# ruff: noqa: PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise stores database."""

from __future__ import annotations
import asyncio
import tempfile
from pathlib import Path
from types import SimpleNamespace
from typing import Self
from unittest.mock import patch
from orionis.cache.stores.database import DatabaseCacheBackend
from orionis.database.connection import Connection
from orionis.database.exceptions import QueryException
from orionis.test import TestCase


class TestDatabaseCacheBackend(TestCase):
    """Test ``DatabaseCacheBackend``."""

    async def asyncSetUp(self: Self) -> None:
        """Create an in-memory SQLite connection and a fresh backend per test.

        Provides an isolated, writable database so every test operates
        on its own state without side effects. Tables are created lazily
        by the backend on first access.

        Returns
        -------
        None
            No return value.
        """
        self._connection = Connection(
            "sqlite",
            {"driver": "sqlite", "database": ":memory:", "prefix": ""},
        )
        self.addAsyncCleanup(self._connection.disconnect)
        self._backend = DatabaseCacheBackend(
            connection=self._connection,
            table="cache",
            lock_table="cache_locks",
        )

    # ── get ──────────────────────────────────────────────────────────────────

    async def testGetMissingKeyReturnsDefault(self: Self) -> None:
        """Return the default value when a key does not exist.

        Validates that a missing key produces the caller-supplied default
        rather than raising an exception.

        Returns
        -------
        None
            No return value.
        """
        result = await self._backend.get("absent")
        self.assertIsNone(result)

    async def testGetMissingKeyReturnsCustomDefault(self: Self) -> None:
        """Return a caller-supplied default for a missing key.

        Validates that the default parameter is forwarded correctly and
        not ignored when the key is absent.

        Returns
        -------
        None
            No return value.
        """
        result = await self._backend.get("absent", default="fallback")
        self.assertEqual(result, "fallback")

    async def testGetExistingKeyReturnsValue(self: Self) -> None:
        """Return the stored value for an existing key.

        Validates the basic happy-path: set then get recovers the value.

        Returns
        -------
        None
            No return value.
        """
        await self._backend.set("k1", "hello")
        result = await self._backend.get("k1")
        self.assertEqual(result, "hello")

    async def testGetAfterTtlExpiryReturnsDefault(self: Self) -> None:
        """Return the default value after a key's TTL has elapsed.

        Validates that expired entries are lazily evicted on first read
        and the default is returned instead.

        Returns
        -------
        None
            No return value.
        """
        clock = SimpleNamespace(now=100.125)
        with patch(
            "orionis.cache.stores.database.time",
            SimpleNamespace(time=lambda: clock.now),
        ):
            await self._backend.set("ttl_key", "data", ttl=0.05)
            clock.now += 0.1
            self.assertIsNone(await self._backend.get("ttl_key"))

    # ── set ──────────────────────────────────────────────────────────────────

    async def testSetReturnsTrueOnSuccess(self: Self) -> None:
        """Return True after a successful set operation.

        Validates the documented return value contract for set.

        Returns
        -------
        None
            No return value.
        """
        result = await self._backend.set("k", "v")
        self.assertTrue(result)

    async def testSetOverwritesExistingValue(self: Self) -> None:
        """Overwrite an existing key with a new value.

        Validates that a second set replaces the previous value so get
        returns the latest data.

        Returns
        -------
        None
            No return value.
        """
        await self._backend.set("k", "first")
        await self._backend.set("k", "second")
        result = await self._backend.get("k")
        self.assertEqual(result, "second")

    async def testSetWithNoneTtlPersistsForever(self: Self) -> None:
        """Persist a value with no TTL indefinitely.

        Validates that passing ttl=None stores the entry without an
        expiry timestamp, so it is always returned.

        Returns
        -------
        None
            No return value.
        """
        clock = SimpleNamespace(now=100.125)
        with patch(
            "orionis.cache.stores.database.time",
            SimpleNamespace(time=lambda: clock.now),
        ):
            await self._backend.set("persist", 42, ttl=None)
            clock.now += 10**9
            self.assertEqual(await self._backend.get("persist"), 42)

    async def testSetStoresNoneValue(self: Self) -> None:
        """Store and retrieve an explicit None value.

        Validates that None stored intentionally is recovered as None,
        not confused with a missing-key None.

        Returns
        -------
        None
            No return value.
        """
        await self._backend.set("null_key", None)
        result = await self._backend.get("null_key", default="missing")
        self.assertIsNone(result)

    # ── exists ───────────────────────────────────────────────────────────────

    async def testExistsTrueForExistingKey(self: Self) -> None:
        """Return True when the key exists and has not expired.

        Validates the exists method for the basic present-key case.

        Returns
        -------
        None
            No return value.
        """
        await self._backend.set("ex", "val")
        self.assertTrue(await self._backend.exists("ex"))

    async def testExistsFalseForMissingKey(self: Self) -> None:
        """Return False when the key has never been stored.

        Validates that exists does not raise for unknown keys.

        Returns
        -------
        None
            No return value.
        """
        self.assertFalse(await self._backend.exists("ghost"))

    async def testExistsFalseAfterExpiry(self: Self) -> None:
        """Return False after a key's TTL has elapsed.

        Validates that exists uses the same lazy-eviction logic as get.

        Returns
        -------
        None
            No return value.
        """
        clock = SimpleNamespace(now=100.125)
        with patch(
            "orionis.cache.stores.database.time",
            SimpleNamespace(time=lambda: clock.now),
        ):
            await self._backend.set("exp", "x", ttl=0.05)
            clock.now += 0.1
            self.assertFalse(await self._backend.exists("exp"))

    # ── delete ───────────────────────────────────────────────────────────────

    async def testDeleteExistingKeyReturnsOne(self: Self) -> None:
        """Remove an existing key and report it as deleted.

        Validates the documented int contract (1 for an existing key).

        Returns
        -------
        None
            No return value.
        """
        await self._backend.set("d", "v")
        result = await self._backend.delete("d")
        self.assertEqual(result, 1)
        self.assertFalse(await self._backend.exists("d"))

    async def testDeleteMissingKeyReturnsZero(self: Self) -> None:
        """Report zero affected rows when deleting an absent key.

        Validates that deleting a non-existent key does not raise.

        Returns
        -------
        None
            No return value.
        """
        result = await self._backend.delete("missing")
        self.assertEqual(result, 0)

    # ── clear ────────────────────────────────────────────────────────────────

    async def testClearRemovesAllEntries(self: Self) -> None:
        """Remove every stored entry from the table.

        Validates that clear wipes all rows regardless of key.

        Returns
        -------
        None
            No return value.
        """
        await self._backend.set("a", 1)
        await self._backend.set("b", 2)
        result = await self._backend.clear()
        self.assertTrue(result)
        self.assertFalse(await self._backend.exists("a"))
        self.assertFalse(await self._backend.exists("b"))

    # ── multi get/set ────────────────────────────────────────────────────────

    async def testMultiGetReturnsValuesInOrder(self: Self) -> None:
        """Return values matching the order of the requested keys.

        Validates that missing keys map to None within the batch result.

        Returns
        -------
        None
            No return value.
        """
        await self._backend.set("m1", "one")
        await self._backend.set("m2", "two")
        result = await self._backend.multiGet(["m1", "m2", "missing"])
        self.assertEqual(result, ["one", "two", None])

    async def testMultiGetBatchesKeysAndPreservesValues(self: Self) -> None:
        """Read live keys in one query and avoid sharing decoded objects.

        Returns
        -------
        None
            No return value.
        """
        await self._backend.set("a", ["value"])
        await self._backend.set("b", None)
        await self._backend.set("expired", "stale", ttl=-1)
        missing = object()
        with patch.object(
            Connection,
            "select",
            wraps=self._connection.select,
        ) as select:
            self.assertEqual(await self._backend.multiGet([]), [])
            select.assert_not_awaited()
            values = await self._backend.multiGet(
                ["a", "expired", "b", "a"],
                missing,
            )
            select.assert_awaited_once()
        self.assertEqual(values, [["value"], missing, None, ["value"]])
        self.assertIsNot(values[0], values[3])
        self.assertEqual(
            await self._connection.select(
                "SELECT cache_key FROM cache WHERE cache_key = :key",
                {"key": "expired"},
            ),
            [],
        )

    async def testMultiGetLimitsBatchSize(self: Self) -> None:
        """Bind large requests in bounded batches while keeping key order.

        Returns
        -------
        None
            No return value.
        """
        await self._backend.set("last", 0)
        keys = [f"missing-{index}" for index in range(1000)]
        with patch.object(
            Connection,
            "select",
            wraps=self._connection.select,
        ) as select:
            values = await self._backend.multiGet([*keys, "last"], "unknown")
        self.assertEqual(values, ["unknown"] * len(keys) + [0])
        self.assertGreater(select.await_count, 1)
        self.assertLessEqual(select.await_count, 4)

    async def testMultiGetHonorsDatabaseCollation(self: Self) -> None:
        """Preserve single-key lookup semantics for case-insensitive keys.

        Returns
        -------
        None
            No return value.
        """
        await self._connection.statement(
            "CREATE TABLE cache (cache_key TEXT PRIMARY KEY COLLATE NOCASE, "
            "cache_value TEXT, expiration REAL)",
        )
        await self._backend.set("lower", "value")
        self.assertEqual(
            await self._backend.multiGet(["LOWER", "lower", "miss"], "missing"),
            ["value", "value", "missing"],
        )

    async def testMultiGetBoundsCollatedMisses(self: Self) -> None:
        """
        Resolve aliases and misses in bounded reads without sharing decoded objects.

        Returns
        -------
        None
            Check query counts and per-position results across batch boundaries.
        """
        await self._connection.statement(
            "CREATE TABLE cache (cache_key TEXT PRIMARY KEY COLLATE NOCASE, "
            "cache_value TEXT, expiration REAL)",
        )
        await self._backend.set("lower", [1])
        await self._backend.set("null", None)
        missing = object()
        absent = [f"miss-{index}" for index in range(499)]
        with patch.object(
            Connection,
            "select",
            wraps=self._connection.select,
        ) as select:
            values = await self._backend.multiGet(["LOWER", *absent], missing)
            self.assertEqual(values, [[1], *([missing] * 499)])
            self.assertLessEqual(select.await_count, 3)
            select.reset_mock()
            keys = ["lower", "LOWER", "Null", "LOWER", *absent, "Lower"]
            values = await self._backend.multiGet(keys, missing)
            self.assertEqual(values, [[1], [1], None, [1], *([missing] * 499), [1]])
            self.assertIsNot(values[1], values[3])
            self.assertIsNot(values[1], values[-1])
            self.assertLessEqual(select.await_count, 6)

    async def testMultiGetAvoidsShadowingThePhysicalTable(self: Self) -> None:
        """
        Resolve aliases when the prefixed table shares the lookup relation's name.

        Returns
        -------
        None
            Read the value from the physical cache table through its collation.
        """
        connection = Connection(
            "sqlite",
            {"driver": "sqlite", "database": ":memory:", "prefix": "re"},
        )
        self.addAsyncCleanup(connection.disconnect)
        backend = DatabaseCacheBackend(connection, "quested")
        await connection.statement(
            "CREATE TABLE requested (cache_key TEXT PRIMARY KEY COLLATE NOCASE, "
            "cache_value TEXT, expiration REAL)",
        )
        await backend.set("lower", [1])
        self.assertEqual(await backend.multiGet(["LOWER", "missing"]), [[1], None])

    async def testMultiSetUsesBoundedWrites(self: Self) -> None:
        """
        Limit insert and overwrite operations while preserving key order and TTL.

        Returns
        -------
        None
            Verify the final payload and expiration after each operation.
        """
        await self._connection.statement(
            "CREATE TABLE cache (cache_key TEXT PRIMARY KEY COLLATE NOCASE, "
            "cache_value TEXT, expiration REAL)",
        )
        await self._backend.migrate()
        pairs = [(f"k{i}", [i]) for i in range(700)]
        with patch.object(Connection, "_run", wraps=self._connection._run) as run:
            self.assertTrue(await self._backend.multiSet([], ttl=0))
            run.assert_not_awaited()
            self.assertTrue(await self._backend.multiSet(pairs, ttl=0))
            self.assertLessEqual(run.await_count, 3)
            self.assertIsNone(await self._backend.get("k10"))
            run.reset_mock()
            self.assertTrue(
                await self._backend.multiSet(
                    [*pairs, ("K0", {"last": True}), ("k1", None), ("k2", 0)],
                ),
            )
            self.assertLessEqual(run.await_count, 3)
        missing = object()
        values = await self._backend.multiGet(["k0", "k1", "k2", "K699"], missing)
        self.assertEqual(values, [{"last": True}, None, 0, [699]])
        self.assertEqual(
            await self._connection.select(
                "SELECT cache_key FROM cache WHERE cache_key = 'K0'",
            ),
            [{"cache_key": "k0"}],
        )

    async def testMultiSetPreservesPrefixOnFailure(self: Self) -> None:
        """
        Keep preceding writes when a later value or database constraint fails.

        Returns
        -------
        None
            Check that each failure leaves subsequent pairs untouched.
        """
        await self._connection.statement(
            "CREATE TABLE cache (cache_key TEXT PRIMARY KEY "
            "CHECK (cache_key != 'bad'), "
            "cache_value TEXT, expiration REAL)",
        )
        with self.assertRaises(TypeError):
            await self._backend.multiSet([("a", 1), ("b", object()), ("c", 3)])
        with self.assertRaises(QueryException):
            await self._backend.multiSet([("d", 4), ("bad", 5), ("f", 6)])
        with self.assertRaises(UnicodeEncodeError):
            await self._backend.multiSet([("g", 7), (chr(0xD800), 8), ("i", 9)])
        self.assertEqual(
            await self._backend.multiGet(["a", "b", "c", "d", "bad", "f", "g", "i"]),
            [1, None, None, 4, None, None, 7, None],
        )

    async def testMultiSetRespectsCallerTransaction(self: Self) -> None:
        """
        Roll back every batch write when the caller rolls back a transaction.

        Returns
        -------
        None
            Check visibility during and after the caller's transaction.
        """
        await self._backend.set("a", "existing")
        await self._connection.begin()
        try:
            await self._backend.multiSet([("a", 1), ("b", 2)])
            self.assertEqual(await self._backend.multiGet(["a", "b"]), [1, 2])
        finally:
            await self._connection.rollback()
        self.assertEqual(await self._backend.multiGet(["a", "b"]), ["existing", None])

    async def testMultiSetStoresAllPairs(self: Self) -> None:
        """Store every key/value pair from a batch write.

        Validates that all pairs become individually retrievable.

        Returns
        -------
        None
            No return value.
        """
        result = await self._backend.multiSet([("s1", "a"), ("s2", "b")])
        self.assertTrue(result)
        self.assertEqual(await self._backend.get("s1"), "a")
        self.assertEqual(await self._backend.get("s2"), "b")

    async def testAiocacheAliasesDelegateToCamelCaseMethods(self: Self) -> None:
        """Delegate the snake_case aliases to their camelCase counterparts.

        Validates the aiocache-compatible multi_get/multi_set aliases.

        Returns
        -------
        None
            No return value.
        """
        await self._backend.multi_set([("al1", "x")])
        result = await self._backend.multi_get(["al1"])
        self.assertEqual(result, ["x"])

    # ── add ──────────────────────────────────────────────────────────────────

    async def testAddStoresValueWhenKeyIsAbsent(self: Self) -> None:
        """Store the value when the key does not already exist.

        Validates the happy path of the add operation.

        Returns
        -------
        None
            No return value.
        """
        result = await self._backend.add("new", "val")
        self.assertTrue(result)
        self.assertEqual(await self._backend.get("new"), "val")

    async def testAddRaisesWhenKeyAlreadyExists(self: Self) -> None:
        """Raise ValueError when attempting to add an existing key.

        Validates the documented conflict behaviour of add.

        Returns
        -------
        None
            No return value.
        """
        await self._backend.set("dup", "existing")
        with self.assertRaises(ValueError):
            await self._backend.add("dup", "other")

    # ── increment ────────────────────────────────────────────────────────────

    async def testIncrementCreatesKeyWhenAbsent(self: Self) -> None:
        """Create the key with the delta value when it does not exist.

        Validates the documented auto-creation behaviour of increment.

        Returns
        -------
        None
            No return value.
        """
        result = await self._backend.increment("counter")
        self.assertEqual(result, 1)

    async def testIncrementAddsDeltaToExistingValue(self: Self) -> None:
        """Add the delta to an existing integer value.

        Validates the basic increment happy path.

        Returns
        -------
        None
            No return value.
        """
        await self._backend.set("counter2", 10)
        result = await self._backend.increment("counter2", delta=5)
        self.assertEqual(result, 15)
        self.assertEqual(await self._backend.get("counter2"), 15)

    async def testIncrementSupportsNegativeDelta(self: Self) -> None:
        """Subtract from the stored value using a negative delta.

        Validates that increment doubles as decrement via sign inversion.

        Returns
        -------
        None
            No return value.
        """
        await self._backend.set("counter3", 10)
        result = await self._backend.increment("counter3", delta=-4)
        self.assertEqual(result, 6)

    async def testIncrementResetsAfterExpiry(self: Self) -> None:
        """Restart the counter from the delta once the previous entry expired.

        Validates that increment treats an expired row as absent.

        Returns
        -------
        None
            No return value.
        """
        clock = SimpleNamespace(now=100.125)
        with patch(
            "orionis.cache.stores.database.time",
            SimpleNamespace(time=lambda: clock.now),
        ):
            await self._backend.set("counter4", 10, ttl=0.05)
            clock.now += 0.1
            self.assertEqual(await self._backend.increment("counter4"), 1)

    # ── atomic locks ─────────────────────────────────────────────────────────

    async def testAcquireLockSucceedsWhenFree(self: Self) -> None:
        """Acquire the lock when no row exists for the key yet.

        Validates the base case of the row-based lock.

        Returns
        -------
        None
            No return value.
        """
        acquired = await self._backend.acquireLock("res", "owner-a", lease=5)
        self.assertTrue(acquired)

    async def testAcquireLockFailsWhenHeldByAnotherOwner(self: Self) -> None:
        """Refuse to grant the lock to a different owner while it is valid.

        Validates mutual exclusion between distinct owner tokens.

        Returns
        -------
        None
            No return value.
        """
        await self._backend.acquireLock("res2", "owner-a", lease=5)
        acquired = await self._backend.acquireLock("res2", "owner-b", lease=5)
        self.assertFalse(acquired)

    async def testAcquireLockSucceedsForSameOwner(self: Self) -> None:
        """Allow the current owner to renew its own lock.

        Validates that re-acquiring with the same owner token succeeds.

        Returns
        -------
        None
            No return value.
        """
        await self._backend.acquireLock("res3", "owner-a", lease=5)
        acquired = await self._backend.acquireLock("res3", "owner-a", lease=5)
        self.assertTrue(acquired)

    async def testAcquireLockSucceedsAfterExpiry(self: Self) -> None:
        """Steal an expired lock row on behalf of a new owner.

        Validates that a lease elapsing releases the lock automatically.

        Returns
        -------
        None
            No return value.
        """
        clock = SimpleNamespace(now=100.125)
        with patch(
            "orionis.cache.stores.database.time",
            SimpleNamespace(time=lambda: clock.now),
        ):
            await self._backend.acquireLock("res4", "owner-a", lease=0.05)
            clock.now += 0.1
            self.assertTrue(await self._backend.acquireLock("res4", "owner-b", lease=5))

    async def testReleaseLockAllowsReacquisitionByOtherOwner(self: Self) -> None:
        """Free the lock row so another owner can acquire it immediately.

        Validates the explicit release path of the row-based lock.

        Returns
        -------
        None
            No return value.
        """
        await self._backend.acquireLock("res5", "owner-a", lease=5)
        await self._backend.releaseLock("res5", "owner-a")
        acquired = await self._backend.acquireLock("res5", "owner-b", lease=5)
        self.assertTrue(acquired)

    # ── expiration column ────────────────────────────────────────────────────

    async def testEntryExpirationKeepsSubSecondPrecision(self: Self) -> None:
        """Store a fractional TTL without losing its decimals.

        Validates that the expiration column is wide enough for the
        floating point TTL the public API accepts, so an integer column
        can never silently round it.

        Returns
        -------
        None
            No return value.
        """
        with patch(
            "orionis.cache.stores.database.time",
            SimpleNamespace(time=lambda: 100.125),
        ):
            await self._backend.set("fractional", "v", ttl=0.25)
        rows = await self._connection.select(
            "SELECT expiration FROM cache WHERE cache_key = :k",
            {"k": "fractional"},
        )
        self.assertEqual(rows[0]["expiration"], 100.375)

    async def testLockExpirationKeepsSubSecondPrecision(self: Self) -> None:
        """Store a fractional lease without losing its decimals.

        Validates that a short lease is honoured with the granularity it
        was requested with, instead of being widened to a whole second.

        Returns
        -------
        None
            No return value.
        """
        with patch(
            "orionis.cache.stores.database.time",
            SimpleNamespace(time=lambda: 100.125),
        ):
            await self._backend.acquireLock("res6", "owner-a", lease=0.25)
        rows = await self._connection.select(
            "SELECT expiration FROM cache_locks WHERE cache_key = :k",
            {"k": "res6"},
        )
        self.assertEqual(rows[0]["expiration"], 100.375)


