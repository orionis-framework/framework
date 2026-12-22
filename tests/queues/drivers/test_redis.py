# ruff: noqa: PLR2004, PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.queues.drivers.redis``."""

from typing import TYPE_CHECKING, Self
import msgspec
from redis.exceptions import NoScriptError, RedisError
from orionis.foundation.config.queue import Redis as RedisConfig
from orionis.queues.drivers.redis import (
    _CLEAR,
    _DELETE,
    _PUSH,
    _RELEASE,
    _RESERVE,
    RedisQueueDriver,
    _script_digest,
)
from orionis.queues.exceptions import QueueConfigurationError, QueueStorageError
from orionis.test import TestCase
from tests.queues.drivers.test_database import make_envelope

if TYPE_CHECKING:
    from orionis.queues.entities.reserved_job import ReservedJob


class _RedisTransport:
    """Provide explicit replies and capture atomic Redis transport calls."""

    __slots__ = (
        "calls",
        "closed",
        "error",
        "missing",
        "replies",
        "sha_calls",
        "size_value",
    )

    def __init__(self: Self) -> None:
        """Initialize a transport fake with explicit controllable state.

        Returns
        -------
        None
            Prepare captured calls and queued replies.
        """
        self.calls: list[tuple[str, int, tuple[object, ...]]] = []
        self.replies: list[object] = []
        self.error: RedisError | None = None
        self.size_value = 0
        self.closed = False
        self.missing = False
        self.sha_calls = []

    async def evalsha(self: Self, digest: str, numkeys: int, *values: object) -> object:
        """Model a warmed Redis script cache and an explicit NOSCRIPT response.

        Parameters
        ----------
        digest : str
            Digest identifying the cached Redis script.
        numkeys : int
            Number of leading arguments that identify Redis keys.
        *values : object
            Redis keys followed by the script arguments.

        Returns
        -------
        object
            Result of the wrapped operation.
        """
        self.sha_calls.append((digest, numkeys, values))
        if self.missing:
            self.missing = False
            raise NoScriptError
        scripts = (_PUSH, _RESERVE, _RELEASE, _DELETE, _CLEAR)
        script = next(script for script in scripts if _script_digest(script) == digest)
        return await self.eval(script, numkeys, *values)

    async def eval(self: Self, script: str, numkeys: int, *values: object) -> object:
        """Capture one script invocation and return its explicitly queued reply.

        Parameters
        ----------
        script : str
            Lua source provided by the driver.
        numkeys : int
            Number of keys preceding bound arguments.
        *values : object
            Supplied keys and arguments.

        Returns
        -------
        object
            Next test reply.
        """
        self.calls.append((script, numkeys, values))
        if self.error is not None:
            raise self.error
        return self.replies.pop(0)

    async def hlen(self: Self, key: str) -> int:
        """Capture a hash-size request and return its explicit count.

        Parameters
        ----------
        key : str
            Payload hash whose jobs are counted.

        Returns
        -------
        int
            Test-controlled persisted job count.
        """
        self.calls.append(("HLEN", 1, (key,)))
        if self.error is not None:
            raise self.error
        return self.size_value

    async def aclose(self: Self) -> None:
        """Record a request to close the transport.

        Returns
        -------
        None
            Mark the explicit fake as closed.
        """
        self.closed = True


