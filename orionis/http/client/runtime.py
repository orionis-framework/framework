"""
Own HTTP work on the event loop that admitted it.

Overlapping application lifetimes can share the same pool until its final owner
exits.
"""

from __future__ import annotations

import asyncio
import inspect
import os
from collections import deque
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager, suppress
from contextvars import ContextVar
from threading import Lock
from typing import TYPE_CHECKING, Literal

from orionis.http.client.contracts.transport import IHttpTransport
from orionis.http.client.exceptions import HttpCapacityException, HttpClosedException
from orionis.support.concurrency import complete_on_cancel

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Coroutine
    from contextvars import Token

type Factory = Callable[[], Awaitable[IHttpTransport]]
"""
Create a transport asynchronously on its owning loop.
"""

type Accessor = Callable[[Factory], Awaitable[IHttpTransport]]
"""
Obtain the transport allocated to an admitted exchange.
"""

type Kind = Literal["http", "cli", "headless"]
"""
Identify the application lifecycle that owns outbound HTTP work.
"""

_GRACE_SECONDS = 5.0
"""
Limit the time in seconds to wait for outstanding sends before cancellation.
"""

_CLOSED = "The HTTP runtime has closed."
"""
Report an exchange rejected after the end of its lifecycle.
"""

_FULL = "Outbound HTTP capacity is exhausted."
"""
Report an exchange rejected when all pending slots are occupied.
"""

_UNBOUND = object()
"""
Distinguish an unbound context from an explicit dispatch without a worker.
"""

_index_lock = Lock()
"""
Serialize application registry creation and event-loop index access.
"""


def _after_fork() -> None:
    """
    Discard a registry lock possibly held by a vanished parent thread.

    Returns
    -------
    None
        Leave the child process with its own unlocked registry guard.
    """
    global _index_lock  # noqa: PLW0603
    _index_lock = Lock()


if hasattr(os, "register_at_fork"):
    os.register_at_fork(after_in_child=_after_fork)


def _task[T](
    work: Coroutine[object, object, T],
    *,
    cleanup: bool = False,
) -> asyncio.Task[T]:
    """
    Release rejected work and still schedule mandatory resource finalizers.

    Parameters
    ----------
    work : Coroutine
        Coroutine whose result and exceptions are forwarded by the task.
    cleanup : bool
        Whether a rejected task factory must still schedule cleanup.

    Returns
    -------
    asyncio.Task
        Scheduled task on the running loop.
    """
    try:
        return asyncio.create_task(work)
    except Exception:
        if cleanup and inspect.getcoroutinestate(work) == inspect.CORO_CREATED:
            # A rejecting task factory must not orphan an already opened resource.
            return asyncio.Task(work, loop=asyncio.get_running_loop())
        work.close()
        raise
    except BaseException:
        work.close()
        raise


@asynccontextmanager
async def _finally(cleanup: Callable[[], Awaitable[None]]) -> AsyncGenerator[None]:
    """
    Preserve the operation's exception when its finalizer also fails.

    Parameters
    ----------
    cleanup : Callable[[], Awaitable[None]]
        Asynchronous finalizer executed on every exit.

    Yields
    ------
    None
        Run the protected operation before invoking its finalizer.
    """
    try:
        yield
    except BaseException:
        with suppress(Exception, asyncio.CancelledError):
            await cleanup()
        raise
    else:
        await cleanup()


async def complete_cleanup(work: Coroutine[object, object, None]) -> None:
    """
    Finish releasing a resource despite caller cancellation or factory rejection.

    Parameters
    ----------
    work : Coroutine[object, object, None]
        Coroutine owned by this resource operation.

    Returns
    -------
    None
        Return after the supplied cleanup coroutine has completed.
    """
    await complete_on_cancel(_task(work, cleanup=True))


