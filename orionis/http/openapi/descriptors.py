"""Snapshot route documentation and resolve nominal types when building a contract."""

import re
from collections.abc import Mapping, Sequence
from dataclasses import fields
from enum import Enum
from importlib import import_module
from types import UnionType
from typing import TYPE_CHECKING, Literal, get_args, get_origin, is_typeddict
from uuid import UUID
import msgspec
from orionis.http.openapi.specs import (
    BodySpec,
    MediaSpec,
    ParameterSpec,
    ResponseSpec,
    _text,
)
from orionis.schemas.fields import AnyOf

if TYPE_CHECKING:
    from collections.abc import Callable

_PRIMITIVES = {
    "str": str,
    "int": int,
    "float": float,
    "bool": bool,
    "null": type(None),
    "uuid": UUID,
}
"""Leaf type names that never require an application import."""

_MAX_DEPTH = 32
"""Maximum nesting depth for type expressions in a route descriptor."""


class _Declaration(msgspec.Struct, forbid_unknown_fields=True):
    """Validate the same metadata shape at registration and cache restoration."""

    summary: str | None
    """Operation summary."""
    description: str | None
    """Operation description."""
    tags: list[str]
    """Ordered tag names."""
    deprecated: bool | None
    """Explicit deprecation status."""
    operation_id: str | None
    """Optional identifier independent of internal route identifiers."""
    visibility: Literal["public", "internal", "hidden"] | None
    """Explicit audience selection, independent of the execution profile."""
    parameters: list[ParameterSpec]
    """Declared HTTP parameters."""
    body: BodySpec | None
    """Request description."""
    responses: dict[str, ResponseSpec]
    """Explicit responses by status code."""
    security: list[dict[str, list[str]]] | None
    """Security alternatives or None for inference."""

    def __post_init__(self) -> None:
        """Check route-level constraints before preserving the declaration.

        Returns
        -------
        None
            Ensure that textual keys are usable and statuses are well formed.
        """
        for label in (self.operation_id, self.summary, *self.tags):
            if label is not None:
                _text(label)
        for key in self.responses:
            if key != "default" and not re.fullmatch(r"[1-5]\d{2}", key, re.ASCII):
                message = "Expected an HTTP response status or default."
                raise ValueError(message)
        for alternative in self.security or ():
            for name in alternative:
                _text(name)


def _nominal(value: object) -> bool:
    """Identify concrete importable model families.

    Parameters
    ----------
    value : object
        Proposed class or resolved object.

    Returns
    -------
    bool
        Whether the class is a supported concrete model.
    """
    return (
        isinstance(value, type)
        and not getattr(value, "__parameters__", ())
        and value is not msgspec.Struct
        and value is not Enum
        and (is_typeddict(value) or issubclass(value, (msgspec.Struct, Enum)))
    )


def _qualified(name: str) -> bool:
    """Recognize dotted identifiers without expressions or local class markers.

    Parameters
    ----------
    name : str
        Module or nested class name.

    Returns
    -------
    bool
        Whether every name segment is an identifier.
    """
    return isinstance(name, str) and all(
        part.isidentifier() and not part.startswith("__") for part in name.split(".")
    )


def _encode_type(value: object, depth: int = 0) -> dict:
    """Encode only the type constructions supported in manual descriptions.

    Parameters
    ----------
    value : object
        Python type supplied by the route author.
    depth : int
        Current type expression depth.

    Returns
    -------
    dict
        Reference composed of JSON data without executable expressions.
    """
    if depth > _MAX_DEPTH:
        message = "Documentation type exceeds the nesting limit."
        raise ValueError(message)
    for key, cls in _PRIMITIVES.items():
        if value is cls:
            return {"kind": key}
    if _nominal(value):
        module, name = value.__module__, value.__qualname__
        if not (_qualified(module) and _qualified(name)):
            message = "Documented models must have importable module and class names."
            raise ValueError(message)
        return {"kind": "model", "module": module, "qualname": name}
    origin, args = get_origin(value), get_args(value)
    if origin is list and len(args) == 1:
        return {"kind": "list", "item": _encode_type(args[0], depth + 1)}
    if origin is dict and args[:-1] == (str,):
        return {"kind": "dict", "item": _encode_type(args[1], depth + 1)}
    if origin is UnionType:
        return {"kind": "union", "items": [_encode_type(v, depth + 1) for v in args]}
    message = "Use a concrete model, JSON type, list, string-keyed map or union."
    raise TypeError(message)


def _resolve_model(module: str, name: str) -> type:
    """Look up a model without invoking properties or module attribute hooks.

    Parameters
    ----------
    module : str
        Trusted application module to import for the selected operation.
    name : str
        Qualified name of a model defined in that module.

    Returns
    -------
    type
        Resolved model class.
    """
    value = import_module(module)
    for part in name.split("."):
        value = vars(value)[part]
        if not isinstance(value, type):
            message = "Expected an importable documentation class."
            raise TypeError(message)
    if not _nominal(value) or (value.__module__, value.__qualname__) != (module, name):
        message = "Documented model does not match its declaration."
        raise ValueError(message)
    return value


