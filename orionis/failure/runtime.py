# ruff: noqa: BLE001, PLC0415, PLR0913, S110, SLF001, TC003
# Preserve originals at reporting boundaries; last-resort stderr cannot recurse.
# Helpers share private registries; lazy imports and runtime annotations are required.
"""
Observe failures only inside an activated application runtime.

Core imports use the standard library and failure entities. Cancelled-work
cleanup lazily reuses the shared awaitable utility. Protocols keep ownership of
responses, cancellation and recovery.
"""

# Keyword context fields keep allocations on the error path. Helpers in this
# module cooperate with the private ledger and pending-report registry.

from __future__ import annotations
import asyncio
import contextvars
import sys
from dataclasses import replace
from contextlib import contextmanager
from concurrent.futures import Future as ThreadFuture
from collections.abc import Callable, Generator, Mapping
from functools import partial
from threading import Lock
from typing import Self, cast
from uuid import uuid4
from weakref import ReferenceType, ref
from orionis.failure.entities.context import FailureContext, FailureReceipt
from orionis.failure.entities.handling import FailureHandling

_CONTROL_EXCEPTIONS = (
    asyncio.CancelledError,
    KeyboardInterrupt,
    SystemExit,
    GeneratorExit,
)
"""Control-flow signals excluded from application failure reporting."""

_current: contextvars.ContextVar[_Operation | None] = contextvars.ContextVar(
    "orionis_failure_operation",
    default=None,
)
"""Current operation carrying the application-local incident ledger."""
_reporting: contextvars.ContextVar[FailureRuntime | None] = contextvars.ContextVar(
    "orionis_failure_reporting",
    default=None,
)
"""Runtime executing reporting effects, used to prevent recursive delivery."""


def _emergency(
    exception: BaseException | None,
    context: FailureContext,
    secondary: BaseException | None = None,
) -> None:
    """
    Write fallback diagnostics without exposing exception messages.

    Parameters
    ----------
    exception : BaseException or None
        Failure whose type is reported, or ``None`` for a failed result.
    context : FailureContext
        Incident metadata supplying the event identifier.
    secondary : BaseException or None, optional
        Reporting failure whose type is included in the diagnostic.

    Returns
    -------
    None
        No return value.
    """
    try:
        primary_name = type(exception).__name__ if exception is not None else "result"
        secondary_name = (
            type(secondary).__name__ if secondary is not None else "unavailable"
        )
        # Messages and tracebacks may contain credentials; retain the original
        # object for the caller and avoid exposing it through emergency stderr.
        sys.stderr.write(
            f"Orionis failure {context.event_id}: {primary_name}; "
            f"reporting unavailable ({secondary_name}).\n",
        )
    except Exception:
        pass


async def _cancellation_checkpoint() -> int:
    """
    Deliver pending caller cancellation before entering a protected reporter.

    Returns
    -------
    int
        Cancellation requests already consumed by the caller. A later internal
        ``CancelledError`` must not be mistaken for one of these old requests.

    Raises
    ------
    asyncio.CancelledError
        If a cancellation request is still pending at the checkpoint.
    """
    task = asyncio.current_task()
    if task is not None and task.cancelling():
        await asyncio.sleep(0)
    return task.cancelling() if task is not None else 0


def _find_runtime(app: object | None = None) -> FailureRuntime | None:
    """
    Find an owned runtime without resolving a global facade.

    Parameters
    ----------
    app : object or None, optional
        Application to inspect; use the current operation only when ``None``.

    Returns
    -------
    FailureRuntime or None
        Runtime attached to the application or current operation, regardless of
        activation state, or ``None`` if unavailable.
    """
    if app is not None:
        runtime = getattr(app, "_failure_runtime", None)
        return runtime if isinstance(runtime, FailureRuntime) else None
    current = _current.get()
    return current.runtime if current is not None else None


def get_runtime(app: object | None = None) -> FailureRuntime | None:
    """
    Return the active runtime for an application or current operation.

    Parameters
    ----------
    app : object or None, optional
        Application to inspect; use the current operation only when ``None``.

    Returns
    -------
    FailureRuntime or None
        Resolved runtime if active, otherwise ``None``.
    """
    runtime = _find_runtime(app)
    return runtime if runtime is not None and runtime.active else None


@contextmanager
def _handler_dependencies() -> Generator[None]:
    """
    Detach request and operation scopes while resolving shared handlers.

    Yields
    ------
    None
        Enter a scope-free context and restore the previous contexts on exit.
    """
    from orionis.container.context.scope import (
        reset_scope,
        set_current_scope,
    )

    token = set_current_scope(None)
    failure_token = _current.set(None)
    try:
        yield
    finally:
        _current.reset(failure_token)
        reset_scope(token)


class _Incident:
    """Keep deferred effects and their completion inside an operation ledger."""

    __slots__ = (
        "abandoned",
        "context",
        "exception",
        "handling",
        "ready",
        "receipt",
        "started",
    )
    """Incident fields retained only for the owning operation's lifetime."""

    def __init__(self, exception: BaseException, receipt: FailureReceipt) -> None:
        """
        Initialize an incident with its original exception and delivery status.

        Parameters
        ----------
        exception : BaseException
            Original exception retained for identity-based lookup.
        receipt : FailureReceipt
            Initial delivery status for the incident.

        Returns
        -------
        None
            No return value.
        """
        self.exception = exception
        """Original exception used for incident identity and native traceback."""
        self.receipt = receipt
        """Immutable delivery status shared by duplicate notifications."""
        self.context: FailureContext | None = None
        """Metadata supplied to the hook when delivery starts."""
        self.handling: FailureHandling | None = None
        """Selected deferred effects shared by incident consumers."""
        self.ready: ThreadFuture = ThreadFuture()
        """Thread-safe completion notice without an exception-valued result."""
        self.started = False
        """Whether delivery has started and may already have performed effects."""
        self.abandoned = False
        """Whether delivery was cancelled before starting and can be reclaimed."""

    def abandon(self) -> None:
        """
        Mark unstarted delivery as abandoned and notify waiting owners.

        Returns
        -------
        None
            No return value.
        """
        if not self.started:
            self.abandoned = True
            self.receipt = replace(self.receipt, degraded=True)
            self.finish(None)

    def reclaim(self) -> None:
        """
        Reset an abandoned incident for another delivery attempt.

        Returns
        -------
        None
            No return value.
        """
        self.abandoned = False
        self.receipt = FailureReceipt(event_id=self.receipt.event_id)
        self.ready = ThreadFuture()

    def finish(self, handling: FailureHandling | None) -> None:
        """
        Store the selected handling plan and notify incident waiters.

        Parameters
        ----------
        handling : FailureHandling or None
            Deferred handling plan, or ``None`` when no plan is available.

        Returns
        -------
        None
            No return value.
        """
        self.handling = handling
        if not self.ready.done():
            self.ready.set_result(None)

    async def wait(self) -> None:
        """
        Await incident completion without cancelling its delivery.

        Use a loop-local notification so cancelling one waiter leaves the shared
        completion signal intact.

        Returns
        -------
        None
            No return value.

        Raises
        ------
        asyncio.CancelledError
            If this waiter is cancelled.
        """
        loop = asyncio.get_running_loop()
        while not self.ready.done():
            notification = loop.create_future()

            def wake(signal: asyncio.Future = notification) -> None:
                """
                Resolve the current waiter's loop-local notification.

                Parameters
                ----------
                signal : asyncio.Future, optional
                    Notification future captured for this wait iteration.

                Returns
                -------
                None
                    No return value.
                """
                if not signal.done():
                    signal.set_result(None)

            def finished(_future: ThreadFuture, callback: object = wake) -> None:
                """
                Enqueue a wake-up callback on the waiter's event loop.

                Parameters
                ----------
                _future : concurrent.futures.Future
                    Completed incident signal; its value is unused.
                callback : object, optional
                    Wake-up callback captured for this wait iteration.

                Returns
                -------
                None
                    No return value.
                """
                try:
                    loop.call_soon_threadsafe(callback)
                except RuntimeError:
                    # A cancelled waiter may already have closed its event loop.
                    return

            self.ready.add_done_callback(finished)
            await notification


