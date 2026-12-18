# ruff: noqa: PT009, PT027, SLF001, TC001, UP037
# Use Orionis assertions, the route loader's profiles and runtime annotation probes.
# ruff: noqa: ARG001, ARG002, ARG003, ARG004
# The fixture signatures are the test inputs. Calling the handlers must fail.
"""Check public contract generation from the same table used for dispatch."""

import json
import socket
import sqlite3
from pathlib import Path
from typing import Annotated, NotRequired, TypedDict
import msgspec
from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError
from orionis.auth.middleware import (
    AuthenticateMiddleware,
    AuthenticateTokenMiddleware,
    RequirePermissionMiddleware,
    RequirePolicyMiddleware,
    RequireRoleMiddleware,
    ResolveIdentityMiddleware,
)
from orionis.container.container import Container
from orionis.http import JSONResponse, Request
from orionis.http.base import BaseController
from orionis.http.openapi import (
    BodySpec,
    MediaSpec,
    ParameterSpec,
    ResponseSpec,
    builder,
)
from orionis.http.openapi.builder import build_document
from orionis.http.openapi.diagnostics import BuildResult
from orionis.http.openapi.inspection import Action
from orionis.http.payload.uploaded_file import UploadedFile
from orionis.http.routes.entities.compiled_route import CompiledRoute
from orionis.http.routes.fluent import FluentRoute
from orionis.http.routes.route_cache import RouteCache
from orionis.http.routes.route_compiler import RouteCompiler
from orionis.http.routes.router import Router
from orionis.schemas import Schema
from orionis.schemas.constraints import MinLength
from orionis.schemas.fields import Field
from orionis.schemas.metadata import Description, Examples
from orionis.test import TestCase
from tests.http.openapi.official_schema import validator
from tests.http.test_support import replace_attribute


class PreviewIn(Schema, rename="camel", forbid_unknown_fields=True):
    """Internal input details must never be published."""

    display_name: Field[
        str, MinLength(3), Description("Nombre visible"), Examples(["Ana"]),
    ]
    note: str | None
    active: bool = True


class PreviewOut(Schema, rename="camel"):
    """Describe the response encoded by the HTTP kernel."""

    company_id: int
    display_name: str


class TagsResult(TypedDict):
    """Represent query values explicitly read by an action."""

    tags: list[str]


class UploadForm(TypedDict):
    """Describe a multipart file and a repeated optional text field."""

    attachment: UploadedFile
    label: NotRequired[list[str]]


class Wire(msgspec.Struct):
    """Accept a required name and allow its removal during serialization."""

    name: str | msgspec.UnsetType
    flag: bool = True


def echo(payload: Wire) -> Wire:
    """Reuse one type in both directions without calling the handler."""
    raise AssertionError


class PreviewController(BaseController):
    """Fail the test if the schema builder attempts to instantiate a controller."""

    def __init__(self) -> None:
        """Guard the boundary between reflection and action execution."""
        raise AssertionError

    async def preview(self, company_id: int, payload: PreviewIn) -> PreviewOut:
        """Expose a direct typed response without handling a request."""
        raise AssertionError


class SecretModel(msgspec.Struct):
    """Test redaction below a union branch."""

    password: Annotated[str, msgspec.Meta(examples=["do_not_publish"])] | None


class InputA(Schema):
    """Read the first half of a shared object."""

    name: str


class InputB(Schema):
    """Read the second half of a shared object."""

    age: int


class SharedInput(Schema):
    """Provide a common input supported by both injected readers."""

    name: str
    age: int


def shared(a: InputA, b: InputB) -> dict:
    """Exercise two consumers of the same request."""
    raise AssertionError


def with_secret() -> SecretModel:
    """Advertise an unsafe nested example to exercise the publication gate."""
    raise AssertionError


def flagged() -> Annotated[
    dict, msgspec.Meta(extra_json_schema={"$ref": "https://outside.invalid"}),
]:
    """Try to override a direct schema through a return annotation."""
    raise AssertionError


def loose() -> dict:
    """Return an unstructured mapping with an optional documented shape."""
    raise AssertionError


def deferred(key: "str" = "first") -> dict:
    """Use string annotations even when the path replaces a default."""
    raise AssertionError