def _decode_type(data: object, *, resolve: bool, depth: int = 0) -> object:
    """Check the complete descriptor grammar before optional model lookup.

    Parameters
    ----------
    data : object
        JSON type reference from the route table.
    resolve : bool
        Enable application imports only when building the live schema.
    depth : int
        Current type expression depth.

    Returns
    -------
    object
        A detached JSON descriptor or the corresponding Python type.
    """
    if depth > _MAX_DEPTH:
        message = "Documentation type exceeds the nesting limit."
        raise ValueError(message)
    match data:
        case {"kind": str(kind), **extra} if not extra and kind in _PRIMITIVES:
            return _PRIMITIVES[kind] if resolve else dict(data)
        case {"kind": "model", "module": module, "qualname": name, **extra} if (
            not extra and _qualified(module) and _qualified(name)
        ):
            return _resolve_model(module, name) if resolve else dict(data)
        case {"kind": "dict" | "list" as kind, "item": item, **extra} if not extra:
            child = _decode_type(item, resolve=resolve, depth=depth + 1)
            if not resolve:
                return {"kind": kind, "item": child}
            return list[child] if kind == "list" else dict[str, child]
        case {"kind": "union", "items": list(items), **extra} if (
            not extra and len(items) > 1
        ):
            members = [_decode_type(v, resolve=resolve, depth=depth + 1) for v in items]
            return AnyOf[*members] if resolve else {"kind": "union", "items": members}
        case _:
            message = "Invalid documentation type descriptor."
            raise ValueError(message)


def _transform(value: object, convert: Callable) -> object:
    """Map type slots without interpreting JSON examples as type expressions.

    Parameters
    ----------
    value : object
        A checked specification, container or primitive value.
    convert : collections.abc.Callable
        Function for encoding, copying or resolving a type slot.

    Returns
    -------
    object
        A new tree of plain dictionaries and lists with mapped schema slots.
    """
    if isinstance(value, (ParameterSpec, MediaSpec, ResponseSpec, BodySpec)):
        result = {}
        for field in fields(value):
            item = getattr(value, field.name)
            if field.name == "headers":
                result["headers"] = {key: convert(v) for key, v in item.items()}
            elif field.name == "schema":
                result["schema"] = (
                    None
                    if item is None and isinstance(value, MediaSpec)
                    else convert(item)
                )
            else:
                result[field.name] = _transform(item, convert)
        return result
    if isinstance(value, Mapping):
        return {key: _transform(v, convert) for key, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [_transform(v, convert) for v in value]
    return value


def _record(data: dict, convert: Callable) -> dict:
    """Normalize all typed metadata with one schema transformation.

    Parameters
    ----------
    data : dict
        Fields supplied at registration or restored from a route snapshot.
    convert : collections.abc.Callable
        Type transformation selected by the caller.

    Returns
    -------
    dict
        A fully detached operation descriptor.
    """
    checked = msgspec.convert(data, type=_Declaration)
    return {
        key: _transform(value, convert)
        for key, value in msgspec.structs.asdict(checked).items()
    }


def _sequence(value: object) -> list:
    """Snapshot ordered metadata while rejecting unordered inputs and text.

    Parameters
    ----------
    value : object
        Tags, parameters, security requirements or scopes.

    Returns
    -------
    list
        Values in the exact order supplied by the caller.
    """
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes, bytearray)):
        message = "Route documentation requires an ordered sequence."
        raise TypeError(message)
    return list(value)


def describe(**options: object) -> dict:
    """Capture a route author's documentation at registration.

    Parameters
    ----------
    **options : object
        Keyword options supplied by the fluent route.

    Returns
    -------
    dict
        A JSON-ready route descriptor for compilation.
    """
    responses = options["responses"]
    if responses is None:
        responses = {}
    if not isinstance(responses, Mapping) or any(
        (type(key) is not int and key != "default")
        or not isinstance(spec, ResponseSpec)
        for key, spec in responses.items()
    ):
        message = "Map integer statuses or default to ResponseSpec instances."
        raise TypeError(message)
    options["responses"] = {str(key): spec for key, spec in responses.items()}
    if options["body"] is not None and not isinstance(options["body"], BodySpec):
        message = "Document a request body with BodySpec."
        raise TypeError(message)
    parameters = _sequence(options["parameters"])
    if any(not isinstance(item, ParameterSpec) for item in parameters):
        message = "Use a sequence of ParameterSpec instances."
        raise TypeError(message)
    options["parameters"] = parameters
    options["tags"] = _sequence(options["tags"])
    if options["security"] is not None:
        alternatives = []
        for item in _sequence(options["security"]):
            if not isinstance(item, Mapping):
                message = "Security alternatives must be mappings."
                raise TypeError(message)
            alternatives.append({k: _sequence(v) for k, v in item.items()})
        options["security"] = alternatives
    data = _record(options, _encode_type)
    data["tags"] = list(dict.fromkeys(data["tags"]))
    return data


def copy_documentation(data: dict) -> dict:
    """Validate and detach registered or cached metadata without model imports.

    Parameters
    ----------
    data : dict
        A JSON descriptor from the compiler or the route cache.

    Returns
    -------
    dict
        Canonical data with all expected keys and no unknown fields.
    """
    result = _record(data, lambda value: _decode_type(value, resolve=False))
    if result != data or len(result["tags"]) != len(set(result["tags"])):
        message = "Noncanonical route documentation in the route cache."
        raise ValueError(message)
    return result


def resolve_documentation(data: dict | None) -> dict:
    """Resolve selected descriptions from trusted application modules.

    Parameters
    ----------
    data : dict or None
        Optional descriptor from a selected compiled route.

    Returns
    -------
    dict
        Detached specification with resolved Python types or an empty mapping.

    Raises
    ------
    ValueError
        If a referenced type no longer matches an importable model.
    """
    if data is None:
        return {}
    try:
        return _record(data, lambda value: _decode_type(value, resolve=True))
    except (ImportError, KeyError, TypeError, AttributeError) as exc:
        message = "Cannot resolve a documented model. Check its module and class."
        raise ValueError(message) from exc