class _Operation:
    """Own an error-only ledger for one execution and its nested boundaries."""

    __slots__ = (
        "closed",
        "correlation_id",
        "flow",
        "ledger",
        "name",
        "owns",
        "parent",
        "runtime",
        "token",
    )
    """Bounded operation state with lazy allocation of its incident ledger."""

    def __init__(
        self,
        runtime: FailureRuntime | None,
        flow: str,
        name: str | None,
        correlation_id: str | None,
        *,
        isolated: bool,
        parent: _Operation | None,
    ) -> None:
        """
        Initialize operation metadata and select its ledger owner.

        Parameters
        ----------
        runtime : FailureRuntime or None
            Runtime associated with this execution, if available.
        flow : str
            Execution-flow label.
        name : str or None
            Logical operation name.
        correlation_id : str or None
            Correlation identifier supplied by the execution owner.
        isolated : bool
            Own a separate ledger even when a compatible parent exists.
        parent : _Operation or None
            Enclosing operation; ignore closed parents or a different runtime.

        Returns
        -------
        None
            No return value.
        """
        self.runtime = runtime
        """Application coordinator associated with this execution boundary."""
        self.flow = flow
        """Execution flow used to enrich incident metadata."""
        self.name = name
        """Logical operation name supplied by its owner."""
        self.correlation_id = correlation_id
        """Correlation identifier allocated lazily when an incident occurs."""
        self.parent = (
            parent
            if parent is not None and not parent.closed and parent.runtime is runtime
            else None
        )
        """Live enclosing operation belonging to the same runtime, if any."""
        self.owns = isolated or self.parent is None
        """Whether this boundary owns and releases an independent ledger."""
        self.ledger: dict[int, _Incident] | None = None
        """Incident identity registry, allocated only after a failure."""
        self.token = None
        """Context-variable token restored when this boundary exits."""
        self.closed = False
        """Whether this boundary has released its incident references."""

    def __enter__(self) -> Self:
        """
        Bind this operation to the current context.

        Returns
        -------
        typing.Self
            This operation, with the previous context retained for restoration.
        """
        self.token = _current.set(self)
        return self

    def _owner(self) -> _Operation:
        """
        Return the nearest operation that owns the shared incident ledger.

        Returns
        -------
        _Operation
            This operation or its nearest ledger-owning ancestor.
        """
        current = self
        while not current.owns and current.parent is not None:
            current = current.parent
        return current

    def incident(self, error: BaseException) -> _Incident | None:
        """
        Find the recorded incident for an exception by object identity.

        Parameters
        ----------
        error : BaseException
            Original exception to locate in the owner ledger.

        Returns
        -------
        _Incident or None
            Matching incident from a live owner ledger, or ``None`` if absent.
        """
        if self.closed:
            return None
        owner = self._owner()
        ledger = owner.ledger if not owner.closed else None
        if ledger is None:
            return None
        found = ledger.get(id(error))
        return found if found is not None and found.exception is error else None

    def lookup(self, error: BaseException) -> FailureReceipt | None:
        """
        Find a receipt for an exception or an entirely observed group.

        Parameters
        ----------
        error : BaseException
            Exception or exception group whose observation status is needed.

        Returns
        -------
        FailureReceipt or None
            Direct receipt, or the first child receipt when every group member
            has been observed; ``None`` otherwise.
        """
        pending = [error]
        first_receipt = None
        while pending:
            candidate = pending.pop()
            found = self.incident(candidate)
            if found is not None:
                if first_receipt is None:
                    first_receipt = found.receipt
            elif isinstance(candidate, BaseExceptionGroup):
                pending.extend(reversed(candidate.exceptions))
            else:
                return None
        return first_receipt

    def adopt(self, incident: _Incident) -> None:
        """
        Add an incident to the live ledger owner.

        Parameters
        ----------
        incident : _Incident
            Delivery record to retain by original exception identity.

        Returns
        -------
        None
            No return value.
        """
        if self.closed:
            return
        owner = self._owner()
        if owner.closed:
            return
        if owner.ledger is None:
            owner.ledger = {}
        owner.ledger[id(incident.exception)] = incident

    def _propagate(self, error: BaseException) -> None:
        """
        Transfer escaping incidents to the parent operation.

        Parameters
        ----------
        error : BaseException
            Exception or exception group leaving the owned operation.

        Returns
        -------
        None
            No return value.
        """
        if self.parent is None or not self.ledger:
            return
        pending = [error]
        while pending:
            candidate = pending.pop()
            if isinstance(candidate, BaseExceptionGroup):
                pending.extend(candidate.exceptions)
            found = self.ledger.get(id(candidate))
            if found is not None and found.exception is candidate:
                self.parent.adopt(found)

    def __exit__(
        self,
        exc_type: object,
        error: BaseException | None,
        traceback: object,
    ) -> None:
        """
        Restore the parent context and release this operation's ledger.

        Parameters
        ----------
        exc_type : object
            Exception type supplied by the context manager protocol; unused.
        error : BaseException or None
            Exception leaving the block, if any.
        traceback : object
            Traceback supplied by the context manager protocol; unused.

        Returns
        -------
        None
            No return value.
        """
        # Explicitly transfer incident identity when a nested operation raises
        # back to its parent; independent attempts keep independent ledgers.
        if error is not None and self.owns:
            self._propagate(error)
        if self.token is not None:
            _current.reset(self.token)
        self.closed = True
        if self.owns and self.ledger is not None:
            self.ledger.clear()


class _InactiveOperation:
    """Avoid allocating a context when application observation is inactive."""

    __slots__ = ()
    """The shared inactive sentinel stores no per-operation state."""
    closed = True
    """Inactive boundaries never expose a live operation."""
    ledger = None
    """Inactive boundaries never allocate an incident ledger."""
    runtime = None
    """Inactive boundaries have no application coordinator."""

    def __enter__(self) -> Self:
        """
        Enter the shared no-op operation context.

        Returns
        -------
        typing.Self
            This inactive singleton without allocating execution state.
        """
        return self

    def __exit__(self, *_args: object) -> bool:
        """
        Leave the inactive context without suppressing exceptions.

        Parameters
        ----------
        *_args : object
            Unused exception details supplied by the context manager protocol.

        Returns
        -------
        bool
            False, preserving observation state and exception propagation.
        """
        return False


_inactive_operation = _InactiveOperation()
"""Shared no-op boundary used when observation is inactive."""


class _BorrowedOperation:
    """Reuse identical nested metadata without replacing or closing its owner."""

    __slots__ = ()
    """Borrowed boundaries retain no state beyond the current context."""

    def __enter__(self) -> _Operation:
        """
        Return the operation already bound to the current context.

        Returns
        -------
        _Operation
            Existing operation reused without taking ownership of its lifetime.
        """
        return _current.get()

    def __exit__(self, *_args: object) -> bool:
        """
        Leave the borrowed context without closing its owner.

        Parameters
        ----------
        *_args : object
            Unused exception details supplied by the context manager protocol.

        Returns
        -------
        bool
            False, preserving the owning operation and exception propagation.
        """
        return False


_borrowed_operation = _BorrowedOperation()
"""Shared context manager for an identical nested operation."""


def operation(
    app: object | None = None,
    *,
    runtime: FailureRuntime | None = None,
    flow: str = "runtime",
    operation: str | None = None,
    correlation_id: str | None = None,
    isolated: bool = False,
) -> _Operation | _InactiveOperation | _BorrowedOperation:
    """
    Bind or reuse an execution context for failure observation.

    Allocate a ledger only when an incident is observed. Never capture or
    suppress exceptions; callers must report before consuming a failure.

    Parameters
    ----------
    app : object or None, optional
        Application owning the runtime; use the current operation when omitted.
    runtime : FailureRuntime or None, optional
        Explicit runtime taking precedence over application-based resolution.
    flow : str, optional
        Execution-flow label. Defaults to ``"runtime"``.
    operation : str or None, optional
        Logical operation name, if known.
    correlation_id : str or None, optional
        Correlation identifier shared by related incidents, if supplied.
    isolated : bool, default False
        Own a separate incident ledger instead of sharing the parent ledger.

    Returns
    -------
    _Operation or _InactiveOperation or _BorrowedOperation
        Owned or borrowed context manager, or a no-op context if observation
        is inactive.
    """
    if isinstance(runtime, FailureRuntime):
        runtime = runtime if runtime.active else None
    else:
        runtime = get_runtime(app)
    current = _current.get()
    if runtime is None and (current is None or current.runtime is None):
        return _inactive_operation
    if (
        not isolated
        and current is not None
        and not current.closed
        and current.runtime is runtime
        and current.flow == flow
        and current.name == operation
        and current.correlation_id == correlation_id
    ):
        return _borrowed_operation
    return _Operation(
        runtime,
        flow,
        operation,
        correlation_id,
        isolated=isolated,
        parent=current,
    )


def current_operation() -> _Operation | None:
    """
    Return the live operation bound to the current context.

    Returns
    -------
    _Operation or None
        Current operation, or ``None`` when no live operation is bound.
    """
    current = _current.get()
    return current if current is not None and not current.closed else None


def _runtime_operation(runtime: FailureRuntime) -> _Operation | None:
    """
    Return the live operation only when it belongs to the supplied runtime.

    Parameters
    ----------
    runtime : FailureRuntime
        Runtime whose current operation is required.

    Returns
    -------
    _Operation or None
        Live operation associated with this runtime, or ``None``.
    """
    current = current_operation()
    return current if current is not None and current.runtime is runtime else None


