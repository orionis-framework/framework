# ruff: noqa: PT009, PT027, SLF001
# Preserve native TestCase assertions and test-owned route loader doubles.
"""Exercise documentation declarations through the real router and cache."""

import json
from copy import deepcopy
from enum import Enum
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, TypedDict
import msgspec
from orionis.cache.file_based_cache import FileBasedCache
from orionis.http.openapi import BodySpec, MediaSpec, ParameterSpec, ResponseSpec
from orionis.http.openapi import descriptors
from orionis.http.routes.contracts.fluent import IFluentRoute
from orionis.http.routes.fluent import FluentRoute
from orionis.http.routes.loader import RouteLoader
from orionis.http.routes.params_types import path_tokens
from orionis.http.routes.route_cache import RouteCache
from orionis.http.routes.route_compiler import RouteCompiler
from orionis.http.routes.route_resolver import RouteResolver
from orionis.http.routes.router import Router
from orionis.test import TestCase
from tests.http.routes.test_loader_fallback import _CacheOnlyRouter, _LoaderApp
from tests.http.routes.test_nested_routing import (
    OneMiddleware,
    UserController,
    compile_router,
    make_router,
    route_handler,
)
from tests.http.test_support import replace_attribute


class _Models:
    """Expose nested importable declarations for a route without a schema argument."""

    class Item(TypedDict):
        """Declare one result object."""

        name: str

    class Category(Enum):
        """Define a nominal enum that lives inside a namespace."""

        OPEN = "open"


class _Request(msgspec.Struct):
    """Represent an object that an action would read manually."""

    name: str


class _PolicyController(UserController):
    """Expose a policy marker on both invokable and controller actions."""

    http_protocol_policy = object


def _unexpected_import(module: str) -> None:
    """Detect model resolution outside OpenAPI document generation.

    Parameters
    ----------
    module : str
        Module requested at the wrong time.

    Returns
    -------
    None
        Raise ``AssertionError`` instead of returning a value.

    Raises
    ------
    AssertionError
        Model modules may only be resolved during document generation.
    """
    message = f"Unexpected documentation import of {module}"
    raise AssertionError(message)