class _TransportSlot:
    """
    Publish one successfully initialized transport, including on cancellation.

    Concurrent first sends wait for the same transport initialization.

    Attributes
    ----------
    transport : IHttpTransport or None
        Transport available for sends after the factory succeeds.
    lock : asyncio.Lock
        Guard against concurrent first-use factories.
    charge : int
        Number of connection credits reserved for the transport.
    budget : _PoolBudget or None
        Source of credits to refund when initialization fails or the transport
        closes.
    """

    def __init__(self) -> None:
        """
        Initialize an empty transport slot and its first-use lock.

        Returns
        -------
        None
            Prepare the slot for lazy transport initialization.
        """
        self.transport: IHttpTransport | None = None
        self.lock = asyncio.Lock()
        self.charge = 0
        self.budget: _PoolBudget | None = None

    async def get(
        self,
        factory: Factory,
        budget: _PoolBudget,
        charge: int,
        maximum: int,
    ) -> IHttpTransport:
        """
        Serialize first use and allow another attempt after factory failure.

        Parameters
        ----------
        factory : Factory
            Factory that initializes a transport on its owning loop.
        budget : _PoolBudget
            Shared connection budget for the loop.
        charge : int
            Physical connection credits reserved for this pool.
        maximum : int
            Maximum credits available to concurrent pools.

        Returns
        -------
        IHttpTransport
            Transport initialized on the owning event loop.
        """
        if self.transport is None:
            async with self.lock:
                if self.transport is None:
                    await budget.acquire(charge, maximum)
                    self.budget, self.charge = budget, charge

                    async def install() -> None:
                        """
                        Publish the transport after initialization succeeds.

                        Returns
                        -------
                        None
                            Make the initialized transport available to pending sends.
                        """
                        self.transport = await factory()

                    try:
                        await complete_on_cancel(_task(install()))
                    finally:
                        if self.transport is None:
                            self._refund()
        return self.transport

    def _refund(self) -> None:
        """
        Return the reserved connection credits to the pool budget.

        Returns
        -------
        None
            Restore the slot's connection allowance to its original budget.
        """
        if self.budget is not None:
            self.budget.release(self.charge)
            self.budget = None

    async def close(self) -> None:
        """
        Await the release of an initialized transport exactly once.

        Returns
        -------
        None
            Return all connection credits after closing the transport.
        """
        transport, self.transport = self.transport, None
        try:
            if transport is not None:
                await complete_cleanup(transport.aclose())
        finally:
            self._refund()


class _PoolBudget:
    """
    Track open pools, including idle connections and pending closures.

    Credits return after a physical pool closes or its initialization fails.

    Attributes
    ----------
    used : int
        Connection credits currently held by pools on this loop.
    waiting : collections.deque
        Pending allocations in FIFO order with their limits and wake-up futures.
    """

    def __init__(self) -> None:
        """
        Initialize an empty connection budget and FIFO wait queue.

        Returns
        -------
        None
            Start with all connection credits available.
        """
        self.used = 0
        self.waiting: deque[tuple[int, int, asyncio.Future[None]]] = deque()

    async def acquire(self, charge: int, maximum: int) -> None:
        """
        Grant a temporary pool one socket or a shared pool its full ceiling.

        Parameters
        ----------
        charge : int
            Physical connection credits reserved for this pool.
        maximum : int
            Maximum credits available to concurrent pools.

        Returns
        -------
        None
            Resume when the requested credits have been assigned to the pool.
        """
        if not self.waiting and self.used + charge <= maximum:
            self.used += charge
            return
        notice = asyncio.get_running_loop().create_future()
        entry = (charge, maximum, notice)
        self.waiting.append(entry)
        try:
            await notice
        except asyncio.CancelledError:
            if notice.cancelled():
                self.waiting.remove(entry)
                self._wake()
            else:
                self.release(charge)
            raise

    def release(self, charge: int) -> None:
        """
        Return the budget only after initialization failure or physical close.

        Parameters
        ----------
        charge : int
            Physical connection credits reserved for this pool.

        Returns
        -------
        None
            Make the released credits available to waiting pools.
        """
        self.used -= charge
        self._wake()

    def _wake(self) -> None:
        """
        Grant waiting requests the credits available in FIFO order.

        Returns
        -------
        None
            Notify each waiter whose requested credits now fit.
        """
        while self.waiting:
            charge, maximum, notice = self.waiting[0]
            if notice.cancelled():
                # Its cancelled owner will remove this entry on the next turn.
                break
            if self.used + charge > maximum:
                break
            self.waiting.popleft()
            self.used += charge
            notice.set_result(None)


