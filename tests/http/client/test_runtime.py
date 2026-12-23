# ruff: noqa: PT009, PT027, SLF001
# Use Orionis TestCase assertions and observe private bootstrap and lifecycle state.
"""
Test HTTP admission, cancellation and pool ownership.

Isolated workers exercise event-loop and process boundaries.
"""

from __future__ import annotations
import asyncio
import json
import os
import signal
import subprocess
import sys
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from typing import TYPE_CHECKING, Never
from granian.server import embed
from orionis.console.commands.serve.launch import ServeOptions
from orionis.console.commands.serve.worker import serve_embedded

from orionis.http.client import runtime as runtime_module
from orionis.http.client.contracts.transport import IHttpTransport
from orionis.http.client.manager import HttpManager
from orionis.http.client.provider import HttpClientProvider
from orionis.http.client.exceptions import HttpCapacityException, HttpClosedException
from orionis.http.client.runtime import HttpRuntime, runtime_for
from orionis.support.facades.http import Http
from orionis.test import TestCase
from tests.fixtures.subprocess_environment import checkout_environment
from tests.foundation.test_application_async import _AsyncCall
from tests.foundation.test_application_lifecycle import make_application
from tests.foundation.test_failure_lifecycle import reporting_application
from tests.http.test_support import replace_attribute

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from contextlib import AbstractAsyncContextManager
    from orionis.http.client.contracts.transport import TransportResponse
    from orionis.http.client.request import PreparedRequest
    from orionis.http.client.runtime import Accessor, Factory


class _ProbeTransport(IHttpTransport):
    """
    Expose the transport lifetime while keeping the test entirely in memory.

    Fixtures can pause the close operation at a deterministic point.
    """

    def __init__(self, close: Callable[[], Awaitable[None]]) -> None:
        """Bind the assertion or barrier to run during transport teardown.

        Parameters
        ----------
        close : Callable[[], Awaitable[None]]
            Callback controlling the transport's final release.

        Returns
        -------
        None
            Initialize ``close`` on the instance.
        """
        self.close = close

    def open(
        self,
        _request: PreparedRequest,
    ) -> AbstractAsyncContextManager[TransportResponse]:
        """Detect accidental network attempts during a resource ownership test.

        Parameters
        ----------
        _request : PreparedRequest
            Prepared request for this attempt.

        Returns
        -------
        AbstractAsyncContextManager[TransportResponse]
            Transport context that a simulated request must never open.

        Raises
        ------
        AssertionError
            If a resource ownership check opens a network connection.
        """
        message = "Unexpected exchange in an ownership test."
        raise AssertionError(message)

    async def aclose(self) -> None:
        """
        Complete the fixture's close operation on the calling loop.

        Returns
        -------
        None
            No return value.
        """
        await self.close()


class Spy:
    """
    Observe the creation and closure of test transports.

    The counters let lifecycle tests verify which loop and process own each pool.
    """

    def __init__(self) -> None:
        """
        Keep distinct records of opened and closed resources.

        Returns
        -------
        None
            Initialize ``created`` and ``closed`` on the instance.
        """
        self.created = []
        self.closed = []

    async def create(self) -> IHttpTransport:
        """
        Record the process and loop responsible for each transport lifetime.

        Returns
        -------
        IHttpTransport
            Transport initialized on the owning event loop.
        """

        async def close() -> None:
            """
            Record the context that actually closes this transport.

            Returns
            -------
            None
                Record the result in ``self.closed``.
            """
            self.closed.append((transport, os.getpid(), asyncio.get_running_loop()))

        transport = _ProbeTransport(close)
        self.created.append((transport, os.getpid(), asyncio.get_running_loop()))
        return transport


async def send(
    runtime: HttpRuntime,
    factory: Factory,
    *,
    callback: Callable[[], Awaitable[None]] | None = None,
) -> IHttpTransport:
    """
    Reserve an operation, borrow its transport and release admission on exit.

    Parameters
    ----------
    runtime : HttpRuntime
        Application registry that owns this loop state.
    factory : Factory
        Factory that initializes a transport on its owning loop.
    callback : Callable[[], Awaitable[None]] | None
        Admitted operation to run with a transport accessor.

    Returns
    -------
    IHttpTransport
        Transport initialized on the owning event loop.
    """
    slot = runtime.reserve(1, 1)
    try:

        async def exchange(access: Accessor) -> IHttpTransport:
            """
            Hold the active transport until the caller's barrier completes.

            Parameters
            ----------
            access : Accessor
                Accessor for the admitted test transport.

            Returns
            -------
            IHttpTransport
                Transport initialized on the owning event loop.
            """
            transport = await access(factory)
            if callback is not None:
                await callback()
            return transport

        return await slot.run(exchange)
    finally:
        slot.release()


