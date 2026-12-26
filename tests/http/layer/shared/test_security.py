# ruff: noqa: PT009
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.http.layer.shared.security``."""

from orionis.http.adapters.request.rsgi import RSGITransportAdapter
from orionis.http.layer.shared.security import SecurityMiddleware
from orionis.http.responses import Response
from orionis.test import TestCase
from tests.http.test_kernel import _StubRsgiHeaders, _StubRsgiScope
from tests.http.test_support import make_adapter


class _DefaultResponses:
    """Produce plain error responses for middleware assertions."""

    @staticmethod
    async def error(*, status_code: int, content: str, **_kwargs: object) -> Response:
        """Return the requested error status and body.

        Parameters
        ----------
        status_code : int
            HTTP status for the error response.
        content : str
            Body supplied to the error response.
        **_kwargs : object
            Arguments passed to the wrapped callable.

        Returns
        -------
        Response
            An HTTP response with the requested error status and body.
        """
        return Response(status_code=status_code, content=content)


class TestSecurityHeaderChecks(TestCase):
    """Preserve host and header policies across middleware changes."""

    async def testRejectsDuplicateHostHeadersRegardlessOfCase(self) -> None:
        """Reject two Host fields even when their casing differs.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        middleware = SecurityMiddleware({}, _DefaultResponses())
        response = await middleware.handle(
            make_adapter(
                [
                    (b"Host", b"example.com"),
                    (b"host", b"other.example.com"),
                ],
            ),
        )
        self.assertEqual(response.getStatusCode(), 400)

    async def testMatchesExactAndWildcardHosts(self) -> None:
        """Match wildcard suffixes at a domain boundary and retain exact hosts.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        middleware = SecurityMiddleware(
            {"allowed_hosts": ["*.example.com", "internal.local"]},
            _DefaultResponses(),
        )
        for hostname in (
            b"example.com",
            b"api.example.com",
            b"API.EXAMPLE.COM:443",
            b"internal.local",
        ):
            with self.subTest(hostname=hostname):
                self.assertIsNone(
                    await middleware.handle(
                        make_adapter(
                            [
                                (b"host", hostname),
                            ],
                        ),
                    ),
                )
        for hostname in (b"evil-example.com", b"example.com.evil", b"unknown"):
            with self.subTest(hostname=hostname):
                response = await middleware.handle(make_adapter([(b"host", hostname)]))
                self.assertEqual(response.getStatusCode(), 400)

    async def testValidatesCompleteHostBeforeIgnoringThePort(self) -> None:
        """Check the full Host authority in both HTTP transports.

        Returns
        -------
        None
            Accept complete hosts and reject malformed authorities.
        """
        middleware = SecurityMiddleware(
            {"allowed_hosts": ["*.example.com", "::1"]},
            _DefaultResponses(),
        )
        for host, allowed in (
            ("[::1]", True),
            ("[::1]:8443", True),
            ("api.example.com:65535", True),
            ("example.com:65536", False),
            ("example.com:abc", False),
            ("[::1]extra", False),
            ("[::1]:443:80", False),
            ("bad name.example.com", False),
            ("bad..example.com", False),
        ):
            scope = _StubRsgiScope("/")
            scope.headers = _StubRsgiHeaders({"Host": [host]})
            asgi = make_adapter([(b"host", host.encode())])
            for adapter in (asgi, RSGITransportAdapter(scope)):
                with self.subTest(host=host, adapter=type(adapter).__name__):
                    response = await middleware.handle(adapter)
                    if allowed:
                        self.assertIsNone(response)
                    else:
                        self.assertEqual(response.getStatusCode(), 400)

    async def testRetainsHeaderInjectionValidation(self) -> None:
        """Reject carriage returns and line feeds before accepting the request.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        middleware = SecurityMiddleware({}, _DefaultResponses())
        for headers in (
            [(b"x-value", b"text\r\ninvalid")],
            [(b"x-invalid\n", b"text")],
        ):
            response = await middleware.handle(make_adapter(headers))
            self.assertEqual(response.getStatusCode(), 400)
