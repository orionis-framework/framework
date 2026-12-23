# ruff: noqa: PT009, PT027, SLF001
# Use unittest assertions and exercise internal contracts directly.
"""Exercise cache integrity, authorization boundaries and wire transformations."""

import json
import unittest
from types import SimpleNamespace

from orionis.http import RedirectResponse, Response
from orionis.http.payload.estructures.headers import Headers
from orionis.http.routes.entities.compiled_route import CompiledPageRoute
from orionis.http.routes.fluent import FluentRoute
from orionis.http.routes.route_cache import RouteCache
from orionis.http.routes.route_compiler import RouteCompiler
from orionis.inertia import live
from orionis.foundation.config.inertia import InertiaConfig
from orionis.inertia.properties.listeners import event_payload, extract_live
from orionis.inertia.http.navigation import location, normalize
from orionis.inertia.http.protocol import (
    VisitError,
    finish,
    local_target,
    validate_visit,
)
from orionis.inertia.runtime import _page_csrf
from orionis.inertia.testing import assert_page


async def action() -> Response:
    """Provide a resolvable controller function.

    Returns
    -------
    Response
        A successful text response for the route fixture.
    """
    return Response("ok")


class PageContractTests(unittest.TestCase):
    """Test threat boundaries without requiring Node or a browser."""

    def testPageOptionsKeepTheRuntimeContract(self) -> None:
        """Apply declared page settings and preserve the default root view.

        Returns
        -------
        None
            Verify explicit settings and defaults.
        """
        config = InertiaConfig(
            entry="custom.ts",
            manifest="build/manifest.json",
            version="v1",
        )
        self.assertEqual(config.entry, "custom.ts")
        self.assertEqual(config.manifest, "build/manifest.json")
        self.assertEqual(config.version, "v1")
        self.assertIsNone(config.root_view)
        self.assertEqual(InertiaConfig(root_view="app").root_view, "app")

    def testRoutes(self) -> None:
        """Keep form and route identity through JSON and reject corrupt cache flags.

        Returns
        -------
        None
            Check route identity and metadata after a cache round trip.
        """
        route = FluentRoute("POST", "/posts/{item:int}", action)._kind("inertia")
        route.pageForm(back="/posts", precognition=True)
        table, fallback = RouteCompiler().compile([route.export()], None, [])
        cache = RouteCache()
        snapshot = json.loads(json.dumps(cache.toCache(table, fallback)))
        resolved, _ = cache.fromCache(snapshot)
        page = resolved["POST"]["dynamic"][0]
        self.assertIsInstance(page, CompiledPageRoute)
        self.assertEqual(page.kind, "web")
        self.assertEqual(page.page_form, ("/posts", True))
        entry = snapshot["routes"]["POST"]["dynamic"][0]
        for field, value in (
            ("kind", "api"),
            ("public", True),
            ("page", "yes"),
            ("page", False),
        ):
            old = entry[field]
            entry[field] = value
            with self.assertRaises(ValueError):
                cache.fromCache(snapshot)
            entry[field] = old

    def testInvalidProfiles(self) -> None:
        """Reject declaration shortcuts that bypass the session or web guard.

        Returns
        -------
        None
            Check that page routes cannot bypass the required guard.
        """
        for route in (
            FluentRoute("GET", "/r", action)._kind("inertia").public(),
            FluentRoute("POST", "/r", action).pageForm(back="/"),
            FluentRoute("GET", "/r", action)._kind("inertia").pageForm(back="/"),
            FluentRoute("POST", "/r", action)
            ._kind("inertia")
            .pageForm(back="//evil.test"),
        ):
            compiler = RouteCompiler()
            exported = route.export()
            with self.assertRaises(ValueError):
                compiler.compile([exported], None, [])

    def testNegotiationHeadersIgnoreCasing(self) -> None:
        """Enforce unique names and byte limits regardless of header casing.

        Returns
        -------
        None
            Reject repeated flags and oversized selectors before dispatch.
        """
        for pairs in (
            [("X-Inertia", "true"), ("X-Inertia", "true")],
            [("Precognition", "true"), ("preCognition", "true")],
            [("X-Inertia-Partial-Data", "x" * 8193)],
            [("X-Inertia-Partial-Data", "é" * 4097)],
        ):
            with self.subTest(header=pairs[0][0]), self.assertRaises(VisitError):
                validate_visit(SimpleNamespace(headers=Headers(pairs)))
        validate_visit(SimpleNamespace(headers=Headers([("X-Inertia", "true")])))

    def testDestinations(self) -> None:
        """Reject protocol-relative, encoded and ambiguous destinations.

        Returns
        -------
        None
            Verify rejection of ambiguous or untrusted redirect targets.
        """
        for target in (
            "https://example.com",
            "//evil.test",
            "/%252fevil",
            "/%5cevil",
            "/page\r\nOther: yes",
        ):
            with self.assertRaises(VisitError):
                local_target(target)
        visit = SimpleNamespace(
            request=SimpleNamespace(baseUrl="https://app.test", method="PUT"),
            runtime=SimpleNamespace(
                config=InertiaConfig(external_origins=["https://safe.test"]),
            ),
            inertia=True,
            prefetch=False,
            document_redirect=None,
        )
        self.assertEqual(
            location(visit, "https://safe.test/login").getStatusCode(),
            409,
        )
        with self.assertRaises(VisitError):
            location(visit, "https://safe.test.evil/login")
        original = RedirectResponse("/target#note", status_code=302)
        original.addHeader("Set-Cookie", "a=1")
        original.addHeader("Set-Cookie", "b=2")
        result = normalize(visit, original)
        self.assertEqual(
            result.getHeader("x-inertia-redirect"),
            ["https://app.test/target#note"],
        )
        self.assertEqual(result.getHeader("set-cookie"), ["a=1", "b=2"])
        self.assertFalse(result.hasHeader("x-inertia"))

    def testAssertions(self) -> None:
        """Compare wire assertions against manually prepared good and bad bodies.

        Returns
        -------
        None
            Check page assertions against valid and malformed response bodies.
        """
        page = {
            "component": "Home",
            "props": {"errors": {}},
            "url": "/",
            "version": "42",
        }
        response = finish(
            Response(
                json.dumps(page),
                headers={"X-Inertia": "true", "Vary": "Origin"},
                media_type="application/json",
            ),
            form=True,
        )
        self.assertEqual(assert_page(response, component="Home"), page)
        self.assertEqual(
            response.getHeader("vary"),
            ["Origin, X-Inertia, Precognition"],
        )
        response.setHeader("X-Inertia", "false")
        with self.assertRaises(AssertionError):
            assert_page(response)
        for errors in ({}, []):
            page["props"]["errors"] = errors
            body = (
                '<script data-page="app" type="application/json">'
                + json.dumps(page)
                + '</script><div id="app"></div>'
            )
            html = finish(Response(body, media_type="text/html"))
            if errors == {}:
                self.assertEqual(assert_page(html), page)
            else:
                with self.assertRaises(AssertionError):
                    assert_page(html)

    def testCookieBoundaries(self) -> None:
        """Fail during boot when XSRF can overwrite or expose the session cookie.

        Returns
        -------
        None
            Verify that unsafe cookie settings prevent startup.
        """
        config = {
            "http.csrf": {},
            "session.http_only": True,
            "session.cookie": "sessionid",
        }
        self.assertIsNotNone(_page_csrf(SimpleNamespace(config=config.get)))
        for change in (
            {"http.csrf": {"enabled": False}},
            {"session.http_only": False},
            {"session.cookie": "XSRF-TOKEN"},
            {"http.csrf": {"cookie_name": "sessionid"}},
        ):
            with self.assertRaises(ValueError):
                _page_csrf(SimpleNamespace(config=(config | change).get))

    def testLive(self) -> None:
        """Project only explicitly subscribed props and encode an authorized event.

        Returns
        -------
        None
            Check the event encoding and the set of projected properties.
        """
        listener = {
            "channel": {"name": "org.2", "type": "private"},
            "events": ["updated"],
        }
        definitions = {"report": {"rows": live([1], listeners=[listener], throttle=50)}}
        result = extract_live(definitions)
        self.assertEqual(result["liveProps"]["report.rows"]["listeners"], [listener])
        self.assertEqual(definitions, {"report": {"rows": [1]}})
        cycle = {}
        cycle["nested"] = cycle
        with self.assertRaises(ValueError):
            extract_live(cycle)
        event = event_payload("updated", props={"rows": [1]}, socket_id="connection")
        self.assertEqual(event["__inertia"]["socketId"], "connection")
        with self.assertRaises(ValueError):
            live([1], listeners=[], throttle=-1)
        with self.assertRaises(TypeError):
            event_payload("updated", props={"model": object()})
