# ruff: noqa: FBT003, PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Keep established public and external protocol names and signatures.
"""Exercise response transport."""

from __future__ import annotations
import asyncio
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, get_ident
from types import SimpleNamespace
from typing import TYPE_CHECKING, TypedDict
from orionis.http import response as factory
from orionis.http.adapters.request.asgi import ASGITransportAdapter
from orionis.http.adapters.request.rsgi import RSGITransportAdapter
from orionis.http.adapters.response.asgi import ASGIResponseAdapter
from orionis.http.adapters.response.ranges import parse_range
from orionis.http.adapters.response.rsgi import RSGIResponseAdapter
from orionis.http.enums.status import HTTPStatus
from orionis.http.responses import FileResponse, Response, StreamingResponse
from orionis.test import TestCase
from tests.http.test_support import make_adapter, replace_attribute

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable, Iterator
    from typing import BinaryIO


class _AsgiEvent(TypedDict, total=False):
    """Derive ``_AsgiEvent`` from ``TypedDict``."""

    type: str
    status: int
    headers: list[tuple[bytes, bytes]]
    body: bytes
    more_body: bool


class _RsgiHeaders:
    """Provide ``getAll`` on the ``_RsgiHeaders`` fixture."""

    def __init__(self) -> None:
        """
        Expose the header accessor required by the RSGI interface.

        Returns
        -------
        None
            No return value.
        """
        self.get_all = self.getAll

    def __iter__(self) -> Iterator[str]:
        """
        Yield the available header names.

        Returns
        -------
        Iterator[str]
            Iterator over the available header names.
        """
        return iter(("X-Test",))

    def getAll(self, _key: str) -> list[str]:
        """
        Return both values of the repeated request header.

        Parameters
        ----------
        _key : str
            Header name requested through the RSGI interface.

        Returns
        -------
        list[str]
            Values belonging to the requested header.
        """
        return ["one", "two"]


def _request(range_header: str | None = None) -> ASGITransportAdapter:
    """
    Build a GET request with an optional byte range.

    Parameters
    ----------
    range_header : str | None
        Optional Range header sent with the request.

    Returns
    -------
    ASGITransportAdapter
        Transport adapter containing the request headers.
    """
    return ASGITransportAdapter(
        {
            "method": "GET",
            "headers": []
            if range_header is None
            else [
                (b"range", range_header.encode("ascii")),
            ],
        },
    )


async def _deliver(
    name: str,
    method: str,
    result: Response,
    range_header: bytes | None = None,
) -> tuple[int, list[tuple[str, str]], bytes]:
    """
    Capture a buffered or empty response through either transport.

    Parameters
    ----------
    name : str
        Transport to exercise.
    method : str
        Request method.
    result : Response
        Response passed to the adapter.
    range_header : bytes or None, optional
        Optional range that must not override a bodyless status.

    Returns
    -------
    tuple
        Wire status, decoded headers and body.
    """
    request = make_adapter([(b"range", range_header)] if range_header else [], method)
    if name == "asgi":
        events: list[_AsgiEvent] = []

        async def send(event: _AsgiEvent) -> None:
            """
            Record one ASGI message.

            Parameters
            ----------
            event : _AsgiEvent
                Event sent by the adapter.

            Returns
            -------
            None
                Keep the original event for inspection.
            """
            events.append(event)

        await ASGIResponseAdapter().send(request, result, None, send)
        start, end = events
        headers = [(k.decode(), v.decode("latin-1")) for k, v in start["headers"]]
        return start["status"], headers, end["body"]

    deliveries = []

    def record(status: int, headers: list[tuple[str, str]], body: bytes = b"") -> None:
        """
        Capture an RSGI response without providing a file or stream path.

        Parameters
        ----------
        status : int
            Selected response status.
        headers : list
            Serialized headers.
        body : bytes, optional
            Content passed to the protocol.

        Returns
        -------
        None
            Record one delivery.
        """
        deliveries.append((status, headers, body))

    protocol = SimpleNamespace(response_empty=record, response_bytes=record)
    await RSGIResponseAdapter().send(request, result, protocol)
    (delivered,) = deliveries
    return delivered