def _previous_receipt(
    exception: BaseException,
    current: _Operation | None,
    incident: _Incident | None,
) -> FailureReceipt | None:
    """
    Reuse a direct incident receipt or an already observed group's receipt.

    Parameters
    ----------
    exception : BaseException
        Exception or exception group to look up.
    current : _Operation or None
        Operation supplying the ledger when no direct incident is available.
    incident : _Incident or None
        Previously located incident, if any.

    Returns
    -------
    FailureReceipt or None
        Existing incident or ledger receipt, or ``None`` when neither is available.
    """
    if incident is not None:
        return incident.receipt
    return current.lookup(exception) if current is not None else None


def _parent_context(
    exception: BaseException,
    context: FailureContext,
    current: _Operation | None,
) -> FailureContext:
    """
    Link a secondary failure to an already observed cause.

    Parameters
    ----------
    exception : BaseException
        Failure whose explicit cause or implicit context may have been observed.
    context : FailureContext
        Metadata to enrich when no parent event is already set.
    current : _Operation or None
        Operation used to look up the causal failure.

    Returns
    -------
    FailureContext
        Context with the cause's event identifier, or the original context when
        no link can be added.
    """
    if current is None or context.parent_event_id is not None:
        return context
    cause = exception.__cause__
    if cause is None:
        cause = exception.__context__
    parent = current.lookup(cause) if cause is not None else None
    if parent is not None:
        return cast("FailureContext", replace(context, parent_event_id=parent.event_id))
    return context


def handoff(
    exception: BaseException,
    *,
    target: _Operation | None,
    receipt: FailureReceipt | None = None,
) -> bool:
    """
    Transfer an observed incident to its awaiting operation owner.

    Reuse incident identity instead of mutating the exception.

    Parameters
    ----------
    exception : BaseException
        Original exception whose delivery record is being transferred.
    target : _Operation or None
        Destination operation; reject unavailable or closed targets.
    receipt : FailureReceipt or None, optional
        Known receipt; otherwise look up the receipt in the current operation.

    Returns
    -------
    bool
        ``True`` when a receipt can be handed to the live, compatible target,
        otherwise ``False``.
    """
    if target is None or target.closed:
        return False
    source = current_operation()
    if source is not None and source.runtime is not target.runtime:
        return False
    if receipt is None and source is not None:
        receipt = source.lookup(exception)
    if receipt is None:
        return False
    incident = source.incident(exception) if source is not None else None
    if incident is not None:
        target.adopt(incident)
    else:
        incident = _Incident(exception, receipt)
        incident.started = True
        incident.finish(None)
        target.adopt(incident)
    return True


