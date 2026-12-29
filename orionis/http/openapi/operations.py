"""Reconcile declared metadata with route, container and kernel behavior."""

from __future__ import annotations
from annotationlib import ForwardRef
from dataclasses import dataclass
from typing import TYPE_CHECKING, get_origin, is_typeddict
import msgspec
from orionis.http.openapi.inspection import input_models, unwrap_annotation
from orionis.http.routes.params_types import PARAM_TYPES
from orionis.schemas.schema import Schema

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
    """
    Map an actual router converter to its canonical path schema.

    Parameters
    ----------
    kind : str
        Converter name parsed from the route template.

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
    """
    Recognize direct results that the kernel wraps in a JSON success response.

    Parameters
    ----------
    model : object
        Python type to describe in the schema.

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


def _refines_mapping(annotation: object, explicit: object) -> bool:
    """
    Recognize a typed schema that refines a bare dictionary annotation.

    Parameters
    ----------
    annotation : object
        Python annotation declared by the action.
    explicit : object
        Response model supplied by the route metadata.

    Returns
    -------
    bool
        Whether the explicit type can supply the missing mapping shape.
    """
    return annotation is dict and (
        is_typeddict(explicit) or get_origin(explicit) is dict
    )


def _covers_input(model: type, candidate: type) -> bool:
    """
    Prove structural coverage without instantiating either input model.

    Parameters
    ----------
    model : type
        Python type to describe in the schema.
    candidate : type
        Explicit request model to compare against the injected model.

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
    """
    Require one concrete input model across all declared media.

    Parameters
    ----------
    body : dict or None
        Request body metadata declared on the route.
    models : list[type]
        Input schemas resolved from the action signature.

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
    except AttributeError, NameError, TypeError, ValueError:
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

    def _inputParameter(self, param: dict) -> dict:
        """
        Describe a declared query, header or cookie parameter.

        Parameters
        ----------
        param : dict
            Query, header or cookie parameter metadata.

        Returns
        -------
        dict
            Parameter with form serialization for repeated query values.
        """
        model = param["schema"]
        value = {
            "name": param["name"],
            "in": param["location"],
            "required": param["required"],
            "schema": self.schemas.root(model, self.item.route),
        }
        if param["location"] == "query" and get_origin(model) is list:
            value.update(style="form", explode=True)
        return value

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
        seen = {
            ("header", "authorization"),
            ("header", "content-type"),
            ("header", "accept"),
        }
        for param in self.docs.get("parameters", ()):
            location, name = param["location"], param["name"]
            key = (location, name.lower() if location == "header" else name)
            if key in seen:
                self.diagnostics.add(route, "OAS002", "Repeated or reserved parameter.")
                continue
            seen.add(key)
            if location == "path":
                kind = self.item.converters.get(name)
                model = param["schema"]
                if kind is None or model is not PARAM_TYPES[kind]["converter"]:
                    self.diagnostics.add(
                        route,
                        "OAS002",
                        "Path metadata conflicts with URL.",
                    )
                    continue
                value = parameters[key]
            else:
                value = self._inputParameter(param)
                parameters[key] = value
            if param.get("description"):
                value["description"] = param["description"]
        return [parameters[key] for key in sorted(parameters)]

    def _body(self, models: list[type]) -> dict | None:
        """
        Describe a single reader input and reject incompatible declarations.

        Parameters
        ----------
        models : list[type]
            Input schemas resolved from the action signature.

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
        """
        Match documented media with the reader used by the container.

        Parameters
        ----------
        body : dict
            Request body metadata declared on the route.
        models : list[type]
            Input schemas resolved from the action signature.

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
                    route,
                    "OAS003",
                    "Unsupported injected media type.",
                )
            if model is not None:
                if spec.get("schema") is not None and spec["schema"] != model:
                    self.diagnostics.add(route, "OAS003", "Incompatible body schema.")
                spec = {**spec, "schema": model}
            result["content"][mime] = self.schemas.media(
                spec,
                route,
                multipart=mime == "multipart/form-data",
            )
        return result

    def _explicit(self, code: str, spec: dict) -> dict:
        """
        Check bodyless statuses and emit typed headers and content.

        Parameters
        ----------
        code : str
            HTTP status code of the response.
        spec : dict
            Declared description, headers and response content.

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
                route,
                "OAS004",
                "Declare an empty content map here.",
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
        self,
        response: dict,
        content: dict | None,
        model: object,
    ) -> None:
        """
        Retain return metadata and allow refinement of an untyped mapping.

        Parameters
        ----------
        response : dict
            Success response to update with the resolved schema.
        content : dict or None
            Media descriptions supplied for the successful response.
        model : object
            Python type to describe in the schema.

        Returns
        -------
        None
            Set the JSON representation or diagnose a conflicting declaration.
        """
        route = self.item.route
        explicit = (content or {}).get(_JSON, {}).get("schema")
        annotation = self.action.returns
        media = response.setdefault("content", {}).setdefault(_JSON, {})
        if content is not None and set(content) != {_JSON}:
            self.diagnostics.add(route, "OAS004", "Direct results use JSON only.")
        if explicit is not None and explicit != model:
            if _refines_mapping(annotation, explicit):
                return
            self.diagnostics.add(route, "OAS004", "Direct JSON has a different shape.")
        media["schema"] = self.schemas.root(annotation, route, output=True)

    def _directSuccess(
        self,
        responses: dict,
        model: object,
        successes: set[str],
    ) -> None:
        """
        Infer JSON content for each declared schema success or the default 200.

        Parameters
        ----------
        responses : dict
            Responses already populated from route metadata.
        model : object
            Return annotation stripped of descriptive metadata.
        successes : set[str]
            Declared success codes, excluding validation redirects.

        Returns
        -------
        None
            Attach the output schema and report incompatible status codes.
        """
        route = self.item.route
        declared = self.docs.get("responses", {})
        if not isinstance(model, type) or not issubclass(model, Schema):
            if successes - {"200"}:
                self.diagnostics.add(route, "OAS004", "Direct JSON has status 200.")
            successes = {"200"}
        for code in sorted(successes or {"200"}):
            if code in {"204", "205"}:
                self.diagnostics.add(
                    route,
                    "OAS004",
                    "A schema response requires a JSON body.",
                )
                continue
            response = responses.setdefault(code, {"description": "Respuesta correcta"})
            content = declared.get(code, {}).get("content")
            self._directSchema(response, content, model)

    def _success(self, responses: dict, model: object, *, web_redirect: bool) -> None:
        """
        Reconcile explicit successes with kernel JSON wrapping.

        Parameters
        ----------
        responses : dict
            Response map indexed by HTTP status code.
        model : object
            Python type to describe in the schema.
        web_redirect : bool
            Whether a 302 response can indicate failed web validation.

        Returns
        -------
        None
            Populate direct responses and flag uncertain representations.
        """
        route = self.item.route
        declared = self.docs.get("responses", {})
        successes = {
            code for code in declared if code.startswith(("2", "3")) and code != "304"
        }
        if web_redirect:
            successes.discard("302")
        if _direct(model):
            self._directSuccess(responses, model, successes)
            return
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
            return
        self.diagnostics.add(
            route,
            "OAS004",
            "No known success response.",
            severity="uncertain",
        )
        responses.setdefault("default", {"description": "Respuesta sin especificar"})

    def _errors(self, responses: dict) -> None:
        """
        Add the native rejection only when the API error policy applies.

        Parameters
        ----------
        responses : dict
            Response map indexed by HTTP status code.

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
                route,
                "OAS004",
                "Conflict with native validation errors.",
            )
        response = responses.setdefault(
            "422",
            {"description": "Datos de entrada inválidos"},
        )
        response.setdefault("content", {}).setdefault(_JSON, {})["schema"] = {
            "$ref": _VALIDATION,
        }
        self.validation = True

    def build(self, security: Security) -> dict:
        """
        Build one operation with the effective native security requirements.

        Parameters
        ----------
        security : Security
            Native authentication and authorization policy for the contract.

        Returns
        -------
        dict
            One OpenAPI operation.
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
        model = unwrap_annotation(self.action.returns)
        responses = {
            code: self._explicit(code, spec)
            for code, spec in self.docs.get("responses", {}).items()
        }
        self._success(
            responses,
            model,
            web_redirect=bool(models) and route.kind == "web" and not route.public,
        )
        if models:
            self._errors(responses)
        access, failures = security.requirements(route, self.docs.get("security"))
        if not self.policy:
            for code, description in failures.items():
                responses.setdefault(code, {"description": description})
        result["responses"] = responses
        if access is not None:
            result["security"] = access
        return result