class TestHttpRuntime(TestCase):
    """
    Test admission and ownership of outbound HTTP calls.

    The cases drive cleanup and cancellation with event-loop barriers.
    """

    async def testBoundedQueueAndCancellationRecoverCapacity(self) -> None:
        """
        Recover a full admission queue after cancelling its waiting operation.

        Returns
        -------
        None
            Fail unless the operation raises ``HttpCapacityException``.
        """
        runtime = HttpRuntime()
        spy = Spy()
        running = asyncio.Event()
        finish = asyncio.Event()

        async def hold() -> None:
            """
            Keep the first send active while the test fills and drains the queue.

            Returns
            -------
            None
                No return value.
            """
            running.set()
            await finish.wait()

        first = asyncio.create_task(send(runtime, spy.create, callback=hold))
        await running.wait()
        queued = runtime.reserve(1, 1)
        with self.assertRaises(HttpCapacityException):
            runtime.reserve(1, 1)
        pending = asyncio.create_task(queued.run(_AsyncCall()))
        await asyncio.sleep(0)
        pending.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await pending
        queued.release()
        next_request = asyncio.create_task(send(runtime, spy.create))
        finish.set()
        await asyncio.gather(first, next_request)
        self.assertEqual(spy.created, spy.closed)
        self.assertEqual(len(spy.created), 2)
        self.assertFalse(runtime._loops)

    async def testConcurrentFirstUseAndFailedInitialization(self) -> None:
        """
        Retry a failed initialization and publish one transport to concurrent callers.

        Returns
        -------
        None
            Fail unless the operation raises ``ValueError``.
        """
        runtime = HttpRuntime()
        spy = Spy()
        started = asyncio.Event()
        release = asyncio.Event()
        attempts = []

        async def factory() -> IHttpTransport:
            """
            Fail once, then pause the initializing caller before publishing its pool.

            Returns
            -------
            IHttpTransport
                Transport initialized on the owning event loop.
            """
            attempts.append(None)
            if len(attempts) == 1:
                message = "failed"
                raise ValueError(message)
            started.set()
            await release.wait()
            return await spy.create()

        async def perform() -> IHttpTransport:
            """
            Request the shared transport using one of two available send slots.

            Returns
            -------
            IHttpTransport
                Transport initialized on the owning event loop.
            """
            slot = runtime.reserve(2, 0)
            try:
                return await slot.run(lambda access: access(factory))
            finally:
                slot.release()

        async with runtime.scope("cli"):
            with self.assertRaises(ValueError):
                await perform()
            first = asyncio.create_task(perform())
            await started.wait()
            second = asyncio.create_task(perform())
            await asyncio.sleep(0)
            release.set()
            self.assertIs(*(await asyncio.gather(first, second)))
        self.assertEqual(len(attempts), 2)
        self.assertEqual(spy.created, spy.closed)

    async def testFinalCloseRejectsQueueAndStopsOnlyOwnedIo(self) -> None:
        """
        Reject queued work and limit forced shutdown to the child performing I/O.

        Returns
        -------
        None
            Fail unless the operation raises ``HttpClosedException``.
        """
        runtime = HttpRuntime()
        spy = Spy()
        running = asyncio.Event()
        child_done = asyncio.Event()
        result = []

        async def hold() -> None:
            """
            Report completion when shutdown cancels the held transport operation.

            Returns
            -------
            None
                No return value.
            """
            running.set()
            try:
                await asyncio.Event().wait()
            finally:
                child_done.set()

        async def application_task() -> None:
            """
            Record whether forced shutdown cancelled the application task itself.

            Returns
            -------
            None
                Record the result in ``result``.
            """
            try:
                await send(runtime, spy.create, callback=hold)
            except HttpClosedException:
                result.append(asyncio.current_task().cancelling())

        with replace_attribute(runtime_module, "_GRACE_SECONDS", 0):
            async with runtime.scope("cli") as owner:
                first = asyncio.create_task(application_task())
                await running.wait()
                queued = runtime.reserve(1, 1)
                try:
                    await asyncio.gather(runtime.close(owner), runtime.close(owner))
                    with self.assertRaises(HttpClosedException):
                        await queued.run(_AsyncCall())
                    with self.assertRaises(HttpClosedException):
                        runtime.reserve(1, 1)
                finally:
                    queued.release()
                await first
        self.assertEqual(result, [0])
        self.assertTrue(child_done.is_set())
        self.assertEqual(spy.created, spy.closed)
        self.assertFalse(runtime._loops)

    async def testRepeatedCancellationFinishesTemporaryClose(self) -> None:
        """
        Drain a temporary transport even when its caller is cancelled twice.

        Returns
        -------
        None
            Fail unless the operation raises ``asyncio.CancelledError``.
        """
        runtime = HttpRuntime()
        closing = asyncio.Event()
        finish = asyncio.Event()
        closed = asyncio.Event()

        async def aclose() -> None:
            """
            Signal the start of cleanup and wait for permission to finish.

            Returns
            -------
            None
                No return value.
            """
            closing.set()
            await finish.wait()
            closed.set()

        async def factory() -> IHttpTransport:
            """
            Make a transport whose release can be paused by the test.

            Returns
            -------
            IHttpTransport
                Transport initialized on the owning event loop.
            """
            return _ProbeTransport(aclose)

        caller = asyncio.create_task(send(runtime, factory))
        await closing.wait()
        caller.cancel()
        await asyncio.sleep(0)
        caller.cancel()
        await asyncio.sleep(0)
        self.assertFalse(caller.done())
        finish.set()
        with self.assertRaises(asyncio.CancelledError):
            await caller
        self.assertTrue(closed.is_set())
        self.assertFalse(runtime._loops)

    async def testIndependentLoops(self) -> None:
        """
        Share a pool within one event loop and open a separate pool in another.

        Returns
        -------
        None
            No return value.
        """
        runtime = HttpRuntime()
        spy = Spy()

        async def cycle() -> None:
            """
            Send twice through a single command lifetime on the current loop.

            Returns
            -------
            None
                No return value.
            """
            async with runtime.scope("cli"):
                await send(runtime, spy.create)
                await send(runtime, spy.create)

        await cycle()
        await asyncio.to_thread(asyncio.run, cycle())
        self.assertEqual(spy.closed, spy.created)
        self.assertIsNot(spy.created[0][2], spy.created[1][2])
        self.assertFalse(runtime._loops)

    async def testWorkerProcessesReleaseOnlyTheirOwnPools(self) -> None:
        """
        Verify that each worker closes the transports it creates.

        Returns
        -------
        None
            No return value.
        """

        def worker() -> str:
            """
            Launch a fresh interpreter and read the PID of the verified worker.

            Returns
            -------
            str
                The worker process ID printed by the isolated interpreter.
            """
            with TemporaryDirectory() as directory:
                return subprocess.check_output(
                    [
                        sys.executable,
                        "-B",
                        "-c",
                        (
                            "from tests.http.client.test_runtime import process_probe; "
                            "process_probe()"
                        ),
                    ],
                    text=True,
                    timeout=30,
                    cwd=directory,
                    env=checkout_environment(),
                )

        first, second = await asyncio.gather(
            asyncio.to_thread(worker),
            asyncio.to_thread(worker),
        )
        self.assertNotEqual(int(first), int(second))
        self.assertNotIn(os.getpid(), (int(first), int(second)))

    async def testRealPoolBudgetSurvivesTemporaryAndGenerationOverlap(self) -> None:
        """
        Charge real pools until physical close and let fakes bypass that budget.

        Returns
        -------
        None
            No return value.
        """
        runtime = HttpRuntime()
        entered, release = asyncio.Event(), asyncio.Event()
        old_closed, finish_close = asyncio.Event(), asyncio.Event()
        created = []
        closed = []

        async def factory() -> IHttpTransport:
            """
            Assign a sequence to each physical transport created by either lifetime.

            Returns
            -------
            IHttpTransport
                Transport initialized on the owning event loop.
            """
            sequence = len(created)

            async def close() -> None:
                """
                Hold the temporary transport during close and record the actual release.

                Returns
                -------
                None
                    Record the result in ``closed``.
                """
                if sequence == 0:
                    old_closed.set()
                    await finish_close.wait()
                closed.append(sequence)

            created.append(sequence)
            return _ProbeTransport(close)

        async def perform(*, hold: bool = False, fake: bool = False) -> None:
            """Run either a real or simulated send under the one-connection limit.

            Parameters
            ----------
            hold : bool
                Whether the operation waits at the test barrier.
            fake : bool
                Whether to use the in-memory response path.

            Returns
            -------
            None
                No return value.
            """
            request = runtime.reserve(4, 4, 1)
            try:

                async def exchange(access: Accessor) -> None:
                    """Hold the response and allocate a transport only for real traffic.

                    Parameters
                    ----------
                    access : Accessor
                        Accessor for the admitted test transport.

                    Returns
                    -------
                    None
                        No return value.
                    """
                    if not fake:
                        await access(factory)
                    if hold:
                        entered.set()
                        await release.wait()

                await request.run(exchange)
            finally:
                request.release()

        # A temporary real send can use its only socket through response cleanup.
        temporary = asyncio.create_task(perform(hold=True))
        await entered.wait()
        async with runtime.scope("cli") as owner:
            current = asyncio.create_task(perform())
            await perform(fake=True)
            self.assertEqual(created, [0])
            release.set()
            await old_closed.wait()
            await perform(fake=True)
            self.assertEqual(created, [0])
            finish_close.set()
            await asyncio.gather(current, temporary)
            self.assertEqual(created, [0, 1])

            # Direct requests share the pool while this independent CLI is alive.
            with runtime.dispatch():
                await perform()
            self.assertEqual(created, [0, 1])
            await asyncio.gather(runtime.close(owner), runtime.close(owner))
        self.assertEqual(closed, [0, 1])
        self.assertFalse(runtime._loops)

    async def testConcurrentTemporaryPoolsRespectSocketLimit(self) -> None:
        """
        Retain the socket limit across cancelled and replacement temporary sends.

        Returns
        -------
        None
            Fail unless the operation raises ``asyncio.CancelledError``.
        """
        runtime = HttpRuntime()
        spy = Spy()
        busy = asyncio.Event()
        finish = asyncio.Event()

        async def attempt(*, block: bool) -> None:
            """Reserve and execute one temporary send against a one-socket budget.

            Parameters
            ----------
            block : bool
                Whether to pause the test operation at the barrier.

            Returns
            -------
            None
                No return value.
            """
            slot = runtime.reserve(4, 4, 1)
            try:

                async def exchange(access: Accessor) -> None:
                    """Hold the socket at the first response barrier.

                    Parameters
                    ----------
                    access : Accessor
                        Accessor for the admitted test transport.

                    Returns
                    -------
                    None
                        No return value.
                    """
                    await access(spy.create)
                    if block:
                        busy.set()
                        await finish.wait()

                await slot.run(exchange)
            finally:
                slot.release()

        first = asyncio.create_task(attempt(block=True))
        await busy.wait()
        second = asyncio.create_task(attempt(block=False))
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        self.assertEqual(len(spy.created), 1)
        second.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await second
        replacement = asyncio.create_task(attempt(block=False))
        finish.set()
        await asyncio.gather(first, replacement)
        self.assertEqual(spy.closed, spy.created)
        self.assertEqual(len(spy.created), 2)

    async def testNewGenerationWaitsForOldPhysicalClose(self) -> None:
        """
        Prevent a new generation from opening a pool while its predecessor closes.

        Returns
        -------
        None
            No return value.
        """
        runtime = HttpRuntime()
        finish = asyncio.Event()
        closing = asyncio.Event()
        opened = []

        async def factory() -> IHttpTransport:
            """
            Provide a pool with an observable physical close barrier.

            Returns
            -------
            IHttpTransport
                Transport initialized on the owning event loop.
            """
            number = len(opened)
            opened.append(number)

            async def close() -> None:
                """
                Block release of the first pool until the test permits the next one.

                Returns
                -------
                None
                    No return value.
                """
                if number == 0:
                    closing.set()
                    await finish.wait()

            return _ProbeTransport(close)

        async def request() -> IHttpTransport:
            """
            Acquire the transport under the shared one-connection ceiling.

            Returns
            -------
            IHttpTransport
                Transport initialized on the owning event loop.
            """
            slot = runtime.reserve(4, 0, 1)
            try:
                return await slot.run(lambda access: access(factory))
            finally:
                slot.release()

        async with runtime.scope("cli") as previous:
            await request()
            first_close = asyncio.create_task(runtime.close(previous))
            await closing.wait()
            duplicate_close = asyncio.create_task(runtime.close(previous))
            async with runtime.scope("cli"):
                next_send = asyncio.create_task(request())
                await asyncio.sleep(0)
                await asyncio.sleep(0)
                self.assertEqual(opened, [0])
                self.assertFalse(duplicate_close.done())
                finish.set()
                await asyncio.gather(first_close, duplicate_close, next_send)
        self.assertEqual(opened, [0, 1])
        self.assertFalse(runtime._loops)

    async def testCloseFailurePreservesPrimaryErrorAndCancellation(self) -> None:
        """
        Preserve startup errors and propagate independent cleanup failures.

        Returns
        -------
        None
            Fail unless the operation raises ``RuntimeError``.
        """
        runtime = HttpRuntime()
        closes = []

        async def close() -> None:
            """Record the failed cleanup before surfacing its error.

            Returns
            -------
            None
                Raise ``OSError`` instead of returning a value.

            Raises
            ------
            OSError
                After recording the attempted transport cleanup.
            """
            closes.append(None)
            message = "close failed"
            raise OSError(message)

        async def factory() -> IHttpTransport:
            """
            Construct a transport whose shutdown fails.

            Returns
            -------
            IHttpTransport
                Transport initialized on the owning event loop.
            """
            return _ProbeTransport(close)

        primary = RuntimeError("startup failed")
        with self.assertRaises(RuntimeError) as caught:
            async with runtime.scope("cli"):
                await send(runtime, factory)
                raise primary
        self.assertIs(caught.exception, primary)
        self.assertFalse(runtime._loops)
        self.assertEqual(len(closes), 1)
        with self.assertRaises(OSError):
            async with runtime.scope("cli"):
                await send(runtime, factory)

    async def testRejectedTaskFactoryCannotStrandAnOpenPool(self) -> None:
        """
        Release the pool when the loop refuses to create ordinary application tasks.

        Returns
        -------
        None
            Fail unless the operation raises ``RuntimeError``.
        """
        runtime = HttpRuntime()
        spy = Spy()
        loop = asyncio.get_running_loop()
        previous_factory = loop.get_task_factory()

        def reject(*_args: object, **_kwargs: object) -> Never:
            """
            Reject every subsequent task creation to exercise mandatory cleanup.

            Parameters
            ----------
            *_args : object
                Positional arguments supplied by the caller.
            **_kwargs : object
                Keyword arguments supplied by the caller.

            Returns
            -------
            Never
                The factory raises a runtime error on every new task request.
            """
            message = "No new tasks"
            raise RuntimeError(message)

        async with runtime.scope("cli") as owner:
            await send(runtime, spy.create)
            loop.set_task_factory(reject)
            try:
                with self.assertRaises(RuntimeError):
                    await send(runtime, spy.create)
                await runtime.close(owner)
            finally:
                loop.set_task_factory(previous_factory)
        self.assertEqual(spy.created, spy.closed)
        self.assertFalse(runtime._loops)