class FailureRuntime:
    """Own one application's handler, active lifetimes and pending reports."""

    def __init__(
        self,
        app: object,
        handler: object | None = None,
        *,
        timeout: float = 5.0,
    ) -> None:
        """
        Initialize runtime ownership, reporting state, and task registries.

        Parameters
        ----------
        app : object
            Application providing handler resolution, construction, and invocation.
        handler : object or None, optional
            Pre-resolved failure handler; resolve lazily when omitted.
        timeout : float, optional
            Maximum seconds allowed for each handler or logging action. Defaults
            to ``5.0``.

        Returns
        -------
        None
            No return value.
        """
        self.app = app
        """Application providing dependency resolution and hook invocation."""
        self.handler = handler
        """Prepared shared application handler, resolved lazily when absent."""
        self.timeout = timeout
        """Cooperative timeout in seconds for a reporting operation."""
        self._owners: set[object] = set()
        """Active owners retaining the runtime's shared resources."""
        self._closing_owners: set[object] = set()
        """Owners retaining observation while final resource closure completes."""
        self._loop: asyncio.AbstractEventLoop | None = None
        """Serving loop used to schedule notification from native threads."""
        self._pending: set[asyncio.Future] = set()
        """Loop-local reports and abandoned futures retained through cleanup."""
        self._tasks: set[asyncio.Task] = set()
        """Supervised application tasks cancelled and drained at final shutdown."""
        self._shutting_down = False
        """Reject new work until a valid activation reopens task admission."""
        self._shutdown_pending: asyncio.Task[None] | None = None
        """Shared shutdown coordinator retained only while cleanup is pending."""
        self._thread_pending: set[ThreadFuture] = set()
        """Submissions retained until ownership transfers to a loop-side task."""
        self._pending_lock = Lock()
        """Serialize incident reservation and pending cross-thread registries."""
        self._prepare_lock = asyncio.Lock()
        """Serialize preparation of the shared application handler."""
        self.lifecycle_lock = asyncio.Lock()
        """Coordinate runtime activation with final shared-resource closure."""
        self._reporting_enabled = True
        """Whether ordinary logging resources remain safe to use."""
        self._fallback_handler = None
        """Scope-free native policy selected after custom handling fails."""

    @property
    def active(self) -> bool:
        """
        Check whether active or closing owners keep observation enabled.

        Returns
        -------
        bool
            ``True`` if either ownership set is nonempty, otherwise ``False``.
        """
        return bool(self._owners or self._closing_owners)

    @property
    def ownerCount(self) -> int:
        """
        Return the number of owners still holding resource ownership.

        Returns
        -------
        int
            Count of active owners, excluding owners already moved into closing.
        """
        return len(self._owners)

    def hasOwner(self, owner: object) -> bool:
        """
        Check whether an owner is active or still completing shutdown.

        Parameters
        ----------
        owner : object
            Hashable lifecycle token to locate in the ownership sets.

        Returns
        -------
        bool
            ``True`` if the owner appears in either ownership set, otherwise
            ``False``.
        """
        return owner in self._owners or owner in self._closing_owners

    async def prepare(self) -> None:
        """
        Resolve the application handler once outside operational scopes.

        Returns
        -------
        None
            No return value.
        """
        if self.handler is not None:
            return
        async with self._prepare_lock:
            if self.handler is not None:
                return
            with _handler_dependencies():
                self.handler = await self.app.getExceptionHandler()

    def activate(self, owner: object) -> None:
        """
        Register a started owner and record the current event loop.

        Parameters
        ----------
        owner : object
            Hashable lifecycle token whose startup completed.

        Returns
        -------
        None
            No return value.

        Raises
        ------
        RuntimeError
            If no event loop is running or earlier shutdown is still pending.
        """
        pending = self._shutdown_pending
        if pending is not None and not pending.done():
            message = "Cannot activate a runtime while shutdown is pending."
            raise RuntimeError(message)
        loop = asyncio.get_running_loop()
        if owner not in self._owners:
            self._reporting_enabled = True
        self._loop = loop
        self._shutting_down = False
        self._owners.add(owner)

    async def start(self, owner: object) -> None:
        """
        Activate an owner after earlier lifecycle transitions complete.

        Parameters
        ----------
        owner : object
            Hashable token for the successfully started lifecycle.

        Returns
        -------
        None
            No return value.

        Raises
        ------
        RuntimeError
            If cleanup or its reporter attempts to await its own restart.
        """
        while True:
            pending = self._shutdown_pending
            if pending is not None and not pending.done():
                current = asyncio.current_task()
                if (
                    current in self._tasks
                    or current in self._pending
                    or _reporting.get() is self
                ):
                    message = "Runtime cleanup cannot restart its own runtime."
                    raise RuntimeError(message)
                await asyncio.shield(pending)
            async with self.lifecycle_lock:
                pending = self._shutdown_pending
                if pending is None or pending.done():
                    self.activate(owner)
                    return

    def deactivate(self, owner: object) -> None:
        """
        Release active and closing ownership for a lifecycle token.

        Parameters
        ----------
        owner : object
            Hashable lifecycle token whose work and reporting have drained.

        Returns
        -------
        None
            No return value.
        """
        self._owners.discard(owner)
        self._closing_owners.discard(owner)

    def beginClosing(self, owner: object) -> None:
        """
        Move an owner into closing while retaining cleanup observation.

        Call while holding ``lifecycle_lock``; drain reports before deactivation.

        Parameters
        ----------
        owner : object
            Hashable lifecycle token retiring its resource ownership.

        Returns
        -------
        None
            No return value.
        """
        if owner in self._owners:
            self._owners.remove(owner)
            self._closing_owners.add(owner)

    def stopReporting(self) -> None:
        """
        Disable logging effects while retaining owner-based observation.

        Returns
        -------
        None
            No return value.
        """
        self._reporting_enabled = False

    async def _invoke(self, method: str, **kwargs: object) -> object:
        """
        Invoke an application handler method within the reporting timeout.

        Parameters
        ----------
        method : str
            Name of the configured failure-handler method to invoke.
        **kwargs : object
            Keyword arguments passed through application dependency injection.

        Returns
        -------
        object
            Value returned by the selected handler method.

        Raises
        ------
        TimeoutError
            If handler preparation or invocation exceeds the configured timeout.
        """
        async with asyncio.timeout(self.timeout):
            if self.handler is None:
                await self.prepare()
            return await self.app.call(self.handler, method, **kwargs)

    async def _attempt(
        self,
        method: str,
        original: BaseException | None,
        incident: FailureContext,
        **kwargs: object,
    ) -> tuple[bool, FailureHandling | None]:
        """
        Select and validate deferred effects through an application hook.

        Parameters
        ----------
        method : str
            Application failure-handler method to invoke.
        original : BaseException or None
            Original exception for fallback diagnostics, or ``None`` for a result.
        incident : FailureContext
            Incident metadata used if application policy fails.
        **kwargs : object
            Keyword arguments forwarded to the application hook.

        Returns
        -------
        tuple[bool, FailureHandling | None]
            Whether policy completed with a valid return value, plus its plan.
            Return ``(False, None)`` after recoverable hook failures.

        Raises
        ------
        BaseException
            If caller cancellation or another control-flow exception must propagate.
        """
        cancellations = await _cancellation_checkpoint()
        try:
            handling = await self._invoke(method, **kwargs)
            if handling is not None and not isinstance(handling, FailureHandling):
                message = "Failure handlers must return FailureHandling or None."
                raise TypeError(message)
        except BaseException as secondary:
            if isinstance(secondary, asyncio.CancelledError):
                task = asyncio.current_task()
                if task is not None and task.cancelling() > cancellations:
                    raise
            elif not isinstance(secondary, Exception):
                raise
            _emergency(original, incident, secondary)
            return False, None
        return True, handling

    async def _defaultHandling(
        self,
        exception: BaseException,
        context: FailureContext,
    ) -> FailureHandling | None:
        """
        Select native failure effects after application policy fails.

        Parameters
        ----------
        exception : BaseException
            Original failure to pass to the native exception handler.
        context : FailureContext
            Incident metadata controlling the fallback policy.

        Returns
        -------
        FailureHandling or None
            Native handling plan, or ``None`` when no plan can be selected.

        Raises
        ------
        BaseException
            If caller cancellation or another control-flow exception must propagate.
        """
        from orionis.failure.base.handler import BaseExceptionHandler

        cancellations = await _cancellation_checkpoint()
        try:
            async with asyncio.timeout(self.timeout):
                handler = self.handler
                if not isinstance(handler, BaseExceptionHandler):
                    if self._fallback_handler is None:
                        with _handler_dependencies():
                            self._fallback_handler = await self.app.build(
                                BaseExceptionHandler,
                            )
                    handler = self._fallback_handler
                return await BaseExceptionHandler.handleFailure(
                    handler,
                    exception,
                    context,
                )
        except BaseException as secondary:
            if isinstance(secondary, asyncio.CancelledError):
                task = asyncio.current_task()
                if task is not None and task.cancelling() > cancellations:
                    raise
            elif not isinstance(secondary, Exception):
                raise
            _emergency(exception, context, secondary)
            return None

    def _correlate(self, context: FailureContext) -> FailureContext:
        """
        Assign operation correlation lazily when recording a failure.

        Parameters
        ----------
        context : FailureContext
            Metadata to correlate with the current operation for this runtime.

        Returns
        -------
        FailureContext
            Context carrying an existing or newly allocated correlation identifier,
            or the original context when correlation is already set or unavailable.
        """
        current = current_operation()
        if (
            context.correlation_id is None
            and current is not None
            and current.runtime is self
        ):
            owner = current._owner()
            if owner.correlation_id is None:
                owner.correlation_id = uuid4().hex
            return cast(
                "FailureContext",
                replace(
                    context,
                    correlation_id=current.correlation_id or owner.correlation_id,
                ),
            )
        return context

    def _begin(
        self,
        exception: BaseException,
        *,
        context: FailureContext,
        claimed: _Incident | None = None,
    ) -> tuple[FailureContext, FailureReceipt, _Incident | None]:
        """
        Claim or reuse an incident before handler execution can suspend.

        Parameters
        ----------
        exception : BaseException
            Original exception whose incident identity is being claimed.
        context : FailureContext
            Metadata supplied for the observation attempt.
        claimed : _Incident or None, optional
            Callback incident already claimed before asynchronous delivery.

        Returns
        -------
        tuple[FailureContext, FailureReceipt, _Incident | None]
            Resolved context, delivery receipt, and incident. A duplicate receipt
            signals that the caller must not deliver the failure again.
        """
        with self._pending_lock:
            current = _runtime_operation(self)
            incident = claimed or (
                current.incident(exception) if current is not None else None
            )
            if incident is not None and incident.abandoned:
                if claimed is not None:
                    return context, replace(incident.receipt, duplicate=True), incident
                context = incident.context or context
                incident.reclaim()
                context = replace(context, event_id=incident.receipt.event_id)
            previous = _previous_receipt(exception, current, incident)
            if previous is not None and (
                previous.event_id != context.event_id
                or (incident is not None and incident.started)
            ):
                return context, replace(previous, duplicate=True), incident
            return self._recordIncident(exception, context, current, incident)

    def _recordIncident(
        self,
        exception: BaseException,
        context: FailureContext,
        current: _Operation | None,
        incident: _Incident | None,
    ) -> tuple[FailureContext, FailureReceipt, _Incident]:
        """
        Record a new or reclaimed incident before invoking a handler.

        Parameters
        ----------
        exception : BaseException
            Original exception to retain in the incident.
        context : FailureContext
            Metadata to enrich with event, correlation, and parent identifiers.
        current : _Operation or None
            Current operation that can retain the incident.
        incident : _Incident or None
            Reclaimed incident, or ``None`` to create one.

        Returns
        -------
        tuple[FailureContext, FailureReceipt, _Incident]
            Enriched context, fresh receipt, and incident marked as started.
        """
        if not self._reporting_enabled and context.reporting_allowed:
            context = replace(context, reporting_allowed=False)
        if context.event_id is None:
            context = replace(context, event_id=uuid4().hex)
        context = self._correlate(context)
        context = _parent_context(exception, context, current)
        receipt = FailureReceipt(event_id=context.event_id)
        # Claim before awaiting: sibling callbacks for the same operation must
        # not enter the reporter twice. The ledger is scoped, never global.
        if incident is None:
            incident = _Incident(exception, receipt)
            if current is not None:
                current.adopt(incident)
        incident.receipt = receipt
        incident.started = True
        incident.context = context
        return context, receipt, incident

    async def _completeHandling(
        self,
        handling: FailureHandling | None,
        exception: BaseException | None,
        context: FailureContext,
    ) -> tuple[bool, bool]:
        """
        Complete selected logging effects without requesting presentation.

        Parameters
        ----------
        handling : FailureHandling or None
            Deferred plan to complete, or ``None`` for observation without effects.
        exception : BaseException or None
            Original failure, or ``None`` for a failed result.
        context : FailureContext
            Metadata controlling whether reporting is allowed or expected.

        Returns
        -------
        tuple[bool, bool]
            Reported and degraded status flags, respectively.

        Raises
        ------
        BaseException
            If caller cancellation or another control-flow exception must propagate.
        """
        if not self._reporting_enabled or not context.reporting_allowed:
            if not context.expected:
                _emergency(exception, context)
            return False, True
        if handling is None:
            return False, False
        cancellations = await _cancellation_checkpoint()
        try:
            async with asyncio.timeout(self.timeout):
                await handling.complete()
        except BaseException as secondary:
            if isinstance(secondary, asyncio.CancelledError):
                task = asyncio.current_task()
                if task is not None and task.cancelling() > cancellations:
                    raise
            elif not isinstance(secondary, Exception):
                raise
            handling.degraded = True
            _emergency(exception, context, secondary)
        return handling.reported, handling.degraded

    async def capture(
        self,
        exception: BaseException,
        *,
        context: FailureContext,
        _incident: _Incident | None = None,
    ) -> FailureReceipt | None:
        """
        Observe an original exception once per operation.

        Leave presentation to the execution owner and ignore cancellation or
        process-control exceptions.

        Parameters
        ----------
        exception : BaseException
            Original exception instance to observe.
        context : FailureContext
            Execution metadata for the incident.
        _incident : _Incident or None, optional
            Incident claimed by a callback before asynchronous delivery.

        Returns
        -------
        FailureReceipt or None
            Delivery receipt, including duplicate status, or ``None`` when inactive
            or when the exception represents cancellation or process control.

        Raises
        ------
        BaseException
            If delivery is interrupted by caller cancellation or a control-flow
            failure in the reporting path.
        """
        if not self.active:
            if _incident is not None:
                _incident.abandon()
            return None
        if isinstance(exception, _CONTROL_EXCEPTIONS):
            if _incident is not None:
                _incident.abandon()
            return None
        context, receipt, incident = self._begin(
            exception,
            context=context,
            claimed=_incident,
        )
        if receipt.duplicate:
            return receipt
        handling = None
        try:
            receipt, handling = await self.dispatchFailure(exception, context=context)
        except BaseException:
            receipt = replace(receipt, degraded=True)
            raise
        finally:
            incident.receipt = receipt
            incident.finish(handling)
        return receipt

    async def dispatchFailure(
        self,
        exception: BaseException,
        *,
        context: FailureContext,
    ) -> tuple[FailureReceipt, FailureHandling | None]:
        """
        Select and complete failure effects without requesting presentation.

        Allow explicitly invoked standalone handling without activating the
        runtime; normal framework observation enters through ``capture``.
        Control-flow signals return an undelivered receipt and no plan without
        invoking application policy; exception groups remain intact.

        Parameters
        ----------
        exception : BaseException
            Original exception supplied to application policy.
        context : FailureContext
            Incident metadata, with an event identifier allocated if needed.

        Returns
        -------
        tuple[FailureReceipt, FailureHandling | None]
            Delivery and logging status, followed by the selected plan, if any.

        Raises
        ------
        BaseException
            If cancellation or a control-flow error escapes application policy.
        """
        if context.event_id is None:
            context = replace(context, event_id=uuid4().hex)
        receipt = FailureReceipt(event_id=context.event_id)
        if isinstance(exception, _CONTROL_EXCEPTIONS):
            return receipt, None
        reporter = _reporting.get()
        if reporter is not None and reporter.app is self.app:
            _emergency(exception, context)
            return replace(receipt, degraded=True), None
        token = _reporting.set(self)
        degraded = False
        reported = False
        delivered = False
        handling = None
        try:
            delivered, handling = await self._attempt(
                "handleFailure",
                exception,
                context,
                exception=exception,
                context=context,
            )
            if not delivered:
                degraded = True
                handling = await self._defaultHandling(exception, context)
            reported, effects_failed = await self._completeHandling(
                handling,
                exception,
                context,
            )
            degraded = degraded or effects_failed
        except Exception as secondary:
            degraded = True
            _emergency(exception, context, secondary)
        finally:
            _reporting.reset(token)
        return replace(
            receipt,
            delivered=delivered,
            reported=reported,
            degraded=degraded,
        ), handling

    async def handlingFor(
        self,
        exception: BaseException,
        *,
        context: FailureContext,
    ) -> FailureHandling | None:
        """
        Return the selected plan without observing the exception twice.

        Wait for in-flight delivery and retry claims abandoned before execution.

        Parameters
        ----------
        exception : BaseException
            Original exception whose deferred handling is required.
        context : FailureContext
            Metadata for observation or native fallback selection.

        Returns
        -------
        FailureHandling or None
            Shared plan, or ``None`` when observation is inactive, reporting is
            recursive, or no plan is selected.
        """
        if not self.active or _reporting.get() is self:
            return None
        with operation(runtime=self, flow=context.flow):
            while True:
                receipt = await self.capture(exception, context=context)
                if receipt is None:
                    return None
                current = current_operation()
                incident = current.incident(exception) if current is not None else None
                if incident is None:
                    break
                await incident.wait()
                if incident.abandoned:
                    continue
                if incident.context is None:
                    break
                return incident.handling
            return await self._fallbackPresentation(
                exception,
                context,
                receipt,
                current,
                incident,
            )

    async def _fallbackPresentation(
        self,
        exception: BaseException,
        context: FailureContext,
        receipt: FailureReceipt,
        current: _Operation | None,
        incident: _Incident | None,
    ) -> FailureHandling | None:
        """
        Share native presentation planning for an incident without a plan.

        Parameters
        ----------
        exception : BaseException
            Previously observed exception requiring presentation policy.
        context : FailureContext
            Metadata passed to fallback policy with reporting disabled.
        receipt : FailureReceipt
            Existing delivery status used for the fallback claim.
        current : _Operation or None
            Operation that can retain the fallback incident.
        incident : _Incident or None
            Existing incident, or ``None`` to create a shared fallback claim.

        Returns
        -------
        FailureHandling or None
            Native handling plan, or ``None`` when fallback selection yields no plan.
        """
        if incident is None:
            incident = _Incident(exception, receipt)
            if current is not None:
                current.adopt(incident)
        else:
            incident.ready = ThreadFuture()
        incident.started = True
        incident.context = context
        handling = None
        token = _reporting.set(self)
        try:
            handling = await self._defaultHandling(
                exception,
                cast("FailureContext", replace(context, reporting_allowed=False)),
            )
        finally:
            _reporting.reset(token)
            incident.finish(handling)
        return handling

    async def captureResult(
        self,
        value: object,
        *,
        context: FailureContext,
    ) -> FailureReceipt | None:
        """
        Observe a declared failed result without constructing an exception.

        Parameters
        ----------
        value : object
            Original result classified as a failure by its execution owner.
        context : FailureContext
            Execution metadata for the failed result.

        Returns
        -------
        FailureReceipt or None
            Delivery and reporting status, or ``None`` when the runtime is inactive.

        Raises
        ------
        BaseException
            If cancellation or a control-flow error escapes application policy.
        """
        if not self.active:
            return None
        if context.event_id is None:
            context = replace(context, event_id=uuid4().hex)
        if not self._reporting_enabled and context.reporting_allowed:
            context = replace(context, reporting_allowed=False)
        context = self._correlate(context)
        receipt = FailureReceipt(event_id=context.event_id)
        if _reporting.get() is self:
            _emergency(None, context)
            return cast("FailureReceipt", replace(receipt, degraded=True))
        token = _reporting.set(self)
        try:
            delivered, handling = await self._attempt(
                "handleResult",
                None,
                context,
                value=value,
                context=context,
            )
            reported, degraded = await self._completeHandling(handling, None, context)
            return cast(
                "FailureReceipt",
                replace(
                    receipt,
                    delivered=delivered,
                    reported=reported,
                    degraded=not delivered or degraded,
                ),
            )
        except Exception as secondary:
            _emergency(None, context, secondary)
            return cast("FailureReceipt", replace(receipt, degraded=True))
        finally:
            _reporting.reset(token)

    async def presentHandling(
        self,
        handling: FailureHandling,
        exception: BaseException,
        *,
        context: FailureContext,
        request: object | None = None,
    ) -> object:
        """
        Present a selected plan with bounded, nonrecursive failure handling.

        Parameters
        ----------
        handling : FailureHandling
            Shared incident plan whose presentation must never be retried.
        exception : BaseException
            Primary failure to preserve if presentation cannot complete.
        context : FailureContext
            Presentation flow and incident metadata for emergency diagnostics.
        request : object or None, optional
            Live transport state, retained only by the selected plan.

        Returns
        -------
        object
            Selected presentation result, or ``None`` on reporter reentry.

        Raises
        ------
        BaseException
            The primary failure if presentation fails or times out. Genuine
            caller cancellation and process-control signals propagate unchanged.
        """
        reporter = _reporting.get()
        if reporter is not None and reporter.app is self.app:
            return None
        current = _runtime_operation(self)
        incident = current.incident(exception) if current is not None else None
        diagnostic_context = (
            incident.context
            if incident is not None and incident.context is not None
            else context
        )
        cancellations = await _cancellation_checkpoint()
        token = _reporting.set(self)
        try:
            async with asyncio.timeout(self.timeout):
                return await handling.present(flow=context.flow, request=request)
        except BaseException as secondary:
            if isinstance(secondary, asyncio.CancelledError):
                task = asyncio.current_task()
                if task is not None and task.cancelling() > cancellations:
                    raise
            elif not isinstance(secondary, Exception):
                raise
            handling.degraded = True
            if not handling._presentation_diagnosed:
                handling._presentation_diagnosed = True
                _emergency(exception, diagnostic_context, secondary)
        finally:
            _reporting.reset(token)
        # Raise outside the secondary's except block so the primary keeps its
        # existing cause and context, including its original traceback chain.
        raise exception

    async def drain(self) -> None:
        """
        Await owned callback reports until no pending report remains.

        Include reports enqueued during draining. Return immediately from this
        runtime's application reporter or an adopted cleanup task to avoid
        self-deadlock. Yield after joining completed reports so their queued
        ownership callbacks can run.

        Returns
        -------
        None
            No return value.
        """
        # A hook cannot join itself (including its cross-thread submission),
        # or a parent task awaiting that hook. Its external owner does the drain.
        if _reporting.get() is self or asyncio.current_task() in self._pending:
            return
        while True:
            with self._pending_lock:
                thread_pending = tuple(self._thread_pending)
            pending = (
                *tuple(self._pending),
                *(asyncio.wrap_future(future) for future in thread_pending),
            )
            if not pending:
                return
            await asyncio.gather(*pending, return_exceptions=True)
            # On Python 3.14 gather of completed tasks can finish inline. Their
            # queued done callbacks must run before checking ownership again.
            await asyncio.sleep(0)

    def createTask(
        self,
        coroutine: object,
        *,
        name: str | None = None,
    ) -> asyncio.Task:
        """
        Create and supervise application work until shutdown.

        During shutdown, cancel new work before entering its awaitable. Valid
        activation or startup reopens admission after cleanup. If scheduling
        fails, close only the runtime wrapper; the original remains caller-owned.
        Adopted futures on the running loop remain owned until cancellation
        cleanup completes, without cancelling an already unwinding task again.

        Parameters
        ----------
        coroutine : object
            Awaitable application work whose failures must be observed.
        name : str or None, optional
            Task name and operation label for failure observation.

        Returns
        -------
        asyncio.Task
            Supervised task registered for cancellation during runtime shutdown.

        Raises
        ------
        RuntimeError
            If no event loop is running.
        """

        async def run() -> object:
            """
            Await application work inside an isolated background operation.

            Returns
            -------
            object
                Result returned by the supervised awaitable.

            Raises
            ------
            BaseException
                If the work fails or is cancelled, after attempted observation.
            """
            if self._shutting_down:
                raise asyncio.CancelledError
            with operation(
                runtime=self,
                flow="background",
                operation=name,
                isolated=True,
            ):
                try:
                    return await coroutine
                except BaseException as error:
                    await capture(
                        error,
                        runtime=self,
                        flow="background",
                        operation=name,
                    )
                    raise

        supervised = asyncio.isfuture(coroutine) and (
            coroutine in self._tasks or coroutine in self._pending
        )
        wrapper = run()
        try:
            task = asyncio.create_task(wrapper, name=name)
        except BaseException:
            wrapper.close()
            raise
        self._tasks.add(task)

        def observe_cleanup(error: BaseException) -> None:
            """
            Observe an abandoned awaitable's cleanup failure once.

            Parameters
            ----------
            error : BaseException
                Original synchronous or deferred cleanup failure.

            Returns
            -------
            None
                No return value.
            """
            capture_nowait(
                error,
                runtime=self,
                flow="background",
                phase="cancelled_cleanup",
                operation=name,
            )

        def finished(completed: asyncio.Task) -> None:
            """
            Release a completed application task and collect its outcome.

            Parameters
            ----------
            completed : asyncio.Task
                Owned task that finished or was cancelled.

            Returns
            -------
            None
                No return value.
            """
            self._tasks.discard(completed)
            if completed.cancelled():
                # Cancellation before first execution never entered run().
                self._finishCancelledWork(
                    coroutine,
                    supervised=supervised,
                    on_error=observe_cleanup,
                )
            else:
                completed.exception()

        task.add_done_callback(finished)
        return task

    def _finishCancelledWork(
        self,
        awaitable: object,
        *,
        supervised: bool,
        on_error: Callable[[BaseException], object],
    ) -> None:
        """
        Cancel abandoned work and retain local futures until cleanup completes.

        Parameters
        ----------
        awaitable : object
            Application work whose supervising wrapper was cancelled.
        supervised : bool
            Whether this runtime already owned the future at wrapper registration.
        on_error : collections.abc.Callable[[BaseException], object]
            Central observer for original cleanup failures.

        Returns
        -------
        None
            No return value.
        """
        from orionis.support.concurrency import close_abandoned_awaitable

        future = (
            awaitable
            if asyncio.isfuture(awaitable)
            and awaitable.get_loop() is asyncio.get_running_loop()
            else None
        )
        retained = future is not None and future in self._pending
        supervised = future is not None and (
            supervised or future in self._tasks or retained
        )
        cancelling = isinstance(future, asyncio.Task) and future.cancelling() > 0
        if not cancelling and not (supervised and future.done()):
            try:
                close_abandoned_awaitable(awaitable, on_error=on_error)
            except Exception as error:
                on_error(error)
        if future is None or future.done() or retained:
            return
        # Cancellation has already been requested. Draining must not request it
        # again while the adopted task is inside its asynchronous finally block.
        self._tasks.discard(future)
        self._pending.add(future)

        future.add_done_callback(
            partial(
                self._settleCancelledFuture,
                supervised=supervised,
                on_error=on_error,
            ),
        )

    def _settleCancelledFuture(
        self,
        completed: asyncio.Future,
        *,
        supervised: bool,
        on_error: Callable[[BaseException], object],
    ) -> None:
        """
        Release completed cleanup and observe only unsupervised failures.

        Parameters
        ----------
        completed : asyncio.Future
            Adopted local future whose cleanup has reached a terminal state.
        supervised : bool
            Whether another runtime observer already owns this failure.
        on_error : collections.abc.Callable[[BaseException], object]
            Central observer for original cleanup failures.

        Returns
        -------
        None
            No return value.
        """
        self._pending.discard(completed)
        error = None if completed.cancelled() else completed.exception()
        if error is not None and not supervised:
            on_error(error)

    async def shutdown(self, *, exclude: asyncio.Task | None = None) -> None:
        """
        Cancel owned application tasks and drain their failure reports.

        Exclude the current task and return immediately from a reporting callback
        or adopted cleanup task to avoid self-deadlock. Concurrent callers share
        one cleanup task; cancelling a waiter does not cancel that cleanup. Keep
        admission closed until a subsequent valid activation or startup.

        Parameters
        ----------
        exclude : asyncio.Task or None, optional
            Lifecycle owner awaiting this cleanup from another task. Exclude it
            to avoid cancelling and waiting on the task that owns this shutdown.

        Returns
        -------
        None
            No return value.
        """
        if _reporting.get() is self:
            return
        current = asyncio.current_task()
        if current in self._pending:
            return
        pending = self._shutdown_pending
        if pending is not None and not pending.done():
            if current in self._tasks or current is pending:
                return
        else:
            self._shutting_down = True
            excluded = frozenset(
                task for task in (current, exclude) if task is not None
            )
            cleanup = self._drainShutdown(excluded)
            try:
                pending = asyncio.create_task(cleanup)
            except BaseException:
                cleanup.close()
                raise
            self._shutdown_pending = pending
            pending.add_done_callback(self._shutdownFinished)
        await asyncio.shield(pending)

    async def _drainShutdown(self, excluded: frozenset[asyncio.Task]) -> None:
        """
        Settle owned work and reports while admission remains closed.

        Parameters
        ----------
        excluded : frozenset[asyncio.Task]
            Lifecycle owners that are waiting for this coordinator.

        Returns
        -------
        None
            No return value.
        """
        while True:
            tasks = tuple(task for task in self._tasks if task not in excluded)
            if tasks:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
                # Release done callbacks, including cleanup of unstarted children.
                await asyncio.sleep(0)
                continue
            await self.drain()
            if all(task in excluded for task in self._tasks):
                return

    def _shutdownFinished(self, completed: asyncio.Task[None]) -> None:
        """
        Release the coordinator context and retrieve an unclaimed failure.

        Parameters
        ----------
        completed : asyncio.Task[None]
            Shared shutdown coordinator that finished or was cancelled.

        Returns
        -------
        None
            No return value.
        """
        if self._shutdown_pending is completed:
            self._shutdown_pending = None
        if not completed.cancelled():
            error = completed.exception()
            if error is not None:
                capture_nowait(error, runtime=self, flow="lifecycle", phase="cleanup")