class _Generation:
    """
    Share a pool among overlapping application lifetimes.

    The final owner drains admitted sends before releasing the transport.

    Attributes
    ----------
    owners : set
        Live application lifetimes sharing the transport.
    sends : dict
        Admitted tasks and the reservations that account for them.
    slot : _TransportSlot
        Transport shared throughout this generation.
    closing : asyncio.Task or None
        Drain task started by the final owner and awaited by concurrent closers.
    """

    def __init__(self) -> None:
        """
        Initialize ownership and task tracking for a fresh pool.

        Returns
        -------
        None
            Create an empty generation ready to accept its first owner.
        """
        self.owners: set[_Owner] = set()
        self.sends: dict[asyncio.Task, Reservation] = {}
        self.slot = _TransportSlot()
        self.closing: asyncio.Task[None] | None = None

    async def drain(self) -> None:
        """
        Finish accepted I/O before closing its transport on its own loop.

        Returns
        -------
        None
            Return after the sends have settled and the transport has closed.
        """
        async with _finally(self.slot.close):
            sends = set(self.sends)
            if sends:
                _, pending = await asyncio.wait(sends, timeout=_GRACE_SECONDS)
                for task in pending:
                    reservation = self.sends.get(task)
                    if reservation is not None and not task.done():
                        reservation.stopped = True
                        task.cancel()
                await asyncio.gather(*pending, return_exceptions=True)


class _LoopState:
    """
    Limit admission across owned generations and temporary transports.

    Waiting requests share a FIFO queue on this loop.

    Attributes
    ----------
    loop : asyncio.AbstractEventLoop
        Event loop that runs every exchange admitted through this state.
    pid : int
        Process identifier captured when this state was created.
    named : dict
        HTTP and headless owners retained across startup and shutdown calls.
    generation : _Generation or None
        Pool generation currently accepting exchanges.
    budget : _PoolBudget
        Physical connection capacity shared by all pools on the loop.
    active : int
        Number of reservations holding an active request slot.
    waiting : collections.deque
        Reservations awaiting a request slot in arrival order.
    """

    def __init__(self, loop: asyncio.AbstractEventLoop) -> None:
        """
        Bind admission counters and pool ownership to one event loop.

        Parameters
        ----------
        loop : asyncio.AbstractEventLoop
            Event loop that owns the resources.

        Returns
        -------
        None
            Prepare the supplied loop to accept outbound exchanges.
        """
        self.loop = loop
        self.pid = os.getpid()
        self.named: dict[Kind, _Owner] = {}
        self.generation: _Generation | None = None
        self.budget = _PoolBudget()
        self.active = 0
        self.waiting: deque[Reservation] = deque()

    def stop(self, generation: _Generation) -> None:
        """
        Close admission and wake this generation's waiters without starting I/O.

        Parameters
        ----------
        generation : _Generation
            Pool generation shared by active owners.

        Returns
        -------
        None
            Detach the generation and schedule its remaining cleanup if needed.
        """
        self.generation = None
        for reservation in tuple(self.waiting):
            if reservation.generation is generation:
                self.waiting.remove(reservation)
                reservation.stopped = True
                if not reservation.waiter.done():
                    reservation.waiter.set_result(None)
        if generation.sends or generation.slot.transport is not None:
            generation.closing = _task(generation.drain(), cleanup=True)


class _Owner:
    """
    Bind tasks to an HTTP, CLI or headless lifetime.

    The token records the loop state and the generation to release.

    Attributes
    ----------
    state : _LoopState
        Loop that admitted this lifecycle.
    generation : _Generation
        Pool kept alive by the owner until release.
    kind : Kind
        Application entry point responsible for this owner.
    closed : bool
        Whether this owner has relinquished its share of the pool.
    """

    def __init__(self, state: _LoopState, generation: _Generation, kind: Kind) -> None:
        """
        Associate an application lifetime with its pool generation.

        Parameters
        ----------
        state : _LoopState
            Admission counters and generation for the owning loop.
        generation : _Generation
            Pool generation shared by active owners.
        kind : Kind
            Framework entry point acquiring the resource.

        Returns
        -------
        None
            Keep the owner attached to the supplied loop and generation.
        """
        self.state = state
        self.generation = generation
        self.kind = kind
        self.closed = False


