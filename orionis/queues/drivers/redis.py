# ruff: noqa: TC001
# Keep driver annotations available for runtime inspection.
"""Persist delayed jobs and fenced reservations through atomic Lua scripts."""

import math
from functools import lru_cache
from hashlib import sha1
from typing import Self
from uuid import UUID, uuid4
import msgspec
from redis.asyncio import Redis
from redis.exceptions import NoScriptError, RedisError
from orionis.foundation.config.queue import Redis as RedisConfig
from orionis.queues.contracts.driver import IQueueDriver
from orionis.queues.entities.envelope import JobEnvelope
from orionis.queues.entities.reserved_job import ReservedJob
from orionis.queues.exceptions import QueueStorageError
from orionis.queues.functions import current_time, validate_name, validate_seconds

_ENCODER = msgspec.json.Encoder()
"""Encoder used by ``redis``."""
_RESERVATION_FIELDS = 4
"""Reservation fields value used by ``redis``."""


@lru_cache(maxsize=16)
def _script_digest(script: str) -> str:
    """
    Return Redis's SHA-1 script identifier (not a security digest).

    Parameters
    ----------
    script : str
        Lua source submitted to Redis.

    Returns
    -------
    str
        Hexadecimal SHA-1 identifier expected by Redis EVALSHA.
    """
    return sha1(script.encode(), usedforsecurity=False).hexdigest()


# Validate key types before any transition can remove persisted queue state.
_CHECK_TYPES = """
local expected = {'zset', 'zset', 'hash', 'hash', 'hash', 'hash'}
for index, key in ipairs(KEYS) do
    local actual = redis.call('TYPE', key)['ok']
    if actual ~= 'none' and actual ~= expected[index] then
        return redis.error_reply('Queue key has invalid Redis type')
    end
end
"""
"""Validate key types before any transition can remove persisted queue state."""

# The reverse index includes the transition that owns cleanup. It works even
# when the worker has to discard a corrupt envelope and cannot read its digest.
_RELEASE_UNIQUE = """
local function release_unique(id, event)
    local field = event .. id
    local digest = redis.call('HGET', KEYS[6], field)
    if not digest then return end
    if redis.call('HGET', KEYS[6], digest) == id then
        redis.call('HDEL', KEYS[6], digest, field)
    else
        redis.call('HDEL', KEYS[6], field)
    end
end
"""
"""Drop only the claim held by this job for the given lifecycle event."""

# Store the envelope and availability together without exposing partial state.
_PUSH = (
    _CHECK_TYPES
    + """
if redis.call('HEXISTS', KEYS[3], ARGV[1]) == 1 then return 0 end
if ARGV[4] then
    local owner = redis.call('HGET', KEYS[6], ARGV[4])
    if owner then
        if redis.call('HEXISTS', KEYS[3], owner) == 0 then
            return redis.error_reply('Unique queue payload is missing')
        end
        return owner
    end
    redis.call('HSET', KEYS[6], ARGV[4], ARGV[1], ARGV[5] .. ARGV[1], ARGV[4])
end
redis.call('HSET', KEYS[3], ARGV[1], ARGV[2])
redis.call('HSET', KEYS[4], ARGV[1], 0)
redis.call('ZADD', KEYS[1], ARGV[3], ARGV[1])
return 1
"""
)
"""Store the envelope and availability together without exposing partial state."""