async def prepare(app: object) -> FailureRuntime | None:
    """
    Resolve an application's failure runtime without activating observation.

    Parameters
    ----------
    app : object
        Application whose configured exception handler should be prepared.

    Returns
    -------
    FailureRuntime or None
        Prepared runtime, or ``None`` if no runtime exists and the application
        is uncreated or lacks a catch binding.
    """
    runtime = _find_runtime(app)
    if runtime is None:
        if getattr(app, "isCreated", False) is not True:
            return None
        from orionis.failure.contracts.catch import ICatch

        if app.bound(ICatch) is not True:
            return None
        runtime = FailureRuntime(app)
        app._failure_runtime = runtime
    await runtime.prepare()
    return runtime


def _context(
    *,
    runtime: FailureRuntime,
    flow: str,
    phase: str,
    operation: str | None,
    correlation_id: str | None,
    expected: bool,
    metadata: Mapping[str, object] | None,
    parent_event_id: str | None = None,
) -> FailureContext:
    """
    Build failure metadata using compatible operation defaults.

    Parameters
    ----------
    runtime : FailureRuntime
        Runtime whose current operation can supply inherited metadata.
    flow : str
        Flow label; inherit the current flow when set to ``"runtime"``.
    phase : str
        Failure phase to record.
    operation : str or None
        Explicit operation name, or ``None`` to inherit the current name.
    correlation_id : str or None
        Explicit correlation identifier, or ``None`` to inherit one.
    expected : bool
        Whether the execution owner classifies this as an expected failure.
    metadata : collections.abc.Mapping[str, object] or None
        Additional incident metadata to sanitize, or ``None`` for no metadata.
    parent_event_id : str or None, optional
        Explicit causal incident transferred across an asynchronous boundary.

    Returns
    -------
    FailureContext
        Immutable, sanitized context enriched by the current matching operation.
    """
    current = _runtime_operation(runtime)
    if current is not None:
        if flow == "runtime":
            flow = current.flow
        if operation is None:
            operation = current.name
        if correlation_id is None:
            correlation_id = current.correlation_id
    return FailureContext(
        flow=flow,
        phase=phase,
        operation=operation,
        correlation_id=correlation_id,
        parent_event_id=parent_event_id,
        expected=expected,
        metadata=metadata or {},
    )


