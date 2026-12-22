# ruff: noqa: ANN201, PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.queues.worker``."""

import asyncio
import traceback
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING, Self
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid4, uuid5
from orionis.container.container import Container
from orionis.container.context.scope import ScopedContext
from orionis.foundation.contracts.application import IApplication
from orionis.foundation.core_paths import CORE_APP_PATHS
from orionis.queues.context import JobContext
from orionis.queues.contracts.driver import IQueueDriver
from orionis.queues.contracts.failed_repository import IFailedJobRepository
from orionis.queues.entities.envelope import JobEnvelope
from orionis.queues.entities.failed_job import FailedJob
from orionis.queues.entities.reserved_job import ReservedJob
from orionis.queues.exceptions import (
    QueueConfigurationError,
    QueueLeaseError,
    QueueStorageError,
)
from orionis.queues.functions import current_time
from orionis.queues.job import BaseJob
from orionis.queues.serializer import JobSerializer
from orionis.queues.worker import Worker, WorkerOptions
from orionis.test import TestCase

if TYPE_CHECKING:
    from collections.abc import Callable


class FakeApp(Container):
    """Expose queue configuration while retaining the real DI container."""

    __slots__ = ("_paths", "basePath", "hooks", "isBooted", "settings")

    def __new__(
        cls,
        settings: dict | None = None,
        *,
        base_path: Path | None = None,
        jobs_path: Path | None = None,
    ) -> Self:
        """Allocate an isolated container for each contractual test.

        Parameters
        ----------
        cls : type
            Application class to instantiate without reusing a singleton.
        settings : dict | None, optional
            Settings consumed during initialization.
        base_path : Path | None, optional
            Application root consumed during initialization.
        jobs_path : Path | None, optional
            Jobs path consumed during initialization.

        Returns
        -------
        FakeApp
            Fresh test container instance.
        """
        del settings, base_path, jobs_path
        return object.__new__(cls)

    def __init__(
        self,
        settings: dict | None = None,
        *,
        base_path: Path | None = None,
        jobs_path: Path | None = None,
    ) -> None:
        """Initialize isolated configuration and real service bindings.

        Parameters
        ----------
        settings : dict | None, optional
            Explicit queue settings.
        base_path : Path | None, optional
            Application root, defaulting to a missing isolated test directory.
        jobs_path : Path | None, optional
            Override the default jobs path from ``CORE_APP_PATHS``.

        Returns
        -------
        None
            Initialize configuration, resolved paths, and service bindings.
        """
        super().__init__()
        self.settings = {} if settings is None else settings
        self.basePath = (
            Path(__file__).resolve().parent / "missing_application"
            if base_path is None
            else base_path
        )
        self._paths = {
            "app_jobs": self.basePath / CORE_APP_PATHS["app_jobs"]
            if jobs_path is None
            else jobs_path,
        }
        self.isBooted = True
        self.hooks: dict[object, set[Callable]] = {}

    def path(self, key: str) -> Path | None:
        """Return one centrally configured application path.

        Parameters
        ----------
        key : str
            Application path key.

        Returns
        -------
        Path | None
            Configured path, or None when the key is absent.
        """
        return self._paths.get(key)

    def on(self, event: object, *callbacks: Callable) -> Self:
        """Record lifecycle hooks using the application's callback contract.

        Parameters
        ----------
        event : object
            Framework lifecycle event.
        *callbacks : Callable
            Callbacks registered for this event.

        Returns
        -------
        Self
            Application stub supporting fluent registration.
        """
        self.hooks.setdefault(event, set()).update(callbacks)
        return self

    def config(self, key: str) -> dict:
        """Return this test application's queue settings.

        Parameters
        ----------
        key : str
            Configuration key required by the manager.

        Returns
        -------
        dict
            Canonical queue configuration.
        """
        del key
        return self.settings

    async def make(self, key: type | str, *args: object, **kwargs: object):
        """Resolve the application contract or delegate to real DI.

        Parameters
        ----------
        key : type | str
            Requested contract.
        *args : object
            Constructor arguments.
        **kwargs : object
            Constructor keyword arguments.

        Returns
        -------
        object
            Application or resolved service.
        """
        if key is IApplication:
            return self
        return await super().make(key, *args, **kwargs)


