"""Define types for queues."""

from collections.abc import Awaitable, Callable
from typing import Protocol, TypedDict, Unpack
from orionis.queues.job import BaseJob


class DispatchTiming(TypedDict, total=False):
    """Carry only the normalized options explicitly set on one dispatch."""

    timeout: float
    """Maximum execution time in seconds for each attempt."""
    retry_after: float
    """Seconds before another worker can reclaim an unacknowledged reservation."""
    backoff: tuple[float, ...]
    """Delays in seconds before retries after failed attempts."""


type DispatchCallback = Callable[
    [BaseJob, str | None, str | None, float],
    Awaitable[str],
]
"""
Accept the original four arguments when no timing overrides are requested.
"""


class TimedDispatchCallback(Protocol):
    """Accept additional timing keywords on a customized submission."""

    def __call__(
        self,
        job: BaseJob,
        connection: str | None,
        queue: str | None,
        delay: float,
        /,
        **timing: Unpack[DispatchTiming],
    ) -> Awaitable[str]:
        """
        Submit one job with its routing and explicit timing options.

        Parameters
        ----------
        job : orionis.queues.BaseJob
            Original job instance.
        connection : str | None
            Selected backend.
        queue : str | None
            Selected channel.
        delay : float
            Seconds before initial availability.
        **timing : orionis.queues.types.DispatchTiming
            Options that take precedence over job defaults.

        Returns
        -------
        collections.abc.Awaitable[str]
            Awaitable that yields the job identifier.
        """
        ...
