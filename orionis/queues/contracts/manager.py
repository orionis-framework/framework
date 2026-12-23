# ruff: noqa: TC001
# Keep public contract annotations available for runtime inspection.
"""Declare the canonical dispatch and queue administration API."""

from abc import ABC, abstractmethod
from orionis.queues.contracts.driver import IQueueDriver
from orionis.queues.contracts.failed_repository import IFailedJobRepository
from orionis.queues.contracts.worker import IWorker
from orionis.queues.job import BaseJob
from orionis.queues.pending import PendingDispatch


class IQueueManager(ABC):
    """Declare the canonical dispatch and queue administration API."""

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    async def boot(self) -> None:
        """
        Initialize the queue manager before accepting jobs.

        Returns
        -------
        None
            Complete any startup work required by the queue manager.
        """
        return  # NOSONAR

    @abstractmethod
    def dispatch(  # noqa: PLR0913 - explicit per-submission options
        self,
        job: BaseJob,
        *,
        timeout: float | None = None,
        retry_after: float | None = None,
        backoff: float | tuple[float, ...] | list[float] | None = None,
        unique: bool | None = None,
        unique_id: str | int | None = None,
        unique_until_processing: bool | None = None,
    ) -> PendingDispatch:
        """
        Create an awaitable operation without performing I/O.

        Parameters
        ----------
        job : orionis.queues.BaseJob
            Serializable application job.
        timeout : float | None, optional
            Override the execution limit in seconds for this dispatch.
        retry_after : float | None, optional
            Override the reservation lifetime in seconds for this dispatch.
        backoff : float | tuple[float, ``...``] | list[float] | None, optional
            Override the delay after a failure with fixed or successive seconds.
        unique : bool | None, optional
            Require a single active job or disable inherited uniqueness.
        unique_id : str | int | None, optional
            Enable uniqueness with this identifier instead of ``job.uniqueId()``.
        unique_until_processing : bool | None, optional
            Enable uniqueness until the first reservation when true.

        Returns
        -------
        orionis.queues.PendingDispatch
            Deferred operation yielding the new or already active job ID.
        """

    @abstractmethod
    async def connection(self, name: str | None = None) -> IQueueDriver:
        """
        Resolve a configured connection lazily.

        Parameters
        ----------
        name : str | None, optional
            Connection name, or the central default.

        Returns
        -------
        orionis.queues.contracts.driver.IQueueDriver
            Driver shared by logical queues on this connection.
        """

    @abstractmethod
    async def worker(
        self,
        connection: str | None = None,
        queues: tuple[str, ...] | None = None,
        concurrency: int | None = None,
    ) -> IWorker:
        """
        Create a worker using validated central settings.

        Parameters
        ----------
        connection : str | None, optional
            Backend name, or the default.
        queues : tuple[str, ``...``] | None, optional
            Priority-ordered channels, or the connection default.
        concurrency : int | None, optional
            Maximum simultaneous attempts, or the worker default.

        Returns
        -------
        orionis.queues.contracts.worker.IWorker
            Independent worker runtime.
        """

    @abstractmethod
    async def failed(self) -> IFailedJobRepository:
        """
        Resolve the durable failure repository lazily.

        Returns
        -------
        orionis.queues.contracts.failed_repository.IFailedJobRepository
            Central repository shared by connections.
        """

    @abstractmethod
    async def migrate(self) -> None:
        """
        Create missing database queue tables and central failed-job storage.

        Returns
        -------
        None
            Prepare every configured database queue connection and the failure
            repository without modifying existing tables or their data.
        """

    @abstractmethod
    async def retryFailed(self, failed_id: str) -> str:
        """
        Requeue a failed job with a fresh attempt budget.

        Parameters
        ----------
        failed_id : str
            Failure identifier to retry.

        Returns
        -------
        str
            Identifier returned by persistent dispatch.

        Raises
        ------
        orionis.queues.exceptions.QueueRetryError
            If the failure is absent, expired or a different job owns the key.
            A blocked replay keeps its failure record.
        """

    @abstractmethod
    async def close(self) -> None:
        """
        Close queue-owned clients without disposing shared database services.

        Returns
        -------
        None
            Release resources owned by queue drivers.
        """
