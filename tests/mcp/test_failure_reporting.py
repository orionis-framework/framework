# ruff: noqa: ANN001, ANN202, PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise central failure delivery through real MCP execution boundaries."""

import asyncio
from contextlib import suppress
from functools import partial
from io import StringIO
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from orionis.auth.exceptions import (
    JwtAuthenticationException,
    JwtRefreshException,
    JwtRequestException,
    JwtStorageException,
)
from orionis.container.container import Container
from orionis.failure.entities.handling import FailureHandling
from orionis.failure.runtime import FailureRuntime, operation
from orionis.http.responses import HTMLResponse
from orionis.mcp.config import McpConfig
from orionis.mcp.protocol.results import CallToolResult
from orionis.mcp.reporting import report
from orionis.mcp.server.primitives import Resource, Server, Tool
from orionis.mcp.streams import OwnedStream
from orionis.mcp.transport.http import McpHttpTransport, _EventFrames
from orionis.mcp.transport.policy import McpHttpPolicy
from orionis.mcp.transport.stdio import McpStdioTransport
from orionis.mcp.transport.standard_io import StandardReader, _finish_write
from orionis.test import TestCase
from orionis.test.clients.mcp import McpTestClient
from tests.mcp.transport.test_stdio import _Reader, _Writer
from tests.mcp.test_streams import _Source


class _FailureContainer(Container):
    """Keep test runtime registration separate from application services."""


class _Handler:
    """Observe the original errors and the unmodified contextual hook contract."""

    def __init__(self) -> None:
        """Initialize the failure, report and result collections.

        Returns
        -------
        None
            Initialize the fixture state.
        """
        self.events = []
        self.reports = []
        self.results = []

    async def handleFailure(self, exception, context) -> FailureHandling:
        """Record the failure and select its logging callback.

        Parameters
        ----------
        exception : BaseException
            Exception delivered by the failure runtime.
        context : FailureContext
            Context passed to the failure hook.

        Returns
        -------
        FailureHandling
            A plan that logs unexpected MCP failures when reporting is allowed.
        """
        self.events.append((exception, context))

        async def log() -> None:
            """Record the exception selected for logging.

            Returns
            -------
            None
                Record the result in ``self.reports``.
            """
            self.reports.append(exception)

        return FailureHandling(
            logging=log if not context.expected and context.reporting_allowed else None,
        )

    async def handleResult(self, value, context) -> None:
        """Record the result with its handling context.

        Parameters
        ----------
        value : object
            Value supplied to the handler.
        context : FailureContext
            Context passed to the failure hook.

        Returns
        -------
        None
            Record the result in ``self.results``.
        """
        self.results.append((value, context))


class _BrokenTool(Tool):
    """Raise an internal error from a tool handler."""

    name = "broken"

    async def handle(self):
        """Raise a tool execution error.

        Returns
        -------
        Never
            A value error prevents the tool from returning a result.

        Raises
        ------
        ValueError
            When the tool executes.
        """
        message = "private-tool-detail"
        raise ValueError(message)


class _DeclaredFailure(Tool):
    """Return a tool result with its error flag set."""

    name = "declared"

    async def handle(self):
        """Return a tool result with a declared error.

        Returns
        -------
        CallToolResult
            An empty tool result with its error flag set.
        """
        return CallToolResult(content=(), isError=True)


class _GroupedFailure(Tool):
    """Raise an exception group containing a cancellation."""

    name = "grouped"

    async def handle(self):
        """Raise the grouped execution and cancellation errors.

        Returns
        -------
        Never
            An exception group propagates both execution failure and cancellation.

        Raises
        ------
        BaseExceptionGroup
            When the handler groups failure and cancellation.
        """
        message = "mixed-control-flow"
        raise BaseExceptionGroup(message, [ValueError(), asyncio.CancelledError()])


class _BrokenResource(Resource):
    """Raise an I/O error while reading a resource."""

    name = "broken-resource"
    uri = "memory://broken"

    async def handle(self):
        """Raise a resource read error.

        Returns
        -------
        Never
            An I/O error interrupts the resource read.

        Raises
        ------
        OSError
            When the resource is read.
        """
        message = "private-resource-detail"
        raise OSError(message)


