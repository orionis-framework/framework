# ruff: noqa: PT009
# Use the HTTP suite's native TestCase assertions and explicit test doubles.
"""Check cache isolation, HTML isolation and publication boundaries."""

import asyncio
import json
from orionis.http.openapi import builder, reference
from orionis.http.routes.route_compiler import RouteCompiler
from orionis.test import TestCase
from tests.http.openapi.test_builder import api
from tests.http.test_support import replace_attribute


class _Settings:
    """Expose only the effective application settings used by the reference."""

    def __init__(self) -> None:
        """Start in local development with a hostile application title."""
        self.env = "development"

    def config(self, key: str) -> object:
        """Read a nonsecret setting without any application services."""
        return {
            "app.env": self.env,
            "app.debug": True,
            "app.name": "Inventory </title><script>unsafe()</script>",
            "app.locale": "es_CO",
        }.get(key)


class TestReference(TestCase):
    """Keep live route descriptions independent of requests and private reports."""

    async def testConcurrentBuildAndAudienceIsolation(self) -> None:
        """Generate once, escape script delimiters and separate public responses."""
        settings = _Settings()
        note = "</script><script>unsafe()</script>"
        routes = [
            api("GET", "/private"),
            api("GET", "/hidden").document(visibility="hidden"),
            api("QUERY", "/lookup").document(
                summary=note, security=(), visibility="public",
            ),
        ]
        table, _ = RouteCompiler().compile([r.export() for r in routes], None)
        viewer = reference.RouteReference(settings, table)
        builds = []
        original = builder.build_document

        def record(*args: object, **kwargs: object) -> object:
            """Count actual invocations of the document builder."""
            builds.append(kwargs["audience"])
            return original(*args, **kwargs)

        with replace_attribute(builder, "build_document", record):
            html = reference.swagger_ui(settings).getBody().decode()
            self.assertEqual(builds, [])
            responses = await asyncio.gather(*(viewer.response() for _ in range(8)))
            self.assertEqual(builds, ["internal"])
            self.assertIsNot(responses[0], responses[2])
            self.assertIs(responses[0].getBody(), responses[2].getBody())
            internal = json.loads(responses[0].getBody())
            self.assertEqual(set(internal["paths"]), {"/private", "/lookup"})
            self.assertEqual(internal["paths"]["/lookup"]["query"]["summary"], note)
            self.assertIn("swagger-ui-bundle.js", html)
            self.assertIn('id="swagger-ui"', html)
            self.assertNotIn("/lookup", html)
            self.assertNotIn("/private", html)
            self.assertIn('lang="es"', html)
            self.assertNotIn("<script>unsafe()", html)
            self.assertNotIn("/hidden", html)
            settings.env = "production"
            fresh = await viewer.response()
            self.assertEqual(list(json.loads(fresh.getBody())["paths"]), ["/lookup"])
            self.assertEqual(builds, ["internal", "public"])

    async def testEmptyPublicInventoryAndBlockedContract(self) -> None:
        """Do not use the internal audience as a fallback for empty or invalid data."""
        settings = _Settings()
        settings.env = "production"
        hidden = api("GET", "/private").export()
        table, _ = RouteCompiler().compile([hidden], None)
        empty = reference.RouteReference(settings, table)
        response = await empty.response()
        self.assertEqual(response.getStatusCode(), 200)
        self.assertEqual(json.loads(response.getBody())["paths"], {})
        invalid = api("GET", "/sensitive").document(
            visibility="public", security=(), summary="Bearer private_canary",
        )
        table, _ = RouteCompiler().compile([hidden, invalid.export()], None)
        blocked = reference.RouteReference(settings, table)
        response = await blocked.response()
        self.assertEqual(response.getStatusCode(), 503)
        for token in (b"canary", b"/private", b"/sensitive", b"OAS007"):
            self.assertNotIn(token, response.getBody())