class Reservation:
    """
    Hold active or pending capacity while preparing and sending a request.

    Release the reservation after either preparation or the exchange finishes.

    Attributes
    ----------
    runtime : HttpRuntime
        Application registry responsible for retiring the loop when idle.
    state : _LoopState
        Loop-local counters and connection budget for this reservation.
    generation : _Generation or None
        Owned pool generation, or None for a temporary transport.
    max_connections : int
        Physical connection ceiling used when acquiring transport capacity.
    waiter : asyncio.Future or None
        Admission signal for a queued reservation.
    active : bool
        Whether the reservation has acquired an active request slot.
    released : bool
        Whether the reservation has already returned its capacity.
    stopped : bool
        Whether shutdown revoked the reservation.
    """

    def __init__(
        self,
        runtime: HttpRuntime,
        state: _LoopState,
        owner: _Owner | None,
        max_connections: int,
        *,
        waiting: bool,
    ) -> None:
        """
        Capture the loop, owner and physical connection ceiling.

        Parameters
        ----------
        runtime : HttpRuntime
            Application registry that owns this loop state.
        state : _LoopState
            Admission counters and generation for the owning loop.
        owner : _Owner | None
            Application lifetime holding the pool, if present.
        max_connections : int
            Maximum number of physical connections.
        waiting : bool
            Whether the request must wait for admission.

        Returns
        -------
        None
            Record the admission state to use when the exchange begins.
        """
        self.runtime = runtime
        self.state = state
        # If another live owner already guarantees close on this loop, a direct
        # send can borrow that pool. An expired inherited owner is rejected.
        self.generation = owner.generation if owner else state.generation
        self.max_connections = max_connections
        self.waiter = state.loop.create_future() if waiting else None
        self.active = not waiting
        self.released = False
        self.stopped = False

    async def _admit(self) -> None:
        """
        Wait for this reservation and reject expired or cross-loop work.

        Returns
        -------
        None
            Proceed once the reservation is admitted and its owner is still valid.
        """
        if self.state.loop is not asyncio.get_running_loop() or (
            self.state.pid != os.getpid()
        ):
            raise HttpClosedException(_CLOSED)
        if self.waiter is not None:
            await self.waiter
        if (
            self.stopped
            or self.released
            or (self.generation is not None and not self.generation.owners)
        ):
            raise HttpClosedException(_CLOSED)

    async def run[T](self, callback: Callable[[Accessor], Awaitable[T]]) -> T:
        """
        Execute only admitted I/O in a separately cancellable child task.

        Parameters
        ----------
        callback : Callable
            Admitted operation to run with a transport accessor.

        Returns
        -------
        object
            Result produced by the admitted operation.
        """
        await self._admit()
        generation = self.generation
        registered = self.state.loop.create_future()

        async def execute() -> T:
            # An eager task factory can start this coroutine during create_task.
            """
            Run the admitted operation after registering its task.

            Returns
            -------
            object
                Result produced by the admitted operation.
            """
            await registered
            slot = generation.slot if generation is not None else _TransportSlot()
            charge = self.max_connections if generation is not None else 1

            async def access(factory: Factory) -> IHttpTransport:
                """
                Acquire the transport for this send within its physical budget.

                Parameters
                ----------
                factory : Factory
                    Factory that initializes a transport on its owning loop.

                Returns
                -------
                IHttpTransport
                    Transport initialized on the owning event loop.
                """
                return await slot.get(
                    factory,
                    self.state.budget,
                    charge,
                    self.max_connections,
                )

            if generation is not None:
                return await callback(access)
            async with _finally(slot.close):
                return await callback(access)

        task = _task(execute())
        if generation is not None:
            generation.sends[task] = self
        registered.set_result(None)
        try:
            return await complete_on_cancel(task, on_cancel=task.cancel)
        except asyncio.CancelledError:
            if not self.stopped or asyncio.current_task().cancelling():
                raise
        finally:
            if generation is not None:
                generation.sends.pop(task, None)
        raise HttpClosedException(_CLOSED)

    def release(self) -> None:
        """
        Return capacity on preparation failure, timeout or completion.

        Returns
        -------
        None
            Transfer a released slot to the next eligible waiter, if present.
        """
        if self.released:
            return
        self.released = True
        if self.active:
            self.state.active -= 1
            while self.state.waiting:
                next_slot = self.state.waiting.popleft()
                if next_slot.waiter.done():
                    continue
                next_slot.active = True
                self.state.active += 1
                next_slot.waiter.set_result(None)
                break
        elif self in self.state.waiting:
            self.state.waiting.remove(self)
        self.runtime.retire(self.state)


