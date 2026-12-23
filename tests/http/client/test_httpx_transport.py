# ruff: noqa: PT009, PT027
# Exercise the public executor against test-controlled trust and wire framing.
"""
Test the HTTPX adapter against local HTTP and HTTPS servers.

Each case controls certificate trust, wire framing and connection teardown.
"""

from __future__ import annotations

import asyncio
import ipaddress
import ssl
from contextlib import suppress
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from typing import TYPE_CHECKING
import httpx
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from orionis.http.client.exceptions import (
    HttpDecodeException,
    HttpSizeLimitException,
    HttpTimeoutException,
    HttpTransportException,
)
from orionis.http.client.executor import read_response
from orionis.http.client.manager import HttpManager
from orionis.http.client.request import PreparedRequest
from orionis.http.client.runtime import runtime_for
from orionis.http.client.transports.httpx import HttpxTransport, create_transport
from orionis.support.formatter.exceptions.parser import ExceptionParser
from orionis.test import TestCase
from tests.http.test_support import replace_attribute

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from typing import Never


def _reject_task(_loop: object, _coro: object, **_kwargs: object) -> Never:
    """
    Represent a loop whose custom factory rejects a cleanup task.

    Parameters
    ----------
    _loop : object
        Event loop invoking the test task factory.
    _coro : object
        Coroutine submitted to the rejecting task factory.
    **_kwargs : object
        Keyword arguments supplied by the caller.

    Returns
    -------
    Never
        The custom factory rejects the cleanup task with a runtime error.
    """
    message = "Factory refused."
    raise RuntimeError(message)


def _raise_wire_error(error: httpx.HTTPError, _request: httpx.Request) -> Never:
    """
    Make the HTTPX transport surface a specific controlled wire error.

    Parameters
    ----------
    error : httpx.HTTPError
        Exception to classify for the caller.
    _request : httpx.Request
        Request received by the test transport.

    Returns
    -------
    Never
        The supplied wire error interrupts the HTTPX request.
    """
    raise error


class GatedStream(httpx.AsyncByteStream):
    """
    Expose when HTTPX starts and finishes releasing an exhausted response.

    Events control when an outstanding close can complete.
    """

    def __init__(self) -> None:
        """
        Create close barriers and an invocation count.

        Returns
        -------
        None
            Initialize the fixture state.
        """
        self.entered = asyncio.Event()
        self.release = asyncio.Event()
        self.finished = asyncio.Event()
        self.closes = 0

    async def __aiter__(self) -> AsyncIterator[bytes]:
        """
        Return a single bounded chunk followed by EOF.

        Yields
        ------
        bytes
            One test chunk before end of stream.
        """
        yield b"complete"

    async def aclose(self) -> None:
        """
        Wait for the test to allow final release.

        Returns
        -------
        None
            Update ``closes`` on the test double.
        """
        self.closes += 1
        self.entered.set()
        await self.release.wait()
        self.finished.set()


def _tls_contexts(directory: Path) -> tuple[ssl.SSLContext, ssl.SSLContext]:
    """
    Issue an ephemeral loopback leaf using a CA trusted only by this test.

    Parameters
    ----------
    directory : Path
        Directory containing temporary test files.

    Returns
    -------
    tuple[ssl.SSLContext, ssl.SSLContext]
        Server and client TLS contexts using the test's ephemeral certificate chain.
    """
    ca_key = ec.generate_private_key(ec.SECP256R1())
    leaf_key = ec.generate_private_key(ec.SECP256R1())
    ca_dn = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Test CA")])
    leaf_dn = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Test server")])
    now = datetime.now(UTC)
    period = (
        x509.CertificateBuilder()
        .issuer_name(ca_dn)
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=1))
    )
    ca = (
        period.subject_name(ca_dn)
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .sign(ca_key, hashes.SHA256())
    )
    cert = (
        period.subject_name(leaf_dn)
        .public_key(leaf_key.public_key())
        .serial_number(x509.random_serial_number())
        .add_extension(
            x509.SubjectAlternativeName(
                [x509.IPAddress(ipaddress.ip_address("127.0.0.1"))],
            ),
            critical=False,
        )
        .sign(ca_key, hashes.SHA256())
    )
    cert_path = directory / "server.pem"
    key_path = directory / "server.key"
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(
        leaf_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ),
    )
    server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server.load_cert_chain(cert_path, key_path)
    client = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    client.load_verify_locations(
        cadata=ca.public_bytes(serialization.Encoding.PEM).decode(),
    )
    return server, client


