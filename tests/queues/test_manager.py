# ruff: noqa: PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.queues.manager``."""

import asyncio
import sys
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, patch
from uuid import uuid4
from orionis.container.providers.deferrable_provider import DeferrableProvider
from orionis.container.context.scope import ScopedContext
from orionis.database.connection import Connection
from orionis.database.connection_manager import ConnectionManager
from orionis.database.contracts.connection_manager import IConnectionManager
from orionis.database.exceptions import QueryException
from orionis.foundation.config.queue import Redis as RedisConfig
from orionis.queues.context import JobContext
from orionis.foundation.enums.lifespan import Lifespan
from orionis.queues.contracts.manager import IQueueManager
from orionis.queues.drivers.sync import SyncQueueDriver
from orionis.queues.exceptions import (
    QueueConfigurationError,
    QueueDispatchError,
    QueueRetryError,
    QueueStorageError,
    UnknownJobError,
)
from orionis.queues.manager import QueueManager
from orionis.queues.provider import QueueProvider
from orionis.queues.schema import build_failed_jobs_table, build_jobs_table
from orionis.queues.serializer import JobSerializer
from orionis.queues.worker import Worker, WorkerOptions
from orionis.support.facades.queue import Queue
from orionis.test import TestCase
from tests.queues.drivers.test_database import make_envelope
from tests.queues.test_worker import (
    FailJob,
    FailedRepository,
    FakeApp,
    GateJob,
    MemoryDriver,
    RecordJob,
    ScopedService,
    State,
    envelope,
)

if TYPE_CHECKING:
    from orionis.queues.entities.envelope import JobEnvelope

_CREDENTIAL = "test:@/credential"


class SlowRetryJob(FailJob):
    """Allow a long execution and wait four minutes after a failure."""

    __slots__ = ()
    timeout = 180.0
    retry_after = 210.0
    backoff = (240.0,)


class FastRetryJob(FailJob):
    """Retry a short operation after five seconds."""

    __slots__ = ()
    timeout = 10.0
    retry_after = 30.0
    backoff = (5.0,)


class UniqueRecordJob(RecordJob):
    """Keep at most one active submission per report in a named queue."""

    __slots__ = ()
    unique = True

    def uniqueId(self) -> str:
        """Derive a UTF-8 key from a persistent record value.

        Returns
        -------
        str
            A deterministic, application-defined business key.
        """
        return f"informe:ñ:{self.value}"


class FastFailureDriver(MemoryDriver):
    """Execute a requeued job before administrative retry finishes."""

    __slots__ = ("_worker",)

    def __init__(
        self,
        serializer: JobSerializer,
        app: FakeApp,
        failed: FailedRepository,
    ) -> None:
        """Prepare a worker that immediately processes each pushed envelope.

        Parameters
        ----------
        serializer : JobSerializer
            Registered job codec.
        app : FakeApp
            Real test DI container.
        failed : FailedRepository
            Failure event repository.

        Returns
        -------
        None
            Initialize ``_worker`` on the instance.
        """
        super().__init__(serializer)
        self._worker = Worker(app, self, serializer, WorkerOptions("database"), failed)

    async def push(self, envelope: JobEnvelope, delay: float = 0.0) -> str:
        """Process a new claim before the caller forgets its earlier failure.

        Parameters
        ----------
        envelope : JobEnvelope
            Job being retried.
        delay : float, optional
            Dispatch availability delay.

        Returns
        -------
        str
            Dispatch identifier.
        """
        dispatch_id = await super().push(envelope, delay)
        reserved = await self.reserve((envelope.queue,), 90)
        await self._worker.execute(reserved)
        return dispatch_id


