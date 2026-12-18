# ruff: noqa: PT009, PT027
# Use framework assertions and context managers for registration failures.
"""Check documentation route precedence, configuration and persistence."""

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from orionis.cache.file_based_cache import FileBasedCache
from orionis.foundation.application import Application
from orionis.http.default.responses import DefaultResponses
from orionis.http.routes.loader import RouteLoader
from orionis.http.routes.route_cache import RouteCache
from orionis.http.routes.route_compiler import RouteCompiler
from orionis.http.routes.router import Router
from orionis.test import TestCase
from tests.http.routes.test_loader_fallback import _CacheOnlyRouter, _LoaderApp
from tests.http.routes.test_nested_routing import compile_router, route_handler


class _SystemApp(_LoaderApp):
    """Vary both system endpoints independently of route file timestamps."""

    __slots__ = ("routeDocs", "routeHealthCheck")


class TestSystemRoutes(TestCase):
    """Check the built-in documentation endpoint through real route compilation."""

    def testDocumentationRequiresAnExplicitApplicationPath(self) -> None:
        """Keep health available when routing or documentation is omitted.

        Returns
        -------
        None
            Register the documentation endpoint only after an explicit opt-in.
        """
        app = object.__new__(Application)
        Application.__init__(app)
        routes = compile_router(Router(app))["GET"]["static"]
        self.assertIn("/up", routes)
        self.assertNotIn("/docs", routes)
        app.withRouting()
        self.assertNotIn("/docs", compile_router(Router(app))["GET"]["static"])
        app.withRouting(docs="/docs")
        self.assertIn("/docs", compile_router(Router(app))["GET"]["static"])
        app.withRouting(docs=None)
        self.assertNotIn("/docs", compile_router(Router(app))["GET"]["static"])

    def testDocsUsesNormalWebDispatchAndAllowsOtherMethods(self) -> None:
        """Keep the documentation GET alongside an application POST.

        Returns
        -------
        None
            Verify the route action and its execution profile.
        """
        app = SimpleNamespace(routeHealthCheck="/up", routeDocs="guide/")
        router = Router(app)
        router.post("/guide", route_handler)
        table = compile_router(router)
        docs = table["GET"]["static"]["/guide"]
        health = table["GET"]["static"]["/up"]
        self.assertEqual(
            docs.action,
            {
                "module": DefaultResponses.__module__,
                "class": DefaultResponses.__name__,
                "method": "docs",
            },
        )
        self.assertEqual(docs.kind, "web")
        self.assertEqual(docs.public, health.public)
        self.assertEqual(docs.compiled_middlewares, health.compiled_middlewares)
        self.assertIsNone(docs.documentation)
        self.assertIn("/guide", table["POST"]["static"])
        self.assertNotIn("/docs", table["GET"]["static"])

    def testDocumentationRespectsCustomAndGroupedGets(self) -> None:
        """Decide replacement from final paths, preserving registration errors.

        Returns
        -------
        None
            Verify direct and grouped overrides still compile as application routes.
        """
        app = SimpleNamespace(routeHealthCheck="/up", routeDocs="/docs")
        direct = Router(app)
        direct.get("docs/", route_handler).name("custom")
        self.assertEqual(
            compile_router(direct)["GET"]["static"]["/docs"].name,
            "custom",
        )
        direct.get("/docs", route_handler)
        with self.assertRaisesRegex(ValueError, "Route conflict"):
            compile_router(direct)

        grouped = Router(app)
        grouped.group(
            prefix="/docs",
            routes=[grouped.get("/", route_handler).name("grouped")],
        )
        self.assertEqual(
            compile_router(grouped)["GET"]["static"]["/docs"].name,
            "grouped",
        )

        prefixed = Router(app)
        prefixed.group(
            prefix="/api",
            routes=[prefixed.get("/docs", route_handler).name("api")],
        )
        routes = compile_router(prefixed)["GET"]["static"]
        self.assertEqual(routes["/docs"].action["method"], "docs")
        self.assertEqual(routes["/api/docs"].name, "api")

    def testExistingSystemPathsTakePrecedence(self) -> None:
        """Preserve health checks and other system GETs on exact collisions.

        Returns
        -------
        None
            URL normalization never creates a duplicate built-in endpoint.
        """
        for path, method in (("/docs", "health"), ("/robots.txt", "robotsTxt")):
            with self.subTest(path=path):
                app = SimpleNamespace(routeHealthCheck="docs/", routeDocs=path)
                routes = compile_router(Router(app))["GET"]["static"]
                self.assertEqual(routes[path].action["method"], method)
        reserved = DefaultResponses.ASSET_PREFIX + "docs"
        app = SimpleNamespace(routeHealthCheck="/up", routeDocs=reserved)
        self.assertNotIn(reserved, compile_router(Router(app))["GET"]["static"])

    def testLegacyAndDisabledApplicationsKeepTheirRoutes(self) -> None:
        """Do not turn absent or synthetic attributes into live endpoints.

        Returns
        -------
        None
            Preserve existing handlers and allow manual routes under opt-out.
        """
        for app in (
            SimpleNamespace(routeHealthCheck="/up"),
            SimpleNamespace(routeHealthCheck="/up", routeDocs=None),
            SimpleNamespace(routeHealthCheck="/up", routeDocs=object()),
        ):
            with self.subTest(app=type(app).__name__):
                router = Router(app)
                self.assertNotIn("/docs", compile_router(router)["GET"]["static"])
                router.get("/docs", route_handler).name("manual")
                routes = compile_router(router)["GET"]["static"]
                self.assertEqual(routes["/docs"].name, "manual")

    def testCacheTracksLegacySnapshotsAndEffectivePaths(self) -> None:
        """Rebuild old caches and remove previously enabled documentation.

        Returns
        -------
        None
            Check cold and warm GET handlers without importing files on a hit.
        """
        with TemporaryDirectory() as directory:
            root = Path(directory)
            FileBasedCache(root, "routes").save(
                {"version": RouteCache.VERSION, "routes": {}, "fallback": None},
            )
            for health, docs in (
                ("/up", "/docs"),
                ("/up", None),
                ("/up", "/guide"),
                ("/up", None),
                ("/guide", "/guide"),
                ("/up", "/guide"),
                ("/up", "/docs"),
            ):
                with self.subTest(health=health, docs=docs):
                    app = _SystemApp(root)
                    app.routeHealthCheck = health
                    app.routeDocs = docs
                    cold = RouteLoader(app, Router(app), RouteCompiler(), RouteCache())
                    routes = cold.load()["GET"]["static"]
                    self.assertTrue(app.imports)
                    self.assertEqual(routes[health].action["method"], "health")
                    self.assertEqual(
                        {
                            path
                            for path, route in routes.items()
                            if route.action.get("method") == "docs"
                        },
                        {docs} if docs and docs != health else set(),
                    )

                    app.cache_only = True
                    warm = RouteLoader(
                        app,
                        _CacheOnlyRouter(app),
                        RouteCompiler(),
                        RouteCache(),
                    )
                    self.assertEqual(warm.load()["GET"]["static"], routes)