# Reclaim expired leases and move one due job into an owned reservation.
_RESERVE = (
    _CHECK_TYPES
    + _RELEASE_UNIQUE
    + """
local expired = redis.call('ZRANGEBYSCORE', KEYS[2], '-inf', ARGV[1],
                           'LIMIT', 0, 100)
local due = redis.call('ZRANGEBYSCORE', KEYS[1], '-inf', ARGV[1], 'LIMIT', 0, 1)
local id = due[1] or expired[1]
if not id then return {} end
local payload = redis.call('HGET', KEYS[3], id)
if not payload then return redis.error_reply('Queue payload is missing') end
-- Keep malformed messages claimable so the worker can record the failure.
local deadline = ARGV[2]
if string.find(payload, '"retry_after"', 1, true) then
    local ok, envelope = pcall(cjson.decode, payload)
    local duration = ok and type(envelope) == 'table' and envelope.retry_after
    if type(duration) == 'number' and duration > 0 and duration < math.huge then
        -- Return the same precise timestamp stored in the sorted set.
        deadline = string.format('%.17g', tonumber(ARGV[1]) + duration)
    end
end
if not redis.call('HGET', KEYS[4], id) then
    return redis.error_reply('Queue attempt counter is missing')
end
local attempts = redis.call('HINCRBY', KEYS[4], id, 1)
for _, expired_id in ipairs(expired) do
    redis.call('ZREM', KEYS[2], expired_id)
    redis.call('HDEL', KEYS[5], expired_id)
    redis.call('ZADD', KEYS[1], ARGV[1], expired_id)
end
redis.call('ZREM', KEYS[1], id)
redis.call('HSET', KEYS[5], id, ARGV[3])
redis.call('ZADD', KEYS[2], deadline, id)
if attempts == 1 then release_unique(id, 'reserve:') end
return {id, payload, attempts, deadline}
"""
)
"""Reclaim expired leases and move one due job into an owned reservation."""

# Release only a token that still owns an unexpired lease.
_RELEASE = (
    _CHECK_TYPES
    + """
local lease = redis.call('ZSCORE', KEYS[2], ARGV[1])
if redis.call('HGET', KEYS[5], ARGV[1]) ~= ARGV[2]
   or not lease or tonumber(lease) <= tonumber(ARGV[3]) then return 0 end
redis.call('ZREM', KEYS[2], ARGV[1])
redis.call('HDEL', KEYS[5], ARGV[1])
redis.call('ZADD', KEYS[1], ARGV[4], ARGV[1])
return 1
"""
)
"""Release only a token that still owns an unexpired lease."""

# Remove only a token that still owns an unexpired lease.
_DELETE = (
    _CHECK_TYPES
    + _RELEASE_UNIQUE
    + """
local lease = redis.call('ZSCORE', KEYS[2], ARGV[1])
if redis.call('HGET', KEYS[5], ARGV[1]) ~= ARGV[2]
   or not lease or tonumber(lease) <= tonumber(ARGV[3]) then return 0 end
redis.call('ZREM', KEYS[2], ARGV[1])
redis.call('HDEL', KEYS[3], ARGV[1])
redis.call('HDEL', KEYS[4], ARGV[1])
redis.call('HDEL', KEYS[5], ARGV[1])
release_unique(ARGV[1], 'delete:')
return 1
"""
)
"""Remove only a token that still owns an unexpired lease."""

# Remove a queue's complete state and report its previous number of jobs.
_CLEAR = """
local count = redis.call('HLEN', KEYS[3])
redis.call('DEL', unpack(KEYS))
return count
"""
"""Remove a queue's complete state and report its previous number of jobs."""


