# ruff: noqa: E731, FBT003, PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Keep established public and external protocol names and signatures.
"""Exercise ``orionis.console.tasks.schedule``."""

from __future__ import annotations
import asyncio
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Self
from unittest.mock import AsyncMock, MagicMock, patch
from zoneinfo import ZoneInfo
from apscheduler.jobstores.memory import MemoryJobStore
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.triggers.cron import CronTrigger
import orionis.console.tasks.schedule as schedule_module
from orionis.console.contracts.schedule import ISchedule
from orionis.console.enums.events import SchedulerEvent
from orionis.console.enums.states import ScheduleStates
from orionis.console.fluent.contracts.task import ITask
from orionis.console.tasks._backend import SchedulerBackend
from orionis.console.tasks.schedule import Schedule
from orionis.support.facades.datetime import DateTime
from orionis.test import TestCase


class TestSchedule(TestCase):
    """
    Verify the scheduler lifecycle and its registered jobs.

    Exercise fluent task definitions, persistent stores, and scheduler events.
    """

    async def testRestartUpgradesDeclaredPersistentCronAndCatchup(self) -> None:
        """Verify that restarting replaces an older persisted cron trigger.

        Replay missed runs from SQLite across a repeated local hour.

        Returns
        -------
        None
            No return value.
        """
        directory = self.enterContext(TemporaryDirectory())
        url = f"sqlite:///{Path(directory) / 'jobs.db'}"
        zone = ZoneInfo("America/New_York")
        legacy = SchedulerBackend(event_loop=asyncio.get_running_loop(), timezone=zone)
        legacy.add_jobstore(SQLAlchemyJobStore(url=url), "database")
        legacy.add_job(
            schedule_module._execute_scheduled_command,
            CronTrigger(hour=1, minute=30, timezone=zone),
            args=["app:cron", []],
            id="app:cron",
            jobstore="database",
        )
        legacy.start(paused=True)
        legacy.shutdown()

        stores = self._makeStores()
        stores.config.store = stores.store = "database"
        stores.database.return_value = SQLAlchemyJobStore(url=url)
        reactor = MagicMock()
        reactor.info = AsyncMock(return_value=[{"signature": "app:cron"}])
        schedule = Schedule(reactor, MagicMock(), stores)
        with (
            patch.object(DateTime, "getZoneInfo", return_value=zone),
            patch.object(schedule, "_Schedule__suppressApschedulerLogging"),
        ):
            schedule.command("app:cron").dailyAt(1, 30)
            await schedule.boot()
            try:
                # Read back the serialized replacement and exercise APScheduler's
                # missed-run enumeration over the autumn overlap.
                job = schedule._Schedule__scheduler.get_job("app:cron", "database")
                first = datetime(2026, 10, 31, 1, 30, tzinfo=zone)
                job.next_run_time = first
                due = job._get_run_times(datetime(2026, 11, 2, 3, tzinfo=zone))
                self.assertEqual(
                    [instant.astimezone(UTC) for instant in due],
                    [
                        datetime(2026, 10, 31, 5, 30, tzinfo=UTC),
                        datetime(2026, 11, 1, 5, 30, tzinfo=UTC),
                        datetime(2026, 11, 2, 6, 30, tzinfo=UTC),
                    ],
                )
            finally:
                schedule.shutdown(wait=0)
                await schedule.wait()

    async def testPartialStartupReleasesTheFailingNativeStore(self) -> None:
        """
        Release an owned store even when its native startup fails.

        Returns
        -------
        None
            Preserve the startup failure after closing initialized resources.
        """
        error = OSError("native store startup failed")
        released = []

        class FailingStore(MemoryJobStore):
            """Record cleanup of a partially initialized memory store."""

            def start(self, scheduler: object, alias: str) -> None:
                """Raise after the native store receives its owner.

                Parameters
                ----------
                scheduler : object
                    Scheduler taking ownership of the store.
                alias : str
                    Registered store alias.

                Returns
                -------
                None
                    Propagate the exception to the caller.

                Raises
                ------
                BaseException
                    When the store fails after binding its scheduler.
                """
                super().start(scheduler, alias)
                raise error

            def shutdown(self) -> None:
                """Release the initialized store once.

                Returns
                -------
                None
                    Record the result in ``released``.
                """
                released.append(self)
                super().shutdown()

        store = FailingStore()
        schedule = self._make()
        schedule._Schedule__stores.store = "database"
        schedule._Schedule__stores.database.return_value = store
        with (
            patch.object(schedule, "_Schedule__suppressApschedulerLogging"),
            self.assertRaises(OSError) as caught,
        ):
            await schedule.boot()
        self.assertIs(caught.exception, error)
        self.assertEqual(released, [store])
        self.assertTrue(schedule.isStopped())
        self.assertIsNone(schedule._Schedule__scheduler)

    async def testWaitIncludesCancelledJobFinalizers(self) -> None:
        """
        Retain native job futures until their cancellation cleanup completes.

        Returns
        -------
        None
            Keep the shutdown waiter pending while the job releases its resources.
        """
        schedule = self._make()
        started, cleaning, release, finished = (
            asyncio.Event(),
            asyncio.Event(),
            asyncio.Event(),
            asyncio.Event(),
        )

        async def job() -> None:
            """Hold asynchronous cleanup after native cancellation.

            Returns
            -------
            None
                No return value.
            """
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                cleaning.set()
                await release.wait()
                finished.set()

        with patch.object(schedule, "_Schedule__suppressApschedulerLogging"):
            await schedule.boot()
            schedule._Schedule__scheduler.add_job(
                job,
                trigger="date",
                run_date=datetime.now(UTC),
                misfire_grace_time=30,
            )
            waiter = None
            try:
                await asyncio.wait_for(started.wait(), 1)
                schedule.shutdown(wait=0)
                waiter = asyncio.create_task(schedule.wait())
                await asyncio.wait_for(cleaning.wait(), 1)
                with self.assertRaises(TimeoutError):
                    await asyncio.wait_for(asyncio.shield(waiter), 1)
            finally:
                release.set()
                if waiter is None:
                    schedule.shutdown(wait=0)
                    await schedule.wait()
                else:
                    await waiter
        self.assertTrue(finished.is_set())

    async def testConcurrentAndRepeatedBootKeepsOneNativeScheduler(self) -> None:
        """
        Share startup without replacing an active native scheduler.

        Returns
        -------
        None
            Admit one scheduler even when command discovery yields.
        """
        schedule = self._make()
        entered, release = asyncio.Event(), asyncio.Event()
        instances = []

        async def commands() -> list[dict]:
            """Pause command discovery so another startup can overlap.

            Returns
            -------
            list[dict]
                An empty command list after the overlapping startup releases the gate.
            """
            entered.set()
            await release.wait()
            return []

        schedule._Schedule__reactor.info = AsyncMock(side_effect=commands)
        schedule.on(
            SchedulerEvent.STARTED,
            lambda _event: instances.append(schedule._Schedule__scheduler),
        )
        tasks = []
        with patch.object(schedule, "_Schedule__suppressApschedulerLogging"):
            try:
                tasks.append(asyncio.create_task(schedule.boot()))
                await asyncio.wait_for(entered.wait(), 1)
                tasks.append(asyncio.create_task(schedule.boot()))
                await asyncio.sleep(0)
                release.set()
                await asyncio.gather(*tasks)
                await schedule.boot()
                self.assertEqual(len(instances), 1)
            finally:
                release.set()
                await asyncio.gather(*tasks, return_exceptions=True)
                for instance in instances:
                    if instance.running:
                        instance.shutdown(wait=False)
                await asyncio.sleep(0)

    async def testWaitIncludesListenersAdmittedDuringShutdown(self) -> None:
        """
        Wait for shutdown callbacks admitted by the native scheduler.

        Returns
        -------
        None
            Keep the shutdown waiter pending until the callback finishes.
        """
        schedule = self._make()
        entered, release, finished = (
            asyncio.Event(),
            asyncio.Event(),
            asyncio.Event(),
        )

        async def on_shutdown(_event: object) -> None:
            """Hold the native shutdown callback until explicitly released.

            Parameters
            ----------
            _event : object
                Unused event required by the caller.

            Returns
            -------
            None
                No return value.
            """
            entered.set()
            await release.wait()
            finished.set()

        schedule.on(SchedulerEvent.SHUTDOWN, on_shutdown)
        with patch.object(schedule, "_Schedule__suppressApschedulerLogging"):
            await schedule.boot()
            schedule.shutdown(wait=0)
            waiter = asyncio.create_task(schedule.wait())
            try:
                await asyncio.wait_for(entered.wait(), 1)
                with self.assertRaises(TimeoutError):
                    await asyncio.wait_for(asyncio.shield(waiter), 1)
            finally:
                release.set()
                await waiter
                await asyncio.gather(
                    *tuple(schedule._Schedule__pending_listener_tasks),
                    return_exceptions=True,
                )
        self.assertTrue(finished.is_set())

    async def testShutdownReportsTheStoppedState(self) -> None:
        """
        Reflect the actual memory scheduler lifecycle after shutdown.

        Returns
        -------
        None
            Report running only while the native scheduler remains started.
        """
        schedule = self._make()
        observed = []
        for event in (
            SchedulerEvent.STARTED,
            SchedulerEvent.PAUSED,
            SchedulerEvent.RESUMED,
            SchedulerEvent.SHUTDOWN,
        ):
            schedule.on(
                event,
                lambda notification: observed.append(
                    (notification.code, schedule.state()),
                ),
            )
        with patch.object(schedule, "_Schedule__suppressApschedulerLogging"):
            await schedule.boot()
            try:
                self.assertTrue(schedule.isRunning())
                schedule.pause()
                schedule.resume()
            finally:
                schedule.shutdown(wait=0)
                await schedule.wait()
        self.assertTrue(schedule.isStopped())
        self.assertFalse(schedule.isRunning())
        self.assertEqual(
            observed,
            [
                (SchedulerEvent.STARTED, ScheduleStates.RUNNING.value),
                (SchedulerEvent.PAUSED, ScheduleStates.PAUSED.value),
                (SchedulerEvent.RESUMED, ScheduleStates.RUNNING.value),
                (SchedulerEvent.SHUTDOWN, ScheduleStates.STOPPED.value),
            ],
        )

    async def testFailedStartDoesNotReportRunning(self) -> None:
        """
        Restore the stopped state when scheduler startup fails.

        Returns
        -------
        None
            Preserve the startup exception and avoid a false running state.
        """
        schedule = self._make()
        error = RuntimeError("scheduler startup rejected")
        with (
            patch("orionis.console.tasks._backend.SchedulerBackend") as scheduler_type,
            patch.object(schedule, "_Schedule__suppressApschedulerLogging"),
        ):
            scheduler_type.return_value.start.side_effect = error
            scheduler_type.return_value.takePending.return_value = ()
            with self.assertRaises(RuntimeError) as caught:
                await schedule.boot()
        self.assertIs(caught.exception, error)
        self.assertTrue(schedule.isStopped())

    def testLegacyScheduledCallableRemainsImportable(self: Self) -> None:
        """
        Resolve jobs stored with the earlier callable path.

        Returns
        -------
        None
            Assert compatibility with the earlier scheduled callable path.
        """
        self.assertIs(
            vars(schedule_module)["_executeScheduledCommand"],
            schedule_module._execute_scheduled_command,
        )

    # ------------------------------------------------------------------ #
    #  Helpers                                                           #
    # ------------------------------------------------------------------ #

    def _make(self: Self) -> Schedule:
        """
        Create a Schedule instance with fully mocked dependencies.

        Returns
        -------
        Schedule
            A Schedule with a mocked IReactor and ICatch so no real
            subprocess or network calls are made during tests.
        """
        reactor = MagicMock()
        reactor.info = AsyncMock(return_value=[])
        reactor.call = AsyncMock(return_value=0)
        handler = MagicMock()
        stores = self._makeStores()
        return Schedule(
            reactor=reactor,
            exception_handler=handler,
            stores=stores,
        )

    def _makeStores(self: Self) -> MagicMock:
        """
        Create a mocked ScheduleStore exposing a realistic config entity.

        Returns
        -------
        MagicMock
            A mock with ``store``/``config`` attributes matching the real
            ``ScheduleStore`` API used by ``Schedule``.
        """
        stores = MagicMock()
        stores.store = "memory"
        config = MagicMock()
        config.store = "memory"
        config.jitter = 0
        config.max_instances = 1
        config.misfire_grace_time = 30
        config.coalesce = True
        config.replace_existing = True
        stores.config = config
        return stores

    # ------------------------------------------------------------------ #
    #  Instantiation & interface                                         #
    # ------------------------------------------------------------------ #

    def testInstantiation(self: Self) -> None:
        """Verify that Schedule can be instantiated with valid dependencies.

        Ensures the constructor completes without raising any exception
        when provided with mocked IReactor and ICatch instances.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        self.assertIsInstance(schedule, Schedule)

    def testIsSubclassOfISchedule(self: Self) -> None:
        """Verify that Schedule is a subclass of ISchedule.

        Ensures the concrete implementation satisfies the abstract interface
        so it can be used polymorphically wherever ISchedule is expected.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertTrue(issubclass(Schedule, ISchedule))

    def testInstanceIsISchedule(self: Self) -> None:
        """Verify that a Schedule instance satisfies isinstance(obj, ISchedule).

        Ensures polymorphic usage is valid and the object passes type checks
        against the abstract interface.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        self.assertIsInstance(schedule, ISchedule)

    # ------------------------------------------------------------------ #
    #  Initial state                                                     #
    # ------------------------------------------------------------------ #

    def testInitialStateIsStopped(self: Self) -> None:
        """Verify that the scheduler state is 'STOPPED' immediately after construction.

        Ensures the scheduler does not auto-start and that callers can rely
        on the STOPPED state before calling boot().

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        self.assertEqual(schedule.state(), "STOPPED")

    def testIsStoppedReturnsTrueInitially(self: Self) -> None:
        """Verify that isStopped() returns True before boot() is called.

        Ensures the initial stopped flag is consistent with the state string
        so callers can use either API interchangeably.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        self.assertTrue(schedule.isStopped())

    def testIsRunningReturnsFalseInitially(self: Self) -> None:
        """Verify that isRunning() returns False before boot() is called.

        Ensures the scheduler does not report itself as running before it
        has been explicitly started.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        self.assertFalse(schedule.isRunning())

    def testIsPausedReturnsFalseInitially(self: Self) -> None:
        """Verify that isPaused() returns False before boot() is called.

        Ensures the scheduler does not report itself as paused when it has
        never been started.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        self.assertFalse(schedule.isPaused())

    # ------------------------------------------------------------------ #
    #  state() after manual state mutation                               #
    # ------------------------------------------------------------------ #

    def testStateReturnsRunningWhenStateIsRunning(self: Self) -> None:
        """Verify that state() returns 'RUNNING' when internal state is RUNNING.

        Ensures the state property correctly reflects an externally set
        running state for test isolation purposes.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        schedule._Schedule__state = ScheduleStates.RUNNING
        self.assertEqual(schedule.state(), "RUNNING")

    def testStateReturnsPausedWhenStateIsPaused(self: Self) -> None:
        """Verify that state() returns 'PAUSED' when internal state is PAUSED.

        Ensures the state property correctly reflects an externally set
        paused state so test scenarios can verify all three values.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        schedule._Schedule__state = ScheduleStates.PAUSED
        self.assertEqual(schedule.state(), "PAUSED")

    def testIsRunningReturnsTrueWhenStateIsRunning(self: Self) -> None:
        """Verify that isRunning() returns True when internal state is RUNNING.

        Ensures the predicate method is consistent with the state string
        so callers never need to compare strings directly.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        schedule._Schedule__state = ScheduleStates.RUNNING
        self.assertTrue(schedule.isRunning())

    def testIsPausedReturnsTrueWhenStateIsPaused(self: Self) -> None:
        """Verify that isPaused() returns True when internal state is PAUSED.

        Ensures the predicate method is consistent with the state string
        for all supported state values.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        schedule._Schedule__state = ScheduleStates.PAUSED
        self.assertTrue(schedule.isPaused())

    def testIsStoppedReturnsFalseWhenRunning(self: Self) -> None:
        """Verify that isStopped() returns False when the state is RUNNING.

        Ensures the stopped predicate is mutually exclusive with the
        running predicate at any given time.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        schedule._Schedule__state = ScheduleStates.RUNNING
        self.assertFalse(schedule.isStopped())

    # ------------------------------------------------------------------ #
    # Tests for command() method and its argument validation             #
    # ------------------------------------------------------------------ #

    def testCommandReturnsITaskForValidSignature(self: Self) -> None:
        """Verify that command() returns an ITask instance for a valid signature.

        Ensures the fluent task builder is returned so callers can chain
        scheduling configuration methods onto it.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        task = schedule.command("inspire:quote")
        self.assertIsInstance(task, ITask)

    def testCommandWithValidArgsReturnsITask(self: Self) -> None:
        """Verify that command() accepts string arguments with a task signature.

        Ensures the method stores the argument list and returns the ITask
        without raising any exception.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        task = schedule.command("db:seed", args=["--class", "UserSeeder"])
        self.assertIsInstance(task, ITask)

    def testCommandWithNoneArgsReturnsITask(self: Self) -> None:
        """Verify that command() accepts None as the args argument.

        Ensures the default None value is treated as an empty argument list
        without raising any exception.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        task = schedule.command("migrate:fresh", args=None)
        self.assertIsInstance(task, ITask)

    def testCommandWithPurposeReturnsITask(self: Self) -> None:
        """Verify that command() stores an optional purpose description.

        Ensures the method accepts and stores the descriptive purpose string
        without raising any exception.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        task = schedule.command("queue:work", purpose="Process queued jobs")
        self.assertIsInstance(task, ITask)

    def testCommandRaisesTypeErrorForEmptySignature(self: Self) -> None:
        """Verify that command() raises TypeError when given an empty string signature.

        Ensures blank signatures are rejected before they can be registered
        in the internal task map, preventing silent misconfiguration.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        with self.assertRaises(TypeError):
            schedule.command("")

    def testCommandRaisesTypeErrorForWhitespaceOnlySignature(self: Self) -> None:
        """Verify that command() raises TypeError for whitespace-only signatures.

        Ensures that signatures containing only spaces or tabs are treated
        as empty and rejected consistently with empty string handling.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        with self.assertRaises(TypeError):
            schedule.command("   ")

    def testCommandRaisesTypeErrorForNonStringSignature(self: Self) -> None:
        """Verify that command() raises TypeError when signature is not a string.

        Ensures numeric and other non-string values are rejected so the
        task map always contains homogeneous string keys.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        with self.assertRaises(TypeError):
            schedule.command(123)  # type: ignore[arg-type]

    def testCommandRaisesTypeErrorForNonListArgs(self: Self) -> None:
        """Verify that command() raises TypeError when args is not a list.

        Ensures that passing a tuple or string instead of a list is rejected
        with a clear error rather than silently accepted.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        with self.assertRaises(TypeError):
            schedule.command("db:seed", args="--force")  # type: ignore[arg-type]

    def testCommandRaisesTypeErrorForArgsWithNonStringElements(self: Self) -> None:
        """Verify that command() raises TypeError when a list element is not a string.

        Ensures that mixed-type argument lists are rejected because the
        scheduler passes these args directly to the CLI which expects strings.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        with self.assertRaises(TypeError):
            schedule.command("db:seed", args=[1, 2, 3])  # type: ignore[arg-type]

    def testCommandRaisesRuntimeErrorWhenNotStopped(self: Self) -> None:
        """Verify that command() raises RuntimeError when the scheduler is running.

        Ensures that new commands cannot be added after boot() so the job
        set remains stable during execution.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        schedule._Schedule__state = ScheduleStates.RUNNING
        with self.assertRaises(RuntimeError):
            schedule.command("migrate:fresh")

    def testCommandRaisesRuntimeErrorWhenPaused(self: Self) -> None:
        """Verify that command() raises RuntimeError when the scheduler is paused.

        Ensures the restriction applies to both the RUNNING and PAUSED states
        so commands can only be added in the STOPPED state.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        schedule._Schedule__state = ScheduleStates.PAUSED
        with self.assertRaises(RuntimeError):
            schedule.command("migrate:fresh")

    def testCommandRegistersSignatureInFluentTasks(self: Self) -> None:
        """Verify that command() stores the signature in the internal fluent tasks map.

        Ensures the command is available for validation and loading when
        boot() is later called.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        schedule.command("cache:clear")
        self.assertIn("cache:clear", schedule._Schedule__fluent_tasks)

    # ------------------------------------------------------------------ #
    # Tests for on() method and its argument validation                  #
    # ------------------------------------------------------------------ #

    def testOnRegistersListenerWhenStopped(self: Self) -> None:
        """Verify that on() registers the listener in the internal listeners map.

        Ensures the listener is stored against the given event code so it
        will be dispatched by the scheduler once boot() is called.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        listener = lambda _: None
        schedule.on(SchedulerEvent.STARTED, listener)
        self.assertIn(SchedulerEvent.STARTED, schedule._Schedule__scheduler_listeners)

    def testOnReturnsSelf(self: Self) -> None:
        """Verify that on() returns the Schedule instance for method chaining.

        Ensures the fluent registration interface allows callers to chain
        multiple on() calls without capturing intermediate results.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        result = schedule.on(SchedulerEvent.STARTED, lambda _: None)
        self.assertIs(result, schedule)

    def testOnRaisesTypeErrorForInvalidEvent(self: Self) -> None:
        """Verify that on() raises TypeError when the event is not a SchedulerEvent.

        Ensures string literals and integers cannot be used as event keys so
        listeners are always bound to a well-typed event.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        with self.assertRaises(TypeError):
            schedule.on("started", lambda _: None)  # type: ignore[arg-type]

    def testOnRaisesTypeErrorForNonCallableListener(self: Self) -> None:
        """Verify that on() raises TypeError when the listener is not callable.

        Ensures non-callable values like strings or None are rejected early
        so the scheduler never tries to invoke an invalid listener.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        with self.assertRaises(TypeError):
            schedule.on(SchedulerEvent.STARTED, "not_a_callable")

    def testOnRaisesRuntimeErrorWhenRunning(self: Self) -> None:
        """Verify that on() raises RuntimeError when the scheduler is already running.

        Ensures scheduler event listeners cannot be registered after boot()
        has been called, enforcing a clear configuration lifecycle.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        schedule._Schedule__state = ScheduleStates.RUNNING
        with self.assertRaises(RuntimeError):
            schedule.on(SchedulerEvent.STARTED, lambda _: None)

    def testOnRaisesRuntimeErrorWhenPaused(self: Self) -> None:
        """Verify that on() raises RuntimeError when the scheduler is paused.

        Ensures that the PAUSED state is also treated as a post-boot state
        that prevents listener registration.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        schedule._Schedule__state = ScheduleStates.PAUSED
        with self.assertRaises(RuntimeError):
            schedule.on(SchedulerEvent.STARTED, lambda _: None)

    def testOnAcceptsAllSchedulerEventValues(self: Self) -> None:
        """Verify that on() accepts every value defined in the SchedulerEvent enum.

        Ensures all documented event types can be registered without raising
        any exception, providing full event coverage.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        for event in SchedulerEvent:
            result = schedule.on(event, lambda _: None)
            self.assertIs(result, schedule)

    # ------------------------------------------------------------------ #
    #  pauseTask() — scheduler not started                               #
    # ------------------------------------------------------------------ #

    def testPauseTaskRaisesRuntimeErrorWhenSchedulerNotStarted(self: Self) -> None:
        """Verify that pauseTask() raises RuntimeError when the scheduler is None.

        Ensures the guard against an uninitialised scheduler prevents
        calling APScheduler methods that would fail with AttributeError.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        with self.assertRaises(RuntimeError):
            schedule.pauseTask("some:task")

    def testPauseTaskErrorMessageMentionsScheduler(self: Self) -> None:
        """Verify that the RuntimeError from pauseTask() contains a meaningful message.

        Ensures the error message helps callers understand that the scheduler
        must be booted before task-level operations can be performed.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        with self.assertRaises(RuntimeError) as ctx:
            schedule.pauseTask("some:task")
        self.assertIn("scheduler", str(ctx.exception).lower())

    # ------------------------------------------------------------------ #
    #  resumeTask() — scheduler not started                              #
    # ------------------------------------------------------------------ #

    def testResumeTaskRaisesRuntimeErrorWhenSchedulerNotStarted(self: Self) -> None:
        """Verify that resumeTask() raises RuntimeError when the scheduler is None.

        Ensures the guard prevents callers from attempting to resume a task
        when the scheduler infrastructure is not yet initialised.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        with self.assertRaises(RuntimeError):
            schedule.resumeTask("some:task")

    # ------------------------------------------------------------------ #
    #  removeTask() — scheduler not started                              #
    # ------------------------------------------------------------------ #

    def testRemoveTaskRaisesRuntimeErrorWhenSchedulerNotStarted(self: Self) -> None:
        """Verify that removeTask() raises RuntimeError when the scheduler is None.

        Ensures the guard prevents callers from trying to remove a job that
        was never registered with an uninitialised APScheduler instance.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        with self.assertRaises(RuntimeError):
            schedule.removeTask("some:task")

    # ------------------------------------------------------------------ #
    #  removeAllTasks() — scheduler not started                          #
    # ------------------------------------------------------------------ #

    def testRemoveAllTasksRaisesRuntimeErrorWhenSchedulerNotStarted(self: Self) -> None:
        """Verify that removeAllTasks() raises RuntimeError when the scheduler is None.

        Ensures the guard covers the bulk-removal code path with the same
        safety check that individual task methods enforce.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        with self.assertRaises(RuntimeError):
            schedule.removeAllTasks()

    # ------------------------------------------------------------------ #
    #  pause() — scheduler not started                                   #
    # ------------------------------------------------------------------ #

    def testPauseRaisesRuntimeErrorWhenSchedulerNotStarted(self: Self) -> None:
        """Verify that pause() raises RuntimeError when the scheduler is None.

        Ensures the scheduler-global pause operation cannot be invoked
        before boot() has initialised the APScheduler instance.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        with self.assertRaises(RuntimeError):
            schedule.pause()

    # ------------------------------------------------------------------ #
    #  resume() — scheduler not started                                  #
    # ------------------------------------------------------------------ #

    def testResumeRaisesRuntimeErrorWhenSchedulerNotStarted(self: Self) -> None:
        """Verify that resume() raises RuntimeError when the scheduler is None.

        Ensures the scheduler-global resume operation cannot be invoked
        before boot() has initialised the APScheduler instance.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        with self.assertRaises(RuntimeError):
            schedule.resume()

    # ------------------------------------------------------------------ #
    #  pause() / resume() state checks with mocked scheduler            #
    # ------------------------------------------------------------------ #

    def testPauseRaisesRuntimeErrorWhenNotRunning(self: Self) -> None:
        """Verify that pause() raises RuntimeError when the scheduler is stopped.

        Ensures a second guard prevents pausing a scheduler that is already
        in the STOPPED state, providing a clear and actionable error.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        schedule._Schedule__scheduler = MagicMock()
        # state is STOPPED by default, not RUNNING
        with self.assertRaises(RuntimeError):
            schedule.pause()

    def testResumeRaisesRuntimeErrorWhenNotPaused(self: Self) -> None:
        """Verify that resume() raises RuntimeError when the scheduler is not paused.

        Ensures a second guard prevents resuming a scheduler in the STOPPED
        or RUNNING state, providing a clear and actionable error.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        schedule._Schedule__scheduler = MagicMock()
        schedule._Schedule__state = ScheduleStates.RUNNING
        with self.assertRaises(RuntimeError):
            schedule.resume()

    # ------------------------------------------------------------------ #
    #  pauseTask() / resumeTask() with mocked scheduler                  #
    # ------------------------------------------------------------------ #

    def testPauseTaskRaisesRuntimeErrorWhenTaskNotRunning(self: Self) -> None:
        """Verify that pauseTask() raises RuntimeError when the task is not running.

        Ensures that tasks must first be registered and running before they
        can be paused, preventing silent no-ops.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        schedule._Schedule__scheduler = MagicMock()
        with self.assertRaises(RuntimeError):
            schedule.pauseTask("non:existent")

    def testResumeTaskRaisesRuntimeErrorWhenTaskNotPaused(self: Self) -> None:
        """Verify that resumeTask() raises RuntimeError when the task is not paused.

        Ensures that tasks must be paused before they can be resumed,
        preventing accidental double-resume calls.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        schedule._Schedule__scheduler = MagicMock()
        with self.assertRaises(RuntimeError):
            schedule.resumeTask("non:existent")

    def testRemoveTaskRaisesRuntimeErrorWhenTaskNotFound(self: Self) -> None:
        """Verify that removeTask() raises RuntimeError when the task is not found.

        Ensures the method rejects removal of unknown tasks before attempting
        any APScheduler operations.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        schedule._Schedule__scheduler = MagicMock()
        with self.assertRaises(RuntimeError):
            schedule.removeTask("non:existent")

    def testPauseTaskSucceedsWithMockedJob(self: Self) -> None:
        """Verify that pauseTask() returns True when the scheduler and job exist.

        Ensures the happy-path completes, moves the task from running to
        paused, and returns the documented boolean result.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        mock_scheduler = MagicMock()
        mock_scheduler.get_job.return_value = MagicMock()
        schedule._Schedule__scheduler = mock_scheduler
        schedule._Schedule__running_tasks = {"my:task"}
        result = schedule.pauseTask("my:task")
        self.assertTrue(result)
        self.assertIn("my:task", schedule._Schedule__paused_tasks)
        self.assertNotIn("my:task", schedule._Schedule__running_tasks)

    def testResumeTaskSucceedsWithMockedJob(self: Self) -> None:
        """Verify that resumeTask() returns True when the job is in the paused set.

        Ensures the happy-path completes, moves the task from paused to
        running, and returns the documented boolean result.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        mock_scheduler = MagicMock()
        mock_scheduler.get_job.return_value = MagicMock()
        schedule._Schedule__scheduler = mock_scheduler
        schedule._Schedule__paused_tasks = {"my:task"}
        result = schedule.resumeTask("my:task")
        self.assertTrue(result)
        self.assertIn("my:task", schedule._Schedule__running_tasks)
        self.assertNotIn("my:task", schedule._Schedule__paused_tasks)

    def testRemoveTaskSucceedsWithMockedJob(self: Self) -> None:
        """Verify that removeTask() returns True when the job is in the running set.

        Ensures the happy-path removes the task from internal sets and
        returns the documented boolean result.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        mock_scheduler = MagicMock()
        mock_scheduler.get_job.return_value = MagicMock()
        schedule._Schedule__scheduler = mock_scheduler
        schedule._Schedule__running_tasks = {"my:task"}
        result = schedule.removeTask("my:task")
        self.assertTrue(result)
        self.assertNotIn("my:task", schedule._Schedule__running_tasks)
        self.assertIn("my:task", schedule._Schedule__removed_tasks)

    def testRemoveAllTasksSucceedsWithMockedScheduler(self: Self) -> None:
        """Verify that removeAllTasks() returns True when the scheduler is initialised.

        Ensures all internal task tracking sets are cleared and the method
        returns True as documented.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        mock_scheduler = MagicMock()
        schedule._Schedule__scheduler = mock_scheduler
        schedule._Schedule__running_tasks = {"t1", "t2"}
        result = schedule.removeAllTasks()
        self.assertTrue(result)
        self.assertEqual(len(schedule._Schedule__running_tasks), 0)

    def testPauseSucceedsWithMockedRunningScheduler(self: Self) -> None:
        """Verify that pause() returns True when the scheduler is in RUNNING state.

        Ensures the state transitions from RUNNING to PAUSED after a
        successful pause call.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        mock_scheduler = MagicMock()
        schedule._Schedule__scheduler = mock_scheduler
        schedule._Schedule__state = ScheduleStates.RUNNING
        result = schedule.pause()
        self.assertTrue(result)
        self.assertEqual(schedule.state(), "PAUSED")

    def testResumeSucceedsWithMockedPausedScheduler(self: Self) -> None:
        """Verify that resume() returns True when the scheduler is in PAUSED state.

        Ensures the state transitions from PAUSED to RUNNING after a
        successful resume call.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()
        mock_scheduler = MagicMock()
        schedule._Schedule__scheduler = mock_scheduler
        schedule._Schedule__state = ScheduleStates.PAUSED
        result = schedule.resume()
        self.assertTrue(result)
        self.assertEqual(schedule.state(), "RUNNING")

    # ------------------------------------------------------------------ #
    #  Registered scheduler callback                                    #
    # ------------------------------------------------------------------ #

    async def testScheduledCommandDelegatesToReactor(self: Self) -> None:
        """Execute the persisted scheduler callback through the Reactor facade.

        Ensures the thin async wrapper delegates correctly to the underlying
        reactor without altering the return value.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with patch.object(schedule_module, "Reactor") as reactor:
            reactor.call = AsyncMock(return_value=7)
            result = await schedule_module._execute_scheduled_command(
                "inspire:quote",
                ["--lang", "en"],
            )
            reactor.call.assert_called_once_with("inspire:quote", ["--lang", "en"])
            self.assertEqual(result, 7)

    async def testScheduledCommandUsesEmptyListWhenArgsIsNone(self: Self) -> None:
        """Pass an empty argument list through the registered scheduler callback.

        Ensures the None default is converted to [] before being forwarded
        to the reactor so the reactor never receives None as its args.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with patch.object(schedule_module, "Reactor") as reactor:
            reactor.call = AsyncMock(return_value=0)
            await schedule_module._execute_scheduled_command("db:seed")
            reactor.call.assert_called_once_with("db:seed", [])

    # ------------------------------------------------------------------ #
    #  shutdown() wait parameter                                         #
    # ------------------------------------------------------------------ #

    async def testShutdownKeepsDefaultWaitForNone(self: Self) -> None:
        """Verify that shutdown(None) keeps the configured default wait time.

        Ensures passing None as the wait argument preserves the grace
        period configured in __init__ (0.5s) instead of collapsing it to
        zero, so pending cleanup still gets a chance to run by default.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()

        with patch.object(
            schedule,
            "_Schedule__finishShutdown",
            new_callable=AsyncMock,
        ):
            schedule.shutdown(None)
            await schedule.wait()
        self.assertEqual(schedule._Schedule__wait_to_shutdown, 0.5)

    async def testShutdownSetsWaitForValidInteger(self: Self) -> None:
        """Verify that shutdown(5) stores 5 as the internal wait-before-shutdown delay.

        Ensures integer wait values are stored verbatim so the graceful
        shutdown coroutine sleeps for the correct duration.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()

        with patch.object(
            schedule,
            "_Schedule__finishShutdown",
            new_callable=AsyncMock,
        ):
            schedule.shutdown(5)
            await schedule.wait()
        self.assertEqual(schedule._Schedule__wait_to_shutdown, 5)

    async def testShutdownRaisesTypeErrorForNegativeInt(self: Self) -> None:
        """Verify that shutdown(-1) raises TypeError instead of silently clamping.

        Ensures negative integers are rejected outright rather than being
        silently normalised to zero, which would mask a caller bug.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()

        with self.assertRaises(TypeError):
            schedule.shutdown(-1)

    async def testShutdownRaisesTypeErrorForBool(self: Self) -> None:
        """Verify that shutdown(True) raises TypeError instead of being accepted.

        Ensures bool (a subtype of int) is explicitly rejected so a caller
        mistake is not silently coerced into a 0/1 second wait.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        schedule = self._make()

        with self.assertRaises(TypeError):
            schedule.shutdown(True)
