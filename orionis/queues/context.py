# ruff: noqa: TC001
# Keep context constructor annotations available for runtime inspection.
"""Expose the current reservation and explicit lifecycle operations."""

from collections.abc import Awaitable, Callable
from orionis.queues.contracts.driver import IQueueDriver
from orionis.queues.entities.reserved_job import ReservedJob
from orionis.queues.exceptions import QueueLeaseError
from orionis.queues.functions import validate_seconds

type FailureCallback = Callable[[ReservedJob, Exception], Awaitable[bool]]
"""Type alias for ``Callable[[ReservedJob, Exception], Awaitable[bool]]``."""


class JobContext:
    """Expose the current reservation and explicit lifecycle operations."""

    __slots__ = (
        "_connection",
        "_driver",
        "_fail",
        "_failure",
        "_finished",
        "_reserved",
    )
    """Declare the instance attribute slots reserved by this class."""

    def __init__(
        self,
        driver: IQueueDriver,
        reserved: ReservedJob,
        connection: str,
        fail: FailureCallback,
    ) -> None:
        """
        Bind operational state to one job execution.

        Parameters
        ----------
        driver : orionis.queues.contracts.driver.IQueueDriver
            Driver owning the reservation.
        reserved : orionis.queues.entities.reserved_job.ReservedJob
            Current fenced reservation.
        connection : str
            Logical connection name.
        fail : orionis.queues.context.FailureCallback
            Callback persisting a terminal failure.

        Returns
        -------
        None
            Bind the reservation to its driver, connection, and failure callback.
        """
        self._driver = driver
        """Driver owning the reservation."""
        self._reserved = reserved
        """Current fenced reservation."""
        self._connection = connection
        """Logical connection name."""
        self._fail = fail
        """Callback persisting a terminal failure."""
        self._finished = False
        """Finished flag used by ``JobContext``."""
        self._failure: Exception | None = None
        """Failure retained for propagation or reporting."""

    @property
    def id(self) -> str:
        """
        Return the immutable job identifier.

        Returns
        -------
        str
            Dispatch identifier.
        """
        return self._reserved.id

    @property
    def attempts(self) -> int:
        """
        Return the number of reservations including this execution.

        Returns
        -------
        int
            One-based attempt count.
        """
        return self._reserved.attempts

    @property
    def queue(self) -> str:
        """
        Return the logical queue name.

        Returns
        -------
        str
            Channel containing the job.
        """
        return self._reserved.queue

    @property
    def connection(self) -> str:
        """
        Return the logical backend connection name.

        Returns
        -------
        str
            Configured connection name.
        """
        return self._connection

    @property
    def finished(self) -> bool:
        """
        Report whether an explicit lifecycle operation completed.

        Returns
        -------
        bool
            Whether automatic worker acknowledgement must be skipped.
        """
        return self._finished

    @property
    def failure(self) -> Exception | None:
        """
        Return an explicitly reported terminal exception.

        Returns
        -------
        Exception | None
            Error passed to ``fail``.
        """
        return self._failure

    def _requireActive(self) -> None:
        """
        Reject repeated transitions on a completed context.

        Returns
        -------
        None
            Allow the transition only while the reservation remains unfinished.

        Raises
        ------
        orionis.queues.exceptions.QueueLeaseError
            If a lifecycle operation already completed.
        """
        if self._finished:
            message = "The job context has already completed its reservation."
            raise QueueLeaseError(message)

    async def release(self, delay: float = 0.0) -> None:
        """
        Release the reservation for another attempt.

        Parameters
        ----------
        delay : float, optional
            Nonnegative delay in seconds.

        Returns
        -------
        None
            Mark the context complete once the driver schedules the next attempt.

        Raises
        ------
        orionis.queues.exceptions.QueueConfigurationError
            If the delay is invalid.
        orionis.queues.exceptions.QueueLeaseError
            If the reservation is no longer owned by this execution.
        """
        self._requireActive()
        validate_seconds(delay, "Job release delay")
        if not await self._driver.release(self._reserved, delay):
            message = "The reservation expired before the job was released."
            raise QueueLeaseError(message)
        self._finished = True

    async def delete(self) -> None:
        """
        Acknowledge the job and remove its reservation.

        Returns
        -------
        None
            Mark the context complete after the driver removes the reservation.

        Raises
        ------
        orionis.queues.exceptions.QueueLeaseError
            If the reservation is no longer owned by this execution.
        """
        self._requireActive()
        if not await self._driver.delete(self._reserved):
            message = "The reservation expired before the job was deleted."
            raise QueueLeaseError(message)
        self._finished = True

    async def fail(self, exception: Exception) -> None:
        """
        Persist a terminal error and acknowledge the reservation.

        Parameters
        ----------
        exception : Exception
            Original application exception.

        Returns
        -------
        None
            Retain the recorded exception and mark the context complete.

        Raises
        ------
        orionis.queues.exceptions.QueueLeaseError
            If the reservation is no longer owned by this execution.
        """
        self._requireActive()
        if not await self._fail(self._reserved, exception):
            message = "The reservation expired before the job was failed."
            raise QueueLeaseError(message)
        self._failure = exception
        self._finished = True
