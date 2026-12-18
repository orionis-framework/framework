"""Declare serializable job fields and asynchronous service dependencies."""

from typing import ClassVar
from orionis.queues.contracts.job import IJob


class BaseJob(IJob):
    """
    Declare serializable job fields and asynchronous service dependencies.

    Attributes
    ----------
    tries : int | None
        Maximum reservations, or the configured worker default.
    timeout : float | None
        Cooperative execution timeout, or the configured worker default.
    retry_after : float | None
        Reservation lifetime in seconds, or the connection default. Must exceed
        the execution timeout so a worker can finish the attempt safely.
    backoff : tuple[float, ``...``] | None
        Delay after each failed attempt, or the configured worker default.
    unique : bool
        Keep a single active job per connection, queue, class and identifier.
    unique_until_processing : bool
        Enable uniqueness only until the first reservation.
    """

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    tries: ClassVar[int | None] = None
    timeout: ClassVar[float | None] = None
    retry_after: ClassVar[float | None] = None
    backoff: ClassVar[tuple[float, ...] | None] = None
    unique: ClassVar[bool] = False
    unique_until_processing: ClassVar[bool] = False

    def uniqueId(self) -> str | int | None:
        """
        Identify related submissions when uniqueness is enabled.

        Returns
        -------
        str | int | None
            A nonblank string or integer distinguishing a logical job. The
            default groups all instances of this class on the same queue.
        """
        return None

    def retryUntil(self) -> float | None:
        """
        Return an optional absolute retry deadline.

        Returns
        -------
        float | None
            Epoch seconds from DateTime, or no deadline.
        """
        return None