class State:
    """Collect DI identities, attempt counts and concurrency observations."""

    __slots__ = ("active", "entered", "events", "gate", "maximum")

    def __init__(self) -> None:
        """
        Initialize isolated execution observations.

        Returns
        -------
        None
            Prepare independent records of job execution.
        """
        self.events: list[tuple[int, str, int, object]] = []
        self.active = self.maximum = 0
        self.entered = asyncio.Event()
        self.gate = asyncio.Event()


class ScopedService:
    """Represent a dependency that must be isolated between jobs."""

    __slots__ = ()


class SlowApp(FakeApp):
    """Suspend scoped-service resolution to exercise timeout coverage of DI."""

    __slots__ = ()

    async def make(self, key: type | str, *args: object, **kwargs: object):
        """Delay scoped dependency construction before invoking real resolution.

        Parameters
        ----------
        key : type | str
            Requested service contract.
        *args : object
            Constructor arguments.
        **kwargs : object
            Constructor keyword arguments.

        Returns
        -------
        object
            Service resolved by the real container.
        """
        if key is ScopedService:
            await asyncio.sleep(0.1)
        return await super().make(key, *args, **kwargs)


class RecordJob(BaseJob):
    """Record an injected scope, context and value."""

    __slots__ = ("value",)
    value: int

    def __init__(self, value: int) -> None:
        """Store persistent job state.

        Parameters
        ----------
        value : int
            Value recorded during execution.

        Returns
        -------
        None
            Initialize ``value`` on the instance.
        """
        self.value = value

    async def handle(
        self,
        context: JobContext,
        service: ScopedService,
        state: State,
    ) -> None:
        """Record context and dependency identity across concurrent jobs.

        Parameters
        ----------
        context : JobContext
            Current reservation.
        service : ScopedService
            Isolated scoped dependency.
        state : State
            Shared observation collector.

        Returns
        -------
        None
            Record the result in ``state.events``.
        """
        state.events.append((self.value, context.queue, context.attempts, service))
        state.active += 1
        state.maximum = max(state.maximum, state.active)
        try:
            await asyncio.sleep(0.001)
        finally:
            state.active -= 1


class FailJob(RecordJob):
    """Raise an original application exception on each attempt."""

    __slots__ = ()

    async def handle(
        self,
        context: JobContext,
        service: ScopedService,
        state: State,
    ) -> None:
        """Record the attempt and raise an application failure.

        Parameters
        ----------
        context : JobContext
            Current reservation.
        service : ScopedService
            Isolated scoped dependency.
        state : State
            Shared observation collector.

        Returns
        -------
        None
            Raise ``ValueError`` instead of returning a value.

        Raises
        ------
        ValueError
            After recording the unsuccessful job attempt.
        """
        await super().handle(context, service, state)
        message = "Application job failure"
        raise ValueError(message)


class ReleaseJob(RecordJob):
    """Release the first attempt explicitly and complete the next."""

    __slots__ = ()

    async def handle(
        self,
        context: JobContext,
        service: ScopedService,
        state: State,
    ) -> None:
        """Record execution and release an unready job.

        Parameters
        ----------
        context : JobContext
            Current reservation.
        service : ScopedService
            Isolated scoped dependency.
        state : State
            Shared observation collector.

        Returns
        -------
        None
            Retain the call for later assertions.
        """
        await super().handle(context, service, state)
        if context.attempts == 1:
            await context.release()