class HttpRuntime:
    """
    Index independent transport lifetimes for one application.

    Each process and event loop owns its own pool and admission state.

    Attributes
    ----------
    _pid : int
        Process identifier for the current event-loop index.
    _loops : dict
        States indexed by event loop in this process.
    _bound : contextvars.ContextVar
        Owner inherited by tasks created within the current lifecycle.
    """

    def __init__(self) -> None:
        """
        Initialize a process-local index and execution-context binding.

        Returns
        -------
        None
            Prepare an empty loop index and an initially unbound context.
        """
        self._pid = os.getpid()
        self._loops: dict[asyncio.AbstractEventLoop, _LoopState] = {}
        self._bound = ContextVar[_Owner | object | None]("http_owner", default=_UNBOUND)

    def _state(self) -> _LoopState:
        """
        Return the state for the current process and event loop.

        Returns
        -------
        _LoopState
            Process-local state of the running event loop.
        """
        loop = asyncio.get_running_loop()
        with _index_lock:
            if self._pid != os.getpid():
                self._pid = os.getpid()
                self._loops = {}
            state = self._loops.get(loop)
            if state is None:
                state = self._loops[loop] = _LoopState(loop)
            return state

    def retire(self, state: _LoopState) -> None:
        """
        Remove an idle loop without retaining closed test or worker loops.

        Parameters
        ----------
        state : _LoopState
            Admission counters and generation for the owning loop.

        Returns
        -------
        None
            Drop the index entry once the loop has no outstanding resources.
        """
        if state.generation or state.named or state.active or state.budget.used:
            return
        with _index_lock:
            if self._loops.get(state.loop) is state:
                del self._loops[state.loop]

    def acquire(self, kind: Kind) -> _Owner:
        """
        Acquire a distinct command token or reuse a named worker lifetime.

        Parameters
        ----------
        kind : Kind
            Framework entry point acquiring the resource.

        Returns
        -------
        _Owner
            Ownership token for the active generation.
        """
        state = self._state()
        existing = state.named.get(kind)
        if existing is not None and not existing.closed:
            return existing
        if state.generation is None:
            state.generation = _Generation()
        owner = _Owner(state, state.generation, kind)
        state.generation.owners.add(owner)
        if kind != "cli":
            state.named[kind] = owner
        return owner

    async def close(self, owner: _Owner) -> None:
        """
        Release only this owner, draining the generation on final release.

        Parameters
        ----------
        owner : _Owner
            Application lifetime holding the pool, if present.

        Returns
        -------
        None
            Finish any drain started by the last owner before returning.
        """
        state, generation = owner.state, owner.generation
        if state.loop is not asyncio.get_running_loop() or state.pid != os.getpid():
            raise HttpClosedException(_CLOSED)
        if asyncio.current_task() in generation.sends and not (
            generation.owners - {owner}
        ):
            message = "An outbound operation cannot drain its own runtime."
            raise HttpClosedException(message)
        if not owner.closed:
            owner.closed = True
            generation.owners.remove(owner)
            if not generation.owners:
                state.stop(generation)
        try:
            if generation.closing is not None:
                await complete_on_cancel(generation.closing)
        finally:
            if state.named.get(owner.kind) is owner:
                del state.named[owner.kind]
            self.retire(state)

    @asynccontextmanager
    async def scope(self, kind: Kind) -> AsyncGenerator[_Owner]:
        """
        Bind an owner to the operation and close it on every exit.

        Parameters
        ----------
        kind : Kind
            Framework entry point acquiring the resource.

        Yields
        ------
        _Owner
            Ownership token for the active generation.
        """
        owner = self.acquire(kind)
        token = self._bound.set(owner)

        async def release() -> None:
            """
            Close the owner before retiring its loop state.

            Returns
            -------
            None
                Finish any pending pool drain for this scope.
            """
            closing = owner.generation.closing
            if not owner.closed or (closing is not None and not closing.done()):
                await self.close(owner)

        try:
            async with _finally(release):
                yield owner
        finally:
            self._bound.reset(token)

    @asynccontextmanager
    async def starting(self, kind: Kind) -> AsyncGenerator[None]:
        """
        Make the owner available during startup, rolling back on failure.

        Parameters
        ----------
        kind : Kind
            Framework entry point acquiring the resource.

        Yields
        ------
        None
            Run startup hooks with the acquired lifetime bound to the context.
        """
        existing = self._state().named.get(kind)
        owner = self.acquire(kind)
        token = self._bound.set(owner)
        try:
            yield
        except BaseException:
            if owner is not existing:
                with suppress(Exception, asyncio.CancelledError):
                    await self.close(owner)
            raise
        finally:
            self._bound.reset(token)

    def inheritHeadless(self) -> None:
        """
        Pass the headless lease to children spawned after a successful boot.

        Returns
        -------
        None
            Bind the headless owner when the current context can inherit it.
        """
        bound = self._bound.get()
        if bound is _UNBOUND or (isinstance(bound, _Owner) and bound.closed):
            self._bound.set(self._state().named["headless"])

    @asynccontextmanager
    async def ending(self, kind: Kind) -> AsyncGenerator[bool]:
        """
        Retain a named owner through shutdown hooks and release it afterwards.

        Parameters
        ----------
        kind : Kind
            Framework entry point acquiring the resource.

        Yields
        ------
        bool
            Whether shutdown hooks should run for this owner.
        """
        state = self._state()
        owner = state.named.get(kind)
        bound = self._bound.get()
        if (
            kind == "headless"
            and owner is not None
            and isinstance(bound, _Owner)
            and bound.kind == kind
            and bound.closed
            and bound.state.loop is state.loop
            and bound is not owner
        ):
            # An old task must not close a newly booted headless generation.
            yield False
            return
        if owner is None:
            self.retire(state)
            yield True
            return
        token = self._bound.set(owner)
        try:
            async with _finally(lambda: self.close(owner)):
                yield True
        finally:
            self._bound.reset(token)
            if kind == "headless" and self._bound.get() is owner:
                self._bound.set(_UNBOUND)

    async def abortHttp(self) -> None:
        """
        Roll back a failed ASGI event before sending its failure response.

        Returns
        -------
        None
            Finish the bound HTTP owner's cleanup before reporting failure.
        """
        owner = self._bound.get()
        if isinstance(owner, _Owner) and owner.kind == "http" and not owner.closed:
            with suppress(Exception, asyncio.CancelledError):
                await self.close(owner)

    def dispatch(self) -> Token[_Owner | object | None]:
        """
        Bind this worker's HTTP owner for the incoming dispatch.

        Returns
        -------
        contextvars.Token
            Enter this token immediately to restore the previous owner on exit.
        """
        with _index_lock:
            state = self._loops.get(asyncio.get_running_loop())
        owner = state.named.get("http") if state and state.pid == os.getpid() else None
        return self._bound.set(owner)

    def reserve(
        self,
        max_in_flight: int,
        max_pending: int,
        max_connections: int = 32,
    ) -> Reservation:
        """
        Limit queued and active work synchronously before copying a payload.

        Parameters
        ----------
        max_in_flight : int
            Maximum simultaneous outbound operations.
        max_pending : int
            Maximum requests waiting for admission.
        max_connections : int
            Maximum number of physical connections.

        Returns
        -------
        Reservation
            Slot reserved for the pending exchange.
        """
        state = self._state()
        bound = self._bound.get()
        owner = bound if isinstance(bound, _Owner) else None
        if owner and (
            owner.state.loop is not state.loop or owner.state.pid != state.pid
        ):
            owner = None
        if bound is _UNBOUND:
            owner = state.named.get("headless")
        if owner is not None and owner.closed:
            self.retire(state)
            raise HttpClosedException(_CLOSED)
        waiting = state.active >= max_in_flight
        if waiting and len(state.waiting) >= max_pending:
            raise HttpCapacityException(_FULL)
        reservation = Reservation(self, state, owner, max_connections, waiting=waiting)
        if waiting:
            state.waiting.append(reservation)
        else:
            state.active += 1
        return reservation


def runtime_for(app: object) -> HttpRuntime:
    """
    Find the registry shared by the application's manager and entry points.

    Parameters
    ----------
    app : object
        Application that owns configuration and runtime state.

    Returns
    -------
    HttpRuntime
        Application registry for outbound connections.
    """
    attributes = vars(app)
    runtime = attributes.get("_outbound_http_runtime")
    if runtime is None:
        with _index_lock:
            runtime = attributes.get("_outbound_http_runtime")
            if runtime is None:
                runtime = attributes["_outbound_http_runtime"] = HttpRuntime()
    return runtime