class TestDatabaseCacheBackendConcurrency(TestCase):
    """Test the atomicity of the operations several callers may race on.

    These run against a file database on purpose: an in-memory SQLite
    database is served by a ``StaticPool``, so every task shares a single
    connection and one task's rollback undoes another task's insert,
    which hides the very behaviour under test.
    """

    async def asyncSetUp(self: Self) -> None:
        """Create a file-backed database and a ready backend per test.

        Gives every concurrent task its own connection, so the database
        arbitrates the race instead of the pool.

        Returns
        -------
        None
            No return value.
        """
        self._tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmpdir.cleanup)
        self._connection = Connection(
            "sqlite",
            {
                "driver": "sqlite",
                "database": str(Path(self._tmpdir.name) / "cache.sqlite"),
                "prefix": "",
                # Match the concurrent SQLite queue fixture: readers must not
                # exhaust SQLite's short default busy timeout under asyncio debug.
                "journal_mode": "WAL",
                "busy_timeout": 30000,
            },
        )
        self.addAsyncCleanup(self._connection.disconnect)
        self._backend = DatabaseCacheBackend(
            connection=self._connection,
            table="cache",
        )
        await self._backend._ensureSchema()

    async def testConcurrentBatchWritersKeepCompleteValues(self: Self) -> None:
        """
        Keep one complete payload per key while writers compete for the same rows.

        Returns
        -------
        None
            Check every writer succeeds and unrelated keys remain available.
        """
        writes = [
            self._backend.multiSet([("common", [i, i]), (f"own-{i}", i)])
            for i in range(8)
        ]
        self.assertTrue(all(await asyncio.gather(*writes)))
        self.assertIn(await self._backend.get("common"), [[i, i] for i in range(8)])
        keys = [f"own-{i}" for i in range(8)]
        self.assertEqual(await self._backend.multiGet(keys), list(range(8)))

    async def testConcurrentAddGrantsASingleWinner(self: Self) -> None:
        """Let exactly one concurrent caller create the key.

        Validates that add() decides the winner through the primary key
        instead of a check-then-act pair, which every caller could pass
        before any of them inserted.

        Returns
        -------
        None
            No return value.
        """
        results = await asyncio.gather(
            *(self._backend.add("race", f"value-{n}") for n in range(10)),
            return_exceptions=True,
        )

        granted = [r for r in results if r is True]
        rejected = [r for r in results if isinstance(r, ValueError)]

        self.assertEqual(len(granted), 1)
        self.assertEqual(len(rejected), 9)

    async def testConcurrentIncrementsAreNotLost(self: Self) -> None:
        """Apply every concurrent increment to the same counter.

        Validates the compare-and-swap retry: a plain read-modify-write
        lets simultaneous writers overwrite each other and the counter
        ends far below the number of calls.

        Returns
        -------
        None
            No return value.
        """
        await self._backend.set("hits", 0)

        await asyncio.gather(
            *(self._backend.increment("hits") for _ in range(10)),
        )

        self.assertEqual(await self._backend.get("hits"), 10)

    async def testConcurrentIncrementsCreateTheCounterOnce(self: Self) -> None:
        """Reach the exact total when the counter does not exist yet.

        Validates that the creation path is retried instead of letting
        two callers both believe they initialised the counter.

        Returns
        -------
        None
            No return value.
        """
        await asyncio.gather(
            *(self._backend.increment("fresh") for _ in range(10)),
        )

        self.assertEqual(await self._backend.get("fresh"), 10)

    async def testConcurrentLockAttemptsGrantASingleOwner(self: Self) -> None:
        """Hand the lock row to one owner when several race for it.

        Validates that the row-based lock keeps mutual exclusion when
        every contender reaches the table at the same time.

        Returns
        -------
        None
            No return value.
        """
        results = await asyncio.gather(
            *(
                self._backend.acquireLock("hot", f"owner-{n}", lease=5)
                for n in range(10)
            ),
        )

        self.assertEqual(sum(1 for granted in results if granted), 1)