class TestRedisQueueDriverTransport(TestCase):
    """Verify driver transport and result validation without a Redis server."""

    __slots__ = ("_driver", "_transport")

    async def asyncSetUp(self: Self) -> None:
        """Create an injected transport with no network connections.

        Returns
        -------
        None
            Bind the driver to an explicit transport fake.
        """
        self._transport = _RedisTransport()
        self._driver = RedisQueueDriver(
            RedisConfig(prefix="test:queues"),
            client=self._transport,
        )

    async def _reserve(self: Self) -> ReservedJob:
        """Prepare and reserve an envelope using a valid transport reply.

        Returns
        -------
        ReservedJob
            Reservation reconstructed from a Redis response.
        """
        envelope = make_envelope("high")
        self._transport.replies.append([envelope.id.encode(), b"envelope", 2, b"4e9"])
        return await self._driver.reserve(("high",), 60.0)

    async def testMissingScriptFallsBackWithoutRepeatingTheTransition(
        self: Self,
    ) -> None:
        """
        Load a missing script on the owning node, then use its digest again.

        Returns
        -------
        None
            Complete the assertions without returning a value.
        """
        self._transport.missing = True
        self._transport.replies.extend([1, 1])
        await self._driver.push(make_envelope("high"))
        await self._driver.push(make_envelope("high"))
        self.assertEqual(len(self._transport.sha_calls), 2)
        self.assertEqual(len(self._transport.calls), 2)
        self.assertTrue(all(len(call[0]) == 40 for call in self._transport.sha_calls))

    async def testPushUsesOneAtomicScriptAndColocatedKeys(self: Self) -> None:
        """Submit payload and availability in one atomic script call.

        Returns
        -------
        None
            Assert namespace, hash tags, script arguments, and stable id.
        """
        envelope = make_envelope("high")
        self._transport.replies.append(1)
        self.assertEqual(await self._driver.push(envelope, delay=5), envelope.id)
        script, key_count, values = self._transport.calls[0]
        self.assertEqual(key_count, 6)
        self.assertTrue(all("{high}" in key for key in values[:key_count]))
        self.assertEqual(values[0], "test:queues:{high}:ready")
        self.assertEqual(values[key_count - 1], "test:queues:{high}:unique")
        self.assertEqual(len(values), key_count + 3)
        self.assertEqual(values[key_count], envelope.id)
        self.assertIsInstance(values[key_count + 1], bytes)
        self.assertIn("HEXISTS", script)
        self.assertEqual(len(self._transport.calls), 1)

    async def testUniquePushReturnsOwnerInOneRoundTrip(self: Self) -> None:
        """Bind the digest and release event to the same script as the payload.

        Returns
        -------
        None
            Return the active owner's UUID without a second Redis operation.
        """
        owner = make_envelope().id
        for until, event in ((False, "delete:"), (True, "reserve:")):
            envelope = msgspec.structs.replace(
                make_envelope(),
                unique_key="a" * 64,
                unique_until_processing=until,
            )
            self._transport.replies.append(owner.encode())
            self.assertEqual(await self._driver.push(envelope), owner)
            script, _, values = self._transport.calls[-1]
            self.assertEqual(script, _PUSH)
            self.assertEqual(values[-2:], (envelope.unique_key, event))
        self.assertEqual(len(self._transport.calls), 2)

    async def testUniquePushRejectsInvalidOwner(self: Self) -> None:
        """Reject malformed ownership replies instead of reporting a duplicate.

        Returns
        -------
        None
            Prevent an invalid job ID from reaching the caller.
        """
        envelope = msgspec.structs.replace(make_envelope(), unique_key="a" * 64)
        for result in (b"bad", b"\xff", None, 0, 3):
            self._transport.replies.append(result)
            with self.assertRaises(QueueStorageError):
                await self._driver.push(envelope)

    async def testReserveRespectsPriorityAndReconstructsClaim(self: Self) -> None:
        """Try queues in priority order and preserve claim metadata.

        Returns
        -------
        None
            Assert first nonempty queue and returned attempt state.
        """
        envelope = make_envelope()
        self._transport.replies.extend(
            [[], [envelope.id.encode(), b"wire", 4, b"4000000000.25"]],
        )
        reserved = await self._driver.reserve(("high", "default"), 60.0)
        self.assertEqual(reserved.id, envelope.id)
        self.assertEqual(reserved.queue, "default")
        self.assertEqual(reserved.payload, b"wire")
        self.assertEqual(reserved.attempts, 4)
        self.assertEqual(reserved.reserved_until, 4000000000.25)
        self.assertEqual(len(reserved.token), 32)
        self.assertEqual(len(self._transport.calls), 2)
        self.assertIn("{high}", self._transport.calls[0][2][0])
        self.assertIn("{default}", self._transport.calls[1][2][0])

    async def testReserveReturnsNoneWhenAllQueuesEmpty(self: Self) -> None:
        """Return no reservation when every priority queue is empty.

        Returns
        -------
        None
            Assert no fabricated reservation is returned.
        """
        self._transport.replies.extend([[], []])
        self.assertIsNone(await self._driver.reserve(("high", "default"), 60.0))

    async def testMalformedRepliesFailExplicitly(self: Self) -> None:
        """Reject malformed claim replies without silently treating them as empty.

        Returns
        -------
        None
            Assert invalid result shape and identifiers fail explicitly.
        """
        for reply in (
            None,
            [b"id"],
            [b"id", "payload", 1, b"4e9"],
            [b"id", b"wire", 0, b"4e9"],
            [b"id", b"wire", "1", b"4e9"],
            [b"\xff", b"wire", 1, b"4e9"],
            [b"id", b"wire", 1],
            [b"id", b"wire", 1, None],
            [b"id", b"wire", 1, b"nan"],
            [b"id", b"wire", 1, b"invalid"],
            [b"id", b"wire", 1, b"0"],
        ):
            self._transport.replies.append(reply)
            with self.assertRaises(QueueStorageError):
                await self._driver.reserve(("default",), 60.0)

    async def testReleaseAndDeleteCarryFencingToken(self: Self) -> None:
        """Bind reservation identifiers and tokens to ownership transitions.

        Returns
        -------
        None
            Assert stale replies remain false and current transitions succeed.
        """
        reserved = await self._reserve()
        self._transport.replies.extend([1, 0, 1, 0])
        self.assertTrue(await self._driver.release(reserved, delay=5))
        self.assertFalse(await self._driver.release(reserved))
        self.assertTrue(await self._driver.delete(reserved))
        self.assertFalse(await self._driver.delete(reserved))
        for script, key_count, values in self._transport.calls[1:]:
            self.assertEqual(values[key_count], reserved.id)
            self.assertEqual(values[key_count + 1], reserved.token)
            self.assertIn("tonumber(lease)", script)

    async def testSizeAndClearReportAllPersistedJobs(self: Self) -> None:
        """Count and clear complete queue state through their transport contracts.

        Returns
        -------
        None
            Assert size and atomic clear result handling.
        """
        self._transport.size_value = 7
        self.assertEqual(await self._driver.size("default"), 7)
        self._transport.replies.append(7)
        self.assertEqual(await self._driver.clear("default"), 7)
        self.assertIn("unpack(KEYS)", self._transport.calls[-1][0])

    async def testTranslateRedisErrorsPreservingCause(self: Self) -> None:
        """Translate transport failures while retaining their original cause.

        Returns
        -------
        None
            Assert Redis diagnostics remain available through exception chaining.
        """
        error_msg = "transport unavailable"
        self._transport.error = RedisError(error_msg)
        with self.assertRaises(QueueStorageError) as raised:
            await self._driver.push(make_envelope())
        self.assertIs(raised.exception.__cause__, self._transport.error)
        with self.assertRaises(QueueStorageError):
            await self._driver.size("default")

    async def testRejectDuplicateIdentifier(self: Self) -> None:
        """Reject Redis's duplicate-id response without mutating the envelope.

        Returns
        -------
        None
            Assert duplicate pushes fail explicitly.
        """
        self._transport.replies.append(0)
        with self.assertRaises(QueueStorageError):
            await self._driver.push(make_envelope())

    async def testCloseLeavesInjectedTransportOwnedByCaller(self: Self) -> None:
        """Preserve caller ownership of an explicitly injected Redis transport.

        Returns
        -------
        None
            Assert external clients are not closed by the driver.
        """
        await self._driver.close()
        self.assertFalse(self._transport.closed)

    async def testRejectInvalidQueueAndPrefix(self: Self) -> None:
        """Reject invalid queue names and Redis key namespaces.

        Returns
        -------
        None
            Assert invalid names fail before script execution.
        """
        with self.assertRaises(QueueConfigurationError):
            await self._driver.reserve(("bad{queue}",), 60.0)
        with self.assertRaises(QueueStorageError):
            RedisQueueDriver(
                RedisConfig(prefix="bad{prefix}"),
                client=self._transport,
            )
        self.assertEqual(self._transport.calls, [])
