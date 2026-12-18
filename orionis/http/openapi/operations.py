"""Reconcile declared metadata with route, container and kernel behavior."""

from __future__ import annotations
from annotationlib import ForwardRef
from dataclasses import dataclass
from typing import TYPE_CHECKING, Annotated, get_args, get_origin, is_typeddict
import msgspec
from orionis.http.openapi.inspection import input_models
from orionis.http.routes.params_types import PARAM_TYPES

if TYPE_CHECKING:
    from orionis.http.openapi.checks import Schemas
    from orionis.http.openapi.diagnostics import Diagnostics
    from orionis.http.openapi.inspection import Action
    from orionis.http.openapi.inventory import Operation
    from orionis.http.openapi.security import Security


_JSON = "application/json"
"""Canonical media type for automatically documented JSON."""
_VALIDATION = "#/components/schemas/OrionisValidationError"
"""Reserved internal JSON pointer for validation failures."""
_READERS = frozenset(
    (
        _JSON,
        "application/msgpack",
        "application/x-www-form-urlencoded",
        "multipart/form-data",
    ),
)
"""Media understood by the injected schema reader."""


def _path_schema(kind: str) -> dict:
    """Map an actual router converter to its canonical path schema.

    Returns
    -------
    dict
        Parameter constraints preserving the distinction between slug and str.
    """
    if kind == "int":
        return {"type": "integer", "minimum": 0}
    if kind == "uuid":
        return {"type": "string", "format": "uuid"}
    schema = {"type": "string", "pattern": f"^{PARAM_TYPES[kind]['pattern']}$"}
    if kind == "str":
        schema["minLength"] = 1
    return schema


def _direct(model: object) -> bool:
    """Recognize direct results that the kernel wraps in a JSON success response.

    Returns
    -------
    bool
        Whether the return type identifies a direct JSON result.
    """
    return (
        model is dict
        or get_origin(model) is dict
        or is_typeddict(model)
        or (isinstance(model, type) and issubclass(model, msgspec.Struct))
    )


def _covers_input(model: type, candidate: type) -> bool:
    """Prove structural coverage without instantiating either input model.

    Returns
    -------
    bool
        Whether the explicit object's encoded fields cover this injected schema.
    """
    config = model.__struct_config__
    proposed = candidate.__struct_config__
    if config.tag is not None or proposed.tag is not None or proposed.array_like:
        return False
    supplied = {f.encode_name: f for f in msgspec.structs.fields(candidate)}
    expected = msgspec.structs.fields(model)
    if config.forbid_unknown_fields and (
        not proposed.forbid_unknown_fields or len(supplied) != len(expected)
    ):
        return False
    return all(
        (field := supplied.get(target.encode_name)) is not None
        and target.type == field.type
        and (not target.required or field.required)
        for target in expected
    )


def _shared_body(body: dict | None, models: list[type]) -> bool:
    """Require one concrete input model across all declared media.

    Returns
    -------
    bool
        Whether every injected reader can accept the declared object shape.
    """
    if not body:
        return False
    candidates = [spec["schema"] for spec in body["content"].values()]
    model = candidates[0]
    if not isinstance(model, type) or not issubclass(model, msgspec.Struct):
        return False
    try:
        return all(m is model for m in candidates) and all(
            _covers_input(reader, model) for reader in models
        )
    except (AttributeError, NameError, TypeError, ValueError):
        return False


