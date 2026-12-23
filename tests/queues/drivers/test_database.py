# ruff: noqa: PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.queues.drivers.database``."""

import tempfile
import asyncio
from pathlib import Path
from uuid import uuid4
import msgspec
from orionis.database.connection import Connection
from orionis.database.exceptions import QueryException
from orionis.queues.drivers import database as database_module
from orionis.queues.drivers.database import DatabaseQueueDriver
from orionis.queues.entities.envelope import JobEnvelope
from orionis.queues.exceptions import QueueConfigurationError, QueueStorageError
from orionis.test import TestCase


def make_envelope(queue: str = "default") -> JobEnvelope:
    """Build a valid envelope for driver contract tests.

    Parameters
    ----------
    queue : str, optional
        Logical queue used by the test envelope.

    Returns
    -------
    JobEnvelope
        Unique envelope independent of application job registration.
    """
    return JobEnvelope(
        id=str(uuid4()),
        job="tests.queues.drivers.test_database:ContractJob",
        payload=b"{}",
        connection="database",
        queue=queue,
        max_tries=3,
        timeout=1.0,
        backoff=(0.0,),
    )


class DurableDriverContract:
    """Exercise identical persistence and lease behavior for durable drivers."""

    __slots__ = ()

    async def testUniqueJobSurvivesDelayRetryAndLeaseRecovery(self) -> None:
        """Retain one owner until an acknowledged terminal removal or clear.

        Returns
        -------
        None
            Verify ownership over every nonterminal driver transition.
        """
        first = msgspec.structs.replace(make_envelope(), unique_key="a" * 64)
        second = msgspec.structs.replace(make_envelope(), unique_key=first.unique_key)
        driver = self._driver
        queues = (first.queue,)
        self.assertEqual(await driver.push(first, 10), first.id)
        self.assertEqual(await driver.push(second), first.id)
        self.assertIsNone(await driver.reserve(queues, 60))
        await self._advanceTime(11)
        expired = await driver.reserve(queues, 60)
        self.assertEqual(expired.id, first.id)
        self.assertEqual(await driver.push(second), first.id)
        await self._advanceTime(61)
        reclaimed = await driver.reserve(queues, 60)
        self.assertFalse(await driver.delete(expired))
        self.assertTrue(await driver.release(reclaimed, 10))
        self.assertEqual(await driver.push(second), first.id)
        await self._advanceTime(11)
        current = await driver.reserve(queues, 60)
        self.assertEqual(current.attempts, 3)
        self.assertTrue(await driver.delete(current))
        self.assertEqual(await driver.push(second), second.id)
        self.assertEqual(await driver.clear(first.queue), 1)
        self.assertEqual(await driver.push(first), first.id)

    async def testUntilProcessingCannotEraseItsSuccessor(self) -> None:
        """Drop an early claim once and fence all later retries and cleanup.

        Returns
        -------
        None
            Keep the waiting successor after the original job finishes.
        """
        driver = self._driver
        first = msgspec.structs.replace(
            make_envelope(),
            unique_key="b" * 64,
            unique_until_processing=True,
        )
        second = msgspec.structs.replace(first, id=str(uuid4()))
        third = msgspec.structs.replace(first, id=str(uuid4()))
        self.assertEqual(await driver.push(first), first.id)
        self.assertEqual(await driver.push(second), first.id)
        claim = await driver.reserve((first.queue,), 60)
        self.assertEqual(await driver.push(second, 30), second.id)
        self.assertTrue(await driver.release(claim))
        retry = await driver.reserve((first.queue,), 60)
        self.assertEqual(retry.id, first.id)
        self.assertEqual(await driver.push(third), second.id)
        self.assertTrue(await driver.delete(retry))
        self.assertEqual(await driver.push(third), second.id)
        self.assertEqual(await driver.size(first.queue), 1)

    async def _advanceTime(self, seconds: float) -> None:
        """Wait for a real backend deadline unless a controlled clock is used.

        Parameters
        ----------
        seconds : float
            Duration added to the backend's notion of current time.

        Returns
        -------
        None
            Make delayed work or leases eligible for the next assertion.
        """
        await asyncio.sleep(seconds)

    async def testPushReserveDelete(self) -> None:
        """Round-trip one envelope through a complete reservation.

        Returns
        -------
        None
            Assert stable payload, first attempt, and acknowledged removal.
        """
        envelope = make_envelope()
        self.assertEqual(await self._driver.push(envelope), envelope.id)
        reserved = await self._driver.reserve(("default",), 60.0)
        self.assertIsNotNone(reserved)
        self.assertEqual(reserved.id, envelope.id)
        self.assertEqual(reserved.attempts, 1)
        self.assertEqual(
            msgspec.json.decode(reserved.payload, type=JobEnvelope),
            envelope,
        )
        self.assertEqual(await self._driver.size("default"), 1)
        self.assertIsNone(await self._driver.reserve(("default",), 60.0))
        self.assertTrue(await self._driver.delete(reserved))
        self.assertFalse(await self._driver.delete(reserved))
        self.assertEqual(await self._driver.size("default"), 0)

    async def testDelayedJob(self) -> None:
        """Keep a delayed job unavailable until its deadline.

        Returns
        -------
        None
            Assert delayed visibility and eventual reservation.
        """
        envelope = make_envelope()
        await self._driver.push(envelope, delay=0.08)
        self.assertIsNone(await self._driver.reserve(("default",), 60.0))
        self.assertEqual(await self._driver.size("default"), 1)
        await self._advanceTime(0.12)
        self.assertEqual(
            (await self._driver.reserve(("default",), 60.0)).id,
            envelope.id,
        )

    async def testReleaseDelayAndAttempts(self) -> None:
        """Preserve attempts when releasing a job with delayed availability.

        Returns
        -------
        None
            Assert one increment per successful reservation.
        """
        await self._driver.push(make_envelope())
        reserved = await self._driver.reserve(("default",), 60.0)
        self.assertTrue(await self._driver.release(reserved, delay=0.08))
        self.assertFalse(await self._driver.release(reserved))
        self.assertIsNone(await self._driver.reserve(("default",), 60.0))
        await self._advanceTime(0.12)
        next_reservation = await self._driver.reserve(("default",), 60.0)
        self.assertEqual(next_reservation.attempts, 2)
        self.assertNotEqual(next_reservation.token, reserved.token)
        self.assertFalse(await self._driver.delete(reserved))
        self.assertTrue(await self._driver.delete(next_reservation))

    async def testExpiredLeaseRecoveryAndFencing(self) -> None:
        """Recover expired reservations while rejecting their stale owners.

        Returns
        -------
        None
            Assert fencing before and after another worker reclaims the job.
        """
        envelope = make_envelope()
        await self._driver.push(envelope)
        expired = await self._driver.reserve(("default",), 0.05)
        await self._advanceTime(0.08)
        self.assertFalse(await self._driver.delete(expired))
        self.assertFalse(await self._driver.release(expired))
        reserved = await self._driver.reserve(("default",), 60.0)
        self.assertEqual(reserved.id, envelope.id)
        self.assertEqual(reserved.attempts, 2)
        self.assertNotEqual(expired.token, reserved.token)
        self.assertFalse(await self._driver.delete(expired))
        self.assertFalse(await self._driver.release(expired))
        self.assertTrue(await self._driver.delete(reserved))

    async def testPerJobLeaseExpiryAndRecovery(self) -> None:
        """Reclaim only the shorter lease when two jobs share a queue.

        Returns
        -------
        None
            Check the stored deadlines, subsequent reservations and stale tokens.
        """
        slow = msgspec.structs.replace(make_envelope(), retry_after=240.0)
        fast = msgspec.structs.replace(make_envelope(), retry_after=5.25)
        await self._driver.push(slow)
        first = await self._driver.reserve(("default",), 60.0)
        await self._driver.push(fast)
        second = await self._driver.reserve(("default",), 60.0)
        self.assertEqual(first.reserved_until, self._clock.now + 240.0)
        self.assertEqual(second.reserved_until, self._clock.now + 5.25)
        await self._advanceTime(5.0)
        self.assertIsNone(await self._driver.reserve(("default",), 60.0))
        await self._advanceTime(0.25)
        retry = await self._driver.reserve(("default",), 60.0)
        self.assertEqual(retry.id, fast.id)
        self.assertEqual(retry.reserved_until, self._clock.now + 5.25)
        self.assertFalse(await self._driver.delete(second))
        self.assertTrue(await self._driver.delete(retry))
        await self._advanceTime(60.0)
        self.assertIsNone(await self._driver.reserve(("default",), 60.0))
        self.assertTrue(await self._driver.delete(first))

    async def testQueueIsolationAndPriority(self) -> None:
        """Consume multiple logical queues in explicit priority order.

        Returns
        -------
        None
            Assert isolation and higher-priority consumption.
        """
        low = make_envelope("default")
        high = make_envelope("high")
        await self._driver.push(low)
        await self._driver.push(high)
        self.assertIsNone(await self._driver.reserve(("emails",), 60.0))
        first = await self._driver.reserve(("high", "default"), 60.0)
        second = await self._driver.reserve(("high", "default"), 60.0)
        self.assertEqual(first.id, high.id)
        self.assertEqual(second.id, low.id)

    async def testClearFencesActiveReservations(self) -> None:
        """Remove ready, delayed, and reserved jobs only from the named queue.

        Returns
        -------
        None
            Assert clear counts and stale acknowledgements.
        """
        await self._driver.push(make_envelope())
        reserved = await self._driver.reserve(("default",), 60.0)
        await self._driver.push(make_envelope(), delay=60)
        await self._driver.push(make_envelope())
        await self._driver.push(make_envelope("other"))
        self.assertEqual(await self._driver.clear("default"), 3)
        self.assertEqual(await self._driver.clear("default"), 0)
        self.assertFalse(await self._driver.delete(reserved))
        self.assertEqual(await self._driver.size("default"), 0)
        self.assertEqual(await self._driver.size("other"), 1)

    async def testConcurrentClaimSingleWinner(self) -> None:
        """Grant exactly one of one hundred simultaneous reservation attempts.

        Returns
        -------
        None
            Assert single ownership repeatedly against a durable backend.
        """
        for _ in range(3):
            envelope = make_envelope()
            await self._driver.push(envelope)
            reservations = await asyncio.gather(
                *(self._driver.reserve(("default",), 60.0) for _ in range(100)),
                return_exceptions=True,
            )
            errors = [item for item in reservations if isinstance(item, BaseException)]
            self.assertEqual(errors, [])
            winners = [item for item in reservations if item is not None]
            self.assertEqual(len(winners), 1)
            self.assertEqual(winners[0].id, envelope.id)
            self.assertEqual(winners[0].attempts, 1)
            self.assertTrue(await self._driver.delete(winners[0]))

    async def _consumeJobs(self) -> list[str]:
        """Reserve and acknowledge jobs until the backend has no ready work.

        Returns
        -------
        list of str
            Identifiers processed by this consumer.
        """
        processed = []
        while reserved := await self._driver.reserve(("default",), 60.0):
            processed.append(reserved.id)
            self.assertTrue(await self._driver.delete(reserved))
        return processed

    async def testManyJobsManyWorkers(self) -> None:
        """Process every job without loss across many competing consumers.

        Returns
        -------
        None
            Assert complete, unique acknowledged processing.
        """
        envelopes = [make_envelope() for _ in range(40)]
        for envelope in envelopes:
            await self._driver.push(envelope)
        async with asyncio.TaskGroup() as group:
            consumers = [group.create_task(self._consumeJobs()) for _ in range(20)]
        results = [task.result() for task in consumers]
        processed = [job_id for group in results for job_id in group]
        self.assertEqual(len(processed), len(envelopes))
        self.assertEqual(set(processed), {item.id for item in envelopes})
        self.assertEqual(await self._driver.size("default"), 0)

    async def testRejectInvalidDurations(self) -> None:
        """Reject invalid persistence and lease durations before writing jobs.

        Returns
        -------
        None
            Assert negative delays and nonpositive leases fail explicitly.
        """
        with self.assertRaises(QueueConfigurationError):
            await self._driver.push(make_envelope(), delay=-1)
        with self.assertRaises(QueueConfigurationError):
            await self._driver.reserve(("default",), 0)
        self.assertEqual(await self._driver.size("default"), 0)


