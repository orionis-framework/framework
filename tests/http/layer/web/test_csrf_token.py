# ruff: noqa: PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.http.layer.web.csrf_token``."""

from types import SimpleNamespace
from orionis.http.layer.web.csrf_token import CSRFTokenMiddleware
from orionis.http.layer.web.exceptions import CSRFTokenMismatchException
from orionis.http.payload.estructures.headers import Headers
from orionis.http.responses import Response
from orionis.session.session import Session
from orionis.test import TestCase
from tests.http.test_request import make_asgi_request


class _Request:
    """Expose request metadata and count body access during CSRF checks."""

    def __init__(self, method: str, headers: list[tuple[str, str]]) -> None:
        """Create a request with a concrete session and an existing CSRF token.

        Parameters
        ----------
        method : str
            HTTP verb checked by the CSRF middleware.
        headers : list[tuple[str, str]]
            Request headers carrying the submitted token.

        Returns
        -------
        None
            Initialize the fixture state.
        """
        self.method = method
        self.scheme = "https"
        self.headers = Headers(headers)
        self.state = SimpleNamespace(session=Session(data={"_csrf_token": "token"}))
        self.bodyReads = 0

    async def data(self) -> dict[str, object]:
        """Count an asynchronous body access and return an empty form.

        Returns
        -------
        dict[str, object]
            An empty form mapping after counting the body read.
        """
        self.bodyReads += 1
        return {}


class _Terminal:
    """Count middleware continuation calls and return a concrete response."""

    def __init__(self) -> None:
        """Initialize the awaited-call counter and outgoing response.

        Returns
        -------
        None
            Initialize ``calls`` and ``response`` on the instance.
        """
        self.calls = 0
        self.response = Response()

    async def __call__(self) -> Response:
        """Record the awaited continuation and return its response.

        Returns
        -------
        Response
            The preset response from the awaited continuation.
        """
        self.calls += 1
        return self.response


class TestCSRFLifecycle(TestCase):
    """Keep token generation and validation consistent for every request method."""

    async def testSafeRequestPublishesTokenAndCookieWithoutReadingBody(self) -> None:
        """Expose the existing session token and issue the HTTPS XSRF cookie.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        request = _Request("GET", [])
        terminal = _Terminal()
        response = await CSRFTokenMiddleware({"xsrf_cookie": True}).handle(
            request,
            terminal,
        )
        self.assertEqual(request.state.csrf_token, "token")
        self.assertEqual(request.bodyReads, 0)
        self.assertEqual(terminal.calls, 1)
        self.assertIs(response, terminal.response)
        self.assertIn("XSRF-TOKEN=token", response.getHeader("set-cookie")[0])
        self.assertIn("Secure", response.getHeader("set-cookie")[0])

    async def testAcceptsMixedCaseFormTypesAndPreservesBoundary(self) -> None:
        """Read tokens from forms independently of media type casing.

        Returns
        -------
        None
            Pass each valid form to its handler exactly once.
        """
        middleware = CSRFTokenMiddleware({})
        for content_type, body in (
            (b"Application/X-Www-Form-Urlencoded; charset=UTF-8", b"_csrf=token"),
            (
                b"Multipart/Form-Data; boundary=MixEd",
                (
                    b'--MixEd\r\nContent-Disposition: form-data; name="csrf_token"'
                    b"\r\n\r\ntoken\r\n--MixEd--\r\n"
                ),
            ),
        ):
            with self.subTest(content_type=content_type):
                request = make_asgi_request(
                    headers=[(b"content-type", content_type)],
                    body=body,
                )
                request.state.session = Session(data={"_csrf_token": "token"})
                terminal = _Terminal()
                await middleware.handle(request, terminal)
                self.assertEqual(terminal.calls, 1)

    async def testIgnoresFormNamesInsideNonFormParameters(self) -> None:
        """Skip non-form bodies even if a parameter mentions a form type.

        Returns
        -------
        None
            Reject missing header tokens before reading the body.
        """
        content_type = 'application/json; profile="multipart/form-data"'
        request = _Request("POST", [("content-type", content_type)])
        terminal = _Terminal()
        with self.assertRaises(CSRFTokenMismatchException):
            await CSRFTokenMiddleware({}).handle(request, terminal)
        self.assertEqual(request.bodyReads, 0)
        self.assertEqual(terminal.calls, 0)

    async def testUnsafeRequestUsesHeaderTokenBeforeReadingBody(self) -> None:
        """Accept matching headers and reject mismatches before calling the handler.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        request = _Request("POST", [("x-csrf-token", "token")])
        terminal = _Terminal()
        middleware = CSRFTokenMiddleware({})
        self.assertIs(await middleware.handle(request, terminal), terminal.response)
        self.assertEqual(request.bodyReads, 0)
        self.assertEqual(terminal.calls, 1)
        request.headers = Headers([("x-csrf-token", "incorrect")])
        with self.assertRaises(CSRFTokenMismatchException):
            await middleware.handle(request, terminal)
        self.assertEqual(terminal.calls, 1)
        self.assertEqual(request.bodyReads, 0)
