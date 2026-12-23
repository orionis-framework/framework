# ruff: noqa: PLR2004, PT009, PT027
# The framework's runner uses native TestCase assertions.
"""
Test detached responses and the strict fixture transport.

The cases exercise the reader used for live HTTP exchanges.
"""

from dataclasses import replace
from orionis.http.client.exceptions import (
    HttpClosedException,
    HttpDecodeException,
    HttpFakeException,
    HttpSizeLimitException,
    HttpStatusException,
    HttpTransportException,
)
from orionis.http.client.executor import read_response
from orionis.http.client.request import PreparedRequest
from orionis.http.client.response import ClientResponse
from orionis.http.client.testing.fake import FakeContext, fake_response
from orionis.test import TestCase


class TestOutboundResponse(TestCase):
    """
    Exercise all status classes, decoders and the in-memory attempt path.

    Cases cover both explicit status checks and lazy body decoding.
    """

    def testStatusAndOrderedHeaders(self) -> None:
        """
        Keep responses inspectable and repeated fields in wire order.

        Returns
        -------
        None
            Fail unless the operation raises ``HttpStatusException``.
        """
        fields = (("Set-Cookie", "first"), ("set-cookie", "second"))
        for status in (100, 200, 201, 299, 302, 399, 400, 499, 500, 599):
            response = ClientResponse(status, fields, b"")
            self.assertEqual(response.status(), status)
            self.assertEqual(response.ok(), status == 200)
            self.assertEqual(response.successful(), 200 <= status < 300)
            self.assertEqual(response.clientError(), 400 <= status < 500)
            self.assertEqual(response.serverError(), status >= 500)
            self.assertEqual(response.failed(), status >= 400)
            self.assertEqual(response.header("SET-COOKIE"), "first")
            self.assertEqual(response.headers(), fields)
            self.assertEqual(response.headerValues("set-cookie"), ("first", "second"))
            self.assertEqual(response.header("x", "fallback"), "fallback")
            if response.failed():
                with self.assertRaises(HttpStatusException) as ctx:
                    response.throw()
                self.assertIs(ctx.exception.response, response)
            else:
                self.assertIs(response.throw(), response)

    def testJsonAndCharset(self) -> None:
        """
        Differentiate decoding failures, nulls and missing object keys.

        Returns
        -------
        None
            Fail unless the operation raises ``KeyError``.
        """
        response = ClientResponse(200, (), b'{"data":{"id":null}}')
        self.assertIsNone(response.json("data.id", default=1))
        self.assertEqual(response.json("data.missing", default=1), 1)
        with self.assertRaises(KeyError):
            response.json("data.missing")
        for data in (b"", b"[NaN]", b"bad", b"\xff"):
            with self.assertRaises(HttpDecodeException):
                ClientResponse(200, (), data).json("key", default=[])
        for charset in ("unknown-codec", "utf-8"):
            fields = (("Content-Type", f"text/plain; charset={charset}"),)
            with self.assertRaises(HttpDecodeException):
                ClientResponse(200, fields, b"\xff").text()
        fields = (("Content-Type", 'text/plain; charset="iso-8859-1"'),)
        self.assertEqual(ClientResponse(200, fields, b"\xe1").text(), "á")

    async def testStrictFixturesUseTheProductionReader(self) -> None:
        """
        Consume a sequence in order, stop at exhaustion and seal on close.

        Returns
        -------
        None
            Fail unless the operation raises ``HttpSizeLimitException``.
        """
        request = PreparedRequest(
            "GET",
            "https://example.test/path",
            (),
            None,
            (1, 1, 1, 1),
            30,
            "test",
        )
        missing = replace(request, url=request.url + "?secret")
        sequence = [
            fake_response({"ok": True}),
            fake_response(b"x" * 31),
            HttpTransportException("read"),
        ]
        fake = FakeContext({(request.method, request.url): sequence})
        sequence.clear()
        response = await read_response(fake, request)
        self.assertTrue(response.json("ok"))
        with self.assertRaises(HttpSizeLimitException):
            await read_response(fake, request)
        with self.assertRaises(HttpTransportException):
            await read_response(fake, request)
        for unexpected in (request, missing):
            with self.assertRaises(HttpFakeException) as ctx:
                await read_response(fake, unexpected)
            self.assertNotIn("secret", str(ctx.exception))
        fake.assertSentCount(5)
        fake.assertSent(lambda item: item is missing)
        with self.assertRaises(AssertionError):
            fake.assertSentCount(0)
        with self.assertRaises(AssertionError):
            fake.assertSent(lambda _: False)
        with self.assertRaises(AssertionError) as assertion:
            fake.assertSent(lambda item: {}[item.url])
        self.assertNotIn(request.url, str(assertion.exception))
        self.assertIsNone(assertion.exception.__context__)
        await fake.aclose()
        with self.assertRaises(HttpClosedException):
            await read_response(fake, request)
        fake.assertSentCount(5)

    async def testFakeEnforcesWireFramingAndBodylessExceptions(self) -> None:
        """
        Validate declared lengths and ignore representation lengths for HEAD/304.

        Returns
        -------
        None
            Fail unless the operation raises ``HttpTransportException``.
        """
        request = PreparedRequest(
            "GET",
            "https://example.test/framing",
            (),
            None,
            (1, 1, 1, 1),
            3,
            "test",
        )
        fixtures = [
            fake_response(b"x", headers={"Content-Length": "2"}),
            fake_response(b"xy", headers={"Content-Length": "1"}),
            fake_response(b"x", headers={"Content-Length": "1, 2"}),
            fake_response(b"x", headers={"Content-Length": "bad"}),
            fake_response(b"x", headers={"Content-Length": "4"}),
            fake_response(b"bar!", headers={"Transfer-Encoding": "chunked"}),
            fake_response(b"foo", headers={"Content-Length": "3, 3"}),
            fake_response(
                b"bar",
                headers={"Transfer-Encoding": "chunked", "Content-Length": "999"},
            ),
            fake_response(b"", status=304, headers={"Content-Length": "999"}),
        ]
        fake = FakeContext(
            {
                ("GET", request.url): fixtures,
                ("HEAD", request.url): fake_response(headers={"Content-Length": "999"}),
            },
        )
        for _ in range(4):
            with self.assertRaises(HttpTransportException) as exc:
                await read_response(fake, request)
            self.assertEqual(exc.exception.category, "protocol")
        for _ in range(2):
            with self.assertRaises(HttpSizeLimitException):
                await read_response(fake, request)
        for content in (b"foo", b"bar", b""):
            self.assertEqual((await read_response(fake, request)).body(), content)
        head = replace(request, method="HEAD")
        self.assertEqual((await read_response(fake, head)).body(), b"")
        await fake.aclose()
