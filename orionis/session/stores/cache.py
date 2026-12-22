# ruff: noqa: PLC0415, SLF001, TC001
# Expose cache contract types to runtime dependency injection.

"""Session store backed by the framework's cache system."""

from datetime import UTC, datetime
from math import ceil
from typing import Any
from orionis.cache.contracts.cache_manager import ICacheManager
from orionis.cache.contracts.repository import ICacheRepository
from orionis.session.contracts.store import _GuardedStore
from orionis.session.entities.record import SessionRecord

# Namespace prefix keeping session entries away from unrelated cache keys.
_KEY_PREFIX: str = "session:"
"""Namespace prefix keeping session entries away from unrelated cache keys."""


class CacheSessionStore(_GuardedStore):
    """
    Session store backed by the framework's cache system.

    Persist each session as one cache entry. Truncate its remaining TTL to
    whole seconds so rounding cannot prolong the record's deadline. This can
    expire a record up to one second early; deadlines less than one full
    second away cannot be persisted or renewed by write or update. The
    guarded operation rounds only the backend's eviction timer up so even
    one-second transfers can be stored. Reads enforce their exact deadline.
    Physical eviction depends on the backend, clock and transport latency.

    Notes
    -----
    ``ICacheManager`` exposes no way to enumerate stored keys, so this
    store cannot (and does not need to) implement an active
    :meth:`orionis.session.stores.cache.CacheSessionStore.gc`:
    the backend enforces expiration. Physical removal of stale entries depends
    on that backend's cleanup policy and may occur only when they are read.
    """

    __slots__ = ("_repository",)
    """Declare the instance attribute slots reserved by this class."""

    def __init__(self, cache: ICacheManager, store: str | None = None) -> None:
        """
        Bind the store to the requested (or default) cache repository.

        Parameters
        ----------
        cache : orionis.cache.contracts.ICacheManager
            The application's cache manager.
        store : str | None, optional
            Name of the cache store to use.  ``None`` selects the
            configured default store.

        Returns
        -------
        None
            No return value.
        """
        self._repository: ICacheRepository = cache.store(store)
        """Repository produced by ``cache.store``."""

    async def read(self, session_id: str) -> SessionRecord | None:
        """
        Return the stored record for *session_id*, or ``None``.

        Parameters
        ----------
        session_id : str
            Unique session identifier to look up.

        Returns
        -------
        orionis.session.entities.record.SessionRecord | None
            The stored record, or ``None`` when absent or expired.
        """
        payload: dict[str, Any] | None = await self._repository.get(
            _KEY_PREFIX + session_id,
        )

        if not isinstance(payload, dict) or payload.get("id") != session_id:
            return None
        expiration = payload.get("expires_at")
        if isinstance(expiration, str):
            try:
                expiration = datetime.fromisoformat(expiration)
            except ValueError:
                return None
        data = payload.get("data")
        if not isinstance(expiration, datetime) or not isinstance(data, dict):
            return None

        try:
            record = SessionRecord(
                id=payload["id"],
                data=data,
                expires_at=expiration,
            )
        except (ValueError, OverflowError):
            return None
        return record if record.expires_at > datetime.now(UTC) else None

    async def write(self, record: SessionRecord) -> None:
        """
        Insert or replace the record keyed by its identifier.

        The cache entry's TTL is derived from ``record.expires_at``; a
        record with less than one full second remaining is deleted instead.

        Parameters
        ----------
        record : orionis.session.entities.record.SessionRecord
            The record to persist.

        Returns
        -------
        None
            No return value.
        """
        ttl = int((record.expires_at - datetime.now(UTC)).total_seconds())

        if ttl <= 0:
            await self.delete(record.id)
            return

        payload = {
            "id": record.id,
            "data": record.data,
            "expires_at": record.expires_at.astimezone(UTC),
        }
        await self._repository.set(_KEY_PREFIX + record.id, payload, ttl=ttl)

    async def update(self, record: SessionRecord) -> bool:
        """
        Replace a live cache session without recreating a missing key.

        Parameters
        ----------
        record : orionis.session.entities.record.SessionRecord
            Replacement record.

        Returns
        -------
        bool
            Whether the cache atomically replaced a live record. Return False
            when the replacement has less than one full second remaining.
        """
        ttl = int((record.expires_at - datetime.now(UTC)).total_seconds())
        if ttl <= 0:
            return False
        return await self._repository.replace(
            _KEY_PREFIX + record.id,
            {
                "id": record.id,
                "data": record.data,
                "expires_at": record.expires_at.astimezone(UTC),
            },
            ttl=ttl,
        )

    def _requireComparison(self) -> None:
        """Check that the backend implements a real optimistic cache operation.

        Returns
        -------
        None
            Allow protected requests only after the backend check passes.

        Raises
        ------
        SessionStorageException
            If no atomic comparison is available for the selected backend.
        """
        from orionis.cache.locks.lock import _is_backend
        from orionis.cache.repository import CacheRepository
        from orionis.session.exceptions import SessionStorageException

        repository = self._repository
        if isinstance(repository, CacheRepository) and any(
            _is_backend(repository._backend, module, name)
            for module, name in (
                ("aiocache.backends.memory", "SimpleMemoryBackend"),
                ("aiocache.backends.redis", "RedisBackend"),
                ("aiocache.backends.memcached", "MemcachedBackend"),
                ("orionis.cache.stores.file", "FileCacheBackend"),
                ("orionis.cache.stores.database", "DatabaseCacheBackend"),
            )
        ):
            return
        message = (
            "Guarded sessions require a cache with atomic comparison. "
            "Select a native Orionis cache store or a direct session driver."
        )
        raise SessionStorageException(message)

    def _deliveryStore(self) -> CacheSessionStore:
        """Select the isolated page delivery store at HTTP startup.

        Returns
        -------
        CacheSessionStore
            Dedicated storage or a store supporting a disjoint key prefix.
        """
        self._requireComparison()
        return self

    async def _compareAndSet(
        self,
        record: SessionRecord,
        previous: SessionRecord | None,
        *,
        remove: bool = False,
    ) -> bool:
        """Create a missing record or change a matching live record atomically.

        Parameters
        ----------
        record : SessionRecord
            Proposed record, or existing record on removal.
        previous : SessionRecord | None
            Independent snapshot read at request start, None to require absence.
        remove : bool
            Remove the matched record instead of storing the replacement.

        Returns
        -------
        bool
            Whether the operation acquired the requested state.
        """
        from aiocache.lock import OptimisticLock, OptimisticLockError

        repository = self._repository
        key = _KEY_PREFIX + record.id
        # Truncating a one-second transfer always gives it a zero-second TTL.
        # The payload enforces the exact deadline independently of eviction.
        ttl = ceil((record.expires_at - datetime.now(UTC)).total_seconds())
        if ttl <= 0:
            return False
        payload = {
            "id": record.id,
            "data": record.data,
            "expires_at": record.expires_at.astimezone(UTC),
        }
        if previous is None:
            return not remove and await repository.add(key, payload, ttl=ttl)

        backend = repository._backend
        prefixed = repository._k(key)
        if hasattr(backend, "_compareAndSet"):
            return await backend._compareAndSet(
                prefixed,
                {
                    "id": previous.id,
                    "data": previous.data,
                    "expires_at": previous.expires_at.astimezone(UTC),
                },
                None if remove else payload,
                ttl,
            )
        async with OptimisticLock(backend, prefixed) as lock:
            # A missing token disables aiocache's compare-and-set check.
            if lock._token is None or not previous._matches(await self.read(record.id)):
                return False
            try:
                # A one-second invalid marker revokes the ID in the same CAS.
                # An unconditional delete here could remove another writer.
                return await lock.cas(
                    {} if remove else payload, ttl=1 if remove else ttl,
                )
            except OptimisticLockError:
                return False

    async def delete(self, session_id: str) -> bool:
        """
        Remove the record for *session_id* (no-op when absent).

        Parameters
        ----------
        session_id : str
            Unique session identifier to remove.

        Returns
        -------
        bool
            True only when an entry was deleted.
        """
        return await self._repository.delete(_KEY_PREFIX + session_id)

    async def gc(self) -> None:
        """
        Leave expiration cleanup to the cache backend's TTL.

        Returns
        -------
        None
            No return value.
        """