class TestHttpRuntimeEntries(TestCase):
    """
    Test HTTP ownership across framework entry points.

    Startup and shutdown hooks exercise overlapping command and worker lifetimes.
    """

    async def testAsgiSiblingCliOverlapAndFinalHook(self) -> None:
        """
        Share a worker pool with a sibling command through the final shutdown hook.

        Returns
        -------
        None
            No return value.
        """
        app = make_application()
        runtime = runtime_for(app)
        spy = Spy()
        ready = asyncio.Event()
        stop = asyncio.Event()
        messages = []
        responses = []

        async def handler(*_args: object) -> IHttpTransport:
            """
            Return the transport that serves this HTTP request or command.

            Parameters
            ----------
            *_args : object
                Positional arguments supplied by the caller.

            Returns
            -------
            IHttpTransport
                Transport initialized on the owning event loop.
            """
            return await send(runtime, spy.create)

        async def receive() -> dict[str, str]:
            """
            Send startup, then hold shutdown until both application entries have run.

            Returns
            -------
            dict[str, str]
                The startup event followed by shutdown once the stop signal arrives.
            """
            if not ready.is_set():
                return {"type": "lifespan.startup"}
            await stop.wait()
            return {"type": "lifespan.shutdown"}

        async def acknowledge(message: dict[str, str]) -> None:
            """Check that the worker closed its pool before acknowledging shutdown.

            Parameters
            ----------
            message : dict[str, str]
                ASGI message emitted by the application.

            Returns
            -------
            None
                Record the result in ``messages``.
            """
            messages.append(message["type"])
            if message["type"] == "lifespan.startup.complete":
                ready.set()
            else:
                self.assertEqual(spy.created, spy.closed)

        async def shutdown(**_kwargs: object) -> None:
            """Make a final outbound call from the command or worker shutdown hook.

            Parameters
            ----------
            **_kwargs : object
                Keyword arguments supplied by the caller.

            Returns
            -------
            None
                Record the result in ``responses``.
            """
            responses.append(await handler())

        app._Application__onStartup = _AsyncCall()
        app._Application__onShutdown = shutdown
        app._Application__kernel_http_asgi = handler
        app._Application__kernel_cli = handler
        server = asyncio.create_task(app({"type": "lifespan"}, receive, acknowledge))
        try:
            await ready.wait()
            responses.append(await app({"type": "http"}, _AsyncCall(), _AsyncCall()))
            responses.append(await app.handleCommand([]))
            self.assertFalse(spy.closed)
        finally:
            stop.set()
            await server
        self.assertEqual(
            messages,
            ["lifespan.startup.complete", "lifespan.shutdown.complete"],
        )
        self.assertEqual(len(spy.created), 1)
        self.assertTrue(all(value is spy.created[0][0] for value in responses))

    async def testAsgiRollbackAndUnexpectedDisconnect(self) -> None:
        """
        Clean up ASGI startup failure, channel loss, cancellation and disconnect.

        Returns
        -------
        None
            No return value.
        """
        for terminal in ("failure", "lifespan.disconnect", "receive_failure", "cancel"):
            with self.subTest(terminal=terminal):
                await self._checkAsgiTermination(terminal)

    async def _checkAsgiTermination(self, terminal: str) -> None:
        """
        Observe ASGI rollback and pool closure for one terminal event.

        Parameters
        ----------
        terminal : str
            Startup failure, transport failure, disconnect or cancellation.

        Returns
        -------
        None
            Record the result in ``acknowledged``.
        """
        app = make_application()
        runtime = runtime_for(app)
        spy = Spy()
        ready = asyncio.Event()
        acknowledged = []

        async def startup(**_kwargs: object) -> None:
            """Open a worker resource before applying the chosen startup outcome.

            Parameters
            ----------
            **_kwargs : object
                Keyword arguments supplied by the caller.

            Returns
            -------
            None
                No return value.
            """
            await send(runtime, spy.create)
            if terminal == "failure":
                message = "startup"
                raise ValueError(message)

        async def ack(message: dict[str, str]) -> None:
            """Verify that rollback precedes the startup failure acknowledgement.

            Parameters
            ----------
            message : dict[str, str]
                ASGI message emitted by the application.

            Returns
            -------
            None
                Record the result in ``acknowledged``.
            """
            acknowledged.append(message["type"])
            if message["type"] == "lifespan.startup.failed":
                self.assertEqual(spy.created, spy.closed)
            ready.set()

        app._Application__onStartup = startup
        receive = partial(receive_terminal, terminal, ready)
        task = asyncio.create_task(app({"type": "lifespan"}, receive, ack))
        if terminal == "cancel":
            await ready.wait()
            task.cancel()
        expected = {"receive_failure": OSError, "cancel": asyncio.CancelledError}
        if terminal in expected:
            with self.assertRaises(expected[terminal]):
                await task
        else:
            await task
        self.assertEqual(spy.created, spy.closed)
        self.assertFalse(runtime._loops)
        if terminal == "failure":
            self.assertEqual(acknowledged, ["lifespan.startup.failed"])

    async def testCliOverlapStartupRollbackAndStaleChild(self) -> None:
        """
        Retire commands independently and reject work from an expired command context.

        Returns
        -------
        None
            Fail unless the operation raises ``ValueError``.
        """
        app = make_application()
        runtime = runtime_for(app)
        spy = Spy()
        started = asyncio.Event()
        release = asyncio.Event()
        late = asyncio.Event()
        children = []

        async def deferred() -> None:
            """
            Attempt a send from the context copied before the second command exited.

            Returns
            -------
            None
                No return value.
            """
            await late.wait()
            await send(runtime, spy.create)

        async def execute(args: list[str]) -> int:
            """
            Overlap commands and let a child continue after its owner exits.

            Parameters
            ----------
            args : list[str]
                Positional arguments supplied by the caller.

            Returns
            -------
            int
                Command exit code.
            """
            await send(runtime, spy.create)
            if args == ["first"]:
                started.set()
                await release.wait()
            else:
                children.append(asyncio.create_task(deferred()))
            return 7

        app._Application__onStartup = _AsyncCall()
        app._Application__onShutdown = _AsyncCall()
        app._Application__kernel_cli = execute
        first = asyncio.create_task(app.handleCommand(["first"]))
        try:
            await started.wait()
            self.assertEqual(await app.handleCommand(["second"]), 7)
            self.assertFalse(spy.closed)
            late.set()
            with self.assertRaises(HttpClosedException):
                await children[0]
        finally:
            release.set()
            await first
        self.assertEqual(len(spy.created), 1)
        self.assertEqual(spy.created, spy.closed)

        async def fail(**_kwargs: object) -> Never:
            """
            Fail command startup after the outbound service has opened its pool.

            Parameters
            ----------
            **_kwargs : object
                Keyword arguments supplied by the caller.

            Returns
            -------
            Never
                Startup raises a value error after opening the outbound connection pool.
            """
            await send(runtime, spy.create)
            message = "startup"
            raise ValueError(message)

        app._Application__onStartup = fail
        with self.assertRaises(ValueError):
            await app.handleCommand([])
        self.assertEqual(spy.created, spy.closed)

    async def testHeadlessCyclesWithAndWithoutReporting(self) -> None:
        """
        Close headless resources with reporting enabled and disabled across reboots.

        Returns
        -------
        None
            No return value.
        """
        for app in (make_application(), reporting_application()[0]):
            app.create = lambda application=app: application
            runtime = runtime_for(app)
            spy = Spy()
            await asyncio.gather(app.boot(), app.boot())
            await send(runtime, spy.create)
            await send(runtime, spy.create)
            self.assertFalse(spy.closed)
            await asyncio.gather(app.aclose(), app.aclose())
            self.assertEqual(len(spy.created), 1)
            self.assertEqual(spy.created, spy.closed)
            await app.boot()
            await send(runtime, spy.create)
            await app.aclose()
            self.assertEqual(len(spy.created), 2)
            self.assertEqual(spy.created, spy.closed)

    async def testDirectHttpDispatchPinsBeforePublishingAndClosesEachSend(self) -> None:
        """
        Pin the eager facade before publishing the directly dispatched HTTP kernel.

        Returns
        -------
        None
            No return value.
        """
        app = make_application()
        app.config = lambda *_args: None
        app._Application__http_disconnect_monitoring = False
        spy = Spy()
        runtime = runtime_for(app)

        async def handler(*_args: object) -> None:
            """Verify that successive ownerless sends use distinct temporary transports.

            Parameters
            ----------
            *_args : object
                Positional arguments supplied by the caller.

            Returns
            -------
            None
                No return value.
            """
            first = await send(runtime, spy.create)
            second = await send(runtime, spy.create)
            self.assertIsNot(first, second)

        async def load() -> SimpleNamespace:
            """
            Publish the test kernel only after observing the eager facade pin.

            Returns
            -------
            SimpleNamespace
                A test kernel exposing both protocol handlers and an empty disconnect
                set.
            """
            self.assertEqual(pin.awaitCount, 1)
            return SimpleNamespace(
                handleASGI=handler,
                handleRSGI=handler,
                disconnectPaths=frozenset,
            )

        app._Application__loadHTTPKernel = load
        pin = _AsyncCall()
        with replace_attribute(Http, "pin", pin):
            app._Application__pending_boot_providers.append(HttpClientProvider(app))
            await app({"type": "http"}, _AsyncCall(), _AsyncCall())
        self.assertEqual(len(spy.created), 2)
        self.assertEqual(spy.created, spy.closed)

    async def testRsgiSynchronousHooksKeepTransportOnSuppliedLoop(self) -> None:
        """
        Open and close an RSGI worker's pool on the server-supplied event loop.

        Returns
        -------
        None
            No return value.
        """
        app = make_application()
        runtime = runtime_for(app)
        spy = Spy()

        async def startup(**_kwargs: object) -> None:
            """Open the pool during native RSGI startup.

            Parameters
            ----------
            **_kwargs : object
                Keyword arguments supplied by the caller.

            Returns
            -------
            None
                No return value.
            """
            await send(runtime, spy.create)

        async def shutdown(**_kwargs: object) -> None:
            """Use the existing pool while RSGI shutdown hooks can still send requests.

            Parameters
            ----------
            **_kwargs : object
                Keyword arguments supplied by the caller.

            Returns
            -------
            None
                No return value.
            """
            await send(runtime, spy.create)
            self.assertFalse(spy.closed)

        app._Application__onStartup = startup
        app._Application__onShutdown = shutdown
        app._Application__kernel_http_rsgi = _AsyncCall()

        def serve() -> None:
            """
            Drive the synchronous RSGI hooks and an intervening request on one loop.

            Returns
            -------
            None
                No return value.
            """
            with asyncio.Runner() as runner:
                loop = runner.get_loop()
                app.__rsgi_init__(loop)
                runner.run(app.__rsgi__(SimpleNamespace(proto="http"), object()))
                app.__rsgi_del__(loop)

        await asyncio.to_thread(serve)
        self.assertEqual(len(spy.created), 1)
        self.assertEqual(spy.created, spy.closed)

    async def testEmbeddedRsgiRetiresPoolOnServeOrStartupFailure(self) -> None:
        """
        Keep the primary embedded-server failure while fully draining its worker.

        Returns
        -------
        None
            No return value.
        """
        for failure in ("startup", "serve"):
            await self._checkEmbeddedFailure(failure)

    async def _checkEmbeddedFailure(self, failure: str) -> None:
        """
        Assert the worker drains its pool and keeps the original error.

        Parameters
        ----------
        failure : str
            Lifecycle stage that raises the original exception.

        Returns
        -------
        None
            No return value.
        """
        app = make_application()
        runtime = runtime_for(app)
        spy = Spy()
        error = ValueError(failure)

        async def startup(**_kwargs: object) -> None:
            """Open a worker transport and optionally fail during embedded startup.

            Parameters
            ----------
            **_kwargs : object
                Keyword arguments supplied by the caller.

            Returns
            -------
            None
                No return value.
            """
            await send(runtime, spy.create)
            if failure == "startup":
                raise error

        async def shutdown(**_kwargs: object) -> Never:
            """
            Use the worker's transport before raising a secondary shutdown error.

            Parameters
            ----------
            **_kwargs : object
                Keyword arguments supplied by the caller.

            Returns
            -------
            Never
                A secondary I/O error follows the worker's final transport request.
            """
            await send(runtime, spy.create)
            message = "secondary"
            raise OSError(message)

        app._Application__onStartup = startup
        app._Application__onShutdown = shutdown
        serve = _AsyncCall(side_effect=error)
        options = ServeOptions(
            root=Path.cwd(),
            host="127.0.0.1",
            port=0,
            interface="rsgi",
            log_level=None,
            mount=None,
            route="/",
            production=False,
        )
        with (
            replace_attribute(embed.Server, "serve", serve),
            self.assertRaises(ValueError) as caught,
        ):
            await serve_embedded(app, options, asyncio.Event())
        self.assertIs(caught.exception, error)
        self.assertEqual(len(spy.closed), 1)
        self.assertEqual(spy.created, spy.closed)

    async def testHeadlessBootFailureRollsBackAndCanRetry(self) -> None:
        """
        Roll back partial headless startup and open a fresh pool on its retry.

        Returns
        -------
        None
            Fail unless the operation raises ``RuntimeError``.
        """
        app = make_application()
        app.create = lambda: app
        runtime = runtime_for(app)
        spy = Spy()
        failure = RuntimeError("provider boot failed")

        async def boot() -> None:
            """
            Allocate in the eager provider and fail only its first boot attempt.

            Returns
            -------
            None
                No return value.
            """
            await send(runtime, spy.create)
            if len(spy.created) == 1:
                raise failure

        app._Application__pending_boot_providers.append(SimpleNamespace(boot=boot))
        with self.assertRaises(RuntimeError) as caught:
            await app.boot()
        self.assertIs(caught.exception, failure)
        self.assertEqual(spy.created, spy.closed)
        await app.boot()
        try:
            await send(runtime, spy.create)
        finally:
            await app.aclose()
        self.assertEqual(spy.created, spy.closed)
        self.assertEqual(len(spy.closed), 2)

    async def testLateHeadlessCleanupCannotCloseTheNextGeneration(self) -> None:
        """
        Prevent an old task's cleanup from retiring a newly booted headless pool.

        Returns
        -------
        None
            Fail unless the operation raises ``HttpClosedException``.
        """
        app = make_application()
        app.create = lambda: app
        runtime = runtime_for(app)
        spy = Spy()
        release = asyncio.Event()
        await app.boot()
        await send(runtime, spy.create)

        async def late_cleanup() -> None:
            """
            Run stale cleanup and verify that its old owner cannot send again.

            Returns
            -------
            None
                No return value.
            """
            await release.wait()
            await app.aclose()
            with self.assertRaises(HttpClosedException):
                await send(runtime, spy.create)

        late = asyncio.create_task(late_cleanup())
        await app.aclose()
        await app.boot()
        try:
            await send(runtime, spy.create)
            release.set()
            await late
            self.assertEqual(len(spy.closed), 1)
        finally:
            release.set()
            await app.aclose()
        self.assertEqual(spy.created, spy.closed)