@dataclass(slots=True)
class OperationBuilder:
    """Accumulate exclusively documentary facts for one selected operation."""

    item: Operation
    """Route and normalized identity."""
    action: Action
    """Resolved callable signature."""
    docs: dict
    """Resolved declaration."""
    diagnostics: Diagnostics
    """Private findings."""
    schemas: Schemas
    """Batch shared with the other operations."""
    policy: bool
    """Whether the path has its own exception handling."""
    validation: bool = False
    """Whether the native validation component is needed."""

    def _parameters(self) -> list[dict]:
        """Merge path descriptions and explicit query, header or cookie parameters.

        Returns
        -------
        list
            Parameters ordered independently of registration order.
        """
        route = self.item.route
        parameters = {
            ("path", name): {
                "name": name,
                "in": "path",
                "required": True,
                "schema": _path_schema(kind),
            }
            for name, kind in self.item.converters.items()
        }
        seen = set()
        for param in self.docs.get("parameters", ()):
            location, name = param["location"], param["name"]
            key = (location, name.lower() if location == "header" else name)
            if key in seen or (
                location == "header"
                and key[1]
                in {
                    "authorization",
                    "content-type",
                    "accept",
                }
            ):
                self.diagnostics.add(route, "OAS002", "Repeated or reserved parameter.")
                continue
            seen.add(key)
            model = param["schema"]
            if location == "path":
                kind = self.item.converters.get(name)
                if kind is None or model is not PARAM_TYPES[kind]["converter"]:
                    self.diagnostics.add(
                        route, "OAS002", "Path metadata conflicts with URL.",
                    )
                    continue
                value = parameters[key]
            else:
                value = {
                    "name": name,
                    "in": location,
                    "required": param["required"],
                    "schema": self.schemas.root(model, route),
                }
                if location == "query" and get_origin(model) is list:
                    value.update(style="form", explode=True)
                parameters[key] = value
            if param.get("description"):
                value["description"] = param["description"]
        return [parameters[key] for key in sorted(parameters)]

    def _body(self, models: list[type]) -> dict | None:
        """Describe a single reader input and reject incompatible declarations.

        Returns
        -------
        dict or None
            Request body without any changes to runtime argument resolution.
        """
        route = self.item.route
        body = self.docs.get("body")
        unique = list(dict.fromkeys(models))
        if len(unique) > 1 and not _shared_body(body, unique):
            self.diagnostics.add(
                route,
                "OAS003",
                "Multiple injected schemas consume the same input.",
                severity="uncertain",
            )
        if not body and len(unique) != 1:
            return None
        if route.method in ("GET", "DELETE"):
            self.diagnostics.add(
                route,
                "OAS003",
                "Body support varies between HTTP clients.",
                severity="warning" if body else "uncertain",
            )
        model = unique[0] if len(unique) == 1 else None
        if any(m.__struct_config__.array_like for m in unique):
            self.diagnostics.add(route, "OAS003", "Injected schemas require objects.")
        if not body:
            return {
                "required": True,
                "content": {_JSON: {"schema": self.schemas.root(model, route)}},
            }
        return self._declaredBody(body, unique)

    def _declaredBody(self, body: dict, models: list[type]) -> dict:
        """Match documented media with the reader used by the container.

        Returns
        -------
        dict
            Explicit body with any inferred model constraints preserved.
        """
        route = self.item.route
        model = models[0] if len(models) == 1 else None
        if models and not body["required"]:
            self.diagnostics.add(route, "OAS003", "An injected body is required.")
        result = {"required": body["required"], "content": {}}
        if body.get("description"):
            result["description"] = body["description"]
        for mime, declared in body["content"].items():
            spec = declared
            if models and mime not in _READERS:
                self.diagnostics.add(
                    route, "OAS003", "Unsupported injected media type.",
                )
            if model is not None:
                if spec.get("schema") is not None and spec["schema"] != model:
                    self.diagnostics.add(route, "OAS003", "Incompatible body schema.")
                spec = {**spec, "schema": model}
            result["content"][mime] = self.schemas.media(spec, route)
        return result

    def _explicit(self, code: str, spec: dict) -> dict:
        """Check bodyless statuses and emit typed headers and content.

        Returns
        -------
        dict
            One response object.
        """
        route = self.item.route
        result = {"description": spec["description"]}
        content = spec.get("content")
        if (code.startswith("1") or code in {"204", "205", "304"}) and content != {}:
            self.diagnostics.add(
                route, "OAS004", "Declare an empty content map here.",
            )
        if content:
            result["content"] = {
                mime: self.schemas.media(value, route, output=True)
                for mime, value in content.items()
            }
        if headers := spec.get("headers"):
            if any(name.lower() == "content-type" for name in headers):
                self.diagnostics.add(route, "OAS004", "Describe media through content.")
            result["headers"] = {
                key: {"schema": self.schemas.root(value, route, output=True)}
                for key, value in headers.items()
            }
        return result

    def _directSchema(
        self, response: dict, content: dict | None, model: object,
    ) -> None:
        """Retain return metadata and allow refinement of an untyped mapping.

        Returns
        -------
        None
            Set the JSON representation or diagnose a conflicting declaration.
        """
        route = self.item.route
        explicit = (content or {}).get(_JSON, {}).get("schema")
        media = response.setdefault("content", {}).setdefault(_JSON, {})
        if content is not None and set(content) != {_JSON}:
            self.diagnostics.add(route, "OAS004", "Direct results use JSON only.")
        if explicit is not None and explicit != model:
            if self.action.returns is dict and (
                is_typeddict(explicit) or get_origin(explicit) is dict
            ):
                return
            self.diagnostics.add(route, "OAS004", "Direct JSON has a different shape.")
        media["schema"] = self.schemas.root(self.action.returns, route, output=True)

    def _success(self, responses: dict, model: object, *, web_redirect: bool) -> str:
        """Reconcile explicit successes with kernel JSON wrapping.

        Returns
        -------
        str
            Success provenance for the private report.
        """
        route = self.item.route
        declared = self.docs.get("responses", {})
        successes = {
            code for code in declared if code.startswith(("2", "3")) and code != "304"
        }
        if web_redirect:
            successes.discard("302")
        if _direct(model):
            if successes - {"200"}:
                self.diagnostics.add(route, "OAS004", "Direct JSON has status 200.")
            response = responses.setdefault(
                "200", {"description": "Respuesta correcta"},
            )
            content = declared.get("200", {}).get("content")
            self._directSchema(response, content, model)
            return "kernel"
        if model in (list, str, bytes, float, int, bool, None, type(None)) or (
            get_origin(model) is list
        ):
            self.diagnostics.add(
                route,
                "OAS004",
                "Unsupported direct return type.",
                severity="uncertain",
            )
        if isinstance(model, (str, ForwardRef)):
            self.diagnostics.add(
                route,
                "OAS005",
                "Unresolved return annotation.",
                severity="uncertain",
            )
        if successes:
            if any(declared[code]["content"] is None for code in successes):
                self.diagnostics.add(
                    route,
                    "OAS004",
                    "Specify success content or an empty map.",
                    severity="uncertain",
                )
            return "declared"
        self.diagnostics.add(
            route,
            "OAS004",
            "No known success response.",
            severity="uncertain",
        )
        responses.setdefault("default", {"description": "Respuesta sin especificar"})
        return "unknown"

    def _errors(self, responses: dict) -> None:
        """Add the native rejection only when the API error policy applies.

        Returns
        -------
        None
            Update responses or request explicit handling for unknown policies.
        """
        route = self.item.route
        if self.policy or (route.kind == "web" and not route.public):
            declared = self.docs.get("responses", {})
            if self.policy:
                described = any(
                    key.startswith("4") or key == "default" for key in declared
                )
            else:
                described = {"302", "422"} <= declared.keys()
            if not described:
                self.diagnostics.add(
                    route,
                    "OAS004",
                    "Review web or custom validation responses.",
                    severity="uncertain",
                )
            return
        explicit = self.docs.get("responses", {}).get("422", {}).get("content")
        if explicit is not None and (
            set(explicit) != {_JSON} or explicit[_JSON].get("schema") is not None
        ):
            self.diagnostics.add(
                route, "OAS004", "Conflict with native validation errors.",
            )
        response = responses.setdefault(
            "422", {"description": "Datos de entrada inválidos"},
        )
        response.setdefault("content", {}).setdefault(_JSON, {})["schema"] = {
            "$ref": _VALIDATION,
        }
        self.validation = True

    def build(self, security: Security) -> tuple[dict, dict]:
        """Build one operation and a separate record of its evidence.

        Returns
        -------
        tuple
            Public operation and private decisions.
        """
        route = self.item.route
        result = {"operationId": self.item.identifier}
        for field in ("summary", "description", "deprecated", "tags"):
            if self.docs.get(field) is not None and self.docs[field] != []:
                result[field] = self.docs[field]
        if params := self._parameters():
            result["parameters"] = params
        models = input_models(self.item, self.action, self.diagnostics)
        if body := self._body(models):
            result["requestBody"] = body
        model = self.action.returns
        if get_origin(model) is Annotated:
            model = get_args(model)[0]
        responses = {
            code: self._explicit(code, spec)
            for code, spec in self.docs.get("responses", {}).items()
        }
        success = self._success(
            responses, model,
            web_redirect=bool(models) and route.kind == "web" and not route.public,
        )
        if models:
            self._errors(responses)
        result["responses"] = responses
        access = security.requirements(route, self.docs.get("security"))
        if access is not None:
            result["security"] = access
        return result, {
            "method": route.method,
            "path": self.item.path,
            "operationId": self.item.identifier,
            "body": "injected" if models else ("declared" if body else "none"),
            "success": success,
            "security": "declared"
            if self.docs.get("security") is not None
            else ("middleware" if access else "unknown"),
        }