class GateJob(RecordJob):
    """Wait for the test to release an in-flight job."""

    __slots__ = ()

    async def handle(
        self,
        context: JobContext,
        service: ScopedService,
        state: State,
    ) -> None:
        """Signal job entry and wait before completing.

        Parameters
        ----------
        context : JobContext
            Current reservation.
        service : ScopedService
            Isolated scoped dependency.
        state : State
            Shared observation collector.

        Returns
        -------
        None
            No return value.
        """
        state.entered.set()
        await state.gate.wait()
        await super().handle(context, service, state)


@dataclass(slots=True)
class Entry:
    """Retain mutable reservation state in the contractual fake backend."""

    envelope: JobEnvelope
    attempts: int = 0
    available: float = 0.0
    reserved_until: float = 0.0
    token: str = ""


class MemoryDriver(IQueueDriver):
    """Implement atomic task-local transitions for lifecycle tests."""

    __slots__ = ("broken", "closed", "entries", "releases", "serializer")

    def __init__(self, serializer: JobSerializer) -> None:
        """Initialize isolated test storage.

        Parameters
        ----------
        serializer : JobSerializer
            Shared job wire codec.

        Returns
        -------
        None
            Initialize the fixture state.
        """
        self.serializer = serializer
        self.entries: dict[str, Entry] = {}
        self.releases: list[float] = []
        self.closed = self.broken = False

    async def push(self, envelope: JobEnvelope, delay: float = 0.0) -> str:
        """Persist an immutable envelope for a future reservation.

        Parameters
        ----------
        envelope : JobEnvelope
            Encoded job metadata.
        delay : float, optional
            Availability delay.

        Returns
        -------
        str
            Dispatch identifier.
        """
        self.entries[envelope.id] = Entry(envelope, available=current_time() + delay)
        return envelope.id

    async def reserve(
        self,
        queues: tuple[str, ...],
        retry_after: float,
    ) -> ReservedJob | None:
        """Claim one ready job in priority order.

        Parameters
        ----------
        queues : tuple[str, ...]
            Priority-ordered channels.
        retry_after : float
            Lease duration.

        Returns
        -------
        ReservedJob | None
            Newly fenced reservation.
        """
        now = current_time()
        for queue in queues:
            for entry in self.entries.values():
                if (
                    entry.envelope.queue == queue
                    and entry.available <= now
                    and entry.reserved_until <= now
                ):
                    entry.attempts += 1
                    entry.token = uuid4().hex
                    duration = entry.envelope.retry_after or retry_after
                    entry.reserved_until = now + duration
                    return ReservedJob(
                        id=entry.envelope.id,
                        queue=queue,
                        token=entry.token,
                        payload=self.serializer.encodeEnvelope(entry.envelope),
                        attempts=entry.attempts,
                        reserved_until=entry.reserved_until,
                    )
        return None

    async def release(self, reserved: ReservedJob, delay: float = 0.0) -> bool:
        """Release an owned claim or emulate a storage failure.

        Parameters
        ----------
        reserved : ReservedJob
            Current reservation.
        delay : float, optional
            New availability delay.

        Returns
        -------
        bool
            Whether the claim was still owned.
        """
        if self.broken:
            message = "Storage transition failure"
            raise QueueStorageError(message)
        entry = self.entries.get(reserved.id)
        if entry is None or entry.token != reserved.token:
            return False
        entry.reserved_until = 0
        entry.available = current_time() + delay
        self.releases.append(delay)
        return True

    async def delete(self, reserved: ReservedJob) -> bool:
        """Delete only the fenced claim belonging to this execution.

        Parameters
        ----------
        reserved : ReservedJob
            Current reservation.

        Returns
        -------
        bool
            Whether deletion succeeded.
        """
        entry = self.entries.get(reserved.id)
        if entry is None or entry.token != reserved.token:
            return False
        del self.entries[reserved.id]
        return True

    async def size(self, queue: str) -> int:
        """Count all jobs on one logical channel.

        Parameters
        ----------
        queue : str
            Selected channel.

        Returns
        -------
        int
            Number of stored jobs.
        """
        return sum(entry.envelope.queue == queue for entry in self.entries.values())

    async def clear(self, queue: str) -> int:
        """Remove all jobs on a selected channel.

        Parameters
        ----------
        queue : str
            Selected channel.

        Returns
        -------
        int
            Number of removed jobs.
        """
        identifiers = [
            key for key, entry in self.entries.items() if entry.envelope.queue == queue
        ]
        for key in identifiers:
            del self.entries[key]
        return len(identifiers)

    async def close(self) -> None:
        """
        Record closure of resources owned by this fake.

        Returns
        -------
        None
            Mark the fake driver's owned resources as closed.
        """
        self.closed = True