async def receive_terminal(terminal: str, ready: asyncio.Event) -> dict[str, str]:
    """
    Supply the channel event or error corresponding to the current scenario.

    Parameters
    ----------
    terminal : str
        Event or error to deliver after startup.
    ready : asyncio.Event
        Barrier set after the application acknowledges startup.

    Returns
    -------
    dict[str, str]
        The startup event or the chosen terminal event when delivery succeeds.
    """
    if not ready.is_set():
        return {"type": "lifespan.startup"}
    if terminal == "receive_failure":
        message = "channel"
        raise OSError(message)
    if terminal == "cancel":
        await asyncio.Event().wait()
    return {"type": terminal}


def process_probe() -> None:
    """
    Run from a fresh interpreter, with an actual fork check where supported.

    Returns
    -------
    None
        No return value.
    """
    app = make_application()
    app.config = lambda _key: {"allowed_origins": ["https://worker.example"]}
    manager = HttpManager(app)
    runtime = runtime_for(app)
    spy = Spy()

    async def start() -> None:
        """
        Allocate the parent process's headless pool before worker isolation is checked.

        Returns
        -------
        None
            No return value.
        """
        async with runtime.starting("headless"):
            await send(runtime, spy.create)
            await send_worker_json(manager)

    async def stop() -> None:
        """
        Release the parent's resource in the same interpreter and loop.

        Returns
        -------
        None
            No return value.
        """
        async with runtime.ending("headless"):
            await send_worker_json(manager)

    with asyncio.Runner() as runner:
        runner.run(start())
        if hasattr(os, "fork"):
            child = os.fork()
            if child == 0:
                status = 1
                try:
                    # An inherited executor can leave a future waiting indefinitely.
                    # Terminate the child itself so this regression cannot orphan it.
                    signal.alarm(10)
                    asyncio.run(start_in_child(runtime, spy, manager))
                    status = 0
                finally:
                    os._exit(status)
            _, status = os.waitpid(child, 0)
            if status:
                message = "A forked worker used the parent's pool."
                raise RuntimeError(message)
        runner.run(stop())
        if spy.closed != spy.created:
            message = "The worker did not close its own pool."
            raise RuntimeError(message)
    sys.stdout.write(f"{os.getpid()}\n")


async def start_in_child(runtime: HttpRuntime, spy: Spy, manager: HttpManager) -> None:
    """Open and close one fresh pool in the child and inspect its process identity.

    Parameters
    ----------
    runtime : HttpRuntime
        Application registry that owns this loop state.
    spy : Spy
        Observer recording transport ownership and cleanup.
    manager : HttpManager
        Application-scoped outbound HTTP service.

    Returns
    -------
    None
        No return value.
    """
    async with runtime.scope("cli"):
        await send(runtime, spy.create)
        await send_worker_json(manager)
    if len(spy.closed) != 1 or spy.closed[0][1] != os.getpid():
        message = "Unexpected close in child."
        raise RuntimeError(message)


async def send_worker_json(manager: HttpManager) -> None:
    """Exercise bounded JSON preparation and verify the bytes that reach the fake.

    Parameters
    ----------
    manager : HttpManager
        Application-scoped outbound HTTP service.

    Returns
    -------
    None
        No return value.
    """
    url = "https://worker.example/callback"
    payload = {"pid": os.getpid()}
    async with manager.fake({("POST", url): manager.response(b"")}) as fake:
        await manager.post(url, json=payload)
        fake.assertSentCount(1)
        fake.assertSent(lambda request: json.loads(request.body) == payload)