class RedisQueueDriver(IQueueDriver):
    """Persist delayed jobs and fenced reservations through atomic Lua scripts."""

    __slots__ = ("_client", "_owns_client", "_prefix")
    """Declare the instance attribute slots reserved by this class."""

    def __init__(
        self: Self,
        config: RedisConfig | None = None,
        *,
        client: Redis | None = None,
    ) -> None:
        """
        Configure a lazy Redis transport and queue key namespace.

        Parameters
        ----------
        config : orionis.foundation.config.queue.Redis | None, optional
            Validated host, port, database, password, and namespace settings.
            Use the configuration entity's environment defaults when omitted.
        client : ``redis.asyncio.Redis`` or None, optional
            Externally owned async client, primarily for explicit test fakes.

        Returns
        -------
        None
            Initialize a lazy transport without opening network connections.

        Raises
        ------
        orionis.queues.exceptions.QueueStorageError
            If the configuration type or queue namespace is invalid.
        TypeError
            If an environment default has an invalid type.
        ValueError
            If an environment default fails its configuration validation.
        """
        settings = RedisConfig() if config is None else config
        if not isinstance(settings, RedisConfig):
            error_msg = "Redis queue settings must be a Redis configuration entity."
            raise QueueStorageError(error_msg)
        prefix = settings.prefix
        if not isinstance(prefix, str) or not prefix or "{" in prefix or "}" in prefix:
            error_msg = "Redis queue prefixes must be nonempty without braces."
            raise QueueStorageError(error_msg)
        self._prefix = prefix
        """Prefix applied when constructing names or storage keys."""
        self._owns_client = client is None
        """Whether this object must close the client during its own cleanup."""
        self._client = (
            client
            if client is not None
            else Redis(
                host=settings.endpoint,
                port=settings.port,
                db=settings.db,
                password=settings.password,
                protocol=2,
            )
        )
        """Externally owned async client, primarily for explicit test fakes."""

    def _keys(self: Self, queue: str) -> tuple[str, ...]:
        """
        Return colocated keys for one logical queue.

        Parameters
        ----------
        queue : str
            Logical queue name used as a Redis hash tag.

        Returns
        -------
        tuple of str
            Ready, reserved, envelope, attempts, token and unique claim keys.
        """
        validate_name(queue, "queue")
        base = f"{self._prefix}:{{{queue}}}"
        return tuple(
            f"{base}:{suffix}"
            for suffix in (
                "ready",
                "reserved",
                "payloads",
                "attempts",
                "tokens",
                "unique",
            )
        )

    async def _executeScript(
        self: Self,
        script: str,
        keys: tuple[str, ...],
        arguments: tuple[str | bytes | float, ...],
    ) -> object:
        """
        Execute one atomic Redis transition and translate transport errors.

        Parameters
        ----------
        script : str
            Framework-owned Lua transition source.
        keys : tuple of str
            Redis keys touched by the transition.
        arguments : tuple
            Bound transition arguments.

        Returns
        -------
        object
            Redis reply supplied by the executed script.

        Raises
        ------
        orionis.queues.exceptions.QueueStorageError
            If Redis cannot perform the transition.
        """
        try:
            try:
                return await self._client.evalsha(
                    _script_digest(script),
                    len(keys),
                    *keys,
                    *arguments,
                )
            except NoScriptError:
                # EVAL loads the script on the node owning these cluster keys.
                return await self._client.eval(script, len(keys), *keys, *arguments)
        except RedisError as exception:
            error_msg = "Unable to execute the atomic Redis queue transition."
            raise QueueStorageError(error_msg) from exception

    async def push(self: Self, envelope: JobEnvelope, delay: float = 0) -> str:
        """
        Store an envelope and its availability atomically.

        Parameters
        ----------
        envelope : orionis.queues.JobEnvelope
            Immutable serialized job configuration and state.
        delay : float, optional
            Seconds before the job becomes available.

        Returns
        -------
        str
            Persisted identifier, including the existing owner's ID on a
            duplicate unique dispatch.

        Raises
        ------
        orionis.queues.exceptions.QueueStorageError
            If the job ID already exists, a claim is invalid or persistence fails.
        """
        delay = validate_seconds(delay, "delay")
        arguments: tuple[str | bytes | float, ...] = (
            envelope.id,
            _ENCODER.encode(envelope),
            current_time() + delay,
        )
        if envelope.unique_key is not msgspec.UNSET:
            arguments += (
                envelope.unique_key,
                "reserve:" if envelope.unique_until_processing is True else "delete:",
            )
        result = await self._executeScript(
            _PUSH,
            self._keys(envelope.queue),
            arguments,
        )
        if result == 1:
            return envelope.id
        if result == 0:
            error_msg = f"Queued job {envelope.id!r} already exists."
            raise QueueStorageError(error_msg)
        if isinstance(result, bytes) and envelope.unique_key is not msgspec.UNSET:
            try:
                owner = result.decode("ascii")
                UUID(owner)
            except ValueError as exception:
                error_msg = "Redis returned an invalid unique job identifier."
                raise QueueStorageError(error_msg) from exception
            return owner
        error_msg = "Redis returned an invalid queue push result."
        raise QueueStorageError(error_msg)

    async def reserve(
        self: Self,
        queues: tuple[str, ...],
        retry_after: float,
    ) -> ReservedJob | None:
        """
        Claim one due job in queue priority order.

        Parameters
        ----------
        queues : tuple of str
            Logical queues ordered from highest to lowest priority.
        retry_after : float
            Default lease duration in seconds for jobs without an override.

        Returns
        -------
        orionis.queues.entities.reserved_job.ReservedJob or None
            Acquired reservation, or no available job.

        Raises
        ------
        orionis.queues.exceptions.QueueStorageError
            If Redis returns invalid reservation data.
        """
        retry_after = validate_seconds(retry_after, "retry_after", positive=True)
        for queue in queues:
            now = current_time()
            token = uuid4().hex
            result = await self._executeScript(
                _RESERVE,
                self._keys(queue),
                (now, now + retry_after, token),
            )
            if result == []:
                continue
            if (
                not isinstance(result, list)
                or len(result) != _RESERVATION_FIELDS
                or not isinstance(result[0], bytes)
                or not isinstance(result[1], bytes)
                or not isinstance(result[2], int)
                or result[2] < 1
                or not isinstance(result[3], bytes)
            ):
                error_msg = "Redis returned an invalid queue reservation."
                raise QueueStorageError(error_msg)
            try:
                job_id = result[0].decode("utf-8")
                reserved_until = float(result[3])
            except ValueError as exception:
                error_msg = "Redis returned an invalid job identifier or lease."
                raise QueueStorageError(error_msg) from exception
            if not math.isfinite(reserved_until) or reserved_until <= now:
                error_msg = "Redis returned an invalid reservation deadline."
                raise QueueStorageError(error_msg)
            return ReservedJob(
                id=job_id,
                payload=result[1],
                queue=queue,
                attempts=result[2],
                token=token,
                reserved_until=reserved_until,
            )
        return None

    async def release(self: Self, reserved: ReservedJob, delay: float = 0) -> bool:
        """
        Release a currently owned reservation with optional delay.

        Parameters
        ----------
        reserved : orionis.queues.entities.reserved_job.ReservedJob
            Reservation owned by the releasing worker.
        delay : float, optional
            Seconds before the job becomes available again.

        Returns
        -------
        bool
            Whether an owned, unexpired reservation was released.
        """
        delay = validate_seconds(delay, "delay")
        now = current_time()
        return (
            await self._executeScript(
                _RELEASE,
                self._keys(reserved.queue),
                (reserved.id, reserved.token, now, now + delay),
            )
            == 1
        )

    async def delete(self: Self, reserved: ReservedJob) -> bool:
        """
        Acknowledge a currently owned reservation atomically.

        Parameters
        ----------
        reserved : orionis.queues.entities.reserved_job.ReservedJob
            Reservation owned by the acknowledging worker.

        Returns
        -------
        bool
            Whether an owned, unexpired reservation was removed.
        """
        return (
            await self._executeScript(
                _DELETE,
                self._keys(reserved.queue),
                (reserved.id, reserved.token, current_time()),
            )
            == 1
        )

    async def size(self: Self, queue: str) -> int:
        """
        Count ready, delayed, and reserved jobs in one queue.

        Parameters
        ----------
        queue : str
            Logical queue whose jobs are counted.

        Returns
        -------
        int
            Total persisted jobs in the queue.
        """
        try:
            return await self._client.hlen(self._keys(queue)[2])
        except RedisError as exception:
            error_msg = "Unable to count Redis queue jobs."
            raise QueueStorageError(error_msg) from exception

    async def clear(self: Self, queue: str) -> int:
        """
        Remove every job and reservation in one queue atomically.

        Parameters
        ----------
        queue : str
            Logical queue whose jobs are removed.

        Returns
        -------
        int
            Number of removed jobs, including active reservations.
        """
        result = await self._executeScript(_CLEAR, self._keys(queue), ())
        if not isinstance(result, int):
            error_msg = "Redis returned an invalid queue size."
            raise QueueStorageError(error_msg)
        return result

    async def close(self: Self) -> None:
        """
        Close the transport only when this driver owns its Redis client.

        Returns
        -------
        None
            Release driver-owned pooled Redis connections.
        """
        if self._owns_client:
            await self._client.aclose()