class TestQueueManager(TestCase):
    """Verify lazy canonical dispatch, provider pinning and administration."""

    def setUp(self) -> None:
        """
        Prepare a real container with isolated queue dependencies.

        Returns
        -------
        None
            Prepare a real container and isolated queue service dependencies.
        """
        self.app = FakeApp()
        self.state = State()
        token = ScopedContext.setCurrentScope(None)
        try:
            self.app.instance(State, self.state)
            self.app.scoped(None, ScopedService)
        finally:
            ScopedContext.reset(token)
        self.serializer = JobSerializer()
        self.manager = QueueManager(self.app, self.serializer)
        self.failed = FailedRepository()
        self.manager._failed = self.failed

    async def testDeferredSyncDispatchUsesQueueAndDi(self) -> None:
        """
        Execute a sync job only when its selected pending operation is awaited.

        Returns
        -------
        None
            Assert that synchronous dispatch remains deferred until awaited.
        """
        pending = self.manager.dispatch(RecordJob(8)).onQueue("emails")
        self.assertEqual(self.state.events, [])
        dispatch_id = await pending
        self.assertEqual(await pending, dispatch_id)
        self.assertEqual(len(self.state.events), 1)
        self.assertEqual(self.state.events[0][:3], (8, "emails", 1))
        self.assertNotIn(JobContext, self.app.getCurrentScope() or {})
        self.assertIsInstance(await self.manager.connection(), SyncQueueDriver)

    async def testSyncUniqueOwnsOnlyTheCurrentExecution(self) -> None:
        """Coalesce overlapping submissions without caching completed results.

        Returns
        -------
        None
            A concurrent submission returns the active dispatch identifier.
        """
        first = asyncio.ensure_future(
            self.manager.dispatch(GateJob(1)).unique("informe:1"),
        )
        try:
            await asyncio.wait_for(self.state.entered.wait(), timeout=3)
            duplicate = await asyncio.wait_for(
                self.manager.dispatch(GateJob(2), unique_id="informe:1"),
                timeout=3,
            )
        finally:
            self.state.gate.set()
            accepted = await first
        self.assertEqual(duplicate, accepted)
        self.assertEqual(len(self.state.events), 1)
        again = await self.manager.dispatch(GateJob(1)).unique("informe:1")
        self.assertNotEqual(again, accepted)
        self.assertEqual(len(self.state.events), 2)

    async def testSyncFailureReleasesTheUniqueClaim(self) -> None:
        """Permit another immediate submission after a failed handler.

        Returns
        -------
        None
            Both attempts run and propagate the original exception.
        """
        for _ in range(2):
            with (
                self.assertLogs("orionis.queues.worker", level="ERROR"),
                self.assertRaisesRegex(ValueError, "Application job failure"),
            ):
                await self.manager.dispatch(FailJob(1), unique=True)
        self.assertEqual(len(await self.failed.all()), 2)

    async def testSyncFailurePreservesAndPropagatesOriginalException(self) -> None:
        """
        Preserve terminal diagnostics and expose the application exception.

        Returns
        -------
        None
            Assert preservation of the original synchronous job exception.
        """
        with (
            self.assertLogs("orionis.queues.worker", level="ERROR"),
            self.assertRaisesRegex(ValueError, "Application job failure"),
        ):
            await self.manager.dispatch(FailJob(1))
        self.assertEqual(len(await self.failed.all()), 1)
        self.assertEqual((await self.failed.all())[0].attempts, 1)

    async def testSyncRejectsDelayAndPersistentWorker(self) -> None:
        """
        Reject durability-dependent behavior on immediate connections.

        Returns
        -------
        None
            Assert rejection of delayed dispatch and persistent sync workers.
        """
        with self.assertRaises(QueueDispatchError):
            await self.manager.dispatch(RecordJob(1)).delay(1)
        with self.assertRaises(QueueConfigurationError):
            await self.manager.worker("sync")

    async def testSyncCancellationPropagatesOriginalCancellation(self) -> None:
        """
        Preserve immediate cancellation when persistent release is unavailable.

        Returns
        -------
        None
            Assert preservation of the original synchronous cancellation.
        """
        task = asyncio.ensure_future(self.manager.dispatch(GateJob(1)))
        await self.state.entered.wait()
        with self.assertLogs("orionis.queues.worker", level="ERROR"):
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        self.assertEqual(await self.failed.all(), ())

    async def testConnectionAndQueueSelectionShareDriver(self) -> None:
        """
        Persist selected queues through one shared connection instance.

        Returns
        -------
        None
            Assert shared driver ownership across selected logical queues.
        """
        driver = MemoryDriver(self.serializer)
        self.manager._drivers["database"] = driver
        await (
            self.manager.dispatch(RecordJob(1))
            .onConnection("database")
            .onQueue(
                "high",
            )
            .delay(0.1)
        )
        await self.manager.dispatch(RecordJob(2)).onConnection("database")
        self.assertIs(await self.manager.connection("database"), driver)
        self.assertEqual(await driver.size("high"), 1)
        self.assertEqual(await driver.size("default"), 1)
        self.assertIsNone(await driver.reserve(("high",), 90))

    async def testUnknownConnectionFailsBeforePersistence(self) -> None:
        """
        Reject unknown connection selections with a module-specific error.

        Returns
        -------
        None
            Assert rejection of unknown connections before persistence.
        """
        with self.assertRaises(QueueConfigurationError):
            await self.manager.dispatch(RecordJob(1)).onConnection("missing")

    async def testRedisConnectionUsesStructuredSettingsWithoutConnecting(self) -> None:
        """
        Pass Redis fields directly to a lazy, manager-owned client.

        Returns
        -------
        None
            Assert lazy Redis client creation with structured connection fields.
        """
        app = FakeApp(
            {
                "default": "redis",
                "connections": {
                    "redis": RedisConfig(
                        endpoint="redis.example.test",
                        port=6380,
                        db=2,
                        password=_CREDENTIAL,
                        prefix="queues:structured",
                    ),
                },
            },
        )
        manager = QueueManager(app, self.serializer)
        try:
            driver = await manager.connection()
            pool = driver._client.connection_pool
            options = pool.connection_kwargs
            self.assertEqual(options["host"], "redis.example.test")
            self.assertEqual(options["port"], 6380)
            self.assertEqual(options["db"], 2)
            self.assertEqual(options["password"], _CREDENTIAL)
            self.assertEqual(driver._prefix, "queues:structured")
            self.assertEqual(pool._available_connections, [])
            self.assertEqual(pool._in_use_connections, set())
            self.assertTrue(driver._owns_client)
            self.assertIs(await manager.connection(), driver)
        finally:
            await manager.close()

    async def testCustomDefaultsFeedEnvelopeAndWorker(self) -> None:
        """
        Normalize application defaults into dispatch and worker settings.

        Returns
        -------
        None
            Assert propagation of custom defaults into envelopes and workers.
        """
        app = FakeApp(
            {
                "default": "database",
                "worker": {
                    "concurrency": 3,
                    "tries": 4,
                    "timeout": 10.0,
                    "backoff": (1.0, 2.0),
                },
            },
        )
        manager = QueueManager(app, self.serializer)
        driver = MemoryDriver(self.serializer)
        manager._drivers["database"] = driver
        await manager.dispatch(RecordJob(1))
        queued = next(iter(driver.entries.values())).envelope
        self.assertEqual(
            (queued.max_tries, queued.timeout, queued.backoff),
            (4, 10.0, (1.0, 2.0)),
        )
        worker = await manager.worker(queues=("high", "default"))
        self.assertEqual(worker._concurrency, 3)
        self.assertEqual(worker._queues, ("high", "default"))

    async def testJobTimingIsIndependentOnOneQueue(self) -> None:
        """Apply each job's timeout and backoff on a shared worker.

        Returns
        -------
        None
            Verify that both failures release their own reservation for retry.
        """
        driver = MemoryDriver(self.serializer)
        self.manager._drivers["database"] = driver
        for job in (SlowRetryJob(1), FastRetryJob(2)):
            await self.manager.dispatch(job).onConnection("database")
        worker = await self.manager.worker("database")
        with (
            patch.object(asyncio, "timeout", wraps=asyncio.timeout) as timer,
            self.assertLogs("orionis.queues.worker", level="ERROR"),
        ):
            self.assertEqual(await worker.run(stop_when_empty=True), 2)
        self.assertEqual([call.args[0] for call in timer.call_args_list], [180.0, 10.0])
        self.assertEqual(driver.releases, [240.0, 5.0])
        self.assertEqual(await self.failed.all(), ())

    async def testConcurrentDispatchesOfOneInstanceKeepSeparateTiming(self) -> None:
        """Submit the same job twice with independent timing on one queue.

        Returns
        -------
        None
            Check the two stored policies, unchanged job defaults and retries.
        """
        driver = MemoryDriver(self.serializer)
        self.manager._drivers["database"] = driver
        job = FailJob(7)
        with (
            patch.object(Queue, "_application", self.app),
            patch.object(Queue, "_pinned_instance", self.manager),
        ):
            slow = (
                Queue.dispatch(job, timeout=180, retry_after=210, backoff=240)
                .onConnection("database")
                .onQueue("reports")
            )
            quick = (
                Queue.dispatch(job)
                .onConnection("database")
                .onQueue("reports")
                .timeout(10)
                .retryAfter(30)
                .backoff(5)
            )
            self.assertEqual(driver.entries, {})
            slow_id, quick_id = await asyncio.gather(slow, quick)
        self.assertNotEqual(slow_id, quick_id)
        self.assertEqual(await slow, slow_id)
        self.assertEqual(
            (job.timeout, job.retry_after, job.backoff),
            (None, None, None),
        )
        for key, policy in (
            (slow_id, (180.0, 210.0, (240.0,))),
            (quick_id, (10.0, 30.0, (5.0,))),
        ):
            queued = driver.entries[key].envelope
            self.assertEqual(
                (queued.timeout, queued.retry_after, queued.backoff),
                policy,
            )
        worker = await self.manager.worker("database", queues=("reports",))
        with self.assertLogs("orionis.queues.worker", level="ERROR"):
            self.assertEqual(await worker.run(stop_when_empty=True), 2)
        self.assertCountEqual(driver.releases, [240.0, 5.0])
        self.assertEqual(await self.failed.all(), ())

    async def testDispatchOverridesOnlySelectedOptions(self) -> None:
        """Snapshot delays and inherit unset timing from the job.

        Returns
        -------
        None
            Verify precedence and the absence of cross-dispatch mutations.
        """
        driver = MemoryDriver(self.serializer)
        self.manager._drivers["database"] = driver
        job = SlowRetryJob(1)
        delays = [0, 5, 30]
        pending = self.manager.dispatch(job, timeout=60, backoff=delays)
        delays.clear()
        key = await pending.onConnection("database").timeout(90)
        queued = driver.entries[key].envelope
        self.assertEqual(queued.timeout, 90.0)
        self.assertEqual(queued.retry_after, 210.0)
        self.assertEqual(queued.backoff, (0.0, 5.0, 30.0))
        key = await self.manager.dispatch(job, backoff=0).onConnection("database")
        self.assertEqual(driver.entries[key].envelope.backoff, (0.0,))
        key = await self.manager.dispatch(job).onConnection("database")
        inherited = driver.entries[key].envelope
        self.assertEqual(inherited.timeout, 180.0)
        self.assertEqual(inherited.backoff, (240.0,))

    async def testDispatchValidatesTheFinalTimingBeforePush(self) -> None:
        """Combine job, connection and dispatch options before comparing durations.

        Returns
        -------
        None
            Ensure each invalid combination fails before storage is opened.
        """
        job = FastRetryJob(1)
        for pending in (
            self.manager.dispatch(job, retry_after=10),
            self.manager.dispatch(job).timeout(31),
            self.manager.dispatch(RecordJob(1), timeout=90),
            self.manager.dispatch(RecordJob(1)).retryAfter(60),
        ):
            with self.assertRaisesRegex(QueueConfigurationError, "retry_after"):
                await pending
        self.assertEqual(self.manager._drivers, {})

    async def testInvalidJobLeaseFailsBeforePush(self) -> None:
        """Reject unsafe job timing before opening a connection.

        Returns
        -------
        None
            Check both explicit overrides and the connection fallback.
        """
        for timeout, lease in ((90, None), (5, 5), (6, 5), (1, 0), (1, True)):
            with (
                self.subTest(timeout=timeout, lease=lease),
                patch.object(RecordJob, "timeout", timeout),
                patch.object(RecordJob, "retry_after", lease),
                self.assertRaisesRegex(QueueConfigurationError, "retry_after"),
            ):
                await self.manager.dispatch(RecordJob(1))
        self.assertEqual(self.manager._drivers, {})

    async def testSyncUsesJobLeaseForExecution(self) -> None:
        """Allow an immediate execution longer than the default lease.

        Returns
        -------
        None
            Verify that sync applies the full job timeout.
        """
        with (
            patch.object(RecordJob, "timeout", 180.0),
            patch.object(RecordJob, "retry_after", 210.0),
            patch.object(asyncio, "timeout", wraps=asyncio.timeout) as timer,
        ):
            await self.manager.dispatch(RecordJob(1))
        timer.assert_called_once_with(180.0)

    async def testManualRetryRestoresAttemptsAndForgetsFailure(self) -> None:
        """
        Preserve envelope identity while resetting backend attempt state.

        Returns
        -------
        None
            Assert reset attempts, preserved identity, and failure deletion.
        """
        driver = MemoryDriver(self.serializer)
        self.manager._drivers["database"] = driver
        key = await self.manager.dispatch(
            RecordJob(1),
            timeout=180,
            retry_after=210,
            backoff=(240, 300),
        ).onConnection("database")
        queued = driver.entries[key].envelope
        reserved = await driver.reserve(("default",), 90)
        failure = await self.failed.record(reserved, "database", ValueError("Failed"))
        await driver.delete(reserved)
        self.assertEqual(await self.manager.retryFailed(failure.id), queued.id)
        self.assertEqual(driver.entries[key].attempts, 0)
        self.assertEqual(driver.entries[key].envelope, queued)
        self.assertEqual(await self.failed.all(), ())
        with self.assertRaises(QueueRetryError):
            await self.manager.retryFailed("missing")

    async def testRetryKeepsAConcurrentNewFailureEvent(self) -> None:
        """
        Forget only the old failure when a fast retry fails before push returns.

        Returns
        -------
        None
            Assert that retry cleanup preserves a newly recorded failure.
        """
        original = MemoryDriver(self.serializer)
        queued = envelope(self.serializer, FailJob(1), tries=1)
        await original.push(queued)
        reserved = await original.reserve(("default",), 90)
        failure = await self.failed.record(reserved, "database", ValueError("Old"))
        self.manager._drivers["database"] = FastFailureDriver(
            self.serializer,
            self.app,
            self.failed,
        )
        with self.assertLogs("orionis.queues.worker", level="ERROR"):
            await self.manager.retryFailed(failure.id)
        remaining = await self.failed.all()
        self.assertEqual(len(remaining), 1)
        self.assertNotEqual(remaining[0].id, failure.id)
        self.assertEqual(remaining[0].job_id, queued.id)
        self.assertEqual(remaining[0].exception_message, "Application job failure")

    async def testCloseReleasesOwnedClients(self) -> None:
        """
        Close initialized queue clients and preserve application services.

        Returns
        -------
        None
            Assert cleanup of owned clients without closing application services.
        """
        driver = MemoryDriver(self.serializer)
        self.manager._drivers["database"] = driver
        await self.manager.close()
        self.assertTrue(driver.closed)
        self.assertTrue(self.failed.closed)
        self.assertEqual(self.manager._drivers, {})

    async def testCloseAttemptsAllResourcesAndPreservesTheFirstError(self) -> None:
        """Close all owned resources while retaining and observing failures.

        Returns
        -------
        None
            No return value.
        """
        first = MemoryDriver(self.serializer)
        second = MemoryDriver(self.serializer)
        self.manager._drivers.update(first=first, second=second)
        primary = RuntimeError("first client close failed")
        cause = OSError("original cause")
        primary.__cause__ = cause
        secondary = RuntimeError("second client close failed")
        closed = []

        async def close_driver(driver: MemoryDriver) -> None:
            """Record closure and raise the selected client failure.

            Parameters
            ----------
            driver : MemoryDriver
                Driver whose close boundary is controlled.

            Returns
            -------
            None
                Propagate the exception to the caller.

            Raises
            ------
            BaseException
                After recording which driver failed to close.
            """
            closed.append(driver)
            raise primary if driver is first else secondary

        observed = AsyncMock()
        with (
            patch.object(MemoryDriver, "close", close_driver),
            patch("orionis.failure.runtime.capture", new=observed),
            self.assertRaises(RuntimeError) as caught,
        ):
            await self.manager.close()
        self.assertIs(caught.exception, primary)
        self.assertIs(caught.exception.__cause__, cause)
        self.assertEqual(closed, [first, second])
        self.assertTrue(self.failed.closed)
        self.assertEqual(self.manager._drivers, {})
        self.assertIsNone(self.manager._failed)
        observed.assert_awaited_once()
        self.assertIs(observed.await_args.args[0], secondary)

    async def testCloseWaitsForAnAdmittedDriverInitialization(self) -> None:
        """Close a driver already being initialized instead of losing ownership.

        Returns
        -------
        None
            No return value.
        """
        entered = asyncio.Event()
        release = asyncio.Event()
        driver = MemoryDriver(self.serializer)

        async def create_driver(_manager: QueueManager, _name: str) -> MemoryDriver:
            """Pause an admitted initialization until the test releases it.

            Parameters
            ----------
            _manager : QueueManager
                Manager constructing the driver.
            _name : str
                Selected connection name.

            Returns
            -------
            MemoryDriver
                Initialized test-owned driver.
            """
            entered.set()
            await release.wait()
            return driver

        with patch.object(QueueManager, "_createDriver", create_driver):
            resolving = asyncio.create_task(self.manager.connection("database"))
            await entered.wait()
            closing = asyncio.create_task(self.manager.close())
            try:
                await asyncio.sleep(0)
                self.assertFalse(closing.done())
                release.set()
                self.assertIs(await resolving, driver)
                await closing
                self.assertTrue(driver.closed)
                self.assertEqual(self.manager._drivers, {})
            finally:
                release.set()
                await asyncio.gather(resolving, closing, return_exceptions=True)
                await driver.close()

    async def testCancelledCloseDrainsOwnedResources(self) -> None:
        """Finish owned cleanup before propagating repeated caller cancellation.

        Returns
        -------
        None
            No return value.
        """
        entered = asyncio.Event()
        release = asyncio.Event()
        driver = MemoryDriver(self.serializer)
        self.manager._drivers["database"] = driver

        async def close_driver(resource: MemoryDriver) -> None:
            """Wait until cleanup can finish and mark the owned driver closed.

            Parameters
            ----------
            resource : MemoryDriver
                Driver whose cleanup is controlled.

            Returns
            -------
            None
                No return value.
            """
            entered.set()
            await release.wait()
            resource.closed = True

        with patch.object(MemoryDriver, "close", close_driver):
            closing = asyncio.create_task(self.manager.close())
            try:
                await entered.wait()
                closing.cancel()
                await asyncio.sleep(0)
                closing.cancel()
                release.set()
                with self.assertRaises(asyncio.CancelledError):
                    await closing
                self.assertTrue(driver.closed)
                self.assertTrue(self.failed.closed)
                self.assertEqual(self.manager._drivers, {})
                self.assertIsNone(self.manager._failed)
            finally:
                release.set()
                await asyncio.gather(closing, return_exceptions=True)

    async def testCloseRejectsReentryFromDriverInitialization(self) -> None:
        """Reject self-dependent shutdown without deadlocking initialization.

        Returns
        -------
        None
            No return value.
        """
        driver = MemoryDriver(self.serializer)

        async def create_driver(manager: QueueManager, _name: str) -> MemoryDriver:
            """Request shutdown from the initialization that it would await.

            Parameters
            ----------
            manager : QueueManager
                Manager currently constructing this driver.
            _name : str
                Selected connection name.

            Returns
            -------
            MemoryDriver
                Unpublished driver if shutdown were incorrectly accepted.
            """
            await manager.close()
            return driver

        with (
            patch.object(QueueManager, "_createDriver", create_driver),
            self.assertRaises(QueueConfigurationError),
        ):
            await self.manager.connection("database")
        self.assertEqual(self.manager._drivers, {})

    async def testEagerProviderPinsImmediateFluentFacade(self) -> None:
        """
        Expose PendingDispatch directly after eager provider startup.

        Returns
        -------
        None
            Assert immediate fluent dispatch through the eagerly pinned facade.
        """
        with (
            patch.object(Queue, "_application", self.app),
            patch.object(Queue, "_pinned_instance", Queue._pinned_instance),
        ):
            provider = QueueProvider(self.app)
            self.assertNotIsInstance(provider, DeferrableProvider)
            provider.register()
            await provider.boot()
            manager = await self.app.make(IQueueManager)
            self.assertIs(Queue._pinned_instance, manager)
            self.assertEqual(self.app.hooks[Lifespan.SHUTDOWN], {manager.close})
            pending = Queue.dispatch(RecordJob(4)).onQueue("high")
            self.assertEqual(self.state.events, [])
            await pending
            self.assertEqual(self.state.events[0][:2], (4, "high"))
            driver = MemoryDriver(self.serializer)
            manager._drivers["database"] = driver
            for callback in self.app.hooks[Lifespan.SHUTDOWN]:
                await callback()
            self.assertTrue(driver.closed)