class FailedRepository(IFailedJobRepository):
    """Preserve original exceptions without an external database."""

    __slots__ = ("broken", "closed", "items")

    def __init__(self) -> None:
        """
        Initialize isolated failed-job records.

        Returns
        -------
        None
            Prepare independent storage for failed-job observations.
        """
        self.items: dict[str, FailedJob] = {}
        self.closed = self.broken = False

    async def record(
        self,
        reserved: ReservedJob,
        connection: str,
        exception: Exception,
    ) -> FailedJob:
        """Preserve a terminal error and its retryable envelope.

        Parameters
        ----------
        reserved : ReservedJob
            Failed reservation.
        connection : str
            Backend name.
        exception : Exception
            Original application error.

        Returns
        -------
        FailedJob
            Stored failure data.
        """
        if self.broken:
            message = "Failure repository unavailable"
            raise QueueStorageError(message)
        failure = FailedJob(
            id=str(uuid5(NAMESPACE_URL, reserved.id + ":" + reserved.token)),
            job_id=reserved.id,
            connection=connection,
            queue=reserved.queue,
            payload=reserved.payload,
            exception_type=type(exception).__qualname__,
            exception_message=str(exception),
            traceback="".join(traceback.format_exception(exception)),
            failed_at=current_time(),
            attempts=reserved.attempts,
        )
        self.items[failure.id] = failure
        return failure

    async def all(self) -> tuple[FailedJob, ...]:
        """Return all recorded failures.

        Returns
        -------
        tuple[FailedJob, ...]
            Current failure records.
        """
        return tuple(self.items.values())

    async def find(self, failed_id: str) -> FailedJob | None:
        """Find one preserved failure.

        Parameters
        ----------
        failed_id : str
            Failure identifier.

        Returns
        -------
        FailedJob | None
            Matching record.
        """
        return self.items.get(failed_id)

    async def forget(self, failed_id: str) -> bool:
        """Remove a preserved failure.

        Parameters
        ----------
        failed_id : str
            Failure identifier.

        Returns
        -------
        bool
            Whether a record existed.
        """
        return self.items.pop(failed_id, None) is not None

    async def close(self) -> None:
        """
        Record repository resource cleanup.

        Returns
        -------
        None
            Mark the fake failure repository as closed.
        """
        self.closed = True


def envelope(
    serializer: JobSerializer,
    job: BaseJob,
    *,
    tries: int = 3,
    timeout: float = 0.5,
    options: dict | None = None,
) -> JobEnvelope:
    """Build real immutable wire metadata for a contractual test job.

    Parameters
    ----------
    serializer : JobSerializer
        Registered wire codec.
    job : BaseJob
        Job whose state must be persisted.
    tries : int, optional
        Maximum reservation budget.
    timeout : float, optional
        Cooperative execution timeout.
    options : dict | None, optional
        Explicit backoff and absolute retry deadline.

    Returns
    -------
    JobEnvelope
        Valid dispatch metadata.
    """
    identity, payload = serializer.encode(job)
    settings = {} if options is None else options
    return JobEnvelope(
        id=str(uuid4()),
        job=identity,
        payload=payload,
        connection="database",
        queue="default",
        max_tries=tries,
        timeout=timeout,
        backoff=settings.get("backoff", (0.0,)),
        retry_until=settings.get("retry_until"),
    )