class TestRouteDocumentation(TestCase):
    """Check immutability, transport neutrality, and versioned route snapshots."""

    def testPolicyMarkerRequiresAStaticHttpController(self) -> None:
        """Retain policy presence on hidden endpoints without resolving handlers.

        Returns
        -------
        None
            Check cold and warm flags, including invokables and invalid caches.
        """
        router = make_router()
        hidden = router.get("/hidden", [_PolicyController, "index"])
        hidden.document(visibility="hidden")
        router.post("/hidden", _PolicyController)
        router.get("/ordinary", UserController)
        router.get("/fn", route_handler)
        router.websocket("/socket", _PolicyController)
        table = compile_router(router)
        cache = RouteCache()
        snapshot = cache.toCache(table, None)
        restored, _ = cache.fromCache(json.loads(json.dumps(snapshot)))
        for routes in (table, restored):
            for method in ("GET", "POST"):
                self.assertTrue(routes[method]["static"]["/hidden"].has_endpoint_policy)
            self.assertFalse(routes["GET"]["static"]["/ordinary"].has_endpoint_policy)
            socket = routes["WEBSOCKET"]["static"]["/socket"]
            self.assertFalse(socket.has_endpoint_policy)
        for invalid in (None, 1, "true", True):
            snapshot["routes"]["GET"]["static"]["/fn"]["has_endpoint_policy"] = invalid
            with self.assertRaises(ValueError):
                cache.fromCache(snapshot)

    def testDeclarationSnapshotsNestedMetadataAndIsSingleUse(self) -> None:
        """Preserve caller data and distinguish explicit absence from omission.

        Returns
        -------
        None
            Check that even nested mutable examples and maps are isolated.
        """
        tags = ["Items", "Search", "Items"]
        examples = {"sample": {"names": ["one"]}}
        media = MediaSpec(_Models.Item, examples=examples)
        examples["sample"]["names"].append("two")
        self.assertEqual(media.examples["sample"]["names"], ("one",))
        with self.assertRaises(TypeError):
            media.examples["sample"]["names"] = ()
        content = {"application/json": media}
        headers = {"Location": str}
        created = ResponseSpec("Created", content=content, headers=headers)
        content.clear()
        headers.clear()
        responses = {
            201: created,
            204: ResponseSpec("No content", content={}),
            "default": ResponseSpec("Unknown response"),
        }
        route = FluentRoute("POST", "/items", route_handler)
        self.assertNotIn("document", IFluentRoute.__abstractmethods__)
        self.assertNotIn("documentation", route.export())
        self.assertIs(
            route.document(tags=tags, responses=responses, security=()),
            route,
        )
        with self.assertRaises(ValueError):
            route.document(visibility="public")
        tags.clear()
        responses.clear()
        first = route.export()["documentation"]
        first["tags"].clear()
        second = descriptors.resolve_documentation(route.export()["documentation"])
        self.assertEqual(second["tags"], ["Items", "Search"])
        self.assertEqual(second["security"], [])
        self.assertIsNone(second["visibility"])
        self.assertEqual(second["responses"]["201"]["headers"], {"Location": str})
        item = second["responses"]["201"]["content"]["application/json"]
        self.assertIs(item["schema"], _Models.Item)
        self.assertEqual(item["examples"], {"sample": {"names": ["one"]}})
        self.assertEqual(second["responses"]["204"]["content"], {})
        self.assertIsNone(second["responses"]["default"]["content"])

    def testSharedTokensAndGroupedDispatchSurviveJsonRoundTrip(self) -> None:
        """Restore documented QUERY routes with nested types and actual converters.

        Returns
        -------
        None
            Confirm dispatch, middleware and resolved schema descriptors agree.
        """
        router = make_router()
        router._setKind("api")
        route = router.query("/files/{id:int}.{ext:slug}", route_handler)
        route.authGuard("token").name("files.show").document(
            summary="Files",
            operation_id="findFiles",
            visibility="public",
            parameters=(
                ParameterSpec("query", "tags", list[str], required=False),
                ParameterSpec("header", "X-Category", _Models.Category, required=True),
            ),
            body=BodySpec(content={"application/json": MediaSpec(list[_Request])}),
            responses={
                200: ResponseSpec(
                    "Files",
                    content={
                        "application/json": MediaSpec(dict[str, _Models.Item | None]),
                    },
                ),
                404: ResponseSpec(
                    "Null",
                    content={"application/json": MediaSpec(type(None))},
                ),
                206: ResponseSpec(
                    "Binary",
                    content={"application/octet-stream": MediaSpec()},
                ),
            },
            security=({"token": ()},),
        )
        router.group(
            prefix="/v1",
            middleware=OneMiddleware,
            routes=[router.group(prefix="/{company}", routes=[route])],
        )
        compiled = compile_router(router)
        cache = RouteCache()
        raw = json.loads(json.dumps(cache.toCache(compiled, None)))
        with replace_attribute(descriptors, "import_module", _unexpected_import):
            restored, _ = cache.fromCache(raw)
        raw["routes"]["QUERY"]["dynamic"][0]["documentation"]["visibility"] = "hidden"
        for table in (compiled, restored):
            result = RouteResolver(table).resolve("QUERY", "/v1/acme/files/007.csv")
            self.assertEqual(result.params, {"company": "acme", "id": 7, "ext": "csv"})
            self.assertEqual(result.route.compiled_middlewares, (OneMiddleware,))
            self.assertFalse(result.route.public)
            self.assertEqual(result.route.auth_guard, "token")
            self.assertEqual(
                [match.groups() for match in path_tokens(result.route.path)],
                [("company", None), ("id", "int"), ("ext", "slug")],
            )
            doc = descriptors.resolve_documentation(result.route.documentation)
            self.assertEqual(doc["visibility"], "public")
            self.assertEqual(doc["security"], [{"token": []}])
            self.assertEqual(doc["parameters"][0]["schema"], list[str])
            self.assertIs(doc["parameters"][1]["schema"], _Models.Category)
            self.assertEqual(
                doc["body"]["content"]["application/json"]["schema"],
                list[_Request],
            )
            answers = doc["responses"]
            self.assertEqual(
                answers["200"]["content"]["application/json"]["schema"],
                dict[str, _Models.Item | None],
            )
            self.assertIs(
                answers["404"]["content"]["application/json"]["schema"],
                type(None),
            )
            self.assertIsNone(
                answers["206"]["content"]["application/octet-stream"]["schema"],
            )

    def testLoaderRebuildsVersionFourAndRestoresExclusions(self) -> None:
        """Restore hidden, opted-in and undecorated routes from the file cache.

        Returns
        -------
        None
            Compare cold and warm snapshots without reexecuting registrations.
        """
        with TemporaryDirectory() as root:
            directory = Path(root)
            persistence = FileBasedCache(directory, "routes")
            persistence.save({"version": 4, "routes": {}, "fallback": None})
            app = _LoaderApp(directory)
            router = Router(app)
            router.get("/visible", route_handler).document(visibility="internal")
            router.get("/private", route_handler).document(visibility="hidden")
            router.get("/plain", route_handler)
            cold = RouteLoader(app, router, RouteCompiler(), RouteCache()).load()
            saved = persistence.get()
            self.assertEqual(saved["version"], RouteCache.VERSION)
            self.assertIsNone(
                saved["routes"]["GET"]["static"]["/plain"]["documentation"],
            )
            frozen = _LoaderApp(directory, cache_only=True)
            warm = RouteLoader(
                frozen,
                _CacheOnlyRouter(frozen),
                RouteCompiler(),
                RouteCache(),
            ).load()
            self.assertEqual(frozen.imports, [])
            self.assertEqual(cold["GET"]["static"], warm["GET"]["static"])
            self.assertIsNone(warm["GET"]["static"]["/plain"].documentation)
            for path, audience in (("/visible", "internal"), ("/private", "hidden")):
                self.assertEqual(
                    warm["GET"]["static"][path].documentation["visibility"],
                    audience,
                )

    def testRejectMalformedMetadataWithoutImportingTypes(self) -> None:
        """Fail on corrupt snapshots before treating a route as undocumented.

        Returns
        -------
        None
            Reject missing fields, expressions, malformed tags and unknown keys.
        """
        route = FluentRoute("GET", "/x", route_handler).document(
            parameters=(ParameterSpec("query", "item", _Request, required=True),),
        )
        table, _ = RouteCompiler().compile([route.export()], None)
        cache = RouteCache()
        snapshot = cache.toCache(table, None)
        entry = snapshot["routes"]["GET"]["static"]["/x"]
        data = entry.pop("documentation")
        with self.assertRaises(ValueError):
            cache.fromCache(snapshot)
        with replace_attribute(descriptors, "import_module", _unexpected_import):
            for change in (
                {"visibility": "other"},
                {"extra": True},
                {"tags": ["x", "x"]},
                {"deprecated": 1},
                {"security": "token"},
                {"summary": 3},
            ):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    entry["documentation"] = {**data, **change}
                    cache.fromCache(snapshot)
            entry["documentation"] = deepcopy(data)
            parameter = entry["documentation"]["parameters"][0]
            for reference in (
                "not.a.type",
                {"kind": "exec"},
                {"kind": "list"},
                {"kind": "int", "payload": True},
                {"kind": "model", "module": "test()", "qualname": "X"},
                {"kind": "model", "module": "app", "qualname": "Outer.__dict__"},
            ):
                with self.subTest(reference=reference), self.assertRaises(ValueError):
                    parameter["schema"] = reference
                    cache.fromCache(snapshot)
            parameter["schema"] = {
                "kind": "model",
                "module": __name__,
                "qualname": "_Missing",
            }
            restored, _ = cache.fromCache(snapshot)
        with self.assertRaises(ValueError):
            descriptors.resolve_documentation(
                restored["GET"]["static"]["/x"].documentation,
            )

    def testRegistrationRejectsUnstableAndUnsupportedDeclarations(self) -> None:
        """Reject unsupported type expressions, invalid names and unstable samples.

        Returns
        -------
        None
            Prevent unsafe references from entering a snapshot.
        """

        class LocalModel(msgspec.Struct):
            """Exercise a class that can never be imported from its module."""

        for schema in ("str", LocalModel, object, list, dict[int, str], Any, list[Any]):
            with (
                self.subTest(schema=schema),
                self.assertRaises((ValueError, TypeError)),
            ):
                FluentRoute("GET", "/", route_handler).document(
                    parameters=(ParameterSpec("query", "q", schema, required=True),),
                )
        for options in (
            {"visibility": "everyone"},
            {"tags": {"unordered", "labels"}},
            {"responses": {600: ResponseSpec("Unknown")}},
            {"responses": {"200": ResponseSpec("Wrong key")}},
            {"security": ({"token": "scope"},)},
            {"parameters": ({"name": "field"},)},
        ):
            with (
                self.subTest(options=options),
                self.assertRaises((ValueError, TypeError)),
            ):
                FluentRoute("GET", "/", route_handler).document(**options)
        with self.assertRaises(ValueError):
            ParameterSpec("path", "id", int, required=False)
        with self.assertRaises(ValueError):
            BodySpec(content={})
        with self.assertRaises(ValueError):
            ResponseSpec("OK", headers={"X-Type": str, "x-type": str})
        with self.assertRaises(ValueError):
            MediaSpec(str, examples={"secret": float("nan")})
        cycle = []
        cycle.append(cycle)
        with self.assertRaises(ValueError):
            MediaSpec(examples={"loop": cycle})