class _Clock:
    """Expose a controlled wall clock without assuming SQLite operation speed."""

    __slots__ = ("now",)

    def __init__(self) -> None:
        """Start with an exactly representable epoch timestamp.

        Returns
        -------
        None
            Set the current time for queue storage operations.
        """
        self.now = 1000.0

    def __call__(self) -> float:
        """Return the controlled timestamp.

        Returns
        -------
        float
            Timestamp advanced only by the contract's explicit time hook.
        """
        return self.now


class TestDatabaseQueueDriver(DurableDriverContract, TestCase):
    """Run the durable driver contract against a prefixed SQLite file."""

    __slots__ = (
        "_clock",
        "_connection",
        "_driver",
        "_original_time",
        "_path",
        "_temporary",
    )

    async def asyncSetUp(self) -> None:
        """Create independent pooled connections backed by a temporary file.

        Returns
        -------
        None
            Prepare real database arbitration for concurrent reservations.
        """
        self._original_time = database_module.current_time
        self.addCleanup(setattr, database_module, "current_time", self._original_time)
        self._clock = _Clock()
        database_module.current_time = self._clock
        self._temporary = tempfile.TemporaryDirectory()
        self._path = str(Path(self._temporary.name) / "queues.sqlite")
        self._connection = Connection(
            "queues",
            {
                "driver": "sqlite",
                "database": self._path,
                "prefix": "q_",
                "journal_mode": "WAL",
                "busy_timeout": 30000,
            },
        )
        self._driver = DatabaseQueueDriver(self._connection)
        await self._driver.size("default")

    async def asyncTearDown(self) -> None:
        """Close database handles before removing the temporary directory.

        Returns
        -------
        None
            Release the SQLite file and its containing directory.
        """
        try:
            await self._connection.disconnect()
            self._temporary.cleanup()
        finally:
            database_module.current_time = self._original_time

    async def _advanceTime(self, seconds: float) -> None:
        """Advance queue deadlines deterministically, independent of I/O speed.

        Parameters
        ----------
        seconds : float
            Duration added to the controlled queue clock.

        Returns
        -------
        None
            Yield once after changing the backend's current timestamp.
        """
        self._clock.now += seconds
        await asyncio.sleep(0)

    async def testConcurrentUniqueProducers(self) -> None:
        """Arbitrate identical work across independent engines and pooled connections.

        Returns
        -------
        None
            All producers observe one original message and its unmodified payload.
        """
        connections = [
            Connection(
                f"producer_{index}",
                {
                    "driver": "sqlite",
                    "database": self._path,
                    "prefix": "q_",
                    "journal_mode": "WAL",
                    "busy_timeout": 30000,
                },
            )
            for index in range(4)
        ]
        drivers = [
            DatabaseQueueDriver(connection, "invoices") for connection in connections
        ]
        messages = [
            msgspec.structs.replace(
                make_envelope(),
                unique_key="a" * 64,
                payload=str(index).encode(),
            )
            for index in range(24)
        ]
        try:
            results = await asyncio.gather(
                *(
                    drivers[i % len(drivers)].push(job)
                    for i, job in enumerate(messages)
                ),
            )
            self.assertEqual(len(set(results)), 1)
            self.assertEqual(await drivers[0].size("default"), 1)
            original = next(job for job in messages if job.id == results[0])
            reserved = await drivers[1].reserve(("default",), 60)
            self.assertEqual(reserved.payload, msgspec.json.encode(original))
            self.assertTrue(await drivers[2].delete(reserved))
            self.assertEqual(
                await self._connection.select("SELECT * FROM q_invoices_unique"),
                [],
            )
        finally:
            await asyncio.gather(*(db.disconnect() for db in connections))

    async def testUniqueDispatchSavepointAndCallerRollback(self) -> None:
        """Keep duplicate handling and successful claims inside the caller transaction.

        Returns
        -------
        None
            A rollback undoes both inserts, including cold schema initialization.
        """
        job = msgspec.structs.replace(make_envelope(), unique_key="b" * 64)
        duplicate = msgspec.structs.replace(job, id=str(uuid4()))
        with self.assertRaisesRegex(RuntimeError, "rollback"):
            async with self._connection.transaction():
                self.assertEqual(await self._driver.push(job), job.id)
                self.assertEqual(await self._driver.push(duplicate), job.id)
                self.assertEqual(await self._driver.size("default"), 1)
                message = "rollback"
                raise RuntimeError(message)
        self.assertEqual(await self._driver.size("default"), 0)
        self.assertEqual(await self._driver.push(duplicate), duplicate.id)
        async with self._connection.transaction():
            self.assertEqual(await self._driver.push(job), duplicate.id)
            self.assertEqual(await self._driver.size("default"), 1)
        with self.assertRaises(QueryException):
            await self._driver.push(duplicate)
        self.assertEqual(await self._driver.size("default"), 1)

    async def testUniqueClaimWriteFailureRollsBackMessage(self) -> None:
        """Reject failed SQL writes even when the message itself was inserted.

        Returns
        -------
        None
            The transaction leaves no unprotected work behind.
        """
        await self._driver.clear("default")
        await self._connection.execute(
            "CREATE TRIGGER reject_insert BEFORE INSERT ON q_jobs_unique "
            "BEGIN SELECT RAISE(ABORT, 'blocked'); END",
        )
        with self.assertRaises(QueryException):
            await self._driver.push(
                msgspec.structs.replace(make_envelope(), unique_key="c" * 64),
            )
        self.assertEqual(await self._driver.size("default"), 0)

    async def testOrphanedClaimCannotReportSuccess(self) -> None:
        """Refuse to return the ID of a job removed outside the queue driver.

        Returns
        -------
        None
            Inconsistent storage is surfaced until the queue is cleared.
        """
        job = msgspec.structs.replace(make_envelope(), unique_key="a" * 64)
        await self._driver.push(job)
        await self._connection.execute(
            "DELETE FROM q_jobs WHERE id=:id",
            {"id": job.id},
        )
        fresh = msgspec.structs.replace(job, id=str(uuid4()))
        with self.assertRaises(QueryException):
            await self._driver.push(fresh)
        self.assertEqual(await self._driver.clear("default"), 0)
        self.assertEqual(await self._driver.push(fresh), fresh.id)

    async def testKeyRemovalIsAtomicWithLeaseAndAcknowledgement(self) -> None:
        """Force SQL cleanup failures to roll back the associated queue transition.

        Returns
        -------
        None
            A failed claim release never loses a message or its ownership token.
        """
        for early in (False, True):
            with self.subTest(until_processing=early):
                job = msgspec.structs.replace(
                    make_envelope(),
                    unique_key="d" * 64,
                    unique_until_processing=early,
                )
                await self._driver.push(job)
                await self._connection.execute(
                    "CREATE TRIGGER reject_release BEFORE DELETE ON q_jobs_unique "
                    "BEGIN SELECT RAISE(ABORT, 'blocked'); END",
                )
                if early:
                    with self.assertRaises(QueryException):
                        await self._driver.reserve(("default",), 60)
                else:
                    reserved = await self._driver.reserve(("default",), 60)
                    with self.assertRaises(QueryException):
                        await self._driver.delete(reserved)
                with self.assertRaises(QueryException):
                    await self._driver.clear("default")
                self.assertEqual(await self._driver.size("default"), 1)
                await self._connection.execute("DROP TRIGGER reject_release")
                if early:
                    reserved = await self._driver.reserve(("default",), 60)
                    self.assertEqual(reserved.attempts, 1)
                self.assertTrue(await self._driver.delete(reserved))

    async def testPlainDispatchKeepsLegacySchema(self) -> None:
        """Require no additional schema for ordinary pushes and acknowledgements.

        Returns
        -------
        None
            A job can run on an existing table without creating a claim table.
        """
        await self._driver.push(make_envelope())
        reserved = await self._driver.reserve(("default",), 60)
        self.assertTrue(await self._driver.release(reserved))
        retry = await self._driver.reserve(("default",), 60)
        self.assertTrue(await self._driver.delete(retry))
        self.assertEqual(
            await self._connection.select(
                "SELECT name FROM sqlite_master WHERE name='q_jobs_unique'",
            ),
            [],
        )

    async def testTamperingWithReservedPayloadCannotBypassCleanup(self) -> None:
        """Bind cleanup to durable ownership instead of caller-provided metadata.

        Returns
        -------
        None
            A fabricated ordinary payload cannot leave a unique claim stranded.
        """
        job = msgspec.structs.replace(make_envelope(), unique_key="f" * 64)
        await self._driver.push(job)
        reserved = await self._driver.reserve(("default",), 60)
        forged = msgspec.structs.replace(
            reserved,
            payload=msgspec.json.encode(make_envelope()),
        )
        self.assertTrue(await self._driver.delete(forged))
        self.assertEqual(
            await self._connection.select("SELECT * FROM q_jobs_unique"),
            [],
        )

    async def testCorruptPayloadStillReleasesSqlClaim(self) -> None:
        """Use durable job identity when cleaning up a damaged envelope.

        Returns
        -------
        None
            The worker can remove a corrupt job and a new dispatch can own its key.
        """
        job = msgspec.structs.replace(make_envelope(), unique_key="e" * 64)
        await self._driver.push(job)
        await self._connection.execute(
            "UPDATE q_jobs SET payload=:payload WHERE id=:id",
            {"payload": b"broken", "id": job.id},
        )
        reserved = await self._driver.reserve(("default",), 60)
        self.assertTrue(await self._driver.delete(reserved))
        fresh = msgspec.structs.replace(job, id=str(uuid4()))
        self.assertEqual(await self._driver.push(fresh), fresh.id)

    async def testPersistenceAcrossConnectionRecreation(self) -> None:
        """Retain queued state after rebuilding the driver and connection.

        Returns
        -------
        None
            Assert persisted attempts and delayed reservation state survive.
        """
        envelope = make_envelope()
        await self._driver.push(envelope)
        reserved = await self._driver.reserve(("default",), 60.0)
        await self._driver.release(reserved)
        await self._driver.close()
        await self._connection.disconnect()
        self._connection = Connection(
            "queues",
            {
                "driver": "sqlite",
                "database": self._path,
                "prefix": "q_",
                "journal_mode": "WAL",
                "busy_timeout": 30000,
            },
        )
        self._driver = DatabaseQueueDriver(self._connection)
        next_reservation = await self._driver.reserve(("default",), 60.0)
        self.assertEqual(next_reservation.id, envelope.id)
        self.assertEqual(next_reservation.attempts, 2)

    async def testDamagedLeaseDoesNotBlockFailureHandling(self) -> None:
        """Claim malformed JSON for normal worker failure handling.

        Returns
        -------
        None
            Verify the fallback lease and preservation of the original bytes.
        """
        envelope = make_envelope()
        await self._driver.push(envelope)
        damaged = b'{"retry_after":'
        await self._connection.execute(
            "UPDATE q_jobs SET payload=:payload WHERE id=:id",
            {"payload": damaged, "id": envelope.id},
        )
        reserved = await self._driver.reserve(("default",), 60.0)
        self.assertEqual(reserved.reserved_until, self._clock.now + 60.0)
        self.assertEqual(reserved.payload, damaged)
        self.assertTrue(await self._driver.delete(reserved))

    async def testClosePreservesSharedConnection(self) -> None:
        """Preserve framework connection ownership when closing the driver.

        Returns
        -------
        None
            Assert the shared engine remains usable after queue closure.
        """
        await self._driver.push(make_envelope())
        engine = self._connection._engine
        await self._driver.close()
        self.assertIs(self._connection._engine, engine)
        self.assertEqual(await self._driver.size("default"), 1)

    async def testSchemaUsesIndexesAndFractionalTimestamps(self) -> None:
        """Create useful claim indexes and preserve subsecond deadlines.

        Returns
        -------
        None
            Assert prefixed table indexes and floating timestamp storage.
        """
        envelope = make_envelope()
        await self._driver.push(envelope, delay=0.125)
        rows = await self._connection.select(
            "SELECT available_at, created_at FROM q_jobs WHERE id=:id",
            {"id": envelope.id},
        )
        self.assertIsInstance(rows[0]["available_at"], float)
        self.assertAlmostEqual(
            rows[0]["available_at"] - rows[0]["created_at"],
            0.125,
        )
        indexes = await self._connection.select("PRAGMA index_list(q_jobs)")
        self.assertTrue(any("available_at" in item["name"] for item in indexes))

    async def testRejectUnsafeTableName(self) -> None:
        """Reject invalid SQL identifiers in queue table configuration.

        Returns
        -------
        None
            Assert unsafe table names fail before database access.
        """
        with self.assertRaises(QueueConfigurationError):
            DatabaseQueueDriver(self._connection, "jobs;DROP TABLE jobs")

    async def testFirstUseSchemaRollbackIsRecoverable(self) -> None:
        """Rebuild a lazily created queue table after its transaction rolls back.

        Returns
        -------
        None
            Assert schema readiness never outlives uncommitted creation.
        """
        driver = DatabaseQueueDriver(self._connection, "transaction_jobs")
        with self.assertRaisesRegex(RuntimeError, "rollback"):
            async with self._connection.transaction():
                await driver.push(make_envelope())
                self.assertEqual(await driver.size("default"), 1)
                message = "rollback"
                raise RuntimeError(message)
        self.assertEqual(await driver.size("default"), 0)
        self.assertIsNone(await driver.reserve(("default",), 60.0))

    async def testPushJoinsCurrentTransaction(self) -> None:
        """Keep database queue pushes subject to the caller's transaction.

        Returns
        -------
        None
            Assert a push is removed by rollback on an existing queue table.
        """
        with self.assertRaisesRegex(RuntimeError, "rollback"):
            async with self._connection.transaction():
                await self._driver.push(make_envelope())
                self.assertEqual(await self._driver.size("default"), 1)
                message = "rollback"
                raise RuntimeError(message)
        self.assertEqual(await self._driver.size("default"), 0)

    async def testReserveRejectsAmbientTransaction(self) -> None:
        """Reject reservations that could return an uncommitted lease.

        Returns
        -------
        None
            Assert queue claims cannot join a caller's open transaction.
        """
        await self._driver.push(make_envelope())
        async with self._connection.transaction():
            with self.assertRaisesRegex(QueueStorageError, "committed"):
                await self._driver.reserve(("default",), 60.0)
        self.assertIsNotNone(await self._driver.reserve(("default",), 60.0))

    async def testCommittedPushVisibleToIndependentConnection(self) -> None:
        """Expose a queued job to other connections only after its commit.

        Returns
        -------
        None
            Assert independent consumers cannot reserve uncommitted queue rows.
        """
        independent = Connection(
            "consumer",
            {
                "driver": "sqlite",
                "database": self._path,
                "prefix": "q_",
                "journal_mode": "WAL",
                "busy_timeout": 30000,
            },
        )
        consumer = DatabaseQueueDriver(independent)
        try:
            await consumer.size("default")
            envelope = make_envelope()
            async with self._connection.transaction():
                await self._driver.push(envelope)
                self.assertIsNone(await consumer.reserve(("default",), 60.0))
            reserved = await consumer.reserve(("default",), 60.0)
            self.assertEqual(reserved.id, envelope.id)
        finally:
            await independent.disconnect()

    async def testIndependentDriverWaitsForSchemaCommit(self) -> None:
        """Wait for another connection to commit the queue schema.

        Returns
        -------
        None
            Assert a concurrent creator cannot expose an uncommitted table.
        """
        independent = Connection(
            "bootstrap",
            {
                "driver": "sqlite",
                "database": self._path,
                "prefix": "q_",
                "journal_mode": "WAL",
                "busy_timeout": 30000,
            },
        )
        producer = DatabaseQueueDriver(self._connection, "pending_jobs")
        consumer = DatabaseQueueDriver(independent, "pending_jobs")
        bootstrap = None
        try:
            async with self._connection.transaction():
                self.assertEqual(await producer.size("default"), 0)
                bootstrap = asyncio.create_task(consumer.size("default"))
                completed, _ = await asyncio.wait({bootstrap}, timeout=1.0)
                self.assertFalse(
                    completed,
                    "Schema initialization must wait for the creator's commit.",
                )
            self.assertEqual(await asyncio.wait_for(bootstrap, 5.0), 0)
        finally:
            if bootstrap is not None:
                await asyncio.gather(bootstrap, return_exceptions=True)
            await independent.disconnect()

    async def testIndependentDriversBootstrapAndClaimAtomically(self) -> None:
        """Arbitrate cold schema creation and claims across independent engines.

        Returns
        -------
        None
            Assert one owner across one hundred calls using twenty connections.
        """
        connections = tuple(
            Connection(
                f"worker_{index}",
                {
                    "driver": "sqlite",
                    "database": self._path,
                    "prefix": "q_",
                    "journal_mode": "WAL",
                    "busy_timeout": 30000,
                },
            )
            for index in range(20)
        )
        drivers = tuple(
            DatabaseQueueDriver(connection, "independent_jobs")
            for connection in connections
        )
        try:
            sizes = await asyncio.gather(
                *(driver.size("default") for driver in drivers),
                return_exceptions=True,
            )
            self.assertEqual(
                sizes,
                [0] * len(drivers),
                "\n".join(
                    str(size.__context__ or size)
                    for size in sizes
                    if isinstance(size, BaseException)
                ),
            )
            for _ in range(3):
                envelope = make_envelope()
                await drivers[0].push(envelope)
                reserved = await asyncio.gather(
                    *(
                        drivers[index % len(drivers)].reserve(("default",), 60.0)
                        for index in range(100)
                    ),
                    return_exceptions=True,
                )
                errors = [item for item in reserved if isinstance(item, BaseException)]
                self.assertEqual(errors, [])
                winners = [item for item in reserved if item is not None]
                self.assertEqual(len(winners), 1)
                self.assertEqual(winners[0].id, envelope.id)
                self.assertTrue(await drivers[0].delete(winners[0]))
        finally:
            await asyncio.gather(
                *(connection.disconnect() for connection in connections),
            )
