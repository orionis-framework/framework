"""Inspect trusted handlers without constructing controllers or resolving services."""

from __future__ import annotations
import inspect
from annotationlib import Format, ForwardRef
from dataclasses import dataclass
from importlib import import_module
from types import FunctionType
from typing import TYPE_CHECKING, Annotated, Any, get_args, get_origin, get_type_hints
from orionis.http.request import Request
from orionis.http.routes.params_types import PARAM_TYPES
from orionis.introspection.dependencies.reflection import ReflectDependencies

if TYPE_CHECKING:
    from orionis.http.openapi.diagnostics import Diagnostics
    from orionis.http.openapi.inventory import Operation
    from orionis.http.routes.entities.compiled_route import CompiledRoute
    from orionis.introspection.dependencies.entities.signature import Signature


@dataclass(frozen=True, slots=True)
class Action:
    """Describe a resolved function or method without storing a bound instance."""

    signature: inspect.Signature
    """Python parameters after removing any bound receiver."""
    dependencies: Signature
    """The container's own argument classification."""
    returns: object
    """Annotated return type, or the empty annotation sentinel."""
    policy: bool
    """Whether this controller declares a path-level policy."""


def _lookup(parent: object, name: str) -> object:
    """Traverse qualified names without invoking descriptors.

    Returns
    -------
    object
        Raw attribute from the defining module or class.
    """
    for part in name.split("."):
        if not part.isidentifier():
            msg = "Invalid qualified handler name."
            raise ValueError(msg)
        parent = inspect.getattr_static(parent, part)
    return parent


def _unwrap(annotation: object) -> object:
    """Remove descriptive extras when classifying a transport type.

    Returns
    -------
    object
        Underlying declared type.
    """
    if get_origin(annotation) is Annotated:
        return get_args(annotation)[0]
    return annotation


def inspect_action(route: CompiledRoute) -> Action:
    """Resolve a trusted action and retain both Python and container signatures.

    Returns
    -------
    Action
        Signature information without any application service instances.
    """
    descriptor = route.action
    module = import_module(descriptor["module"])
    bound = policy = False
    if "class" in descriptor:
        owner = _lookup(module, descriptor["class"])
        method = descriptor["method"]
        raw = inspect.getattr_static(owner, method)
        if not isinstance(owner, type) or not isinstance(
            raw,
            (staticmethod, classmethod, FunctionType),
        ):
            msg = "Unsupported action descriptor."
            raise TypeError(msg)
        func = raw.__func__ if isinstance(raw, (classmethod, staticmethod)) else raw
        if not inspect.isfunction(func):
            msg = "Expected a Python method."
            raise TypeError(msg)
        policy = inspect.getattr_static(owner, "http_protocol_policy", None) is not None
        bound = not isinstance(raw, staticmethod)
        dependencies = ReflectDependencies(owner).methodSignature(method)
    else:
        func = _lookup(module, descriptor["function"])
        if not inspect.isfunction(func):
            msg = "Expected a Python function."
            raise TypeError(msg)
        dependencies = ReflectDependencies(func).callableSignature()
    signature = inspect.signature(func, annotation_format=Format.FORWARDREF)
    if bound:
        signature = signature.replace(
            parameters=list(signature.parameters.values())[1:],
        )
    returns = signature.return_annotation
    if isinstance(returns, (str, ForwardRef)) or any(
        isinstance(p.annotation, (str, ForwardRef))
        for p in signature.parameters.values()
    ):
        try:
            hints = get_type_hints(func, include_extras=True)
        except (TypeError, NameError, AttributeError, SyntaxError):
            hints = {}
        returns = hints.get("return", returns)
        signature = signature.replace(parameters=[
            p.replace(annotation=hints.get(p.name, p.annotation))
            for p in signature.parameters.values()
        ])
    return Action(signature, dependencies, returns, policy)


def _check_path(item: Operation, action: Action, diagnostics: Diagnostics) -> None:
    """Verify keyword binding and the concrete converter type for each token.

    Returns
    -------
    None
        Report conflicts instead of changing argument binding.
    """
    params = action.signature.parameters
    variadic = any(p.kind == p.VAR_KEYWORD for p in params.values())
    for name, kind in item.converters.items():
        param = params.get(name)
        if param is None or param.kind in {param.VAR_KEYWORD, param.VAR_POSITIONAL}:
            if not variadic:
                diagnostics.add(item.route, "OAS002", f"Missing path argument {name}.")
            continue
        if param.kind == param.POSITIONAL_ONLY:
            diagnostics.add(item.route, "OAS002", "Path argument is positional-only.")
        annotation = _unwrap(param.annotation)
        if isinstance(annotation, (str, ForwardRef)):
            diagnostics.add(
                item.route, "OAS005", f"Unresolved annotation for {name}.",
                severity="uncertain",
            )
        if isinstance(annotation, type) and annotation not in (
            Any,
            object,
            param.empty,
            PARAM_TYPES[kind]["converter"],
        ):
            diagnostics.add(item.route, "OAS002", f"Incompatible converter for {name}.")


def input_models(
    item: Operation,
    action: Action,
    diagnostics: Diagnostics,
) -> list[type]:
    """Select only outstanding schema arguments the container would populate.

    Returns
    -------
    list
        Body models, with no synthetic parameters for application dependencies.
    """
    _check_path(item, action, diagnostics)
    models = []
    for name, dep in action.dependencies.ordered.items():
        if name in item.converters:
            continue
        param = action.signature.parameters[name]
        if param.default is not param.empty:
            continue
        if dep.is_schema:
            models.append(dep.type)
        elif dep.type is Request:
            diagnostics.add(
                item.route,
                "OAS003",
                "Review manual Request reads.",
                severity="info",
            )
        elif (
            not dep.resolved
            or not isinstance(dep.type, type)
            or dep.type in (Any, str)
            or param.kind == param.POSITIONAL_ONLY
        ):
            diagnostics.add(
                item.route,
                "OAS003",
                f"Unknown source for required argument {name}.",
                severity="uncertain",
            )
    return models