async def capture(
    exception: BaseException,
    *,
    app: object | None = None,
    runtime: FailureRuntime | None = None,
    flow: str = "runtime",
    phase: str = "execution",
    operation: str | None = None,
    correlation_id: str | None = None,
    parent_event_id: str | None = None,
    expected: bool = False,
    metadata: Mapping[str, object] | None = None,
) -> FailureReceipt | None:
    """
    Observe an exception through an active application runtime.

    Inherit flow, operation name, and correlation from a matching operation when
    their default values are used. Leave presentation and recovery to the caller.

    Parameters
    ----------
    exception : BaseException
        Original exception instance to observe.
    app : object or None, optional
        Application used to locate a runtime when none is supplied.
    runtime : FailureRuntime or None, optional
        Explicit runtime; otherwise resolve one from the application or operation.
    flow : str, optional
        Execution-flow label; inherit the current flow when ``"runtime"``.
    phase : str, optional
        Failure phase. Defaults to ``"execution"``.
    operation : str or None, optional
        Logical operation name; inherit the current name when ``None``.
    correlation_id : str or None, optional
        Correlation identifier; inherit the current value when ``None``.
    parent_event_id : str or None, optional
        Causal incident identifier supplied by an owner transferring cleanup
        across a task boundary without modifying the exception's Python chain.
    expected : bool, default False
        Mark the failure as expected for reporting policy.
    metadata : collections.abc.Mapping[str, object] or None, optional
        Additional incident metadata to copy, bound, and redact.

    Returns
    -------
    FailureReceipt or None
        Delivery status, or ``None`` when no runtime is active or the failure
        represents cancellation or process control.

    Raises
    ------
    BaseException
        If observation is interrupted by cancellation or a reporting-path
        control-flow exception.
    """
    runtime = runtime if isinstance(runtime, FailureRuntime) else get_runtime(app)
    if runtime is None or not runtime.active:
        return None
    return await runtime.capture(
        exception,
        context=_context(
            runtime=runtime,
            flow=flow,
            phase=phase,
            operation=operation,
            correlation_id=correlation_id,
            parent_event_id=parent_event_id,
            expected=expected,
            metadata=metadata,
        ),
    )


