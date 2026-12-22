# ruff: noqa: PYI021
# Keep public facade methods documented alongside their static signatures.
"""Declare the typed facade for the queue manager."""

from orionis.container.facades.facade import Facade
from orionis.queues.contracts.driver import IQueueDriver
from orionis.queues.contracts.failed_repository import IFailedJobRepository
from orionis.queues.contracts.manager import IQueueManager
from orionis.queues.contracts.worker import IWorker
from orionis.queues.job import BaseJob
from orionis.queues.pending import PendingDispatch

class Queue(Facade):
    """Dispatch jobs, create workers and recover failed submissions."""

    @classmethod
    def getFacadeAccessor(cls) -> type[IQueueManager]:
        """Return the container key for the queue manager.

        Returns
        -------
        type[IQueueManager]
            The ``IQueueManager`` interface registered with the application.
        """

    @classmethod
    async def resolve(cls, *args: object, **kwargs: object) -> IQueueManager:
        """Resolve the queue manager from the application container.

        Parameters
        ----------
        *args : object
            Positional arguments passed to the container when resolving the service.
        **kwargs : object
            Named arguments passed to the container when resolving the service.

        Returns
        -------
        IQueueManager
            The queue manager bound to the active application.
        """

    @classmethod
    async def boot(cls) -> None:
        """Register jobs from the application's configured jobs path.

        Returns
        -------
        None
            The shared serializer can resolve the discovered job classes.
        """

    @classmethod
    def dispatch(
        cls,
        job: BaseJob,
        *,
        timeout: float | None = None,
        retry_after: float | None = None,
        backoff: float | tuple[float, ...] | list[float] | None = None,
        unique: bool | None = None,
        unique_id: str | int | None = None,
        unique_until_processing: bool | None = None,
    ) -> PendingDispatch:
        """Create one awaitable dispatch with timing and uniqueness overrides.

        Parameters
        ----------
        job : BaseJob
            Application job containing persistent constructor state.
        timeout : float | None, optional
            Positive execution limit in seconds for each attempt of this message.
        retry_after : float | None, optional
            Reservation lifetime in seconds, strictly longer than the timeout.
        backoff : float | tuple[float, ...] | list[float] | None, optional
            Fixed retry delay or sequence of nonnegative delays in seconds. Omitted
            timing options inherit the job and configuration defaults.
        unique : bool | None, optional
            Coalesce active jobs, or explicitly bypass an inherited policy.
        unique_id : str | int | None, optional
            Enable uniqueness for this identifier instead of the job's uniqueId.
        unique_until_processing : bool | None, optional
            Release the claim at the first reservation when true.

        Returns
        -------
        PendingDispatch
            Await to receive the accepted or already active job identifier.
        """

    @classmethod
    async def connection(cls, name: str | None = None) -> IQueueDriver:
        """Resolve one shared lazy driver for the selected named connection.

        Parameters
        ----------
        name : str | None, optional
            Explicit connection or central default.

        Returns
        -------
        IQueueDriver
            Backend shared by its logical channels.
        """

    @classmethod
    async def worker(
        cls,
        connection: str | None = None,
        queues: tuple[str, ...] | None = None,
        concurrency: int | None = None,
    ) -> IWorker:
        """Create an independent persistent worker using validated defaults.

        Parameters
        ----------
        connection : str | None, optional
            Explicit backend or central default.
        queues : tuple[str, ...] | None, optional
            Channels ordered by priority.
        concurrency : int | None, optional
            Simultaneous job executions or configured default.

        Returns
        -------
        IWorker
            Consumer runtime sharing the existing application container.
        """

    @classmethod
    async def failed(cls) -> IFailedJobRepository:
        """Resolve durable failed-job storage only when first requested.

        Returns
        -------
        IFailedJobRepository
            Repository shared by all queue connections.
        """

    @classmethod
    async def migrate(cls) -> None:
        """Create the tables used by database-backed queues and failed jobs.

        Returns
        -------
        None
            Missing queue and failure tables are created with their configured
            names.
        """

    @classmethod
    async def retryFailed(cls, failed_id: str) -> str:
        """Requeue preserved job data with attempts reset by a fresh push.

        Parameters
        ----------
        failed_id : str
            Failure record identifier.

        Returns
        -------
        str
            Restored job identifier.
        """

    @classmethod
    async def close(cls) -> None:
        """Release queue-owned resources without closing shared database services.

        Returns
        -------
        None
            Queue resources close while shared database services remain available.
        """
