# ruff: noqa: PT009, PT027, S704
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise default response cache."""

from __future__ import annotations
import asyncio
import json
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING
from markupsafe import Markup
from orionis.http.default.responses import DefaultResponses
from orionis.test import TestCase
from orionis.view.engine import Jinja2Engine
from orionis.view.environment import ViewEnvironment

if TYPE_CHECKING:
    from orionis.http.responses import FileResponse


class _DefaultFixture:
    """Expose configuration and maintenance status to the kernel."""

    __slots__ = ("basePath", "directory", "settings")

    def __init__(self, directory: Path) -> None:
        """
        Store the public directory and application configuration.

        Parameters
        ----------
        directory : Path
            Public directory containing the test assets.

        Returns
        -------
        None
            No return value.
        """
        self.directory = directory
        self.basePath = directory
        self.settings = {
            "app.name": "Example",
            "app.locale": "en",
            "app.maintenance": False,
            "app.debug": True,
            "app.env": "testing",
            "app.interface": "asgi",
            "view": {
                "paths": [str(directory)],
                "cache_path": None,
                "autoescape": True,
                "auto_reload": False,
            },
        }

    def config(self, key: str) -> object:
        """
        Return the requested configuration value.

        Parameters
        ----------
        key : str
            Configuration key to retrieve.

        Returns
        -------
        object
            Stored configuration value.
        """
        return self.settings[key]

    def underMaintenance(self) -> bool:
        """Return the maintenance state configured for the response tests.

        Returns
        -------
        bool
            Whether health responses should report maintenance mode.
        """
        return self.settings["app.maintenance"]

    def storageAppPublic(self) -> Path:
        """
        Return the public asset directory.

        Returns
        -------
        Path
            Configured public directory.
        """
        return self.directory


class _Request:
    """Provide ``wantsJson`` on the ``_Request`` fixture."""

    __slots__ = ("wants_json",)

    def __init__(self, *, wants_json: bool) -> None:
        """
        Store the requested response format.

        Parameters
        ----------
        wants_json : bool
            Whether the request prefers a JSON response.

        Returns
        -------
        None
            No return value.
        """
        self.wants_json = wants_json

    def wantsJson(self) -> bool:
        """
        Return whether the request prefers JSON.

        Returns
        -------
        bool
            Whether JSON is requested.
        """
        return self.wants_json


class _RecordingEngine:
    """Record awaited renders without using a second template implementation."""

    __slots__ = ("calls", "content")

    def __init__(self, content: str = "<main>Injected engine</main>") -> None:
        """Store the response text and allocate an independent call history.

        Parameters
        ----------
        content : str
            Rendered markup returned by the view engine.

        Returns
        -------
        None
            Initialize ``content`` and ``calls`` on the instance.
        """
        self.content = content
        self.calls: list[tuple[str, dict[str, object]]] = []

    async def render(self, template: str, context: dict[str, object]) -> str:
        """Record a render that was awaited and return its configured content.

        Parameters
        ----------
        template : str
            Template requested by the response service.
        context : dict[str, object]
            Variables supplied to the template renderer.

        Returns
        -------
        str
            The configured template content after recording the render call.
        """
        self.calls.append((template, context))
        return self.content


class _ErrorPage(HTMLParser):
    """Collect markup, description text and scripts from an error page."""

    def __init__(self, content: bytes) -> None:
        """Parse the rendered UTF-8 page into observable browser contexts.

        Parameters
        ----------
        content : bytes
            UTF-8 page bytes passed to the HTML parser.

        Returns
        -------
        None
            Initialize the fixture state.
        """
        super().__init__(convert_charrefs=True)
        self.tags: list[str] = []
        self.description: list[str] = []
        self.heading: list[str] = []
        self.scripts: list[str] = []
        self._in_description = False
        self._in_heading = False
        self._in_script = False
        self.feed(content.decode("utf-8"))
        self.close()

    def handleStartTag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        """Record element structure and the active text context.

        Parameters
        ----------
        tag : str
            Opening tag name.
        attrs : list[tuple[str, str | None]]
            HTML attributes used to identify the current element.

        Returns
        -------
        None
            Record the result in ``self.tags``.
        """
        self.tags.append(tag)
        classes = (dict(attrs).get("class") or "").split()
        if "status-description" in classes:
            self._in_description = True
        if tag == "h1":
            self._in_heading = True
        if tag == "script":
            self._in_script = True

    def handleEndTag(self, tag: str) -> None:
        """Leave the description or script context at its closing tag.

        Parameters
        ----------
        tag : str
            Closing tag that ends the current parsing context.

        Returns
        -------
        None
            No return value.
        """
        if tag in {"div", "p"}:
            self._in_description = False
        if tag == "h1":
            self._in_heading = False
        if tag == "script":
            self._in_script = False

    def handleData(self, data: str) -> None:
        """Collect text independently from HTML elements and script source.

        Parameters
        ----------
        data : str
            Text fragment emitted by the HTML parser.

        Returns
        -------
        None
            Record the result in ``self.description``.
        """
        if self._in_description:
            self.description.append(data)
        if self._in_heading:
            self.heading.append(data)
        if self._in_script:
            self.scripts.append(data)

    # Bind the standard-library callbacks to the project's camelCase methods.
    handle_starttag = handleStartTag
    handle_endtag = handleEndTag
    handle_data = handleData


def _defaults(directory: Path) -> DefaultResponses:
    """
    Build the default response service with deterministic configuration.

    Parameters
    ----------
    directory : Path
        Public directory containing the test assets.

    Returns
    -------
    DefaultResponses
        Service configured for the test assets.
    """
    fixture = _DefaultFixture(directory)
    return DefaultResponses(fixture, fixture, Jinja2Engine(ViewEnvironment(fixture)))


class TestDefaultResponseCache(TestCase):
    """Test default response cache."""

    async def testHealthResponseReadsCurrentMaintenanceState(self) -> None:
        """Report maintenance changes made after the response service boots.

        Returns
        -------
        None
            Assertions verify health status follows current application state.
        """
        with TemporaryDirectory() as directory:
            fixture = _DefaultFixture(Path(directory))
            defaults = DefaultResponses(
                fixture,
                fixture,
                Jinja2Engine(ViewEnvironment(fixture)),
            )
            request = _Request(wants_json=True)

            healthy = await defaults.health(request)
            fixture.settings["app.maintenance"] = True
            under_maintenance = await defaults.health(request)
            fixture.settings["app.maintenance"] = False
            restored = await defaults.health(request)

        self.assertEqual(healthy.getStatusCode(), 200)
        self.assertEqual(under_maintenance.getStatusCode(), 503)
        self.assertEqual(restored.getStatusCode(), 200)

    async def testHealthResponsesDoNotShareMutableState(self) -> None:
        """Keep headers and flash data private to each health request.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with TemporaryDirectory() as directory:
            defaults = _defaults(Path(directory))
            for wants_json in (True, False):
                request = _Request(wants_json=wants_json)
                first = await defaults.health(request)
                first.setHeader("x-private", "first")
                first.withFlash("message", "private")
                second = await defaults.health(request)
                self.assertIsNot(first, second)
                self.assertEqual(first.getBody(), second.getBody())
                self.assertFalse(second.hasHeader("x-private"))
                self.assertIsNone(second.getFlashData())

    async def testErrorDoesNotSerializeUnusedDetails(self) -> None:
        """Render an explicit message without serializing other fields.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with TemporaryDirectory() as directory:
            defaults = _defaults(Path(directory))
            result = await defaults.error(
                500,
                {"message": "Readable", "opaque": object()},
                expects_json=False,
            )
            self.assertIn(b"Readable", result.getBody())

    async def testErrorRendersUntrustedDescriptionsAsText(self) -> None:
        """Keep payloads out of markup and scripts across cached renders.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        payload = (
            '</script><script>probe()</script><img src=x onerror="probe()">'
            " 'quoted' & \"double\" \\ newline\nEspañol \u2028 \u2029"
        )
        with TemporaryDirectory() as directory:
            defaults = _defaults(Path(directory))
            baseline = _ErrorPage(
                (await defaults.error(500, "Safe", expects_json=False)).getBody(),
            )
            for content, expected in (
                (payload, payload),
                (Markup(payload), payload),  # Test caller trust markers.
                ({"message": payload, "opaque": object()}, payload),
                ({"detail": payload}, json.dumps({"detail": payload})),
                ("&lt;unchanged&gt;", "&lt;unchanged&gt;"),
                ("Next response", "Next response"),
            ):
                with self.subTest(content=content):
                    response = await defaults.error(500, content, expects_json=False)
                    parsed = _ErrorPage(response.getBody())
                    self.assertEqual("".join(parsed.description), expected)
                    self.assertEqual(parsed.tags, baseline.tags)
                    self.assertEqual(parsed.scripts, baseline.scripts)

    async def testErrorJsonPreservesDescriptionValues(self) -> None:
        """Keep JSON strings and structured fields independent of HTML escaping.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        payload = '<em title="quoted">A&B</em>\nEspañol'
        with TemporaryDirectory() as directory:
            defaults = _defaults(Path(directory))
            for content, expected in (
                (payload, {"message": payload}),
                ({"message": payload, "code": 42}, {"message": payload, "code": 42}),
                ({"detail": payload}, {"detail": payload}),
            ):
                with self.subTest(content=content):
                    result = await defaults.error(500, content, expects_json=True)
                    self.assertEqual(json.loads(result.getBody()), expected)

    async def testErrorAcceptsKnownAndUnlistedStatusCodesInBothFormats(self) -> None:
        """Preserve custom status codes and existing labels on repeated renders.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with TemporaryDirectory() as directory:
            defaults = _defaults(Path(directory))
            for status, label in (
                (100, "Continue"),
                (404, "Not Found"),
                (419, "Page Expired"),
                (499, "HTTP 499"),
                (599, "HTTP 599"),
            ):
                with self.subTest(status=status):
                    for expects_json in (True, False, False):
                        result = await defaults.error(
                            status,
                            "Example",
                            expects_json=expects_json,
                        )
                        self.assertEqual(result.getStatusCode(), status)
                        if not expects_json:
                            parsed = _ErrorPage(result.getBody())
                            self.assertEqual("".join(parsed.heading), label)

    async def testErrorRejectsInvalidStatusesBeforeRendering(self) -> None:
        """Validate type and range before reading templates or converting content.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with TemporaryDirectory() as directory:
            fixture = _DefaultFixture(Path(directory))
            engine = _RecordingEngine()
            defaults = DefaultResponses(fixture, fixture, engine)
            for value, exception in (
                ("400", TypeError),
                (400.0, TypeError),
                (None, TypeError),
                (-1, ValueError),
                (99, ValueError),
                (600, ValueError),
                (True, ValueError),
                (False, ValueError),
            ):
                for expects_json in (True, False):
                    with (
                        self.subTest(value=value, expects_json=expects_json),
                        self.assertRaises(exception),
                    ):
                        await defaults.error(
                            value,
                            {"opaque": object()},
                            expects_json=expects_json,
                        )
            self.assertEqual(engine.calls, [])

    async def testErrorPreservesCallerHeaders(self) -> None:
        """Apply cache defaults without mutating the supplied mapping.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with TemporaryDirectory() as directory:
            defaults = _defaults(Path(directory))
            headers = {"x-test": "value"}
            result = await defaults.error(
                500,
                "Error",
                expects_json=True,
                headers=headers,
            )
            self.assertEqual(headers, {"x-test": "value"})
            self.assertTrue(result.hasHeader("cache-control"))
            result = await defaults.error(
                500,
                "Error",
                expects_json=True,
                headers={"Cache-Control": "custom"},
            )
            self.assertEqual(result.getHeader("cache-control"), ["custom"])

    async def testApplicationFaviconFormatsUseTheSameEndpoint(self) -> None:
        """Serve the site's icon with its original format for the documentation logo.

        Returns
        -------
        None
            Check each icon's media type and contents at the shared URL.
        """
        for extension, mime in (
            ("ico", "image/x-icon"),
            ("svg", "image/svg+xml"),
            ("png", "image/png"),
        ):
            with self.subTest(extension=extension), TemporaryDirectory() as directory:
                public = Path(directory)
                content = f"application icon {extension}".encode()
                (public / f"favicon.{extension}").write_bytes(content)
                result = await _defaults(public).favicon()
                self.assertEqual(result.getStatusCode(), 200)
                self.assertEqual(result.getHeader("content-type"), [mime])
                self.assertEqual(
                    b"".join([part async for part in result.getStream()]),
                    content,
                )

    async def testCachedAssetsRemainIndependentAcrossConcurrentRequests(self) -> None:
        """Serve each cached asset through a fresh stream and header mapping.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        with TemporaryDirectory() as directory:
            public = Path(directory)
            defaults = _defaults(public)
            for filename, method in (
                ("favicon.ico", defaults.favicon),
                ("robots.txt", defaults.robotsTxt),
                ("sitemap.xml", defaults.sitemapXml),
            ):
                content = filename.encode("ascii")
                (public / filename).write_bytes(content)
                first = await method()
                first.setHeader("x-private", "first")
                second = await method()
                self.assertIsNot(first, second)
                self.assertFalse(second.hasHeader("x-private"))

                async def consume(response: FileResponse) -> bytes:
                    """
                    Collect the response body from its asynchronous stream.

                    Parameters
                    ----------
                    response : FileResponse
                        Response whose stream is consumed.

                    Returns
                    -------
                    bytes
                        Byte content read from the stream.
                    """
                    return b"".join([part async for part in response.getStream()])

                self.assertEqual(
                    await asyncio.gather(consume(first), consume(second)),
                    [content, content],
                )