async def capture_result(
    value: object,
    *,
    app: object | None = None,
    runtime: FailureRuntime | None = None,
    flow: str = "runtime",
    phase: str = "result",
    operation: str | None = None,
    correlation_id: str | None = None,
    expected: bool = True,
    metadata: Mapping[str, object] | None = None,
) -> FailureReceipt | None:
    """
    Observe a declared failed result through an active runtime.

    Preserve the result without synthesizing an exception or traceback.

    Parameters
    ----------
    value : object
        Original result classified as a failure by its execution owner.
    app : object or None, optional
        Application used to locate a runtime when none is supplied.
    runtime : FailureRuntime or None, optional
        Explicit runtime; otherwise resolve one from the application or operation.
    flow : str, optional
        Execution-flow label; inherit the current flow when ``"runtime"``.
    phase : str, optional
        Failure phase. Defaults to ``"result"``.
    operation : str or None, optional
        Logical operation name; inherit the current name when ``None``.
    correlation_id : str or None, optional
        Correlation identifier; inherit the current value when ``None``.
    expected : bool, default True
        Mark the result as expected for reporting policy.
    metadata : collections.abc.Mapping[str, object] or None, optional
        Additional incident metadata to copy, bound, and redact.

    Returns
    -------
    FailureReceipt or None
        Delivery and reporting status, or ``None`` when no runtime is active.

    Raises
    ------
    BaseException
        If cancellation or a control-flow error escapes application policy.
    """
    runtime = runtime if isinstance(runtime, FailureRuntime) else get_runtime(app)
    if runtime is None or not runtime.active:
        return None
    return await runtime.captureResult(
        value,
        context=_context(
            runtime=runtime,
            flow=flow,
            phase=phase,
            operation=operation,
            correlation_id=correlation_id,
            expected=expected,
            metadata=metadata,
        ),
    )


def _completed_receipt(
    loop: asyncio.AbstractEventLoop,
    running: asyncio.AbstractEventLoop | None,
    receipt: FailureReceipt,
) -> asyncio.Future | ThreadFuture:
    """
    Return a completed receipt future for the caller's event-loop context.

    Parameters
    ----------
    loop : asyncio.AbstractEventLoop
        Runtime event loop used for same-loop callers.
    running : asyncio.AbstractEventLoop or None
        Caller's event loop, or ``None`` outside an async event loop.
    receipt : FailureReceipt
        Delivery status used to complete the returned future.

    Returns
    -------
    asyncio.Future or concurrent.futures.Future
        Completed asyncio future on the runtime loop, or a thread-safe future
        for callers outside that loop.
    """
    complete = loop.create_future() if running is loop else ThreadFuture()
    complete.set_result(receipt)
    return complete


def _pending_incident(
    runtime: FailureRuntime,
    exception: BaseException,
    context: FailureContext,
) -> tuple[FailureContext, _Incident | None, FailureReceipt | None]:
    """
    Claim or reuse callback incident identity while its operation is live.

    Parameters
    ----------
    runtime : FailureRuntime
        Runtime owning the pending report and its claim lock.
    exception : BaseException
        Original exception whose identity must be claimed before scheduling.
    context : FailureContext
        Metadata to enrich for a new or reclaimed incident.

    Returns
    -------
    tuple[FailureContext, _Incident | None, FailureReceipt | None]
        Resolved context, pending incident, and duplicate receipt; the final
        two entries are mutually exclusive.
    """
    # Copied ContextVars can share one ledger across worker threads. Lookup,
    # event allocation and publication must remain one atomic claim.
    with runtime._pending_lock:
        current = _runtime_operation(runtime)
        incident = current.incident(exception) if current is not None else None
        previous = _previous_receipt(exception, current, incident)
        if previous is not None and (incident is None or not incident.abandoned):
            return context, None, replace(previous, duplicate=True)
        if incident is not None:
            context = incident.context or context
            incident.reclaim()
            context = replace(context, event_id=incident.receipt.event_id)
        else:
            context = replace(context, event_id=uuid4().hex)
            incident = _Incident(exception, FailureReceipt(event_id=context.event_id))
        context = runtime._correlate(context)
        context = _parent_context(exception, context, current)
        if current is not None:
            current.adopt(incident)
        incident.context = context
        return context, incident, None


def capture_nowait(
    exception: BaseException,
    *,
    app: object | None = None,
    runtime: FailureRuntime | None = None,
    flow: str = "runtime",
    phase: str = "execution",
    operation: str | None = None,
    correlation_id: str | None = None,
    expected: bool = False,
    metadata: Mapping[str, object] | None = None,
) -> asyncio.Future | ThreadFuture | None:
    """
    Schedule supervised exception observation from a callback or worker.

    Claim incident identity before scheduling delivery on the runtime loop.
    Return completed futures for recursive or duplicate observations.

    Parameters
    ----------
    exception : BaseException
        Original exception instance to observe.
    app : object or None, optional
        Application used to locate a runtime when none is supplied.
    runtime : FailureRuntime or None, optional
        Explicit runtime; otherwise resolve one from the application or operation.
    flow : str, optional
        Execution-flow label; inherit the current flow when ``"runtime"``.
    phase : str, optional
        Failure phase. Defaults to ``"execution"``.
    operation : str or None, optional
        Logical operation name; inherit the current name when ``None``.
    correlation_id : str or None, optional
        Correlation identifier; inherit the current value when ``None``.
    expected : bool, default False
        Mark the failure as expected for reporting policy.
    metadata : collections.abc.Mapping[str, object] or None, optional
        Additional incident metadata to copy, bound, and redact.

    Returns
    -------
    asyncio.Task or asyncio.Future or concurrent.futures.Future or None
        Supervised report task or receipt future, or ``None`` when observation
        is inactive, the exception is a control signal, or admission cannot be
        scheduled. Cross-thread callers receive a thread-safe future; cancelling
        it preserves ownership of admitted work until its cleanup completes.
    """
    runtime = runtime if isinstance(runtime, FailureRuntime) else get_runtime(app)
    if (
        runtime is None
        or not runtime.active
        or isinstance(exception, _CONTROL_EXCEPTIONS)
    ):
        return None
    context = _context(
        runtime=runtime,
        flow=flow,
        phase=phase,
        operation=operation,
        correlation_id=correlation_id,
        expected=expected,
        metadata=metadata,
    )
    loop = runtime._loop
    if loop is None or loop.is_closed():
        _emergency(exception, context)
        return None

    try:
        running = asyncio.get_running_loop()
    except RuntimeError:
        running = None

    if _reporting.get() is runtime:
        context = replace(context, event_id=uuid4().hex)
        _emergency(exception, context)
        return _completed_receipt(
            loop,
            running,
            FailureReceipt(event_id=context.event_id, degraded=True),
        )

    context, incident, previous = _pending_incident(runtime, exception, context)
    if previous is not None:
        return _completed_receipt(loop, running, previous)

    if running is loop:
        return _submit_loop(runtime, loop, exception, context, incident)
    return _ThreadReport(runtime, loop, exception, context, incident).submit()


