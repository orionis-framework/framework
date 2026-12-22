# ruff: noqa: PYI021
# Keep public facade methods documented alongside their static signatures.
"""Declare the typed facade for the scheduler."""

from collections.abc import Callable
from orionis.console.entities.task import ScheduledTaskInfo
from orionis.console.entities.scheduler_event import (
    SchedulerEvent as SchedulerEventEntity,
)
from orionis.console.contracts.schedule import ISchedule
from orionis.console.enums.events import SchedulerEvent
from orionis.console.fluent.contracts.task import ITask
from orionis.container.facades.facade import Facade

class Schedule(Facade):
    """Register tasks and control the scheduler lifecycle."""

    @classmethod
    def getFacadeAccessor(cls) -> type[ISchedule]:
        """Return the container key for the scheduler.

        Returns
        -------
        type[ISchedule]
            The ``ISchedule`` interface registered with the application.
        """

    @classmethod
    async def resolve(cls, *args: object, **kwargs: object) -> ISchedule:
        """Resolve the scheduler from the application container.

        Parameters
        ----------
        *args : object
            Positional arguments passed to the container when resolving the service.
        **kwargs : object
            Named arguments passed to the container when resolving the service.

        Returns
        -------
        ISchedule
            The scheduler bound to the active application.
        """

    @classmethod
    def command(
        cls,
        signature: str,
        args: list[str] | None = None,
        purpose: str | None = None,
    ) -> ITask:
        """Add a command for fluent configuration.

        Parameters
        ----------
        signature : str
            Unique signature of the command to schedule.
        args : list[str] | None, optional
            Arguments for the command. Defaults to None.
        purpose : str | None, optional
            Description of the command's purpose.

        Returns
        -------
        ITask
            Task instance for further configuration.
        """

    @classmethod
    async def info(cls) -> list[ScheduledTaskInfo]:
        """Return information about the loaded tasks.

        Returns
        -------
        list[ScheduledTaskInfo]
            A list of dictionaries, each containing details about a loaded task.
        """

    @classmethod
    async def boot(cls) -> None:
        """Boot the scheduler and register all configured tasks.

        Returns
        -------
        None
            The scheduler initializes the configured tasks.
        """

    @classmethod
    def on(
        cls,
        event: SchedulerEvent,
        listener: Callable[[SchedulerEventEntity], object],
    ) -> ISchedule:
        """Register a listener for a scheduler event.

        Parameters
        ----------
        event : SchedulerEvent
            The scheduler event to listen for.
        listener : Callable[[SchedulerEventEntity], object]
            The callable to invoke when the event occurs.

        Returns
        -------
        ISchedule
            The Schedule instance for method chaining.
        """

    @classmethod
    def state(cls) -> str:
        """Return the current scheduler state.

        Returns
        -------
        str
            The current state of the scheduler, e.g., "RUNNING", "PAUSED", or
            "STOPPED".
        """

    @classmethod
    def isRunning(cls) -> bool:
        """Check whether the scheduler is running.

        Returns
        -------
        bool
            True if the scheduler state is "RUNNING", otherwise False.
        """

    @classmethod
    def isPaused(cls) -> bool:
        """Check whether the scheduler is paused.

        Returns
        -------
        bool
            True if the scheduler state is "PAUSED", otherwise False.
        """

    @classmethod
    def isStopped(cls) -> bool:
        """Check whether the scheduler is stopped.

        Returns
        -------
        bool
            True if the scheduler state is "STOPPED", otherwise False.
        """

    @classmethod
    def pauseTask(cls, signature: str) -> bool:
        """Pause a task by its signature.

        Parameters
        ----------
        signature : str
            Unique identifier of the task to pause.

        Returns
        -------
        bool
            True if the task was successfully paused, otherwise raises an exception.
        """

    @classmethod
    def resumeTask(cls, signature: str) -> bool:
        """Resume a task by its signature.

        Parameters
        ----------
        signature : str
            Unique identifier of the task to resume.

        Returns
        -------
        bool
            True if the task was successfully resumed, otherwise raises an
            exception.
        """

    @classmethod
    def removeTask(cls, signature: str) -> bool:
        """Remove a task by its signature.

        Parameters
        ----------
        signature : str
            Unique identifier of the task to remove.

        Returns
        -------
        bool
            True if the task was successfully removed, otherwise raises an
            exception.
        """

    @classmethod
    def removeAllTasks(cls) -> bool:
        """Remove all tasks from the scheduler.

        Returns
        -------
        bool
            True if all tasks were successfully removed, otherwise raises an
            exception.
        """

    @classmethod
    def pause(cls) -> bool:
        """Pause the scheduler.

        Returns
        -------
        bool
            True if the scheduler was successfully paused.
        """

    @classmethod
    def resume(cls) -> bool:
        """Resume the scheduler.

        Returns
        -------
        bool
            True if the scheduler was successfully resumed.
        """

    @classmethod
    def shutdown(cls, wait: int | None = None) -> None:
        """Shut down the task scheduler.

        Parameters
        ----------
        wait : int | None, optional
            Time in seconds to wait before completing shutdown. Defaults to None.

        Returns
        -------
        None
            The scheduler begins shutdown with the requested wait policy.
        """

    @classmethod
    async def wait(cls) -> None:
        """Wait for the scheduler to stop.

        Returns
        -------
        None
            The coroutine completes after scheduler shutdown.
        """