def unresolved() -> "MissingReturn":  # noqa: F821 - deliberately unavailable model
    """Refer to a type that cannot be imported."""
    raise AssertionError


class Actions:
    """Exercise class binding and deferred types."""

    class Nested:
        """Keep the controller under a qualified name."""

        @classmethod
        def byId(cls, item: int) -> "PreviewOut":
            """Resolve a class method without constructing its owner."""
            raise AssertionError

        @staticmethod
        def bySlug(item: str) -> Annotated[dict[str, int], "private"]:
            """Resolve a static method without discarding its first argument."""
            raise AssertionError

    def __call__(self, **values: object) -> dict:
        """Accept all named route variables without executing the action."""
        raise AssertionError


class PolicyController:
    """Exercise presence of an endpoint policy on another HTTP verb."""

    http_protocol_policy = object

    def handle(self) -> dict:
        """Provide a static endpoint policy marker."""
        raise AssertionError


def forbidden(*args: object, **kwargs: object) -> None:
    """Fail on any attempt to use an application service during schema generation."""
    raise AssertionError


class DynamicGuard:
    """Fail if a descriptor on an authentication middleware is evaluated."""

    def __get__(self, instance: object, owner: type) -> str:
        """Report unexpected evaluation of application code."""
        raise AssertionError


class CustomAuthentication(AuthenticateMiddleware):
    """Exercise a middleware without a statically knowable guard."""

    guard = DynamicGuard()


class Settings:
    """Supply only configuration values and a health path."""

    routeHealthCheck = "/up"  # noqa: N815 - application protocol

    def __init__(self, *, jwt: bool = False) -> None:
        """Configure an optional JWT deployment."""
        self.jwt = jwt

    def config(self, key: str) -> object:
        """Restrict reads to selected nonsecret settings."""
        return {
            "session.cookie": "test_session",
            "auth.default": "session",
            "auth.api_guard": "token",
            "auth.jwt.enabled": self.jwt,
        }[key]


def manual(request: Request, page: int = 1) -> JSONResponse:
    """Keep both service and default arguments out of the parameter list."""
    raise AssertionError


def typed(payload: PreviewIn) -> PreviewOut:
    """Declare one injected body."""
    raise AssertionError


def multiple(first: PreviewIn, second: PreviewOut) -> dict:
    """Accept two injected inputs from the same reader."""
    raise AssertionError


def missing(identifier: int) -> dict:
    """Accept a scalar that the route must provide."""
    raise AssertionError


def mapping() -> dict[str, int]:
    """Provide a typed dictionary success."""
    raise AssertionError


def api(method: str, path: str, handler: object = mapping) -> FluentRoute:
    """Create an application action in the API profile."""
    return FluentRoute(method, path, handler)._kind("api")


def contract(
    *routes: FluentRoute,
    public: bool = False,
    jwt: bool = False,
) -> BuildResult:
    """Build from compiled test routes using only the declared settings."""
    table, _ = RouteCompiler().compile([route.export() for route in routes], None)
    return build_document(
        table,
        app=Settings(jwt=jwt),
        audience="public" if public else "internal",
        api_version="1.0.0",
    )