class _Server(Server):
    """Register failing handlers for central failure delivery."""

    name = "Failure delivery"
    tools = (_BrokenTool, _DeclaredFailure, _GroupedFailure)
    resources = (_BrokenResource,)


class _NoDispatchStdio(McpStdioTransport):
    """Reach the real EOF drain with deterministic failing child cleanup."""

    async def _readLoop(self, reader, writer) -> None:
        """Start two failing cleanup tasks before reporting end of input.

        Parameters
        ----------
        reader : object
            Input stream supplied by the transport.
        writer : object
            Output stream supplied by the transport.

        Returns
        -------
        None
            No return value.
        """
        del reader, writer
        ready = asyncio.Queue()

        async def child(label):
            """Wait for cancellation and raise the labeled cleanup error.

            Parameters
            ----------
            label : str
                Identifier for the cleanup failure.

            Returns
            -------
            Never
                Cancellation triggers a cleanup error carrying the child label.

            Raises
            ------
            RuntimeError
                When the task is cancelled.
            """
            ready.put_nowait(label)
            try:
                await asyncio.Event().wait()
            finally:
                raise RuntimeError(label)

        for label in ("first-cleanup", "second-cleanup"):
            task = asyncio.create_task(child(label))
            self._active[label] = task
            task.add_done_callback(partial(self._done, label))
        await ready.get()
        await ready.get()


