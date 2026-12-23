# ruff: noqa: TC001, TC003
# Keep awaitable protocol and dispatch annotations resolvable at runtime.
"""Defer a single dispatch until awaited and allow options before submission."""

import asyncio
from collections.abc import Generator
from inspect import iscoroutinefunction
from types import MemberDescriptorType
from typing import cast
from orionis.queues.exceptions import QueueConfigurationError, QueueDispatchError
from orionis.queues.functions import validate_name, validate_seconds
from orionis.queues.job import BaseJob
from orionis.queues.types import DispatchCallback, DispatchTiming, TimedDispatchCallback


def _flag(value: object, name: str) -> bool:
    """Require a boolean policy flag.

    Parameters
    ----------
    value : object
        Class or dispatch setting.
    name : str
        Option name for error messages.

    Returns
    -------
    bool
        The validated flag.
    """
    if not isinstance(value, bool):
        message = f"Job {name} must be a boolean."
        raise QueueConfigurationError(message)
    return value


def _unique_id(value: object) -> str | int:
    """Validate an identifier without changing its type or spelling.

    Parameters
    ----------
    value : object
        Explicit identifier or result of a job's ``uniqueId()``.

    Returns
    -------
    str | int
        A nonblank UTF-8 string or an integer.
    """
    if type(value) is int:
        return value
    if type(value) is str and value.strip():
        try:
            value.encode("utf-8")
        except UnicodeEncodeError as exc:
            message = "Job unique_id must be valid UTF-8."
            raise QueueConfigurationError(message) from exc
        return value
    message = "Job unique_id must be a nonblank string or an integer."
    raise QueueConfigurationError(message)


def _class_flag(job: BaseJob, name: str) -> bool:
    """Read class policy while preserving existing jobs with instance fields.

    Parameters
    ----------
    job : orionis.queues.BaseJob
        Job containing application state.
    name : str
        Class option to read.

    Returns
    -------
    bool
        The class flag, ignoring slots and instance data with the same name.
    """
    value = getattr(type(job), name)
    if value is False or isinstance(value, MemberDescriptorType):
        return False
    if name in getattr(job, "__dict__", {}):
        return False
    return _flag(value, name)


def resolve_uniqueness(
    job: BaseJob,
    options: DispatchTiming,
) -> tuple[bool, str | int | None, bool]:
    """Resolve uniqueness for one submission, calling the job only when needed.

    Parameters
    ----------
    job : orionis.queues.BaseJob
        Job supplying policy defaults.
    options : orionis.queues.types.DispatchTiming
        Validated overrides selected by the producer.

    Returns
    -------
    tuple
        Whether to deduplicate, the optional key and whether to release at
        the first reservation.
    """
    enabled = options.get("unique")
    if enabled is False:
        return False, None, False
    until = options.get("unique_until_processing")
    if until is None:
        until = _class_flag(job, "unique_until_processing")
    if "unique_id" in options:
        return True, options["unique_id"], until
    if not (enabled or until or _class_flag(job, "unique")):
        return False, None, False
    identify = job.uniqueId
    if not callable(identify) or iscoroutinefunction(identify):
        message = "Job uniqueId must be a synchronous method."
        raise QueueConfigurationError(message)
    identifier = identify()
    return True, None if identifier is None else _unique_id(identifier), until