class TestContract(TestCase):
    """Check OpenAPI shape, correspondence and publication gates."""

    def testReuseModelWithDifferentEncodedResponseShape(self) -> None:
        """Check required fields against native decoding and actual JSON bytes."""
        result = contract(
            api("POST", "/echo", echo).document(visibility="public", security=()),
            public=True,
        )
        self.assertFalse(result.has_errors, result.report)
        validator().validate(result.document)
        operation = result.document["paths"]["/echo"]["post"]
        request = operation["requestBody"]["content"]["application/json"]
        response = operation["responses"]["200"]["content"]["application/json"]
        models = result.document["components"]["schemas"]
        incoming = models[request["schema"]["$ref"].split("/")[-1]]
        outgoing = models[response["schema"]["$ref"].split("/")[-1]]
        self.assertEqual(incoming["required"], ["name"])
        self.assertEqual(outgoing["required"], ["flag"])
        body = JSONResponse(content=Wire(msgspec.UNSET), status_code=200).getBody()
        self.assertEqual(json.loads(body), {"flag": True})
        self.assertTrue(Draft202012Validator(outgoing).is_valid(json.loads(body)))
        self.assertFalse(Draft202012Validator(incoming).is_valid(json.loads(body)))
        with self.assertRaises(msgspec.ValidationError):
            msgspec.json.decode(body, type=Wire)

    def testProtectPrivateDiagnosticsAsWellAsTheContract(self) -> None:
        """Reject unsafe samples without repeating secrets in actionable findings."""
        for route in (
            api("GET", "/p/api_key=SECRET_CANARY", manual),
            api("GET", "/p").document(
                summary="Visit https://service.invalid/path?token=SECRET_CANARY",
            ),
            api("GET", "/p", manual).document(
                security=(),
                visibility="public",
                responses={
                    200: ResponseSpec(
                        "OK",
                        content={
                            "application/json": MediaSpec(
                                dict[str, str],
                                examples={"sample": {"X-API-Key": "SECRET_CANARY"}},
                            ),
                        },
                    ),
                },
            ),
        ):
            result = contract(route)
            self.assertTrue(result.has_errors)
            self.assertIn("OAS007", {issue["code"] for issue in result.report})
            self.assertNotIn("secret_canary", json.dumps(result.report).lower())
            self.assertNotIn("secret_canary", json.dumps(result.document).lower())

    def testRetainReturnMetadataAndRefineUnstructuredJson(self) -> None:
        """Reject injected schema keywords and allow documented dictionary fields."""
        unsafe = contract(api("GET", "/unsafe", flagged))
        self.assertIn("OAS007", {issue["code"] for issue in unsafe.report})
        route = api("GET", "/tags", loose).document(
            security=(),
            visibility="public",
            responses={
                200: ResponseSpec(
                    "OK", content={"application/json": MediaSpec(TagsResult)},
                ),
            },
        )
        result = contract(route, public=True)
        self.assertFalse(result.has_errors, result.report)
        self.assertIn("TagsResult", result.document["components"]["schemas"])
        validator().validate(result.document)

    def testPreviewMatchesReviewedContractWithAndWithoutCache(self) -> None:
        """Freeze the typed example and validate its schema using offline resources."""
        app = Settings()
        router = Router(app)
        router._setKind("api")
        preview = (
            router.post("/preview", [PreviewController, "preview"])
            .name("companies.preview")
            .document(
                summary="Previsualizar un usuario",
                visibility="public",
                tags=("Usuarios", "Usuarios"),
                security=(),
            )
        )
        group = router.group(prefix="/companies/{company_id:int}", routes=[preview])
        router.group(prefix="/v1", routes=[group])
        table, _ = RouteCompiler().compile(router.export()["routes"], None)
        cache = RouteCache()
        restored, _ = cache.fromCache(
            json.loads(json.dumps(cache.toCache(table, None))),
        )
        expected = Path(__file__).with_name("preview.json").read_text(encoding="utf-8")
        for source in (table, restored):
            result = build_document(
                source,
                app=app,
                audience="public",
                title="Empresas",
                api_version="1.0.0",
            )
            self.assertFalse(result.has_errors, result.report)
            self.assertEqual(
                json.dumps(
                    result.document, sort_keys=True, ensure_ascii=False, indent=2,
                )
                + "\n",
                expected,
            )
            validator().validate(result.document)
        model = result.document["components"]["schemas"]["PreviewIn"]
        check = Draft202012Validator(model)
        self.assertTrue(check.is_valid({"displayName": "Ana", "note": None}))
        self.assertFalse(check.is_valid({"displayName": "Ana"}))
        self.assertFalse(check.is_valid({"displayName": "A", "note": "text"}))
        self.assertFalse(check.is_valid({"displayName": "Ana", "note": None, "x": 1}))
        model["type"] = "not-a-schema-type"
        with self.assertRaises(ValidationError):
            validator().validate(result.document)

    def testQueryMediaAndManualInputs(self) -> None:
        """Support explicit query arrays, examples, response headers and null."""
        route = api("QUERY", "/search", manual).document(
            parameters=(
                ParameterSpec("query", "tag", list[str], required=False),
                ParameterSpec("header", "X-Code", int, required=True),
                ParameterSpec("cookie", "locale", str, required=False),
            ),
            body=BodySpec(content={"application/json": MediaSpec(list[str])}),
            responses={
                200: ResponseSpec(
                    "OK",
                    content={
                        "application/json": MediaSpec(
                            TagsResult,
                            examples={"two": {"tags": ["a", "b"]}},
                        ),
                    },
                ),
                201: ResponseSpec(
                    "Created",
                    content={"application/json": MediaSpec(type(None))},
                    headers={"Location": str},
                ),
                204: ResponseSpec("No content", content={}),
                404: ResponseSpec("Missing"),
            },
            visibility="public",
            security=(),
        )
        result = contract(route, public=True)
        self.assertFalse(result.has_errors, result.report)
        validator().validate(result.document)
        op = result.document["paths"]["/search"]["query"]
        self.assertEqual(len(op["parameters"]), 3)
        query = next(p for p in op["parameters"] if p["in"] == "query")
        self.assertEqual((query["style"], query["explode"]), ("form", True))
        self.assertIn("requestBody", op)
        created = op["responses"]["201"]
        self.assertEqual(created["headers"]["Location"]["schema"]["type"], "string")
        self.assertEqual(
            created["content"]["application/json"]["schema"], {"type": "null"},
        )
        self.assertNotIn("content", op["responses"]["204"])

    def testMultipartFileAndOptionalRepeatedFields(self) -> None:
        """Project uploads only for multipart input and preserve required names."""
        mime = "multipart/form-data"
        route = api("POST", "/attachments", manual).document(
            body=BodySpec(content={mime: MediaSpec(UploadForm)}),
            responses={201: ResponseSpec("Created", content={})},
            visibility="public",
            security=(),
        )
        result = contract(route, public=True)
        self.assertFalse(result.has_errors, result.report)
        validator().validate(result.document)
        op = result.document["paths"]["/attachments"]["post"]
        schema = op["requestBody"]["content"][mime]["schema"]
        self.assertTrue(op["requestBody"]["required"])
        self.assertEqual(schema, {"$ref": "#/components/schemas/UploadForm"})
        model = result.document["components"]["schemas"]["UploadForm"]
        self.assertEqual(model["required"], ["attachment"])
        self.assertEqual(
            model["properties"]["attachment"],
            {"contentMediaType": "application/octet-stream"},
        )
        self.assertEqual(
            model["properties"]["label"],
            {"type": "array", "items": {"type": "string"}},
        )
        json_input = api("POST", "/plain", manual).document(
            body=BodySpec(content={"application/json": MediaSpec(UploadForm)}),
        )
        self.assertTrue(contract(json_input).has_errors)
        self.assertTrue(contract(route, json_input).has_errors)

    def testConvertersAndStableIdentity(self) -> None:
        """Document all path tokens and preserve every distinct HTTP method."""
        get = api("GET", "/file/{item:int}", [Actions.Nested, "byId"]).name("file.get")
        post = api("POST", "/file/{item:slug}", [Actions.Nested, "bySlug"])
        compound = api("PATCH", "/file/{id:uuid}.{ext}", Actions).document(
            operation_id="patchFile",
        )
        one = contract(get, post, compound)
        two = contract(compound, post, get)
        self.assertEqual(one.document, two.document)
        self.assertFalse(one.has_errors, one.report)
        validator().validate(one.document)
        paths = one.document["paths"]
        self.assertEqual(set(paths["/file/{item}"]), {"get", "post"})
        self.assertEqual(paths["/file/{item}"]["get"]["operationId"], "get_file_get")
        self.assertRegex(
            paths["/file/{item}"]["post"]["operationId"],
            r"^post_file_item_[a-f0-9]{10}$",
        )
        patch = paths["/file/{id}.{ext}"]["patch"]
        self.assertEqual(patch["operationId"], "patchFile")
        params = patch["parameters"]
        self.assertEqual(params[0]["schema"]["pattern"], "^[^/]+$")
        self.assertEqual(params[1]["schema"]["format"], "uuid")
        self.assertNotIn("private", json.dumps(one.document))

    def testBoundAndUnboundActionsKeepDistinctSignatures(self) -> None:
        """Require an unbound receiver even after inspecting the bound method."""
        bound = api(
            "POST", "/bound/{company_id:int}", [PreviewController, "preview"],
        ).document(visibility="public", security=())
        unbound = api(
            "POST", "/unbound/{company_id:int}", PreviewController.preview,
        ).document(visibility="public", security=())
        self.assertFalse(contract(bound, public=True).has_errors)
        result = contract(bound, unbound, public=True)
        self.assertTrue(result.has_errors)
        self.assertEqual([entry["code"] for entry in result.report], ["OAS003"])

    def testSharedStaticFunctionIsInspectedOnce(self) -> None:
        """Resolve a directly registered static function once across HTTP methods."""
        calls = []
        inspect = builder.inspect_action

        def record(route: CompiledRoute) -> Action:
            """Count uncached signature resolutions."""
            calls.append(route)
            return inspect(route)

        routes = [
            api(method, "/file/{item:slug}", Actions.Nested.bySlug)
            for method in ("GET", "POST")
        ]
        with replace_attribute(builder, "inspect_action", record):
            result = contract(*routes)
        self.assertFalse(result.has_errors, result.report)
        self.assertEqual(len(calls), 1)
        self.assertEqual(set(result.document["paths"]["/file/{item}"]), {"get", "post"})

    def testNoAutomaticWebOrHiddenImports(self) -> None:
        """Do not load private actions or traverse their types in a public contract."""
        selected = api("GET", "/robots.txt").document(visibility="public", security=())
        hidden = api("POST", "/secret", typed).document(
            visibility="hidden",
            summary="Bearer hidden_private_secret",
        )
        table, _ = RouteCompiler().compile(
            [
                selected.export(),
                hidden.export(),
                api("GET", "/private").public().export(),
                FluentRoute("GET", "/admin", mapping)
                .document(summary="Internal")
                .export(),
                FluentRoute("GET", "/view", view="private").export(),
                FluentRoute("WEBSOCKET", "/ws", mapping).export(),
            ],
            None,
        )
        table["POST"]["static"]["/secret"].action["module"] = "_never_import_this"
        result = build_document(
            table, app=Settings(), audience="public", api_version="1",
        )
        self.assertFalse(result.has_errors, result.report)
        self.assertEqual(list(result.document["paths"]), ["/robots.txt"])
        self.assertNotIn("components", result.document)
        self.assertNotIn("secret", json.dumps(result.document))

    def testHardErrorsAndStrictGaps(self) -> None:
        """Reject conflicts without converting missing evidence to invented facts."""
        cases = (
            (
                "OAS001",
                [
                    api("GET", "/p/{id:int}", Actions),
                    api("GET", "/p/{slug:slug}", Actions),
                ],
            ),
            (
                "OAS001",
                [api("GET", "/x").name("case.one"), api("GET", "/y").name("case_one")],
            ),
            (
                "OAS001",
                [
                    api("GET", "/x").document(operation_id="same"),
                    api("POST", "/x").document(operation_id="same"),
                ],
            ),
            ("OAS001", [api("GET", "/x/{a}", Actions), api("POST", "/x/{b}", Actions)]),
            ("OAS002", [api("GET", "/x/{id}", mapping)]),
            ("OAS002", [api("GET", "/p/{identifier:slug}", missing)]),
            (
                "OAS002",
                [
                    api("GET", "/x").document(
                        parameters=(
                            ParameterSpec("header", "X-Code", str, required=True),
                            ParameterSpec("header", "x-code", str, required=True),
                        ),
                    ),
                ],
            ),
            (
                "OAS002",
                [
                    api("GET", "/x").document(
                        parameters=(
                            ParameterSpec(
                                "header", "Authorization", str, required=False,
                            ),
                        ),
                    ),
                ],
            ),
            (
                "OAS003",
                [
                    api("POST", "/p", typed).document(
                        body=BodySpec(
                            content={"application/json": MediaSpec(list[int])},
                        ),
                    ),
                ],
            ),
            (
                "OAS004",
                [
                    api("POST", "/x", typed).document(
                        responses={201: ResponseSpec("Created", content={})},
                    ),
                ],
            ),
            (
                "OAS004",
                [
                    api("DELETE", "/x", manual).document(
                        responses={
                            204: ResponseSpec(
                                "Invalid", content={"text/plain": MediaSpec()},
                            ),
                        },
                    ),
                ],
            ),
            ("OAS007", [api("GET", "/x").document(summary="Bearer secret_test_token")]),
            (
                "OAS007",
                [
                    api("GET", "/x", manual).document(
                        responses={
                            200: ResponseSpec(
                                "OK",
                                content={
                                    "application/json": MediaSpec(
                                        TagsResult,
                                        examples={"invalid": {"tags": [7]}},
                                    ),
                                },
                            ),
                        },
                    ),
                ],
            ),
        )
        for expected, routes in cases:
            with self.subTest(code=expected, path=routes[0].export()["path"]):
                result = contract(*routes)
                self.assertTrue(result.has_errors, result.report)
                self.assertIn(
                    expected, {d["code"] for d in result.report},
                )
        for action, code in (
            (manual, "OAS004"),
            (multiple, "OAS003"),
            (missing, "OAS003"),
        ):
            route = api("POST", "/p", action).document(visibility="public", security=())
            inventory = contract(route)
            self.assertFalse(inventory.has_errors)
            self.assertTrue(contract(route, public=True).has_errors)
            self.assertIn(code, {d["code"] for d in inventory.report})
        self.assertEqual(contract().document["paths"], {})
        empty = contract(public=True)
        self.assertFalse(empty.has_errors, empty.report)
        validator().validate(empty.document)
        self.assertEqual(empty.document["paths"], {})

    def testBuildingNeverExecutesServicesOrGuardDescriptors(self) -> None:
        """Block application I/O and dependency resolution during inspection."""
        route = api("POST", "/preview/{company_id:int}", [PreviewController, "preview"])
        dynamic = api("GET", "/private").middleware(CustomAuthentication)
        for owner, name in (
            (Container, "make"),
            (Container, "build"),
            (sqlite3, "connect"),
            (socket.socket, "connect"),
        ):
            if name in vars(owner):
                self.addCleanup(setattr, owner, name, vars(owner)[name])
            else:
                self.addCleanup(delattr, owner, name)
            setattr(owner, name, forbidden)
        result = contract(route, dynamic)
        self.assertTrue(result.has_errors, result.report)
        self.assertIn("OAS006", {issue["code"] for issue in result.report})

    def testEffectiveAuthentication(self) -> None:
        """Separate guest identity resolution from required access and JWT selection."""
        for middleware in (
            AuthenticateMiddleware,
            RequireRoleMiddleware,
            RequirePermissionMiddleware,
            RequirePolicyMiddleware,
        ):
            protected = api("GET", "/api").middleware(middleware)
            result = contract(protected)
            self.assertFalse(result.has_errors, result.report)
            self.assertEqual(
                result.document["paths"]["/api"]["get"]["security"],
                [{"token": []}],
            )
            self.assertTrue(contract(protected.document(security=())).has_errors)
        option = (
            api("GET", "/api").middleware(ResolveIdentityMiddleware).authGuard("jwt")
        )
        self.assertTrue(contract(option).has_errors)
        self.assertNotIn(
            "security", contract(option, jwt=True).document["paths"]["/api"]["get"],
        )
        token = api("POST", "/api").authGuard("jwt").middleware(AuthenticateMiddleware)
        jwt = contract(token, jwt=True)
        self.assertEqual(
            jwt.document["components"]["securitySchemes"]["jwt"]["bearerFormat"], "JWT",
        )
        web = FluentRoute("GET", "/web", mapping).middleware(AuthenticateMiddleware)
        web.document(visibility="public")
        cookie = contract(web, public=True)
        self.assertFalse(cookie.has_errors, cookie.report)
        self.assertEqual(
            cookie.document["components"]["securitySchemes"]["session"]["name"],
            "test_session",
        )
        route = api("GET", "/open").public().middleware(AuthenticateTokenMiddleware)
        route.document(security=(), visibility="public")
        self.assertTrue(contract(route, public=True).has_errors)
        route.withOutMiddleware(AuthenticateTokenMiddleware)
        self.assertFalse(contract(route, public=True).has_errors)
        for requirement in (({"missing": ()},), ({"token": ("write",)},)):
            self.assertTrue(
                contract(api("GET", "/").document(security=requirement)).has_errors,
            )

    def testPolicyIsSharedByPath(self) -> None:
        """Do not infer a native validation response across a custom policy."""
        hidden = api("GET", "/p", [PolicyController, "handle"]).document(
            visibility="hidden",
        )
        target = api("POST", "/p", typed).document(visibility="public", security=())
        result = contract(hidden, target, public=True)
        self.assertTrue(result.has_errors)
        self.assertNotIn("422", result.document["paths"]["/p"]["post"]["responses"])

    def testProjectionBlocksNestedSecretsAndInvalidPaths(self) -> None:
        """Keep credentials and invalid paths out of contracts and report messages."""
        for route in (
            api("GET", "/a", with_secret),
            api("GET", "/b").document(summary="Cookie: sid=do_not_publish"),
            api("GET", "/c").document(description="Authorization: do_not_publish"),
            api("GET", "/d?token=yes"),
            api("GET", "/e#fragment"),
            api("GET", "/f/{key:int}", deferred),
        ):
            with self.subTest(path=route.export()["path"]):
                result = contract(route)
                self.assertTrue(result.has_errors)
                self.assertNotIn("do_not_publish", json.dumps(result.report))
        unknown = contract(api("GET", "/unknown", unresolved))
        self.assertFalse(unknown.has_errors)
        self.assertIn("OAS005", {d["code"] for d in unknown.report})

    def testExplicitSharedBodyMustSatisfyBothReaders(self) -> None:
        """Permit one object only when both readers accept its structural fields."""
        for model in (InputA, SharedInput):
            route = api("POST", "/shared", shared).document(
                body=BodySpec(content={"application/json": MediaSpec(model)}),
                visibility="public",
                security=(),
            )
            result = contract(route, public=True)
            self.assertEqual(result.has_errors, model is InputA, result.report)
        self.assertEqual(
            set(result.document["components"]["schemas"]),
            {"SharedInput", "OrionisValidationError"},
        )
        validator().validate(result.document)

    def testWebValidationIsDistinctFromSuccessfulRedirection(self) -> None:
        """Require the browser and JSON validation variants on a web profile."""
        route = FluentRoute("POST", "/form", typed)
        route.document(
            visibility="public",
            security=(),
            responses={
                302: ResponseSpec(
                    "Invalid form", content={}, headers={"Location": str},
                ),
                422: ResponseSpec("Validation error"),
            },
        )
        result = contract(route, public=True)
        self.assertFalse(result.has_errors, result.report)
        self.assertEqual(
            set(result.document["paths"]["/form"]["post"]["responses"]),
            {"302", "422", "200"},
        )
        validator().validate(result.document)
        missing_web = FluentRoute("POST", "/form", typed).document(
            visibility="public", security=(), responses={404: ResponseSpec("Missing")},
        )
        self.assertTrue(contract(missing_web, public=True).has_errors)
        direct = (
            FluentRoute("POST", "/form", typed)
            .public()
            .document(visibility="public", security=())
        )
        result = contract(direct, public=True)
        self.assertFalse(result.has_errors, result.report)
        self.assertIn(
            "OrionisValidationError", result.document["components"]["schemas"],
        )

    def testSamePathExcludedControllerDoesNotAffectCachedSchema(self) -> None:
        """Use a policy marker without resolving another hidden action on cache hits."""
        for owner, method, blocked in (
            (PreviewController, "preview", False),
            (PolicyController, "handle", True),
        ):
            other = api("GET", "/same", [owner, method]).document(visibility="hidden")
            target = api("POST", "/same", typed).document(
                visibility="public", security=(),
            )
            table, _ = RouteCompiler().compile([other.export(), target.export()], None)
            before = build_document(
                table, app=Settings(), audience="public", api_version="1",
            )
            cache = RouteCache()
            warm, _ = cache.fromCache(
                json.loads(json.dumps(cache.toCache(table, None))),
            )
            warm["GET"]["static"]["/same"].action["module"] = "_not_loaded"
            after = build_document(
                warm, app=Settings(), audience="public", api_version="1",
            )
            self.assertEqual(before, after)
            self.assertEqual(after.has_errors, blocked, after.report)
