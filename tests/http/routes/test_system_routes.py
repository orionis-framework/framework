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
from tests.http.test_kernel import boot_kernel, dispatch


class _SystemApp(_LoaderApp):
    """Vary both system endpoints independently of route file timestamps."""

    __slots__ = ("routeDocs", "routeHealthCheck")


class TestSystemRoutes(TestCase):
    """Check the documentation endpoints through real route compilation."""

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
        self.assertNotIn("/openapi.json", routes)
        app.withRouting()
        routes = compile_router(Router(app))["GET"]["static"]
        self.assertNotIn("/docs", routes)
        self.assertNotIn("/openapi.json", routes)
        app.withRouting(docs="/docs")
        routes = compile_router(Router(app))["GET"]["static"]
        self.assertIn("/docs", routes)
        self.assertIn("/openapi.json", routes)
        app.withRouting(docs=None)
        routes = compile_router(Router(app))["GET"]["static"]
        self.assertNotIn("/docs", routes)
        self.assertNotIn("/openapi.json", routes)

    def testDocsUsesNormalWebDispatchAndAllowsOtherMethods(self) -> None:
        """Keep both documentation GETs alongside application POSTs.

        Returns
        -------
        None
            Verify the route action and its execution profile.
        """
        app = SimpleNamespace(routeHealthCheck="/up", routeDocs="guide/")
        router = Router(app)
        router.post("/guide", route_handler)
        router.post("/openapi.json", route_handler)
        table = compile_router(router)
        health = table["GET"]["static"]["/up"]
        for path, method in (("/guide", "docs"), ("/openapi.json", "openapi")):
            route = table["GET"]["static"][path]
            self.assertEqual(
                route.action,
                {
                    "module": DefaultResponses.__module__,
                    "class": DefaultResponses.__name__,
                    "method": method,
                },
            )
            self.assertEqual(route.kind, "web")
            self.assertEqual(route.public, health.public)
            self.assertEqual(route.compiled_middlewares, health.compiled_middlewares)
            self.assertIsNone(route.documentation)
            self.assertIn(path, table["POST"]["static"])
        self.assertNotIn("/docs", table["GET"]["static"])

    async def testMaintenanceBlocksTheViewerAndItsContract(self) -> None:
        """Keep both endpoints behind the normal HTTP maintenance gate.

        Returns
        -------
        None
            Confirm only the health route bypasses the gate.
        """
        app = SimpleNamespace(routeHealthCheck="/health", routeDocs="/docs")
        kernel, _, responses, catch = await boot_kernel(
            routes=compile_router(Router(app)),
            maintenance=True,
        )
        for path in ("/docs", "/docs/", "/openapi.json", "/openapi.json/"):
            response = await dispatch(kernel, path)
            self.assertEqual(response.getStatusCode(), 503)
        self.assertEqual([call[0] for call in responses.calls], [503] * 4)
        await dispatch(kernel, "/health")
        self.assertEqual(responses.health_calls, 1)
        self.assertEqual(catch.handled, [])

    def testDocumentationRespectsCustomAndGroupedGets(self) -> None:
        """Decide replacement from final paths, preserving registration errors.

        Returns
        -------
        None
            Verify direct and grouped overrides still compile as application routes.
        """
        app = SimpleNamespace(routeHealthCheck="/up", routeDocs="/docs")
        for path, other in (
            ("/docs", "/openapi.json"),
            ("/openapi.json", "/docs"),
        ):
            with self.subTest(path=path):
                direct = Router(app)
                direct.get(path.lstrip("/") + "/", route_handler).name("custom")
                routes = compile_router(direct)["GET"]["static"]
                self.assertEqual(routes[path].name, "custom")
                self.assertNotIn(other, routes)
                direct.get(path, route_handler)
                with self.assertRaisesRegex(ValueError, "Route conflict"):
                    compile_router(direct)

                grouped = Router(app)
                grouped.group(
                    prefix=path,
                    routes=[grouped.get("/", route_handler).name("grouped")],
                )
                routes = compile_router(grouped)["GET"]["static"]
                self.assertEqual(routes[path].name, "grouped")
                self.assertNotIn(other, routes)

        prefixed = Router(app)
        prefixed.group(
            prefix="/api",
            routes=[prefixed.get("/docs", route_handler).name("api")],
        )
        routes = compile_router(prefixed)["GET"]["static"]
        self.assertEqual(routes["/docs"].action["method"], "docs")
        self.assertEqual(routes["/openapi.json"].action["method"], "openapi")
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
                self.assertNotIn("/openapi.json", routes)
        app = SimpleNamespace(routeHealthCheck="openapi.json/", routeDocs="/docs")
        routes = compile_router(Router(app))["GET"]["static"]
        self.assertEqual(routes["/openapi.json"].action["method"], "health")
        self.assertNotIn("/docs", routes)
        app = SimpleNamespace(routeHealthCheck="/up", routeDocs="/openapi.json")
        routes = compile_router(Router(app))["GET"]["static"]
        self.assertNotIn("/openapi.json", routes)
        reserved = DefaultResponses.ASSET_PREFIX + "docs"
        app = SimpleNamespace(routeHealthCheck="/up", routeDocs=reserved)
        routes = compile_router(Router(app))["GET"]["static"]
        self.assertNotIn(reserved, routes)
        self.assertNotIn("/openapi.json", routes)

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
                routes = compile_router(router)["GET"]["static"]
                self.assertNotIn("/docs", routes)
                self.assertNotIn("/openapi.json", routes)
                router.get("/docs", route_handler).name("manual")
                routes = compile_router(router)["GET"]["static"]
                self.assertEqual(routes["/docs"].name, "manual")

    def testCachePreservesAnApplicationOverrideOfTheContract(self) -> None:
        """Keep a custom GET at the schema path isolated after restoring routes.

        Returns
        -------
        None
            Rebuild an incomplete snapshot and cache only the application GET.
        """
        with TemporaryDirectory() as directory:
            root = Path(directory)
            FileBasedCache(root, "routes").save(
                {"version": RouteCache.VERSION, "routes": {}, "fallback": None},
            )
            app = _SystemApp(root)
            app.routeHealthCheck = "/up"
            app.routeDocs = "/guide"
            router = Router(app)
            router.get("/openapi.json", route_handler).name("custom")
            cold = RouteLoader(app, router, RouteCompiler(), RouteCache()).load()
            self.assertEqual(cold["GET"]["static"]["/openapi.json"].name, "custom")
            self.assertNotIn("/guide", cold["GET"]["static"])
            app.cache_only = True
            warm = RouteLoader(
                app,
                _CacheOnlyRouter(app),
                RouteCompiler(),
                RouteCache(),
            ).load()
            self.assertEqual(warm["GET"]["static"], cold["GET"]["static"])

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
                {
                    "version": 5,
                    "routes": {},
                    "fallback": None,
                    "health": "/up",
                    "docs": "/docs",
                },
            )
            for health, docs in (
                ("/up", "/docs"),
                ("/up", None),
                ("/up", "/guide"),
                ("/up", None),
                ("/guide", "/guide"),
                ("/openapi.json", "/guide"),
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
                    expected = {}
                    if docs and health not in (docs, "/openapi.json"):
                        expected = {docs: "docs", "/openapi.json": "openapi"}
                    self.assertEqual(
                        {
                            path: route.action["method"]
                            for path, route in routes.items()
                            if route.action.get("method") in ("docs", "openapi")
                        },
                        expected,
                    )

                    app.cache_only = True
                    warm = RouteLoader(
                        app,
                        _CacheOnlyRouter(app),
                        RouteCompiler(),
                        RouteCache(),
                    )
                    self.assertEqual(warm.load()["GET"]["static"], routes)