class TestQueueMigrations(TestCase):
    """Prepare real isolated databases without constructing queue clients."""

    async def asyncSetUp(self) -> None:
        """
        Configure separate prefixed databases for jobs, reports, and failures.

        Returns
        -------
        None
            Prepare isolated prefixed databases for queue migration tests.
        """
        self.directory = TemporaryDirectory()
        directory = Path(self.directory.name)
        self.databases = ConnectionManager(
            FakeApp(
                {
                    "default": "primary",
                    "connections": {
                        name: {
                            "driver": "sqlite",
                            "database": str(directory / f"{name}.sqlite"),
                            "prefix": prefix,
                        }
                        for name, prefix in (
                            ("primary", "q_"),
                            ("reports", "r_"),
                            ("failures", "f_"),
                        )
                    },
                },
            ),
        )
        self.app = FakeApp(
            {
                "default": "sync",
                "connections": {
                    "sync": {"driver": "sync"},
                    "database": {
                        "driver": "database",
                        "connection": None,
                        "table": "pending_jobs",
                    },
                    "reports": {
                        "driver": "database",
                        "connection": "reports",
                        "table": "report_jobs",
                    },
                    "redis": {"driver": "redis", "endpoint": "redis.invalid"},
                },
                "failed": {"connection": "failures", "table": "queue_failures"},
            },
        )
        token = ScopedContext.setCurrentScope(None)
        try:
            self.app.instance(IConnectionManager, self.databases)
        finally:
            ScopedContext.reset(token)
        self.manager = QueueManager(self.app, JobSerializer())

    async def asyncTearDown(self) -> None:
        """
        Release shared database handles before removing the temporary files.

        Returns
        -------
        None
            Close shared handles and remove the temporary database files.
        """
        await self.manager.close()
        await self.databases.disconnect()
        self.directory.cleanup()

    async def testMigrateCreatesAllConfiguredTablesAndIndexes(self) -> None:
        """
        Create complete prefixed schemas even when the default queue is sync.

        Returns
        -------
        None
            Assert creation of all configured tables and indexes.
        """
        await self.manager.migrate()
        expected = (
            (
                "primary",
                "q_pending_jobs",
                build_jobs_table("pending_jobs"),
                ("queue", "available_at", "reserved_until"),
            ),
            (
                "reports",
                "r_report_jobs",
                build_jobs_table("report_jobs"),
                ("queue", "available_at", "reserved_until"),
            ),
            (
                "failures",
                "f_queue_failures",
                build_failed_jobs_table("queue_failures"),
                ("failed_at",),
            ),
        )
        for name, table, definition, index_columns in expected:
            with self.subTest(connection=name, table=table):
                connection = self.databases.connection(name)
                tables = await connection.select(
                    "SELECT name FROM sqlite_master WHERE type = 'table'",
                )
                names = {table}
                if name != "failures":
                    names.add(f"{table}_unique")
                self.assertEqual({row["name"] for row in tables}, names)
                columns = await connection.select(
                    "SELECT name FROM pragma_table_info(:table)",
                    {"table": table},
                )
                self.assertEqual(
                    {row["name"] for row in columns},
                    set(definition.columns),
                )
                indexes = await connection.select(
                    "SELECT name FROM pragma_index_list(:table) WHERE origin = 'c'",
                    {"table": table},
                )
                self.assertEqual(len(indexes), 1)
                indexed = await connection.select(
                    "SELECT name FROM pragma_index_info(:index_name)",
                    {"index_name": indexes[0]["name"]},
                )
                self.assertEqual(
                    tuple(row["name"] for row in indexed),
                    index_columns,
                )
        self.assertEqual(self.manager._drivers, {})
        self.assertIsNone(self.manager._failed)

    async def testUniqueDispatchUsesTypedIdentifiersAndStableScope(self) -> None:
        """Resolve keys at dispatch without rewriting an existing message.

        Returns
        -------
        None
            Isolate types, classes, connections and queues across real SQL pushes.
        """
        manager = self.manager
        driver = await manager.connection("database")
        job = UniqueRecordJob(8)
        first = await manager.dispatch(job, backoff=5).onConnection("database")
        duplicate = await manager.dispatch(
            UniqueRecordJob(12),
            unique_id="informe:ñ:8",
            backoff=240,
        ).onConnection("database")
        self.assertEqual(duplicate, first)
        self.assertEqual(await driver.size("default"), 1)
        reserved = await driver.reserve(("default",), 90)
        self.assertNotIn("informe:ñ:8".encode(), reserved.payload)
        stored = JobSerializer().decodeEnvelope(reserved.payload)
        self.assertEqual(stored.backoff, (5.0,))
        self.assertEqual(
            await manager.dispatch(job).onConnection("database"),
            first,
        )
        distinct = [
            await manager.dispatch(job, unique=False).onConnection("database"),
            await manager.dispatch(job).onConnection("reports"),
            await manager.dispatch(job).onConnection("database").onQueue("high"),
            await manager.dispatch(UniqueRecordJob(9)).onConnection("database"),
            await manager.dispatch(job).onConnection("database").unique(0),
            await manager.dispatch(job).onConnection("database").unique("0"),
            await manager.dispatch(RecordJob(8))
            .onConnection("database")
            .unique("informe:ñ:8"),
        ]
        self.assertEqual(len({first, *distinct}), len(distinct) + 1)
        self.assertTrue(await driver.delete(reserved))
        self.assertNotEqual(
            await manager.dispatch(job).onConnection("database"),
            first,
        )

    async def testUniqueRetryDoesNotForgetABlockedFailure(self) -> None:
        """Avoid losing failed work when another job already owns its key.

        Returns
        -------
        None
            Restore the original UUID once the newer dispatch finishes.
        """
        manager = self.manager
        driver = await manager.connection("database")
        job = UniqueRecordJob(2)
        first = await manager.dispatch(job).onConnection("database")
        original = await driver.reserve(("default",), 90)
        failed = await manager.failed()
        failure = await failed.record(original, "database", ValueError("Failed"))
        self.assertTrue(await driver.delete(original))
        newer = await manager.dispatch(job).onConnection("database")
        self.assertNotEqual(newer, first)
        with self.assertRaises(QueueRetryError):
            await manager.retryFailed(failure.id)
        self.assertIsNotNone(await failed.find(failure.id))
        self.assertEqual(await driver.size("default"), 1)
        self.assertTrue(await driver.delete(await driver.reserve(("default",), 90)))
        self.assertEqual(await manager.retryFailed(failure.id), first)
        self.assertIsNone(await failed.find(failure.id))
        self.assertEqual(
            await manager.dispatch(job).onConnection("database"),
            first,
        )

    async def testRepeatedMigrationsPreserveJobsAndFailures(self) -> None:
        """
        Keep pending reservations and failure records across repeated calls.

        Returns
        -------
        None
            Assert that repeated migrations preserve queued and failed jobs.
        """
        await self.manager.migrate()
        driver = await self.manager.connection("database")
        queued = make_envelope()
        await driver.push(queued)
        reserved = await driver.reserve(("default",), 90)
        repository = await self.manager.failed()
        failure = await repository.record(
            reserved,
            "database",
            ValueError("Preserved failure"),
        )
        await self.manager.migrate()
        await self.manager.migrate()
        self.assertEqual(await driver.size("default"), 1)
        self.assertTrue(await driver.delete(reserved))
        self.assertEqual(await repository.all(), (failure,))

    async def testMigratePreparesFailuresWithoutDatabaseQueueConnections(self) -> None:
        """
        Prepare failure storage without opening sync or Redis queue clients.

        Returns
        -------
        None
            Assert failure storage preparation without opening queue clients.
        """
        self.app.settings["connections"] = {
            "sync": {"driver": "sync"},
            "redis": {"driver": "redis", "endpoint": "redis.invalid"},
        }
        self.manager = QueueManager(self.app, JobSerializer())
        await self.manager.migrate()
        self.assertEqual(
            set(self.databases._cached_connections),
            {"failures"},
        )
        tables = await self.databases.connection("failures").select(
            "SELECT name FROM sqlite_master WHERE type = 'table'",
        )
        self.assertEqual(
            {row["name"] for row in tables},
            {"f_queue_failures"},
        )
        self.assertEqual(self.manager._drivers, {})
        self.assertIsNone(self.manager._failed)

    async def testMigratePropagatesStorageErrors(self) -> None:
        """
        Preserve the database error when queue DDL cannot execute.

        Returns
        -------
        None
            Assert propagation of database errors during migration.
        """
        error = QueryException("Queue schema creation failed.")
        with (
            patch.object(Connection, "createTable", side_effect=error),
            self.assertRaises(QueryException) as raised,
        ):
            await self.manager.migrate()
        self.assertIs(raised.exception, error)

    async def testMigrateRejectsUnenforcedUniqueConstraints(self) -> None:
        """
        Reject database storage that cannot enforce unique job identifiers.

        Returns
        -------
        None
            Assert rejection of storage without enforced unique job identifiers.
        """
        with (
            patch.object(Connection, "supportsUniqueConstraints", return_value=False),
            self.assertRaisesRegex(QueueStorageError, "unique constraints"),
        ):
            await self.manager.migrate()