class TestOutboundWire(TestCase):
    """
    Check stream cleanup, pool reuse and strict TLS on the real network stack.

    The server supplies a test-only certificate authority and ephemeral port.
    """

    async def asyncSetUp(self) -> None:
        """
        Start a local HTTP/1.1 listener and create a verified transport.

        Returns
        -------
        None
            Prepare the fixture for each test.
        """
        await super().asyncSetUp()
        with TemporaryDirectory() as tmp:
            server_tls, client_tls = await asyncio.to_thread(_tls_contexts, Path(tmp))
        self.client_tls = client_tls
        self.trickle_bytes = 0
        self.slow = asyncio.Event()
        self.release = asyncio.Event()
        self.connection_ids: list[int] = []
        self.received: list[tuple[bytes, bytes]] = []
        self.connections: dict[int, asyncio.Event] = {}
        self.writers: list[asyncio.StreamWriter] = []
        self.server = await asyncio.start_server(
            self._serve,
            "127.0.0.1",
            0,
            ssl=server_tls,
        )
        port = self.server.sockets[0].getsockname()[1]
        self.base = f"https://127.0.0.1:{port}"
        self.config = SimpleNamespace(
            max_connections=1,
            max_keepalive_connections=1,
            keepalive_expiry=5,
        )
        with replace_attribute(httpx, "create_ssl_context", lambda **_: client_tls):
            self.transport = await create_transport(self.config)
        self.request = PreparedRequest(
            "GET",
            self.base,
            (),
            None,
            (2, 2, 2, 0.2),
            256,
            "crm",
        )

    async def asyncTearDown(self) -> None:
        """
        Close all locally owned sockets and let server handlers finish.

        Returns
        -------
        None
            Clean up the test fixture.
        """
        self.release.set()
        await self.transport.aclose()
        self.server.close()
        await self.server.wait_closed()
        for writer in self.writers:
            writer.close()
        async with asyncio.timeout(5):
            for event in self.connections.values():
                await event.wait()
        await super().asyncTearDown()

    async def _serve(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None:
        """Serve a small set of deterministic framing scenarios on one connection.

        Parameters
        ----------
        reader : asyncio.StreamReader
            Stream used to read the test request.
        writer : asyncio.StreamWriter
            Stream used to send the test response.

        Returns
        -------
        None
            Update ``trickle_bytes`` on the test double.
        """
        stream = len(self.connections) + 1
        done = self.connections[stream] = asyncio.Event()
        self.writers.append(writer)
        try:
            while True:
                head = await reader.readuntil(b"\r\n\r\n")
                start, *fields = head.split(b"\r\n")
                method, target, _ = start.split(b" ")
                path = target.partition(b"?")[0]
                size = next(
                    (
                        int(line.split(b":", 1)[1])
                        for line in fields
                        if line.lower().startswith(b"content-length:")
                    ),
                    0,
                )
                body = await reader.readexactly(size)
                self.received.append((head, body))
                self.connection_ids.append(stream)
                if path == b"/trickle":
                    writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 4096\r\n\r\n")
                    while not self.release.is_set():
                        writer.write(b"x")
                        await writer.drain()
                        self.trickle_bytes += 1
                        await asyncio.sleep(0.02)
                    break
                if path == b"/slow":
                    writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 9\r\n\r\nx")
                    await writer.drain()
                    self.slow.set()
                    await self.release.wait()
                    break
                wire = _wire(path, method, body)
                writer.write(wire)
                await writer.drain()
                if path in {b"/unframed", b"/truncated"}:
                    break
        except asyncio.IncompleteReadError, ConnectionError:
            pass
        finally:
            writer.close()
            with suppress(ConnectionError):
                await writer.wait_closed()
            done.set()

    async def testCookiesKeepaliveFramingAndVerbs(self) -> None:
        """
        Read repeated headers, preserve keepalive and return redirects untouched.

        Returns
        -------
        None
            No return value.
        """
        response = await read_response(
            self.transport,
            replace(self.request, url=self.base + "/cookies"),
        )
        self.assertEqual(response.body(), b"hello")
        self.assertEqual(response.headerValues("Set-Cookie"), ("a=1", "b=2"))
        for media, content in (
            ("application/json", b'{"id":1}'),
            ("application/x-www-form-urlencoded", b"a=1&a=2"),
            ("application/octet-stream", b"\x00\xff"),
        ):
            send = replace(
                self.request,
                method="POST",
                url=self.base + "/echo",
                body=content,
                headers=(("Content-Type", media),),
            )
            self.assertEqual(
                (await read_response(self.transport, send)).body(),
                content,
            )
            self.assertNotIn(b"\r\ncookie:", self.received[-1][0].lower())
            self.assertIn(b"accept-encoding: identity", self.received[-1][0].lower())
        for status in (302, 404, 500):
            url = f"{self.base}/{status}"
            response = await read_response(
                self.transport,
                replace(self.request, url=url),
            )
            self.assertEqual(response.status(), status)
        self.assertEqual(self.connection_ids, [1] * 7)
        await self.transport.aclose()
        async with asyncio.timeout(2):
            await self.connections[1].wait()

    async def testBoundedBodiesAndRecovery(self) -> None:
        """
        Refuse oversized headers/chunks, compression and truncated messages.

        Returns
        -------
        None
            Fail unless the operation raises ``exception``.
        """
        for path, exception in (
            ("/declared", HttpSizeLimitException),
            ("/cookies", HttpSizeLimitException),
            ("/unframed", HttpSizeLimitException),
            ("/encoded", HttpDecodeException),
            ("/truncated", HttpTransportException),
        ):
            send = replace(self.request, url=self.base + path, max_response_bytes=3)
            with self.assertRaises(exception):
                await read_response(self.transport, send)
            ok = await read_response(self.transport, self.request)
            self.assertTrue(ok.ok())
        for method, path in (("GET", "/304"), ("HEAD", "/large")):
            send = replace(self.request, url=self.base + path, method=method)
            self.assertEqual((await read_response(self.transport, send)).body(), b"")
        chunked = replace(self.request, url=self.base + "/chunked-length")
        self.assertEqual((await read_response(self.transport, chunked)).body(), b"abc")

    async def testBlockedReadPoolTimeoutCancellationAndRecovery(self) -> None:
        """
        Cancel an active read after a waiter has exhausted its pool budget.

        Returns
        -------
        None
            Fail unless the operation raises ``HttpTimeoutException``.
        """
        slow = replace(self.request, url=self.base + "/slow")
        blocked = asyncio.create_task(read_response(self.transport, slow))
        async with asyncio.timeout(2):
            await self.slow.wait()
        with self.assertRaises(HttpTimeoutException) as timeout:
            await read_response(self.transport, self.request)
        self.assertEqual(timeout.exception.phase, "pool")
        blocked.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await blocked
        self.release.set()
        self.assertTrue((await read_response(self.transport, self.request)).ok())

    async def testReadTimeoutAndRecovery(self) -> None:
        """
        Read timeout applies to an incomplete response after headers arrive.

        Returns
        -------
        None
            Fail unless the operation raises ``HttpTimeoutException``.
        """
        slow = replace(
            self.request,
            url=self.base + "/slow",
            timeouts=(2, 0.1, 2, 1),
        )
        with self.assertRaises(HttpTimeoutException) as ctx:
            await read_response(self.transport, slow)
        self.assertEqual(ctx.exception.phase, "read")
        self.release.set()
        self.assertTrue((await read_response(self.transport, self.request)).ok())

    async def testCancellationAtEofWaitsForActualStreamRelease(self) -> None:
        """Release the wire stream even when the response is marked closed.

        Returns
        -------
        None
            Fail unless the operation raises ``asyncio.CancelledError``.
        """
        stream = GatedStream()
        raw = httpx.Response(200, stream=stream)
        adapter = HttpxTransport(httpx, httpx.MockTransport(lambda _: raw))
        reader = asyncio.create_task(read_response(adapter, self.request))
        async with asyncio.timeout(3):
            await stream.entered.wait()
            try:
                self.assertTrue(raw.is_closed)
                reader.cancel()
                await asyncio.sleep(0)
                reader.cancel()
                await asyncio.sleep(0)
                self.assertFalse(reader.done())
            finally:
                stream.release.set()
            with self.assertRaises(asyncio.CancelledError):
                await reader
        self.assertTrue(stream.finished.is_set())
        self.assertEqual(stream.closes, 1)

    async def testRejectingTaskFactoryStillClosesResponse(self) -> None:
        """
        Release acquired resources when a custom task factory rejects cleanup.

        Returns
        -------
        None
            No return value.
        """
        stream = GatedStream()
        stream.release.set()
        raw = httpx.Response(200, stream=stream)
        adapter = HttpxTransport(httpx, httpx.MockTransport(lambda _: raw))
        loop = asyncio.get_running_loop()
        factory = loop.get_task_factory()
        try:
            loop.set_task_factory(_reject_task)
            result = await read_response(adapter, self.request)
        finally:
            loop.set_task_factory(factory)
        self.assertEqual(result.body(), b"complete")
        self.assertTrue(stream.finished.is_set())
        self.assertEqual(stream.closes, 1)

    async def testDefaultTrustRejectsThePrivateAuthority(self) -> None:
        """Reject an untrusted certificate and sanitize the reported failure.

        Returns
        -------
        None
            Fail unless the operation raises ``HttpTransportException``.
        """
        external = await create_transport(self.config)
        try:
            with self.assertRaises(HttpTransportException) as ctx:
                await read_response(external, self.request)
        finally:
            await external.aclose()
        self.assertEqual(ctx.exception.category, "connect")
        self.assertIsInstance(ctx.exception.__cause__, ssl.SSLCertVerificationError)
        self.assertEqual(self.received, [])

    async def testQueryReachesTheWireAsQueryOverTls(self) -> None:
        """
        Send the method token, media type, URI parameters and JSON body over TLS.

        Returns
        -------
        None
            No return value.
        """
        policy = {"allowed_origins": [self.base]}
        http = HttpManager(SimpleNamespace(config=lambda _: policy))
        with replace_attribute(
            httpx,
            "create_ssl_context",
            lambda **_: self.client_tls,
        ):
            result = await http.query(
                self.base + "/echo",
                params={"page": "2"},
                json={"active": True},
            )
        self.assertEqual(result.throw().json(), {"active": True})
        self.assertEqual(len(self.received), 1)
        head, body = self.received[0]
        self.assertTrue(head.startswith(b"QUERY /echo?page=2 HTTP/1.1\r\n"))
        self.assertIn(b"content-type: application/json\r\n", head.lower())
        self.assertEqual(body, b'{"active":true}')

    async def testNamedHttpClientSendsTheServicePathToTheWire(self) -> None:
        """Send a named client's request to a plain HTTP listener on its actual port.

        Returns
        -------
        None
            No return value.
        """
        async with await asyncio.start_server(self._serve, "127.0.0.1", 0) as server:
            port = server.sockets[0].getsockname()[1]
            service = f"http://127.0.0.1:{port}/swm-api-net2"
            policy = {
                "allowed_origins": [service],
                "clients": {"api": {"base_url": service}},
            }
            manager = HttpManager(SimpleNamespace(config=lambda _: policy))
            result = await manager.client("api").get("/status", params={"page": "2"})
        self.assertTrue(result.ok())
        self.assertEqual(len(self.received), 1)
        head, _ = self.received[0]
        self.assertEqual(
            head.splitlines()[0],
            b"GET /swm-api-net2/status?page=2 HTTP/1.1",
        )

    async def testManagerDeadlineAndConcurrentCredentialsOnTls(self) -> None:
        """
        Exercise two credential branches and the total budget on a shared pool.

        Returns
        -------
        None
            Fail unless the operation raises ``HttpTimeoutException``.
        """
        configuration = {
            "allowed_origins": [self.base],
            "clients": {"crm": {"base_url": self.base}},
            "max_connections": 1,
            "max_keepalive_connections": 1,
        }
        app = SimpleNamespace(config=lambda _: configuration)
        crm = HttpManager(app).client("crm")
        with replace_attribute(
            httpx,
            "create_ssl_context",
            lambda **_: self.client_tls,
        ):
            async with runtime_for(app).scope("headless"):
                await crm.get("/cookies")
                await asyncio.gather(
                    crm.withToken("alpha").get("/alpha"),
                    crm.withToken("beta").get("/beta"),
                )
                for head, _ in self.received[1:]:
                    target = head.split(b" ", 2)[1][1:]
                    self.assertIn(b"Authorization: Bearer " + target + b"\r\n", head)
                    self.assertNotIn(b"\r\ncookie:", head.lower())
                self.assertEqual(self.connection_ids, [1, 1, 1])
                with self.assertRaises(HttpTimeoutException) as ctx:
                    await crm.deadline(0.4).get("/trickle")
                self.assertEqual(ctx.exception.phase, "deadline")
                self.assertGreaterEqual(self.trickle_bytes, 2)
                self.release.set()
                self.assertTrue((await crm.get("/recovered")).ok())

    async def testSanitizedWireErrorsAndPhaseMapping(self) -> None:
        """
        Render framework diagnostics without leaking request or low-level data.

        Returns
        -------
        None
            No return value.
        """
        secret = "-".join(("NEVER", "PRINT", "THIS"))  # noqa: FLY002
        request = replace(
            self.request,
            url=self.base + "/private/" + secret + "?key=" + secret,
            body=secret.encode(),
            headers=(("Authorization", secret),),
        )
        for error, code in (
            (httpx.ConnectTimeout, "connect"),
            (httpx.WriteTimeout, "write"),
            (httpx.ReadError, "read"),
            (httpx.WriteError, "write"),
            (httpx.RemoteProtocolError, "protocol"),
        ):
            pool = httpx.MockTransport(partial(_raise_wire_error, error(secret)))
            adapter = HttpxTransport(httpx, pool)
            with self.assertLogs("orionis.http.client") as logs:
                try:
                    await read_response(adapter, request)
                except HttpTransportException as failure:
                    self.assertEqual(getattr(failure, "phase", failure.category), code)
                    self.assertNotIn(secret, repr(ExceptionParser(failure).toDict()))
                    self.assertIsNone(failure.__context__)
                else:
                    self.fail("A raw transport error escaped its translation.")
            self.assertNotIn(secret, repr(logs.output))


def _wire(path: bytes, method: bytes, body: bytes) -> bytes:
    """
    Render intentionally precise HTTP/1.1 frames for each test scenario.

    Parameters
    ----------
    path : bytes
        Field path to resolve in the decoded JSON object.
    method : bytes
        HTTP method for this attempt.
    body : bytes
        Payload supplied for this response or request.

    Returns
    -------
    bytes
        Serialized HTTP/1.1 response for the requested test scenario.
    """
    status, fields, content = b"200 OK", b"", b""
    if path == b"/cookies":
        fields = b"Set-Cookie: a=1\r\nSet-Cookie: b=2\r\nTransfer-Encoding: chunked\r\n"
        content = b"2\r\nhe\r\n3\r\nllo\r\n0\r\n\r\n"
    elif path == b"/chunked-length":
        fields = b"Transfer-Encoding: chunked\r\nContent-Length: 10000\r\n"
        content = b"3\r\nabc\r\n0\r\n\r\n"
    elif path in (b"/declared", b"/304") or method == b"HEAD":
        status = b"304 Not Modified" if path == b"/304" else status
        fields = b"Content-Length: 10000\r\n"
    elif path == b"/unframed":
        fields, content = b"Connection: close\r\n", b"oversized"
    elif path == b"/truncated":
        fields, content = b"Content-Length: 3\r\n", b"x"
    elif path == b"/encoded":
        fields = b"Content-Encoding: gzip\r\nContent-Length: 0\r\n"
    elif path == b"/echo":
        fields, content = f"Content-Length: {len(body)}\r\n".encode(), body
    elif path == b"/302":
        status, fields = b"302 Found", b"Location: /elsewhere\r\nContent-Length: 0\r\n"
    else:
        status = {b"/404": b"404 Not Found", b"/500": b"500 Server Error"}.get(
            path,
            status,
        )
        fields = b"Content-Length: 0\r\n"
    return b"HTTP/1.1 " + status + b"\r\n" + fields + b"\r\n" + content