class TestMcpFailureReporting(TestCase):
    """Keep public protocol results stable while delivering every failure."""

    async def asyncSetUp(self) -> None:
        """Activate a runtime with real container dispatch and a recording handler.

        Returns
        -------
        None
            Prepare the fixture for each test.
        """
        self.app = _FailureContainer()
        self.handler = _Handler()
        self.runtime = FailureRuntime(self.app, self.handler)
        self.app._failure_runtime = self.runtime
        self.owner = object()
        self.runtime.activate(self.owner)
        self.client = McpTestClient(self.app, _Server)

    async def asyncTearDown(self) -> None:
        """Drain owned reporting and remove the isolated container instance.

        Returns
        -------
        None
            Clean up the test fixture.
        """
        await self.runtime.drain()
        self.runtime.deactivate(self.owner)
        Container._instances.pop(_FailureContainer, None)

    async def testEmbeddedContainerPreventsRecursiveLogging(self) -> None:
        """Use the runtime guard when a standalone embedder logs another error.

        Returns
        -------
        None
            No return value.
        """
        primary = ValueError("private primary")
        secondary = OSError("private secondary")
        events = []
        logs = []

        async def log() -> None:
            """Report a second error while logging the primary failure.

            Returns
            -------
            None
                Record the result in ``logs``.
            """
            logs.append(primary)
            await report(secondary, embedder)

        async def handle_failure(exception, context) -> FailureHandling:
            """Record the failure and attach the reentrant logging callback.

            Parameters
            ----------
            exception : BaseException
                Exception delivered by the failure runtime.
            context : FailureContext
                Context passed to the failure hook.

            Returns
            -------
            FailureHandling
                A failure plan that calls the reentrant logger.
            """
            events.append((exception, context))
            return FailureHandling(logging=log)

        async def get_handler():
            """Return the embedded application's failure hook.

            Returns
            -------
            SimpleNamespace
                An application handler exposing the recorded failure hook.
            """
            return SimpleNamespace(handleFailure=handle_failure)

        embedder = SimpleNamespace(
            call=self.app.call,
            getExceptionHandler=get_handler,
        )
        diagnostic = StringIO()
        with patch("sys.stderr", diagnostic):
            await report(primary, embedder)
        self.assertEqual([error for error, _ in events], [primary])
        self.assertEqual(logs, [primary])
        self.assertEqual(events[0][1].flow, "mcp")
        self.assertIsNotNone(events[0][1].event_id)
        self.assertNotIn("private", diagnostic.getvalue())
        self.assertIn("OSError", diagnostic.getvalue())

    async def testToolFailureReachesHandlerWithoutLeakingIntoProtocol(self) -> None:
        """Observe the tool's original exception and preserve sanitized results.

        Returns
        -------
        None
            No return value.
        """
        response = await self.client.tool("broken")
        self.assertTrue(response.message["result"]["isError"])
        self.assertNotIn("private-tool-detail", str(response.message))
        self.assertEqual(len(self.handler.events), 1)
        error, context = self.handler.events[0]
        self.assertIs(type(error), ValueError)
        self.assertIs(self.handler.reports[0], error)
        self.assertEqual((context.flow, context.operation), ("mcp", "tools/call"))

    async def testTranslatedResourceFailureReportsOriginalOnce(self) -> None:
        """Deduplicate a resource error across its protocol translation.

        Returns
        -------
        None
            No return value.
        """
        response = await self.client.request(
            "resources/read",
            {"uri": "memory://broken"},
        )
        self.assertEqual(response.message["error"]["code"], -32603)
        self.assertEqual(len(self.handler.events), 1)
        self.assertIs(type(self.handler.events[0][0]), OSError)

    async def testDeclaredToolFailureIsAResultWithoutFakeException(self) -> None:
        """Deliver explicit isError results through the result hook only.

        Returns
        -------
        None
            No return value.
        """
        response = await self.client.tool("declared")
        self.assertTrue(response.message["result"]["isError"])
        self.assertEqual(self.handler.events, [])
        self.assertEqual(self.handler.reports, [])
        self.assertEqual(self.handler.results[0][0], "tool_error")

    async def testExpectedProtocolFailureIsObservedWithoutErrorLog(self) -> None:
        """Classify client mistakes without logging a server error.

        Returns
        -------
        None
            No return value.
        """
        response = await self.client.request("tools/call", {"name": "absent"})
        self.assertIn("error", response.message)
        self.assertEqual(len(self.handler.events), 1)
        self.assertTrue(self.handler.events[0][1].expected)
        self.assertEqual(self.handler.reports, [])

    async def testHttpTransportConsumesFailureOnlyAfterReportingOriginal(self) -> None:
        """Observe a transport failure before returning a sanitized response.

        Returns
        -------
        None
            No return value.
        """
        transport = object.__new__(McpHttpTransport)
        transport._app = self.app
        transport._active = 0
        transport._origins = frozenset()
        request = SimpleNamespace(method="POST", headers=None)
        response = await transport.handle(request)
        self.assertEqual(response.getStatusCode(), 500)
        self.assertEqual(len(self.handler.events), 1)
        self.assertEqual(self.handler.events[0][1].phase, "request")
        self.assertNotIn("AttributeError", response.getBody().decode())

    async def testResponseCleanupPreservesCancellationAndOrdinaryPrimary(self) -> None:
        """Never replace cleanup cancellation with a response construction error.

        Returns
        -------
        None
            No return value.
        """
        transport = object.__new__(McpHttpTransport)
        transport._app = self.app
        cases = (
            (ValueError("response"), OSError("cleanup"), False),
            (ValueError("response"), asyncio.CancelledError(), True),
            (asyncio.CancelledError(), OSError("cleanup"), False),
        )
        for original, cleanup, use_cleanup in cases:
            with self.subTest(original=type(original), cleanup=type(cleanup)):
                events = SimpleNamespace(aclose=AsyncMock(side_effect=cleanup))
                expected = cleanup if use_cleanup else original
                with (
                    patch(
                        "orionis.mcp.transport.http.EventStreamResponse",
                        side_effect=original,
                    ),
                    self.assertRaises(type(expected)) as caught,
                ):
                    await transport._streamResponse(events, 200)
                self.assertIs(caught.exception, expected)
                events.aclose.assert_awaited_once()

    async def testStreamCleanupDistinguishesCallerAndInternalCancellation(self) -> None:
        """
        Drain cleanup while preserving real caller cancellation and primary errors.

        Returns
        -------
        None
            Observe the original once and never turn internal cancellation into
            caller cancellation, including an earlier consumed cancellation.
        """
        for mode in ("caller", "internal", "consumed", "pending"):
            with self.subTest(mode=mode):
                self.handler.events.clear()
                self.handler.reports.clear()
                original = ValueError("producer")
                source = _Source()
                source.release.clear()
                if mode in ("internal", "consumed"):
                    source.aclose = AsyncMock(side_effect=asyncio.CancelledError())
                elif mode == "pending":
                    source.release.set()

                async def consume(source: _Source, mode: str) -> None:
                    """
                    Start an independent stream operation after optional cancellation.

                    Parameters
                    ----------
                    source : _Source
                        Producer with controlled cleanup.
                    mode : str
                        Cancellation scenario owned by this task.

                    Returns
                    -------
                    None
                        Propagate the owned stream outcome to the caller.
                    """
                    if mode in ("consumed", "pending"):
                        asyncio.current_task().cancel()
                    if mode == "consumed":
                        with suppress(asyncio.CancelledError):
                            await asyncio.sleep(0)
                    with operation(self.app, flow="mcp", isolated=True):
                        await anext(OwnedStream(source))

                with patch.object(
                    _Source,
                    "__anext__",
                    AsyncMock(side_effect=original),
                ) as read:
                    owner = asyncio.create_task(consume(source, mode))
                    if mode == "caller":
                        await source.closing.wait()
                        owner.cancel()
                        source.release.set()
                    expected = (
                        asyncio.CancelledError
                        if mode in ("caller", "pending")
                        else ValueError
                    )
                    with self.assertRaises(expected) as caught:
                        await owner
                self.assertEqual(owner.cancelled(), mode in ("caller", "pending"))
                if mode in ("caller", "pending"):
                    self.assertEqual(source.closes, 1)
                else:
                    self.assertIs(caught.exception, original)
                    source.aclose.assert_awaited_once()
                errors = [] if mode == "pending" else [original]
                self.assertEqual([error for error, _ in self.handler.events], errors)
                self.assertEqual(self.handler.reports, errors)
                if mode == "pending":
                    read.assert_not_awaited()
                else:
                    self.assertEqual(self.handler.events[0][1].phase, "stream")

    async def testCancelledResponseReportingReleasesAdmission(self) -> None:
        """Release the stream slot when cancellation interrupts the app handler.

        Returns
        -------
        None
            Fail unless the operation raises ``asyncio.CancelledError``.
        """
        transport = object.__new__(McpHttpTransport)
        transport._app = self.app
        transport._active = 1
        source = SimpleNamespace(aclose=AsyncMock())
        events = _EventFrames(source, transport._release)
        entered = asyncio.Event()

        async def stalled(_handler, exception, context):
            """Pause failure handling until the caller cancels it.

            Parameters
            ----------
            _handler : _Handler
                Handler bound by the patch.
            exception : BaseException
                Exception delivered by the failure runtime.
            context : FailureContext
                Context passed to the failure hook.

            Returns
            -------
            None
                No return value.
            """
            del exception, context
            entered.set()
            await asyncio.Event().wait()

        with (
            patch(
                "orionis.mcp.transport.http.EventStreamResponse",
                side_effect=ValueError("response"),
            ),
            patch.object(_Handler, "handleFailure", stalled),
        ):
            task = asyncio.create_task(transport._streamResponse(events, 200))
            await asyncio.wait_for(entered.wait(), 1)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        source.aclose.assert_awaited_once()
        self.assertEqual(transport._active, 0)

    async def testStdioEofObservesBothCleanupFailuresWithoutOutput(self) -> None:
        """Inspect every drained task when input ends with active requests.

        Returns
        -------
        None
            No return value.
        """
        transport = _NoDispatchStdio(
            self.app,
            self.client.dispatcher.server,
            McpConfig(),
            self.client.dispatcher.bus,
        )
        await transport.run(None, None)
        await self.runtime.drain()
        self.assertCountEqual(
            [str(error) for error, _ in self.handler.events],
            ["first-cleanup", "second-cleanup"],
        )
        self.assertEqual(transport._active, {})
        self.assertFalse(transport._running)

    async def testStreamPreservesPrimaryAndObservesCleanup(self) -> None:
        """Keep the producer exception when finalizing the source also fails.

        Returns
        -------
        None
            Fail unless the operation raises ``ValueError``.
        """
        for chaining in ("explicit", "implicit", "suppressed"):
            with self.subTest(chaining=chaining):
                self.handler.events.clear()
                primary = ValueError("producer")
                cause = LookupError("original producer cause")
                primary.__context__ = cause
                if chaining == "explicit":
                    primary.__cause__ = cause
                elif chaining == "suppressed":
                    primary.__suppress_context__ = True
                chain = (
                    primary.__cause__,
                    primary.__context__,
                    primary.__suppress_context__,
                )
                secondary = OSError("cleanup")

                class Source:
                    """Fail during both iteration and cleanup."""

                    def __aiter__(self) -> Source:
                        """Return the failing asynchronous source.

                        Returns
                        -------
                        Source
                            The source itself as the asynchronous iterator.
                        """
                        return self

                    async def __anext__(self, error=primary) -> object:
                        """Raise the original producer error.

                        Parameters
                        ----------
                        error : BaseException
                            Error captured by the source.

                        Returns
                        -------
                        object
                            The item that the failing producer could not deliver.

                        Raises
                        ------
                        BaseException
                            When iteration reaches the producer failure.
                        """
                        raise error

                    async def aclose(self, error=secondary):
                        """Raise the secondary cleanup error.

                        Parameters
                        ----------
                        error : BaseException
                            Error captured by the source.

                        Returns
                        -------
                        Never
                            The secondary cleanup error interrupts source closure.

                        Raises
                        ------
                        BaseException
                            When the source closes.
                        """
                        raise error

                with (
                    operation(self.app, flow="mcp"),
                    self.assertRaises(ValueError) as caught,
                ):
                    await anext(OwnedStream(Source()))
                self.assertIs(caught.exception, primary)
                self.assertEqual(
                    (
                        primary.__cause__,
                        primary.__context__,
                        primary.__suppress_context__,
                    ),
                    chain,
                )
                self.assertEqual(
                    [error for error, _ in self.handler.events],
                    [primary, secondary],
                )
                self.assertEqual(
                    self.handler.events[1][1].parent_event_id,
                    self.handler.events[0][1].event_id,
                )

    async def testInactiveRuntimeDoesNotReportNewFailures(self) -> None:
        """Exclude the interval before successful startup and after shutdown.

        Returns
        -------
        None
            No return value.
        """
        self.runtime.deactivate(self.owner)
        response = await self.client.tool("broken")
        self.assertTrue(response.message["result"]["isError"])
        self.assertEqual(self.handler.events, [])
        self.assertEqual(self.handler.reports, [])

    async def testCancelledWriterStillReportsItsLateIoFailure(self) -> None:
        """Observe an OS write error after its original waiter was cancelled.

        Returns
        -------
        None
            No return value.
        """
        error = BrokenPipeError("late-write")
        future = asyncio.get_running_loop().create_future()
        future.cancel()
        with operation(self.app, flow="mcp", operation="stdio"):
            _finish_write(future, error, self.runtime)
            await self.runtime.drain()
        self.assertTrue(future.cancelled())
        self.assertEqual([event[0] for event in self.handler.events], [error])

    async def testMixedExceptionGroupKeepsIdentityAndPropagates(self) -> None:
        """Observe a mixed group without sanitizing away cancellation members.

        Returns
        -------
        None
            Fail unless the operation raises ``BaseExceptionGroup``.
        """
        with self.assertRaises(BaseExceptionGroup) as caught:
            await self.client.tool("grouped")
        self.assertEqual(
            [event[0] for event in self.handler.events],
            [caught.exception],
        )
        self.assertIsInstance(caught.exception.exceptions[1], asyncio.CancelledError)

    async def testStdioFramingReportsBeforeReturningOriginalWireError(self) -> None:
        """Observe malformed input while preserving the JSON-RPC parse response.

        Returns
        -------
        None
            No return value.
        """
        reader, writer = _Reader(), _Writer()
        transport = McpStdioTransport(
            self.app,
            self.client.dispatcher.server,
            McpConfig(),
            self.client.dispatcher.bus,
        )
        task = asyncio.create_task(transport.run(reader, writer))
        reader.queue.put_nowait(b"{invalid}\n")
        try:
            async with asyncio.timeout(2):
                response = await writer.queue.get()
            self.assertEqual(response["error"]["code"], -32700)
            self.assertEqual(len(self.handler.events), 1)
            self.assertTrue(self.handler.events[0][1].expected)
            self.assertEqual(self.handler.reports, [])
        finally:
            reader.queue.put_nowait(b"")
            await task

    async def testMalformedCancellationRemainsSilentAndObserved(self) -> None:
        """Keep cancellation notifications response-free even when malformed.

        Returns
        -------
        None
            No return value.
        """
        reader, writer = _Reader(), _Writer()
        transport = McpStdioTransport(
            self.app,
            self.client.dispatcher.server,
            McpConfig(),
            self.client.dispatcher.bus,
        )
        reader.queue.put_nowait(
            b'{"jsonrpc":"2.0","method":"notifications/cancelled",'
            b'"params":{"requestId":[]}}\n',
        )
        reader.queue.put_nowait(b"")
        await transport.run(reader, writer)
        self.assertEqual(writer.writes, [])
        self.assertEqual(len(self.handler.events), 1)
        self.assertTrue(self.handler.events[0][1].expected)

    async def testHttpPolicyReportsRejectedHtmlAsResult(self) -> None:
        """Observe an invalid protocol response without manufacturing an error.

        Returns
        -------
        None
            No return value.
        """
        policy = McpHttpPolicy(self.app, McpConfig())
        response = await policy.response(HTMLResponse("Unexpected browser body"))
        self.assertEqual(response.getStatusCode(), 403)
        self.assertEqual(self.handler.events, [])
        self.assertEqual(self.handler.results[0][0], "response_rejected")

    async def testJwtErrorsKeepStatusChallengesAndReporting(self) -> None:
        """Report storage outages and preserve the challenge of each bearer error.

        Returns
        -------
        None
            Check HTTP headers, response status and error reporting for MCP.
        """
        policy = McpHttpPolicy(self.app, McpConfig())
        for error, status, challenge, expected in (
            (
                JwtAuthenticationException("invalid"),
                401,
                'Bearer error="invalid_token"',
                True,
            ),
            (
                JwtRequestException("ambiguous"),
                400,
                'Bearer error="invalid_request"',
                True,
            ),
            (JwtRefreshException("expired"), 400, None, True),
            (JwtStorageException("unavailable"), 503, None, False),
        ):
            with self.subTest(status=status):
                response = await policy.exception(error, None)
                self.assertEqual(response.getStatusCode(), status)
                self.assertEqual(
                    response.getHeader("Cache-Control"),
                    ["no-store, private"],
                )
                self.assertEqual(
                    response.getHeader("WWW-Authenticate"),
                    [challenge] if challenge else None,
                )
                self.assertEqual(policy.isExpectedFailure(error), expected)
                self.assertEqual(self.handler.events[-1][1].expected, expected)
        self.assertIn(error, self.handler.reports)

    async def testClosingReaderObservesAnUnreadThreadFailure(self) -> None:
        """Retain a daemon error even if shutdown wins before the next read.

        Returns
        -------
        None
            No return value.
        """
        error = ValueError("unread-stdin")

        class BrokenInput:
            """Raise a read error from the standard input worker."""

            def readline(self, limit):
                """Raise the pending input error on the reader thread.

                Parameters
                ----------
                limit : int
                    Requested maximum line length.

                Returns
                -------
                Never
                    The reader thread raises the pending input error before delivering a
                    line.

                Raises
                ------
                ValueError
                    When the worker requests another line.
                """
                del limit
                raise error

        reader = StandardReader(BrokenInput(), 128, runtime=self.runtime)
        try:
            async with asyncio.timeout(2):
                # Observe queue admission without transferring it to readline().
                self.assertIs(await reader._queue.get(), error)
        finally:
            reader.close()
        await self.runtime.drain()
        self.assertEqual([event[0] for event in self.handler.events], [error])

    async def testInternalProtocolFailureRemainsAnUnexpectedError(self) -> None:
        """Keep server response failures distinct from expected client mistakes.

        Returns
        -------
        None
            No return value.
        """
        client = McpTestClient(self.app, _Server, McpConfig(max_response_size=1))
        response = await client.request("tools/list")
        self.assertEqual(response.message["error"]["code"], -32603)
        self.assertEqual(len(self.handler.events), 1)
        error, context = self.handler.events[0]
        self.assertFalse(context.expected)
        self.assertEqual(self.handler.reports, [error])
