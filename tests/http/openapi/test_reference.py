# ruff: noqa: PT009
# Use the HTTP suite's native TestCase assertions and explicit test doubles.
"""Check cache isolation, HTML isolation and publication boundaries."""

import asyncio
import json
from orionis.http.openapi import builder, reference
from orionis.http.routes.route_compiler import RouteCompiler
from orionis.test import TestCase
from tests.http.openapi.official_schema import validator
from tests.http.openapi.test_builder import api, typed
from tests.http.test_support import replace_attribute


class _Settings:
    """Expose only the effective application settings used by the reference."""

    def __init__(self) -> None:
        """Start in local development with a hostile application title.

        Returns
        -------
        None
            Initialize the settings used to check title escaping.
        """
        self.env = "development"
        self.name = "Inventory </title><script>unsafe()</script>"
        self.version = "1.2.0"
        self.openapi = {}
        self.cookie = "initial_session"

    def config(self, key: str) -> object:
        """Read a nonsecret setting without any application services.

        Parameters
        ----------
        key : str
            Application, documentation or session setting to look up.

        Returns
        -------
        object
            The selected configuration value or None when absent.
        """
        return {
            "openapi": self.openapi,
            "session.cookie": self.cookie,
            "app.env": self.env,
            "app.version": self.version,
            "app.debug": True,
            "app.name": self.name,
            "app.locale": "es_CO",
        }.get(key)