def _submit_loop(
    runtime: FailureRuntime,
    loop: asyncio.AbstractEventLoop,
    exception: BaseException,
    context: FailureContext,
    incident: _Incident,
) -> asyncio.Task | None:
    """
    Admit a callback report on its running loop and retain task ownership.

    Parameters
    ----------
    runtime : FailureRuntime
        Runtime that owns the report and incident ledger.
    loop : asyncio.AbstractEventLoop
        Running event loop accepting the reporting coroutine.
    exception : BaseException
        Original failure to observe.
    context : FailureContext
        Metadata allocated before admission.
    incident : _Incident
        Claimed incident to abandon if admission fails.

    Returns
    -------
    asyncio.Task or None
        Owned reporting task, or ``None`` after an ordinary admission failure.

    Raises
    ------
    BaseException
        If admission raises a control-flow signal after cleanup.
    """

    def done(task: asyncio.Task) -> None:
        """
        Collect callback-report failures and release pending ownership.

        Parameters
        ----------
        task : asyncio.Task
            Loop-side reporting task that has completed.

        Returns
        -------
        None
            No return value.
        """
        runtime._pending.discard(task)
        incident.abandon()
        error = None if task.cancelled() else task.exception()
        if error is not None:
            _emergency(exception, context, error)

    coroutine = runtime.capture(exception, context=context, _incident=incident)
    try:
        task = loop.create_task(coroutine)
    except BaseException as secondary:
        coroutine.close()
        incident.abandon()
        if not isinstance(secondary, Exception):
            raise
        _emergency(exception, context, secondary)
        return None
    runtime._pending.add(task)
    task.add_done_callback(done)
    return task


class _ThreadReport:
    """Transfer report ownership from a worker submission to its loop task."""

    __slots__ = (
        "_context",
        "_coroutine",
        "_exception",
        "_future",
        "_incident",
        "_loop",
        "_runtime",
    )
    """Submission state retained through admission and terminal delivery."""

    def __init__(
        self,
        runtime: FailureRuntime,
        loop: asyncio.AbstractEventLoop,
        exception: BaseException,
        context: FailureContext,
        incident: _Incident,
    ) -> None:
        """
        Retain one submission until admission and terminal task completion.

        Parameters
        ----------
        runtime : FailureRuntime
            Runtime owning the cross-thread report.
        loop : asyncio.AbstractEventLoop
            Event loop that must execute the report.
        exception : BaseException
            Original failure to deliver.
        context : FailureContext
            Incident metadata claimed by the originating callback.
        incident : _Incident
            Pending incident to retain or abandon at completion.

        Returns
        -------
        None
            No return value.
        """
        self._runtime = runtime
        """Runtime retaining pending report ownership."""
        self._loop = loop
        """Event loop receiving the reporting coroutine."""
        self._exception = exception
        """Original application failure."""
        self._context = context
        """Incident metadata shared by admission and diagnosis."""
        self._incident = incident
        """Claim whose unused delivery must be abandoned."""
        self._coroutine = runtime.capture(
            exception,
            context=context,
            _incident=incident,
        )
        """Reporting coroutine owned until admitted or closed."""
        self._future = ThreadFuture()
        """Public future that stays cancellable until task completion."""

    def _releaseSubmission(self) -> None:
        """
        Release a submission after admission or a terminal scheduling failure.

        Returns
        -------
        None
            No return value.
        """
        with self._runtime._pending_lock:
            self._runtime._thread_pending.discard(self._future)

    def _reject(self, secondary: BaseException) -> None:
        """
        Close unadmitted work and settle its public future before diagnosis.

        Parameters
        ----------
        secondary : BaseException
            Original failure to enqueue or create the reporting task.

        Returns
        -------
        None
            No return value.
        """
        self._coroutine.close()
        self._incident.abandon()
        self._releaseSubmission()
        if self._future.set_running_or_notify_cancel():
            self._future.set_exception(secondary)
        if isinstance(secondary, Exception):
            _emergency(self._exception, self._context, secondary)

    def _finished(self, task: asyncio.Task) -> None:
        """
        Transfer a terminal task outcome and release loop-side ownership.

        Parameters
        ----------
        task : asyncio.Task
            Reporting task whose actual cleanup has completed.

        Returns
        -------
        None
            No return value.
        """
        self._runtime._pending.discard(task)
        self._incident.abandon()
        if task.cancelled():
            self._future.cancel()
            return
        error = task.exception()
        if self._future.set_running_or_notify_cancel():
            if error is None:
                self._future.set_result(task.result())
            else:
                self._future.set_exception(error)
        if error is not None:
            _emergency(self._exception, self._context, error)

    def _admit(self) -> None:
        """
        Transfer a published submission to a real task on the owning loop.

        Returns
        -------
        None
            No return value.

        Raises
        ------
        BaseException
            If task creation raises a control-flow signal after cleanup.
        """
        if self._future.cancelled():
            self._coroutine.close()
            self._incident.abandon()
            self._releaseSubmission()
            return
        try:
            # Eager factories can enter capture and acquire the registry lock.
            task = self._loop.create_task(self._coroutine)
        except BaseException as secondary:
            self._reject(secondary)
            if not isinstance(secondary, Exception):
                raise
            return
        self._runtime._pending.add(task)
        self._releaseSubmission()
        task.add_done_callback(self._finished)
        self._future.add_done_callback(partial(self._cancelTask, ref(task)))

    @staticmethod
    def _cancelTask(
        reference: ReferenceType[asyncio.Task],
        result: ThreadFuture,
    ) -> None:
        """
        Forward public cancellation without releasing task ownership.

        Parameters
        ----------
        reference : weakref.ReferenceType[asyncio.Task]
            Non-owning reference so a retained receipt future releases context.
        result : concurrent.futures.Future
            Public future that may have been cancelled by any thread.

        Returns
        -------
        None
            No return value.
        """
        task = reference()
        if result.cancelled() and task is not None:
            try:
                task.get_loop().call_soon_threadsafe(task.cancel)
            except RuntimeError:
                # A closed loop cannot resume its remaining tasks.
                return

    def submit(self) -> ThreadFuture | None:
        """
        Publish ownership before enqueueing the loop-side admission callback.

        Returns
        -------
        concurrent.futures.Future or None
            Cancellable delivery future, or ``None`` if enqueueing failed.

        Raises
        ------
        BaseException
            If enqueueing raises a control-flow signal after cleanup.
        """
        # The loop can acquire the registry lock while a worker is enqueuing.
        with self._runtime._pending_lock:
            self._runtime._thread_pending.add(self._future)
        try:
            self._loop.call_soon_threadsafe(self._admit)
        except BaseException as secondary:
            self._reject(secondary)
            if not isinstance(secondary, Exception):
                raise
            return None
        return self._future


def is_reporting() -> bool:
    """
    Check whether the current context is executing a failure reporter.

    Returns
    -------
    bool
        ``True`` if a reporting runtime is bound, otherwise ``False``.
    """
    return _reporting.get() is not None


def reporting_runtime() -> FailureRuntime | None:
    """
    Return the reporter identity bound to the current context.

    Returns
    -------
    FailureRuntime or None
        Current reporting runtime, or ``None`` outside reporter execution.
    """
    return _reporting.get()


@contextmanager
def reporting_from(runtime: FailureRuntime) -> Generator[None]:
    """
    Bind a reporter identity while processing its queued log record.

    Parameters
    ----------
    runtime : FailureRuntime
        Runtime whose reporter identity should be restored for the sink.

    Yields
    ------
    None
        Keep the runtime bound for the block and restore the previous identity
        on exit.
    """
    token = _reporting.set(runtime)
    try:
        yield
    finally:
        _reporting.reset(token)