class PendingDispatch:
    """Defer a single dispatch until awaited and allow options before submission."""

    __slots__ = (
        "_completion",
        "_connection",
        "_delay",
        "_job",
        "_options",
        "_queue",
        "_submit",
    )
    """Declare the instance attribute slots reserved by this class."""

    def __init__(
        self,
        submit: DispatchCallback,
        job: BaseJob,
        *,
        unique: bool | None = None,
        unique_id: str | int | None = None,
        unique_until_processing: bool | None = None,
    ) -> None:
        """
        Retain a job and its asynchronous submission callback.

        Parameters
        ----------
        submit : orionis.queues.types.DispatchCallback
            Manager entry point invoked only when awaited. A custom callback
            must accept the policy keywords explicitly set on this operation.
        job : orionis.queues.BaseJob
            Instance whose declared data will be serialized on submission.
        unique : bool | None, optional
            Enable uniqueness or bypass the class policy.
        unique_id : str | int | None, optional
            Explicit logical identifier enabling uniqueness.
        unique_until_processing : bool | None, optional
            Enable uniqueness until the first reservation when true.

        Returns
        -------
        None
            Store the job and its uniqueness options until the dispatch is awaited.
        """
        self._submit = submit
        """Manager entry point invoked only when awaited."""
        self._job: BaseJob | None = job
        """Instance whose declared data will be serialized on submission."""
        self._connection: str | None = None
        """Configured connection used to store or dispatch the operation."""
        self._queue: str | None = None
        """Name of the queue receiving or storing the job."""
        self._delay = 0.0
        """Delay value used by ``PendingDispatch``."""
        self._options: DispatchTiming = {}
        """Execution policy overrides owned by this submission."""
        self._completion: asyncio.Future[str] | None = None
        """Completion provider or result associated with the primitive."""
        if unique is not None:
            self._options["unique"] = _flag(unique, "unique")
        if unique_until_processing is not None:
            self._options["unique_until_processing"] = _flag(
                unique_until_processing,
                "unique_until_processing",
            )
        if unique is False and (unique_id is not None or unique_until_processing):
            message = "A disabled unique job cannot set an ID or release mode."
            raise QueueConfigurationError(message)
        if unique_id is not None:
            self._options["unique_id"] = _unique_id(unique_id)

    def unique(
        self,
        identifier: str | int | None = None,
        *,
        enabled: bool = True,
    ) -> PendingDispatch:
        """Keep a single active job through retries and completion.

        Parameters
        ----------
        identifier : str | int | None, optional
            Override the previous identifier or inherit ``job.uniqueId()``.
        enabled : bool, optional
            False clears the identifier and disables uniqueness.

        Returns
        -------
        orionis.queues.PendingDispatch
            This pending operation.
        """
        self._checkMutable()
        _flag(enabled, "unique")
        if not enabled:
            if identifier is not None:
                message = "A disabled unique job cannot set an ID."
                raise QueueConfigurationError(message)
            self._options.pop("unique_id", None)
        elif identifier is not None:
            self._options["unique_id"] = _unique_id(identifier)
        self._options["unique"] = enabled
        self._options["unique_until_processing"] = False
        return self

    def uniqueUntilProcessing(
        self,
        identifier: str | int | None = None,
        *,
        enabled: bool = True,
    ) -> PendingDispatch:
        """Allow another matching job after the first reservation starts.

        Parameters
        ----------
        identifier : str | int | None, optional
            Override the previous identifier or inherit ``job.uniqueId()``.
        enabled : bool, optional
            False clears the identifier and disables uniqueness.

        Returns
        -------
        orionis.queues.PendingDispatch
            This pending operation.
        """
        self.unique(identifier, enabled=enabled)
        self._options["unique_until_processing"] = enabled
        return self

    def onConnection(self, name: str) -> PendingDispatch:
        """
        Select the configured backend before submission.

        Parameters
        ----------
        name : str
            Connection name from queue configuration.

        Returns
        -------
        orionis.queues.PendingDispatch
            This pending operation.
        """
        self._checkMutable()
        self._connection = validate_name(name, "Connection")
        return self

    def onQueue(self, name: str) -> PendingDispatch:
        """
        Select a logical channel before submission.

        Parameters
        ----------
        name : str
            Channel within the selected connection.

        Returns
        -------
        orionis.queues.PendingDispatch
            This pending operation.
        """
        self._checkMutable()
        self._queue = validate_name(name, "Queue")
        return self

    def delay(self, seconds: float) -> PendingDispatch:
        """
        Schedule availability relative to submission time.

        Parameters
        ----------
        seconds : float
            Finite nonnegative delay.

        Returns
        -------
        orionis.queues.PendingDispatch
            This pending operation.
        """
        self._checkMutable()
        self._delay = validate_seconds(seconds, "Dispatch delay")
        return self

    def timeout(self, seconds: float) -> PendingDispatch:
        """
        Limit each execution attempt for this dispatch.

        Parameters
        ----------
        seconds : float
            Positive, finite execution limit below the effective reservation.

        Returns
        -------
        orionis.queues.PendingDispatch
            This pending operation.
        """
        self._checkMutable()
        self._options["timeout"] = validate_seconds(
            seconds,
            "Job timeout",
            positive=True,
        )
        return self

    def retryAfter(self, seconds: float) -> PendingDispatch:
        """
        Set the lifetime of each reservation for this dispatch.

        Parameters
        ----------
        seconds : float
            Positive, finite duration that must exceed the effective timeout.

        Returns
        -------
        orionis.queues.PendingDispatch
            This pending operation.
        """
        self._checkMutable()
        self._options["retry_after"] = validate_seconds(
            seconds,
            "Job retry_after",
            positive=True,
        )
        return self

    def backoff(
        self,
        seconds: float | tuple[float, ...] | list[float],
    ) -> PendingDispatch:
        """
        Set a fixed retry delay or a sequence of delays after failures.

        Parameters
        ----------
        seconds : float | tuple[float, ``...``] | list[float]
            One nonnegative duration or a nonempty schedule. Later failures
            reuse the last delay.

        Returns
        -------
        orionis.queues.PendingDispatch
            This pending operation with an immutable copy of the schedule.
        """
        self._checkMutable()
        delays = seconds if isinstance(seconds, (tuple, list)) else (seconds,)
        if not delays:
            message = "Job backoff must contain at least one delay."
            raise QueueConfigurationError(message)
        self._options["backoff"] = tuple(
            validate_seconds(delay, "Job backoff") for delay in delays
        )
        return self

    def _checkMutable(self) -> None:
        """
        Reject changes after the submission task has started.

        Returns
        -------
        None
            Validate the pending operation's state.
        """
        if self._completion is not None:
            message = "An awaited dispatch cannot be modified."
            raise QueueDispatchError(message)

    async def _run(self) -> str:
        """
        Submit once and share the result with every awaiter.

        Returns
        -------
        str
            Persisted job identifier.
        """
        if self._completion is not None:
            return await asyncio.shield(self._completion)
        job = self._job
        if job is None:
            message = "The dispatch no longer contains a job."
            raise QueueDispatchError(message)
        completion = self._completion = asyncio.get_running_loop().create_future()
        self._job = None
        try:
            # An empty mapping preserves the original four-argument call.
            submit = cast("TimedDispatchCallback", self._submit)
            result = await submit(
                job,
                self._connection,
                self._queue,
                self._delay,
                **self._options,
            )
        except asyncio.CancelledError:
            completion.cancel()
            raise
        except BaseException as error:
            completion.set_exception(error)
            completion.exception()
            raise
        else:
            completion.set_result(result)
            return result

    def __await__(self) -> Generator[object, None, str]:
        """
        Start or join the deferred dispatch when awaited.

        Returns
        -------
        collections.abc.Generator[object, None, str]
            Iterator consumed by Python's await protocol.
        """
        return self._run().__await__()