class TestReference(TestCase):
    """Keep live route descriptions independent of requests and private reports."""

    async def testConcurrentBuildAndAudienceIsolation(self) -> None:
        """Generate once, escape script delimiters and separate public responses.

        Returns
        -------
        None
            Check build reuse, escaped markup and audience-specific output.
        """
        settings = _Settings()
        note = "</script><script>unsafe()</script>"
        routes = [
            api("GET", "/private"),
            api("GET", "/hidden").document(visibility="hidden"),
            api("QUERY", "/lookup").document(
                summary=note,
                security=(),
                visibility="public",
            ),
        ]
        table, _ = RouteCompiler().compile([r.export() for r in routes], None)
        viewer = reference.RouteReference(settings, table)
        builds = []
        original = builder.build_document

        def record(*args: object, **kwargs: object) -> object:
            """Count actual invocations of the document builder.

            Parameters
            ----------
            *args : object
                Positional arguments forwarded to the document builder.
            **kwargs : object
                Named options forwarded to the document builder.

            Returns
            -------
            object
                The original builder's document after recording the invocation.
            """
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

    async def testVersionChangeRefreshesTheCachedDocument(self) -> None:
        """Expose the effective application version on every schema revision.

        Returns
        -------
        None
            Compare the served version before and after a configuration change.
        """
        settings = _Settings()
        viewer = reference.RouteReference(settings, {})
        first = json.loads((await viewer.response()).getBody())
        self.assertEqual(first["info"]["version"], "1.2.0")
        settings.version = "2.0.0-beta.2"
        second = json.loads((await viewer.response()).getBody())
        self.assertEqual(second["info"]["version"], "2.0.0-beta.2")
        self.assertEqual(second["openapi"], "3.2.1")
        settings.name = "Documentos"
        third = json.loads((await viewer.response()).getBody())
        self.assertEqual(
            third["info"],
            {"title": "Documentos", "version": settings.version},
        )
        self.assertIn(b"Documentos", reference.swagger_ui(settings).getBody())

    async def testNestedMetadataAndSpecificationArePartOfTheCacheKey(self) -> None:
        """Preserve valid operations across version and nested configuration edits.

        Returns
        -------
        None
            Check that metadata edits invalidate the cached document.
        """
        settings = _Settings()
        contact = {"name": "Support"}
        settings.openapi = {
            "info": {"contact": contact, "license": {"name": "Custom"}},
        }
        routes = [api("QUERY", "/search"), api("POST", "/preview", typed)]
        table, _ = RouteCompiler().compile([r.export() for r in routes], None)
        viewer = reference.RouteReference(settings, table)
        default = json.loads((await viewer.response()).getBody())
        validator().validate(default)
        self.assertEqual(default["info"]["contact"], {"name": "Support"})
        self.assertEqual(default["info"]["license"], {"name": "Custom"})
        self.assertEqual(default["info"]["version"], "1.2.0")
        contact["email"] = "help@example.org"
        updated = json.loads((await viewer.response()).getBody())
        self.assertEqual(updated["info"]["contact"], contact)
        settings.openapi["spec_version"] = "3.1.0"
        legacy = json.loads((await viewer.response()).getBody())
        validator("3.1.0").validate(legacy)
        self.assertEqual(legacy["openapi"], "3.1.0")
        self.assertEqual(legacy["paths"]["/preview"], default["paths"]["/preview"])
        self.assertEqual(legacy["components"], default["components"])
        self.assertEqual(
            legacy["paths"]["/search"],
            {"x-query": default["paths"]["/search"]["query"]},
        )

    async def testInvalidRuntimeMetadataWithholdsCachedAndSensitiveData(self) -> None:
        """Allow public contact mail only and fail closed on malformed live edits.

        Returns
        -------
        None
            Check that a malformed edit cannot expose a previously cached schema.
        """
        settings = _Settings()
        viewer = reference.RouteReference(settings, {})
        self.assertEqual((await viewer.response()).getStatusCode(), 200)
        for metadata in (
            {"spec_version": "3.0.0"},
            {"info": {"description": "private@example.org"}},
            {"info": {"contact": {"name": "private@example.org"}}},
            {"info": {"contact": {"email": "sk-abcdefghijklmno123@example.org"}}},
            {"info": {"terms_of_service": "https://test.org/?token=private"}},
            {"info": {"license": {"identifier": "MIT"}}},
            {"info": {"contact": {"url": "javascript:alert(1)"}}},
        ):
            settings.openapi = metadata
            response = await viewer.response()
            self.assertEqual(response.getStatusCode(), 503)
            self.assertEqual(
                json.loads(response.getBody()),
                {
                    "message": "API documentation is unavailable.",
                },
            )
        settings.openapi = {"info": {"summary": "Back online"}}
        document = json.loads((await viewer.response()).getBody())
        self.assertEqual(document["info"]["summary"], "Back online")

    async def testRebuildRetainsTheBootedSecurityConfiguration(self) -> None:
        """Use a single guard snapshot until the router is bound again.

        Returns
        -------
        None
            Verify that regenerating the schema preserves the bound guard settings.
        """
        settings = _Settings()
        route = api("GET", "/profile").document(security=({"session": ()},))
        table, _ = RouteCompiler().compile([route.export()], None)
        viewer = reference.RouteReference(settings, table)
        settings.cookie = "next_session"
        for version in ("1.0.0", "2.0.0"):
            settings.version = version
            doc = json.loads((await viewer.response()).getBody())
            scheme = doc["components"]["securitySchemes"]["session"]
            self.assertEqual(scheme["name"], "initial_session")
        rebound = reference.RouteReference(settings, table)
        doc = json.loads((await rebound.response()).getBody())
        scheme = doc["components"]["securitySchemes"]["session"]
        self.assertEqual(scheme["name"], "next_session")

    async def testCacheHitSkipsValidationAndTransientFailuresRetry(self) -> None:
        """Retry a failed worker call and bypass validation on subsequent hits.

        Returns
        -------
        None
            Check recovery after a failed build and reuse of the valid result.
        """
        settings = _Settings()
        viewer = reference.RouteReference(settings, {})

        def fail(*_args: object, **_kwargs: object) -> None:
            """Raise before constructing the specification.

            Parameters
            ----------
            *_args : object
                Ignored document generation arguments.
            **_kwargs : object
                Ignored document generation options.

            Returns
            -------
            None
                Raise ``OSError`` instead of returning a value.

            Raises
            ------
            OSError
                On every build attempt made through this stub.
            """
            raise OSError

        with replace_attribute(reference, "_generate", fail):
            self.assertEqual((await viewer.response()).getStatusCode(), 503)
        result = await viewer.response()
        self.assertEqual(result.getStatusCode(), 200)
        with replace_attribute(reference.OpenAPIConfig, "__init__", fail):
            cached = await viewer.response()
        self.assertIs(result.getBody(), cached.getBody())

    async def testSensitiveApplicationNameIsNotIncludedInThePage(self) -> None:
        """Withhold private titles from the HTML shell as well as the JSON.

        Returns
        -------
        None
            Verify that private names appear in neither HTML nor JSON.
        """
        settings = _Settings()
        settings.name = "Bearer private_canary"
        self.assertNotIn(b"private_canary", reference.swagger_ui(settings).getBody())
        response = await reference.RouteReference(settings, {}).response()
        self.assertEqual(response.getStatusCode(), 503)
        self.assertNotIn(b"private_canary", response.getBody())

    async def testEmptyPublicInventoryAndBlockedContract(self) -> None:
        """Keep an empty or invalid public document isolated from internal routes.

        Returns
        -------
        None
            Check that the public endpoint never serves an internal document.
        """
        settings = _Settings()
        settings.env = "production"
        hidden = api("GET", "/private").export()
        table, _ = RouteCompiler().compile([hidden], None)
        empty = reference.RouteReference(settings, table)
        response = await empty.response()
        self.assertEqual(response.getStatusCode(), 200)
        self.assertEqual(json.loads(response.getBody())["paths"], {})
        invalid = api("GET", "/sensitive").document(
            visibility="public",
            security=(),
            summary="Bearer private_canary",
        )
        table, _ = RouteCompiler().compile([hidden, invalid.export()], None)
        blocked = reference.RouteReference(settings, table)
        response = await blocked.response()
        self.assertEqual(response.getStatusCode(), 503)
        for token in (b"canary", b"/private", b"/sensitive", b"OAS007"):
            self.assertNotIn(token, response.getBody())