class TestQueueJobDiscovery(TestCase):
    """Discover jobs from resolved paths without queue module configuration."""

    def setUp(self) -> None:
        """Prepare importable jobs under an isolated custom application path.

        Returns
        -------
        None
            Create temporary modules and expose their application root.
        """
        self.directory = TemporaryDirectory()
        self.base_path = Path(self.directory.name)
        self.package_name = "queue_jobs_" + uuid4().hex
        self.jobs_path = self.base_path / self.package_name / "custom_jobs"
        nested = self.jobs_path / "nested"
        nested.mkdir(parents=True)
        (nested / "discovered.py").write_text(
            "from orionis.queues.job import BaseJob\n"
            "from tests.queues.test_worker import RecordJob\n"
            "\n"
            "class DiscoveredJob(RecordJob):\n"
            '    """Expose a job defined inside the custom jobs path."""\n'
            "    __slots__ = ()\n"
            "\n"
            "class AbstractJob(BaseJob):\n"
            '    """Keep an abstract job outside the serializer registry."""\n'
            "    __slots__ = ()\n",
            encoding="utf-8",
        )
        (self.jobs_path / "__init__.py").write_text(
            "from .nested.discovered import DiscoveredJob\n",
            encoding="utf-8",
        )
        self.original_sys_path = list(sys.path)
        sys.path.insert(0, str(self.base_path))
        self.app = FakeApp(base_path=self.base_path, jobs_path=self.jobs_path)
        self.serializer = JobSerializer()
        self.manager = QueueManager(self.app, self.serializer)

    def tearDown(self) -> None:
        """Restore imports and remove temporary jobs after every scenario.

        Returns
        -------
        None
            Restore the interpreter search path and remove fixture modules.
        """
        sys.path[:] = self.original_sys_path
        for name in tuple(sys.modules):
            if name == self.package_name or name.startswith(self.package_name + "."):
                del sys.modules[name]
        self.directory.cleanup()

    async def testCustomJobsPathRegistersNestedConcreteJobs(self) -> None:
        """
        Discover nested modules and preserve canonical job identities.

        Returns
        -------
        None
            Assert nested job discovery and canonical registered identities.
        """
        await self.manager.boot()
        module = import_module(self.package_name + ".custom_jobs.nested.discovered")
        source = JobSerializer()
        source.register(module.DiscoveredJob)
        identity, payload = source.encode(module.DiscoveredJob(42))
        restored = self.serializer.decode(identity, payload)
        self.assertIsInstance(restored, module.DiscoveredJob)
        self.assertEqual(restored.value, 42)
        identity, payload = source.encode(RecordJob(3))
        with self.assertRaises(UnknownJobError):
            self.serializer.decode(identity, payload)

    async def testMissingDefaultJobsDirectoryDoesNotBlockStartup(self) -> None:
        """
        Allow an application to start before its first job is generated.

        Returns
        -------
        None
            Assert startup without an application jobs directory.
        """
        app = FakeApp(base_path=self.base_path)
        self.assertEqual(app.path("app_jobs"), self.base_path / "app/jobs")
        manager = QueueManager(app, JobSerializer())
        await manager.boot()

    async def testMissingJobsPathReportsConfigurationError(self) -> None:
        """
        Reject a missing central path instead of inventing a queue default.

        Returns
        -------
        None
            Assert a configuration error for a missing central jobs path.
        """
        self.app._paths.clear()
        with self.assertRaises(QueueConfigurationError):
            await self.manager.boot()

    async def testUnimportableJobModulePreservesTheOriginalCause(self) -> None:
        """
        Report imports that fail inside the resolved application jobs path.

        Returns
        -------
        None
            Assert preservation of the original job-module import failure.
        """
        (self.jobs_path / "broken.py").write_text(
            "import orionis_queue_missing_dependency\n",
            encoding="utf-8",
        )
        with self.assertRaises(QueueConfigurationError) as raised:
            await self.manager.boot()
        self.assertIsInstance(raised.exception.__cause__, ModuleNotFoundError)