class TestResponseTransport(TestCase):
    """Test response transport."""

    async def testFinalStatusControlsContentAndFraming(self) -> None:
        """
        Check final status precedence over method and buffered content.

        Returns
        -------
        None
            Compare both transports, status mutations and ordinary controls.
        """
        cases = product(
            ("asgi", "rsgi"),
            ("GET", "HEAD"),
            (103, 200, 204, 205, 206, 304),
        )
        for name, method, status in cases:
            for result in (
                Response(b"x").withStatusCode(status),
                factory.json({"ok": True}, status_code=status),
                factory.noContent(status),
            ):
                with self.subTest(
                    adapter=name,
                    method=method,
                    status=status,
                    result=result,
                ):
                    expected = result.getBody() or b""
                    sent, fields, body = await _deliver(name, method, result)
                    self.assertEqual(sent, status)
                    self.assertEqual(
                        body,
                        expected if method == "GET" and status in (200, 206) else b"",
                    )
                    if status == HTTPStatus.RESET_CONTENT:
                        self.assertEqual(dict(fields)["content-length"], "0")
                    elif status in (103, 204, 304):
                        self.assertNotIn("content-length", dict(fields))
                    elif method == "HEAD":
                        self.assertEqual(
                            dict(fields)["content-length"],
                            str(len(expected)),
                        )

    async def testBodylessFramingPreservesRepresentationMetadata(self) -> None:
        """
        Drop conflicting framing without discarding validators or repeated cookies.

        Returns
        -------
        None
            Preserve only a declared representation length on a 304 response.
        """
        cases = product(("asgi", "rsgi"), ("GET", "HEAD"), (103, 204, 205, 304))
        for name, method, status in cases:
            with self.subTest(adapter=name, method=method, status=status):
                result = Response(b"x", headers={"Content-Length": "9", "ETag": '"v1"'})
                result.setHeader("Transfer-Encoding", "chunked")
                result.setHeader("Trailer", "X-Checksum")
                result.addHeader("Set-Cookie", "a=1")
                result.addHeader("Set-Cookie", "b=2")
                result.withStatusCode(status)
                _, fields, body = await _deliver(name, method, result)
                self.assertEqual(body, b"")
                self.assertEqual(dict(fields)["etag"], '"v1"')
                self.assertNotIn("transfer-encoding", dict(fields))
                self.assertNotIn("trailer", dict(fields))
                lengths = [value for key, value in fields if key == "content-length"]
                self.assertEqual(lengths, {205: ["0"], 304: ["9"]}.get(status, []))
                cookies = [value for key, value in fields if key == "set-cookie"]
                self.assertEqual(cookies, ["a=1", "b=2"])
                self.assertEqual(result.getHeader("content-length"), ["9"])

    async def testBodylessFramingNeverSendsAmbiguousLengths(self) -> None:
        """
        Discard invalid 304 lengths and suppress framing for successful CONNECT.

        Returns
        -------
        None
            Confirm both adapters omit unsafe content lengths.
        """
        for name in ("asgi", "rsgi"):
            for method, status, lengths in (
                ("GET", 304, ["-8"]),
                ("GET", 304, ["5", "8"]),
                ("CONNECT", 200, ["8"]),
                ("CONNECT", 205, ["0"]),
            ):
                with self.subTest(adapter=name, method=method, status=status):
                    result = Response(b"unexpected", status_code=status)
                    for length in lengths:
                        result.addHeader("Content-Length", length)
                    sent, fields, body = await _deliver(name, method, result)
                    self.assertEqual((sent, body), (status, b""))
                    self.assertNotIn("content-length", dict(fields))

    async def testBodylessStatusTakesPrecedenceOverFileRanges(self) -> None:
        """
        Keep an empty response from opening a file or dispatching a byte range.

        Returns
        -------
        None
            Verify the original status and permitted file metadata on both transports.
        """
        with TemporaryDirectory() as directory:
            path = Path(directory) / "sample.txt"
            cases = product(("asgi", "rsgi"), ("GET", "HEAD"), (204, 205, 304))
            for name, method, status in cases:
                with self.subTest(adapter=name, method=method, status=status):
                    path.write_bytes(b"sample")
                    result = FileResponse(path, status_code=status)
                    path.unlink()
                    sent, fields, body = await _deliver(
                        name,
                        method,
                        result,
                        b"bytes=0-2",
                    )
                    self.assertEqual((sent, body), (status, b""))
                    self.assertNotIn("content-range", dict(fields))
                    self.assertEqual(
                        dict(fields).get("content-length"),
                        {205: "0", 304: "6"}.get(status),
                    )

    async def testHeadAndFailedDeliveryCloseTransferredSynchronousGenerators(
        self,
    ) -> None:
        """Close a suspended synchronous source even if its async wrapper never starts.

        Returns
        -------
        None
            No return value.
        """
        for protocol_name in ("asgi", "rsgi"):
            for method in ("HEAD", "GET"):
                with self.subTest(protocol=protocol_name, method=method):
                    closed = []

                    def chunks(record: list[bool] = closed) -> Iterator[bytes]:
                        """Retain a source resource until explicit closure.

                        Parameters
                        ----------
                        record : list[bool]
                            Source-owned closure journal.

                        Yields
                        ------
                        bytes
                            Fixed byte chunks.
                        """
                        try:
                            yield b"prepared"
                            yield b"body"
                        finally:
                            record.append(True)

                    async def send(_message: dict) -> None:
                        """Fail after delivery starts.

                        Parameters
                        ----------
                        _message : dict
                            Outgoing ASGI frame.

                        Returns
                        -------
                        None
                            Raise ``ConnectionError`` instead of returning a value.

                        Raises
                        ------
                        BaseException
                            When the asynchronous transport fails after delivery starts.
                        """
                        raise ConnectionError

                    def fail(*_args: object) -> None:
                        """Reject a synchronous transport delivery.

                        Parameters
                        ----------
                        *_args : object
                            RSGI response arguments.

                        Returns
                        -------
                        None
                            Raise ``ConnectionError`` instead of returning a value.

                        Raises
                        ------
                        BaseException
                            When the transport rejects the synchronous send.
                        """
                        raise ConnectionError

                    source = chunks()
                    self.assertEqual(next(source), b"prepared")
                    response = StreamingResponse(source)
                    adapter = ASGITransportAdapter({"method": method})
                    try:
                        with self.assertRaises(ConnectionError):
                            if protocol_name == "asgi":
                                await ASGIResponseAdapter().send(
                                    adapter,
                                    response,
                                    None,
                                    send,
                                )
                            else:
                                await RSGIResponseAdapter().send(
                                    adapter,
                                    response,
                                    SimpleNamespace(
                                        response_empty=fail,
                                        response_stream=fail,
                                    ),
                                )
                        self.assertEqual(closed, [True])
                    finally:
                        source.close()

    async def testHeadClosesUnstartedRegularStreamsOnBothTransports(self) -> None:
        """Release stream-owned resources without advancing a HEAD response body.

        Returns
        -------
        None
            No return value.
        """

        async def check(protocol_name: str) -> None:
            """Keep source observations owned by one protocol scenario.

            Parameters
            ----------
            protocol_name : str
                Adapter variant to exercise.

            Returns
            -------
            None
                No return value.
            """
            with self.subTest(protocol=protocol_name):
                reads = []
                closes = []

                class Source:
                    """Record iterator admission separately from source cleanup."""

                    def __aiter__(self) -> Source:
                        """Return this source without reading a chunk.

                        Returns
                        -------
                        Source
                            The owned iterator.
                        """
                        return self

                    async def __anext__(self) -> bytes:
                        """Reject any attempt to consume the HEAD body.

                        Returns
                        -------
                        bytes
                            Body chunk that a HEAD response must never consume.

                        Raises
                        ------
                        BaseException
                            If the adapter requests a body chunk for a HEAD request.
                        """
                        reads.append(True)
                        raise StopAsyncIteration

                    async def aclose(self) -> None:
                        """Record source cleanup.

                        Returns
                        -------
                        None
                            No return value.
                        """
                        closes.append(True)

                async def send(_message: dict) -> None:
                    """Accept protocol messages without retaining their payloads.

                    Parameters
                    ----------
                    _message : dict
                        Outgoing ASGI response frame.

                    Returns
                    -------
                    None
                        No return value.
                    """
                    return

                def empty(_status: int, _headers: list) -> None:
                    """Accept an empty RSGI response.

                    Parameters
                    ----------
                    _status : int
                        HTTP status code.
                    _headers : list
                        Outgoing headers.

                    Returns
                    -------
                    None
                        No return value.
                    """
                    return

                response = StreamingResponse(Source())
                request = ASGITransportAdapter({"method": "HEAD"})
                if protocol_name == "asgi":
                    await ASGIResponseAdapter().send(request, response, None, send)
                else:
                    await RSGIResponseAdapter().send(
                        request,
                        response,
                        SimpleNamespace(response_empty=empty),
                    )
                self.assertEqual(reads, [])
                self.assertEqual(closes, [True])

        for protocol_name in ("asgi", "rsgi"):
            await check(protocol_name)

    def testRangesCoverPrefixSuffixAndMalformedInput(self) -> None:
        """Parse one bounded interval and ignore malformed or empty intervals.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        cases = {
            None: None,
            "bytes=0-2": (0, 3),
            "bytes=4-": (4, 10),
            "bytes=-3": (7, 10),
            "bytes=-20": (0, 10),
            "bytes=-0": None,
            "bytes=2-99": (2, 10),
            "bytes=10-": None,
            "bytes=5-2": None,
            "bytes=-": None,
            "bytes=1-2,4-5": None,
            "items=1-2": None,
            "bytes=+1-2": None,
            "bytes=1-+2": None,
            "bytes=" + "9" * 5000 + "-": None,
        }
        for value, expected in cases.items():
            with self.subTest(value=value):
                self.assertEqual(parse_range(value, 10), expected)
        self.assertIsNone(parse_range("bytes=0-", 0))

    def testTransportHeadersAndIpv6RemainReadable(self) -> None:
        """Expose duplicate headers and parse the final client port separator.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        asgi = ASGITransportAdapter(
            {
                "headers": [(b"X-Test", b"one"), (b"x-test", b"two")],
                "client": ("::1", 1234),
            },
        )
        scope_headers = _RsgiHeaders()
        rsgi = RSGITransportAdapter(
            SimpleNamespace(
                headers=scope_headers,
                client="::1:1234",
            ),
        )
        for adapter in (asgi, rsgi):
            self.assertEqual(adapter.headers().getAll("x-test"), ["one", "two"])
            self.assertEqual(adapter.client(), "::1")
            self.assertEqual(adapter["port"], 1234)

    async def testFileOpenRunsOutsideTheEventLoop(self) -> None:
        """Open disk streams on a worker thread.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with TemporaryDirectory() as directory:
            path = Path(directory) / "file.txt"
            path.write_bytes(b"abcdef")
            response = FileResponse(path, chunk_size=2)
            open_file = Path.open
            threads = []

            def record_open(file_path: Path, mode: str = "r") -> BinaryIO:
                """
                Record the worker thread before opening the file.

                Parameters
                ----------
                file_path : Path
                    Path of the file to inspect or open.
                mode : str
                    Mode passed to the original file opener.

                Returns
                -------
                BinaryIO
                    Opened binary file handle.
                """
                threads.append(get_ident())
                return open_file(file_path, mode)

            with replace_attribute(Path, "open", record_open):
                chunks = [chunk async for chunk in response.getStream()]
            self.assertEqual(chunks, [b"ab", b"cd", b"ef"])
            self.assertNotEqual(threads, [get_ident()])

    async def testCancellationDuringFileOpenClosesTheHandle(self) -> None:
        """Close a file opened by a worker after its consumer is cancelled.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with TemporaryDirectory() as directory:
            path = Path(directory) / "file.txt"
            path.write_bytes(b"content")
            response = FileResponse(path)
            original_open = Path.open
            loop = asyncio.get_running_loop()
            opened = asyncio.Event()
            release = Event()
            handles = []

            def delayed_open(file_path: Path, mode: str = "r") -> BinaryIO:
                """
                Open the file and wait for the worker to be released.

                Parameters
                ----------
                file_path : Path
                    Path of the file to inspect or open.
                mode : str
                    Mode passed to the original file opener.

                Returns
                -------
                BinaryIO
                    Opened binary file handle.
                """
                file = original_open(file_path, mode)
                handles.append(file)
                loop.call_soon_threadsafe(opened.set)
                release.wait(timeout=5)
                return file

            async def consume() -> list[bytes]:
                """
                Collect the response body from its asynchronous stream.

                Returns
                -------
                list[bytes]
                    Chunks collected in stream order.
                """
                return [part async for part in response.getStream()]

            with replace_attribute(Path, "open", delayed_open):
                task = asyncio.create_task(consume())
                await opened.wait()
                try:
                    for _ in range(2):
                        task.cancel()
                        await asyncio.sleep(0)
                    self.assertFalse(task.done())
                    self.assertFalse(handles[0].closed)
                finally:
                    release.set()
                with self.assertRaises(asyncio.CancelledError):
                    await task
            self.assertTrue(handles[0].closed)

    async def testDisconnectClosesAsgiAndRsgiIterators(self) -> None:
        """Finalize asynchronous streams when the protocol rejects a chunk.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        for protocol_name in ("asgi", "rsgi"):
            closed = []

            async def chunks(
                record: Callable[[bool], None] = closed.append,
            ) -> AsyncIterator[bytes]:
                """
                Yield byte chunks and record when the stream is finalized.

                Parameters
                ----------
                record : Callable[[bool], None]
                    Callback recording the observed lifecycle event.

                Yields
                ------
                bytes
                    Chunks emitted before finalization.
                """
                try:
                    yield b"first"
                    yield b"second"
                finally:
                    record(True)

            async def send(event: _AsgiEvent) -> None:
                """Reject body chunks to simulate a disconnected client.

                Parameters
                ----------
                event : _AsgiEvent
                    Outgoing ASGI message received from the adapter.

                Returns
                -------
                None
                    No return value.

                Raises
                ------
                ConnectionError
                    Raised by this helper to exercise the failure path.
                """
                if event["type"] == "http.response.body":
                    error_msg = "disconnected"
                    raise ConnectionError(error_msg)

            async def send_bytes(_chunk: bytes) -> None:
                """Reject the chunk to simulate a disconnected client.

                Parameters
                ----------
                _chunk : bytes
                    Byte chunk rejected by the protocol.

                Returns
                -------
                None
                    Raise ``ConnectionError`` instead of returning a value.

                Raises
                ------
                ConnectionError
                    Raised by this helper to exercise the failure path.
                """
                error_msg = "disconnected"
                raise ConnectionError(error_msg)

            response = StreamingResponse(chunks())
            with (
                self.subTest(protocol=protocol_name),
                self.assertRaises(ConnectionError),
            ):
                if protocol_name == "asgi":
                    await ASGIResponseAdapter().send(_request(), response, None, send)
                else:

                    def response_stream(
                        _status: int,
                        _headers: list[tuple[str, str]],
                    ) -> SimpleNamespace:
                        """
                        Return a transport that rejects streamed chunks.

                        Parameters
                        ----------
                        _status : int
                            HTTP status supplied when opening the response stream.
                        _headers : list[tuple[str, str]]
                            Response headers supplied when opening the stream.

                        Returns
                        -------
                        SimpleNamespace
                            File or protocol object exposing the required operations.
                        """
                        return SimpleNamespace(send_bytes=send_bytes)

                    protocol = SimpleNamespace(response_stream=response_stream)
                    await RSGIResponseAdapter().send(_request(), response, protocol)
            self.assertEqual(closed, [True])

    async def testDisconnectClosesFileAndRangeHandles(self) -> None:
        """Close streamed files immediately after a failed protocol send.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with TemporaryDirectory() as directory:
            path = Path(directory) / "file.txt"
            path.write_bytes(b"content")
            original_open = Path.open
            for range_header in (None, "bytes=1-3"):
                handles = []

                def record_open(
                    file_path: Path,
                    mode: str = "r",
                    *,
                    record: Callable[[BinaryIO], None] = handles.append,
                ) -> BinaryIO:
                    """
                    Open the file and retain its handle for verification.

                    Parameters
                    ----------
                    file_path : Path
                        Path of the file to inspect or open.
                    mode : str
                        Mode passed to the original file opener.
                    record : Callable[[BinaryIO], None]
                        Callback recording the observed lifecycle event.

                    Returns
                    -------
                    BinaryIO
                        Opened binary file handle.
                    """
                    file = original_open(file_path, mode)
                    record(file)
                    return file

                async def send(event: _AsgiEvent) -> None:
                    """Reject body chunks to simulate a disconnected client.

                    Parameters
                    ----------
                    event : _AsgiEvent
                        Outgoing ASGI message received from the adapter.

                    Returns
                    -------
                    None
                        No return value.

                    Raises
                    ------
                    ConnectionError
                        Raised by this helper to exercise the failure path.
                    """
                    if event["type"] == "http.response.body":
                        error_msg = "disconnected"
                        raise ConnectionError(error_msg)

                response = FileResponse(path)
                with (
                    replace_attribute(Path, "open", record_open),
                    self.assertRaises(ConnectionError),
                ):
                    await ASGIResponseAdapter().send(
                        _request(range_header),
                        response,
                        None,
                        send,
                    )
                self.assertTrue(handles[0].closed)

    async def testCancellationWaitsForFileReadBeforeClosing(self) -> None:
        """Finish a worker read before closing the same file handle.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with TemporaryDirectory() as directory:
            path = Path(directory) / "file.txt"
            path.write_bytes(b"content")
            response = FileResponse(path)
            original_open = Path.open
            loop = asyncio.get_running_loop()
            started = asyncio.Event()
            release = Event()
            finished = Event()
            close_states = []

            def delayed_open(file_path: Path, mode: str = "r") -> SimpleNamespace:
                """
                Open the file and expose a controlled read boundary.

                Parameters
                ----------
                file_path : Path
                    Path of the file to inspect or open.
                mode : str
                    Mode passed to the original file opener.

                Returns
                -------
                SimpleNamespace
                    File or protocol object exposing the required operations.
                """
                file = original_open(file_path, mode)

                def read(size: int) -> bytes:
                    """
                    Wait for release and read bytes from the actual file.

                    Parameters
                    ----------
                    size : int
                        Maximum number of bytes to read.

                    Returns
                    -------
                    bytes
                        Byte content read from the stream.
                    """
                    loop.call_soon_threadsafe(started.set)
                    release.wait(timeout=5)
                    try:
                        return file.read(size)
                    finally:
                        finished.set()

                def close() -> None:
                    """
                    Record whether reading finished and close the actual file.

                    Returns
                    -------
                    None
                        No return value.
                    """
                    close_states.append(finished.is_set())
                    file.close()

                return SimpleNamespace(read=read, close=close)

            async def consume() -> list[bytes]:
                """
                Collect the response body from its asynchronous stream.

                Returns
                -------
                list[bytes]
                    Chunks collected in stream order.
                """
                return [part async for part in response.getStream()]

            with replace_attribute(Path, "open", delayed_open):
                task = asyncio.create_task(consume())
                await started.wait()
                try:
                    for _ in range(2):
                        task.cancel()
                        await asyncio.sleep(0)
                    self.assertFalse(task.done())
                    self.assertEqual(close_states, [])
                    self.assertFalse(finished.is_set())
                finally:
                    release.set()
                with self.assertRaises(asyncio.CancelledError):
                    await task
            self.assertEqual(close_states, [True])

    async def testAsgiRangeUsesPartialContentLength(self) -> None:
        """Send only the requested suffix with matching length metadata.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with TemporaryDirectory() as directory:
            path = Path(directory) / "file.txt"
            path.write_bytes(b"0123456789")
            events = []

            async def send(event: _AsgiEvent) -> None:
                """
                Record the outgoing ASGI event.

                Parameters
                ----------
                event : _AsgiEvent
                    Outgoing ASGI message received from the adapter.

                Returns
                -------
                None
                    No return value.
                """
                events.append(event)

            await ASGIResponseAdapter().send(
                _request("bytes=-3"),
                FileResponse(path),
                None,
                send,
            )
            self.assertEqual(events[0]["status"], 206)
            headers = dict(events[0]["headers"])
            self.assertEqual(headers[b"content-length"], b"3")
            self.assertEqual(headers[b"content-range"], b"bytes 7-9/10")
            self.assertEqual(b"".join(item["body"] for item in events[1:]), b"789")

    async def testRsgiRangeUsesPartialContentLength(self) -> None:
        """Pass the requested interval and length to the RSGI protocol.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with TemporaryDirectory() as directory:
            path = Path(directory) / "file.txt"
            path.write_bytes(b"0123456789")
            calls = []

            def response_file_range(
                status: int,
                headers: list[tuple[str, str]],
                filename: str,
                start: int,
                end: int,
            ) -> None:
                """
                Record the file interval submitted to the RSGI protocol.

                Parameters
                ----------
                status : int
                    HTTP status supplied for the partial response.
                headers : list[tuple[str, str]]
                    Response headers supplied to the protocol.
                filename : str
                    Path of the file sent by the protocol.
                start : int
                    Inclusive starting byte offset.
                end : int
                    Exclusive ending byte offset.

                Returns
                -------
                None
                    No return value.
                """
                calls.append((status, headers, filename, start, end))

            protocol = SimpleNamespace(response_file_range=response_file_range)
            await RSGIResponseAdapter().send(
                _request("bytes=-3"),
                FileResponse(path),
                protocol,
            )
            status, headers, _, start, end = calls[0]
            self.assertEqual((status, start, end), (206, 7, 10))
            self.assertEqual(dict(headers)["content-length"], "3")

    async def testAsgiFinalEventIsOwnedByEachRequest(self) -> None:
        """Keep event mutations local to the protocol callback receiving them.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        adapter = ASGIResponseAdapter()
        bodies = []

        async def send(event: _AsgiEvent) -> None:
            """
            Record and mutate outgoing body messages.

            Parameters
            ----------
            event : _AsgiEvent
                Outgoing ASGI message received from the adapter.

            Returns
            -------
            None
                No return value.
            """
            if event["type"] == "http.response.body":
                bodies.append(event["body"])
                event["body"] = b"changed"

        for _ in range(2):
            await adapter.send(
                ASGITransportAdapter({"method": "HEAD"}),
                Response(),
                None,
                send,
            )
        self.assertEqual(bodies, [b"", b""])