class TestWorker(TestCase):
    """Verify scoped execution and resilient reservation completion."""

    def setUp(self) -> None:
        """
        Prepare real DI, wire serialization and isolated backend fakes.

        Returns
        -------
        None
            Prepare real dependency injection and isolated queue backends.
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
        self.driver = MemoryDriver(self.serializer)
        self.failed = FailedRepository()
        self.worker = Worker(
            self.app,
            self.driver,
            self.serializer,
            WorkerOptions("database", sleep=0.001),
            self.failed,
        )

    async def testSuccessUsesDistinctDependencyScopes(self) -> None:
        """
        Inject operational context and isolate each scoped service.

        Returns
        -------
        None
            Assert a distinct dependency scope for each successful job.
        """
        for value in range(3):
            await self.driver.push(envelope(self.serializer, RecordJob(value)))
        self.assertEqual(await self.worker.run(stop_when_empty=True), 3)
        self.assertEqual(len(self.state.events), 3)
        identities = {id(event[3]) for event in self.state.events}
        self.assertEqual(len(identities), 3)
        self.assertNotIn(JobContext, self.app.getCurrentScope() or {})
        self.assertEqual(await self.driver.size("default"), 0)

    async def testRetryExhaustionPersistsOriginalFailure(self) -> None:
        """
        Apply backoff once per failed reservation and preserve the last error.

        Returns
        -------
        None
            Assert retry backoff and persistence of the final original error.
        """
        await self.driver.push(
            envelope(
                self.serializer,
                FailJob(1),
                options={
                    "backoff": (0.0, 0.001, 0.1),
                },
            ),
        )
        with self.assertLogs("orionis.queues.worker", level="ERROR"):
            self.assertEqual(await self.worker.run(max_jobs=3), 3)
        self.assertEqual([event[2] for event in self.state.events], [1, 2, 3])
        self.assertEqual(self.driver.releases, [0.0, 0.001])
        failure = (await self.failed.all())[0]
        self.assertEqual(failure.attempts, 3)
        self.assertEqual(failure.exception_type, "ValueError")
        self.assertIn("Application job failure", failure.traceback)
        self.assertNotIn(JobContext, self.app.getCurrentScope() or {})

    async def testExplicitReleaseSkipsAutomaticAcknowledgement(self) -> None:
        """
        Reserve an explicitly released job again with the next attempt.

        Returns
        -------
        None
            Assert a new reservation after an explicit release.
        """
        await self.driver.push(envelope(self.serializer, ReleaseJob(2)))
        self.assertEqual(await self.worker.run(stop_when_empty=True), 2)
        self.assertEqual([event[2] for event in self.state.events], [1, 2])
        self.assertEqual(self.driver.releases, [0.0])

    async def testExceptionDoesNotStopOtherJobs(self) -> None:
        """
        Continue processing healthy work after an individual failure.

        Returns
        -------
        None
            Assert continued processing after an individual job fails.
        """
        await self.driver.push(envelope(self.serializer, FailJob(1), tries=1))
        await self.driver.push(envelope(self.serializer, RecordJob(2)))
        with self.assertLogs("orionis.queues.worker", level="ERROR"):
            self.assertEqual(await self.worker.run(stop_when_empty=True), 2)
        self.assertEqual(len(await self.failed.all()), 1)
        self.assertEqual([event[0] for event in self.state.events], [1, 2])

    async def testTransitionFailureRetainsLeaseAndContinues(self) -> None:
        """
        Keep an unacknowledged retry when storage completion fails.

        Returns
        -------
        None
            Assert lease retention and continued work after a transition error.
        """
        self.driver.broken = True
        await self.driver.push(envelope(self.serializer, FailJob(1)))
        await self.driver.push(envelope(self.serializer, RecordJob(2)))
        with self.assertLogs("orionis.queues.worker", level="ERROR") as logs:
            self.assertEqual(await self.worker.run(stop_when_empty=True), 2)
        self.assertTrue(any("Cannot complete" in log for log in logs.output))
        self.assertEqual(await self.driver.size("default"), 1)
        self.assertGreater(
            next(iter(self.driver.entries.values())).reserved_until,
            current_time(),
        )

    async def testRepositoryFailureRetainsLeaseAndContinues(self) -> None:
        """
        Retain a terminal job until storage can preserve its failure.

        Returns
        -------
        None
            Assert lease retention when terminal failure persistence fails.
        """
        self.failed.broken = True
        await self.driver.push(envelope(self.serializer, FailJob(1), tries=1))
        await self.driver.push(envelope(self.serializer, RecordJob(2)))
        with self.assertLogs("orionis.queues.worker", level="ERROR"):
            self.assertEqual(await self.worker.run(stop_when_empty=True), 2)
        self.assertEqual(await self.driver.size("default"), 1)

    async def testTimeoutClosesScopeAndPersistsFailure(self) -> None:
        """
        Cancel a suspended handler cooperatively and preserve TimeoutError.

        Returns
        -------
        None
            Assert cooperative timeout cleanup and failure persistence.
        """
        await self.driver.push(
            envelope(self.serializer, GateJob(1), tries=1, timeout=0.01),
        )
        with self.assertLogs("orionis.queues.worker", level="ERROR"):
            self.assertEqual(await self.worker.run(stop_when_empty=True), 1)
        self.assertEqual((await self.failed.all())[0].exception_type, "TimeoutError")
        self.assertNotIn(JobContext, self.app.getCurrentScope() or {})

    async def testNearExpiredLeaseBoundsExecutionTimeout(self) -> None:
        """
        Shorten a job timeout to the remaining reservation lifetime.

        Returns
        -------
        None
            Assert that the remaining lease bounds execution time.
        """
        await self.driver.push(envelope(self.serializer, GateJob(1), tries=1))
        reserved = await self.driver.reserve(("default",), 90)
        # Control the remaining lease instead of measuring runner scheduling time.
        now = reserved.reserved_until - 0.04
        with (
            patch("orionis.queues.worker.current_time", return_value=now),
            patch(
                "orionis.queues.worker.asyncio.timeout",
                wraps=asyncio.timeout,
            ) as execution_timeout,
            self.assertLogs("orionis.queues.worker", level="ERROR") as logs,
        ):
            await self.worker.execute(reserved)
        execution_timeout.assert_called_once()
        self.assertAlmostEqual(execution_timeout.call_args.args[0], 0.038, places=6)
        self.assertIn("TimeoutError", "\n".join(logs.output))
        self.assertEqual((await self.failed.all())[0].exception_type, "TimeoutError")
        self.assertEqual(self.state.events, [])
        self.assertFalse(self.state.gate.is_set())

    async def testTimeoutIncludesAsyncDependencyResolution(self) -> None:
        """Bound service injection and close its scope when DI suspends too long.

        Returns
        -------
        None
            Assert that timeout includes dependency resolution and scope cleanup.
        """
        app = SlowApp()
        token = ScopedContext.setCurrentScope(None)
        try:
            app.instance(State, self.state)
            app.scoped(None, ScopedService)
        finally:
            ScopedContext.reset(token)
        worker = Worker(
            app,
            self.driver,
            self.serializer,
            WorkerOptions("database"),
            self.failed,
        )
        await self.driver.push(
            envelope(self.serializer, RecordJob(1), tries=1, timeout=0.01),
        )
        with self.assertLogs("orionis.queues.worker", level="ERROR"):
            await worker.run(stop_when_empty=True)
        self.assertEqual(self.state.events, [])
        self.assertEqual((await self.failed.all())[0].exception_type, "TimeoutError")
        self.assertNotIn(JobContext, app.getCurrentScope() or {})

    async def testExpiredLeaseNeverExecutesSideEffects(self) -> None:
        """
        Skip a stale claim before invoking the job handler.

        Returns
        -------
        None
            Assert that an expired reservation never invokes the handler.
        """
        await self.driver.push(envelope(self.serializer, RecordJob(1)))
        reserved = await self.driver.reserve(("default",), 1)
        expired = ReservedJob(
            **{field: getattr(reserved, field) for field in reserved.__struct_fields__}
            | {"reserved_until": current_time() - 1},
        )
        with self.assertLogs("orionis.queues.worker", level="WARNING"):
            await self.worker.execute(expired)
        self.assertEqual(self.state.events, [])
        self.assertEqual(await self.failed.all(), ())

    async def testCrashExhaustionRejectsExtraExecution(self) -> None:
        """
        Fail a recovered claim whose attempt budget was already consumed.

        Returns
        -------
        None
            Assert rejection of a recovered claim with no remaining attempts.
        """
        await self.driver.push(envelope(self.serializer, RecordJob(1), tries=1))
        entry = next(iter(self.driver.entries.values()))
        entry.attempts = 1
        reserved = await self.driver.reserve(("default",), 1)
        with self.assertLogs("orionis.queues.worker", level="ERROR"):
            await self.worker.execute(reserved)
        self.assertEqual(self.state.events, [])
        self.assertEqual((await self.failed.all())[0].exception_type, "QueueRetryError")

    async def testRetryDeadlineFailsBeforeInvocation(self) -> None:
        """
        Reject a job whose absolute retry deadline already expired.

        Returns
        -------
        None
            Assert deadline rejection before invoking job side effects.
        """
        await self.driver.push(
            envelope(
                self.serializer,
                RecordJob(1),
                options={
                    "retry_until": current_time() - 1,
                },
            ),
        )
        with self.assertLogs("orionis.queues.worker", level="ERROR"):
            await self.worker.run(stop_when_empty=True)
        self.assertEqual(self.state.events, [])
        self.assertEqual(len(await self.failed.all()), 1)

    async def testConcurrencyLimitAndAttemptBudget(self) -> None:
        """
        Process many jobs without exceeding concurrency or max_jobs.

        Returns
        -------
        None
            Assert concurrency and processed-attempt limits.
        """
        for value in range(20):
            await self.driver.push(envelope(self.serializer, RecordJob(value)))
        worker = Worker(
            self.app,
            self.driver,
            self.serializer,
            WorkerOptions("database", concurrency=3),
            self.failed,
        )
        self.assertEqual(await worker.run(max_jobs=5), 5)
        self.assertEqual(len(self.state.events), 5)
        self.assertGreater(self.state.maximum, 1)
        self.assertLessEqual(self.state.maximum, 3)
        self.assertEqual(await self.driver.size("default"), 15)

    async def testStopDrainsCurrentExecution(self) -> None:
        """
        Stop new reservations while allowing an active handler to finish.

        Returns
        -------
        None
            Assert that graceful stop drains the current handler.
        """
        await self.driver.push(envelope(self.serializer, GateJob(1)))
        await self.driver.push(envelope(self.serializer, RecordJob(2)))
        task = asyncio.create_task(self.worker.run())
        await self.state.entered.wait()
        self.worker.stop()
        self.assertFalse(task.done())
        self.state.gate.set()
        self.assertEqual(await task, 1)
        self.assertEqual(await self.driver.size("default"), 1)

    async def testCancellationDrainsCurrentExecution(self) -> None:
        """
        Drain handler tasks before propagating external cancellation.

        Returns
        -------
        None
            Assert handler drainage before external cancellation propagates.
        """
        await self.driver.push(envelope(self.serializer, GateJob(1)))
        task = asyncio.create_task(self.worker.run())
        await self.state.entered.wait()
        task.cancel()
        await asyncio.sleep(0)
        self.assertFalse(task.done())
        self.state.gate.set()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertEqual(await self.driver.size("default"), 0)

    async def testIdleStopInterruptsPollingSleep(self) -> None:
        """
        Wake an idle worker immediately when graceful shutdown begins.

        Returns
        -------
        None
            Assert prompt shutdown while the worker is sleeping.
        """
        self.worker._sleep = 60
        polling = asyncio.Event()
        wait_for_stop = self.worker._stop.wait

        async def wait_until_stopped() -> bool:
            """Observe entry into polling before awaiting the real stop event.

            Returns
            -------
            bool
                The original stop waiter's decision after polling begins.
            """
            polling.set()
            return await wait_for_stop()

        with patch.object(self.worker._stop, "wait", side_effect=wait_until_stopped):
            task = asyncio.create_task(self.worker.run())
            try:
                await asyncio.wait_for(polling.wait(), timeout=5)
                self.worker.stop()
                self.assertEqual(await asyncio.wait_for(task, timeout=5), 0)
            finally:
                self.worker.stop()
                if not task.done():
                    task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    async def testCancellationPreservesOriginalWhenReleaseFails(self) -> None:
        """
        Expose cancellation even when its backend release operation fails.

        Returns
        -------
        None
            Assert preservation of cancellation despite a release failure.
        """
        await self.driver.push(envelope(self.serializer, GateJob(1)))
        reserved = await self.driver.reserve(("default",), 90)
        task = asyncio.create_task(self.worker.execute(reserved))
        await self.state.entered.wait()
        self.driver.broken = True
        with self.assertLogs("orionis.queues.worker", level="ERROR"):
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        self.assertEqual(await self.driver.size("default"), 1)

    async def testExplicitContextFailurePersistsImmediately(self) -> None:
        """
        Preserve an explicitly reported failure without automatic retry.

        Returns
        -------
        None
            Assert immediate persistence of an explicitly reported failure.
        """
        await self.driver.push(envelope(self.serializer, RecordJob(1)))
        reserved = await self.driver.reserve(("default",), 90)
        context = JobContext(self.driver, reserved, "database", self.worker._fail)
        exception = ValueError("Explicit failure")
        await context.fail(exception)
        self.assertTrue(context.finished)
        self.assertIs(context.failure, exception)
        self.assertEqual(await self.driver.size("default"), 0)
        self.assertEqual(len(await self.failed.all()), 1)

    async def testCorruptEnvelopePersistsFailureWithoutInvocation(self) -> None:
        """
        Fail malformed persisted data without executing job side effects.

        Returns
        -------
        None
            Assert failure persistence without invoking a corrupt job.
        """
        queued = envelope(self.serializer, RecordJob(1))
        await self.driver.push(queued)
        reserved = await self.driver.reserve(("default",), 90)
        corrupt = ReservedJob(
            **{field: getattr(reserved, field) for field in reserved.__struct_fields__}
            | {"payload": b"malformed"},
        )
        with self.assertLogs("orionis.queues.worker", level="ERROR"):
            await self.worker.execute(corrupt)
        self.assertEqual(self.state.events, [])
        self.assertEqual(len(await self.failed.all()), 1)

    async def testContextPreventsRepeatedTransitions(self) -> None:
        """
        Expose reservation metadata and reject duplicate lifecycle actions.

        Returns
        -------
        None
            Assert reservation metadata and rejection of duplicate transitions.
        """
        payload = envelope(self.serializer, RecordJob(1))
        await self.driver.push(payload)
        reserved = await self.driver.reserve(("default",), 1)
        context = JobContext(self.driver, reserved, "database", self.worker._fail)
        self.assertEqual(
            (context.id, context.queue, context.connection),
            (payload.id, "default", "database"),
        )
        await context.delete()
        with self.assertRaises(QueueLeaseError):
            await context.release()

    def testInvalidDirectWorkerSettingsFailEarly(self) -> None:
        """
        Reject invalid counts, finite durations and direct queue selections.

        Returns
        -------
        None
            Assert early validation of direct worker settings.
        """
        base = WorkerOptions("database")
        for changes in (
            {"concurrency": True},
            {"retry_after": float("nan")},
            {"sleep": -1},
            {"queues": ()},
            {"queues": ("bad key",)},
        ):
            with (
                self.subTest(changes=changes),
                self.assertRaises(QueueConfigurationError),
            ):
                replace(base, **changes)
