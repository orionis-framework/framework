# ruff: noqa: PLC0415
# Keep schema runtime imports deferred until conversion is requested.
"""Provide mcp server operations through ``compile_schema``, ``convert_payload``."""

from collections.abc import Mapping
from typing import cast
import msgspec
from orionis.schemas.rules_executor import (
    _SchemaPlan,
    _schema_plans,
    _validate_schemas,
)

type _ConversionPlan = tuple[bool, Mapping[type, _SchemaPlan]]
"""Preparation requirement and schema rules retained by a compiled primitive."""


def compile_conversion(annotation: object) -> _ConversionPlan:
    """Prepare conversion metadata once for a compiled tool declaration.

    Parameters
    ----------
    annotation : object
        Trusted input or output annotation.

    Returns
    -------
    orionis.mcp.server.schemas._ConversionPlan
        Copy-on-write preparation flag and immutable nested rule plans.
    """
    from orionis.schemas.coercion import _requires_preparation

    return _requires_preparation(annotation), _schema_plans(annotation)


_ANNOTATION_KEYS = frozenset(
    {
        "title",
        "description",
        "examples",
        "default",
        "deprecated",
        "readOnly",
        "writeOnly",
        "x-mcp-header",
        "$comment",
    },
)
"""Annotation keys used by ``schemas``."""
_DIALECT = "https://json-schema.org/draft/2020-12/schema"
"""Dialect identifier: ``https://json-schema.org/draft/2020-12/schema``."""
_DEFINITIONS = "$defs"
"""Definitions identifier: ``$defs``."""


def _schema_hook(annotation: type) -> dict[str, object]:
    """
    Represent an unconstrained JSON value without inventing custom type schemas.

    Parameters
    ----------
    annotation : type
        Native type annotation to inspect or validate.

    Returns
    -------
    dict[str, object]
        Result of the operation described above.
    """
    if annotation is object:
        return {"$comment": "Any JSON value."}
    message = f"Unsupported native MCP schema type {annotation!r}."
    raise TypeError(message)


def compile_schema(
    annotation: object,
    *,
    input_schema: bool = False,
) -> dict[str, object]:
    """
    Produce the native JSON Schema, preserving local references and constraints.

    Parameters
    ----------
    annotation : object
        Native type annotation to inspect or validate.
    input_schema : bool
        Generate the schema for input validation when true.

    Returns
    -------
    dict[str, object]
        Result of the operation described above.
    """
    from orionis.schemas.json_schema import (
        schema_additions,
        validate_schema_additions,
        walk_annotations,
    )

    for item in walk_annotations((annotation,)):
        clean, additions = schema_additions(item)
        if additions:
            native = msgspec.json.schema(clean, schema_hook=_schema_hook)
            validate_schema_additions(
                native,
                additions,
                _ANNOTATION_KEYS,
                dialect=_DIALECT,
            )
    schema = msgspec.json.schema(annotation, schema_hook=_schema_hook)
    if input_schema:
        if not isinstance(annotation, type) or not issubclass(
            annotation,
            msgspec.Struct,
        ):
            message = (
                "MCP tool inputs must be Orionis Schema or msgspec.Struct classes."
            )
            raise TypeError(message)
        definitions = schema.get(_DEFINITIONS, {})
        referenced: set[str] = set()
        schema = cast("dict[str, object]", _inline(schema, definitions, (), referenced))
        if referenced:
            # Keep recursive definitions exactly once; acyclic definitions are
            # inlined so nested x-mcp-header fields are statically reachable.
            schema[_DEFINITIONS] = definitions
        if schema.get("type") != "object":
            message = "MCP input schemas must encode objects, not array-like structs."
            raise TypeError(message)
    return schema


def _inline(
    value: object,
    definitions: dict[str, object],
    ancestors: tuple[str, ...],
    referenced: set[str],
) -> object:
    """
    Inline acyclic local references while preserving recursive definitions.

    Parameters
    ----------
    value : object
        Value to inspect, transform or validate.
    definitions : dict[str, object]
        Local schema definitions available for reference expansion.
    ancestors : tuple[str, ``...``]
        Active reference chain used to detect recursive schemas.
    referenced : set[str]
        Names of definitions that must remain available by reference.

    Returns
    -------
    object
        Result of the operation described above.
    """
    if isinstance(value, list):
        return [_inline(item, definitions, ancestors, referenced) for item in value]
    if not isinstance(value, dict):
        return value
    reference = value.get("$ref")
    if isinstance(reference, str) and reference.startswith("#/$defs/"):
        name = reference.removeprefix("#/$defs/")
        if name in ancestors:
            referenced.add(name)
            return dict(value)
        expanded = cast(
            "dict[str, object]",
            _inline(
                definitions[name],
                definitions,
                (*ancestors, name),
                referenced,
            ),
        )
        return {
            **expanded,
            **{
                key: item
                for key, item in value.items()
                if key not in ("$ref", _DEFINITIONS)
            },
        }
    return {
        key: _inline(item, definitions, ancestors, referenced)
        for key, item in value.items()
        if key != _DEFINITIONS
    }


async def convert_payload(
    value: object,
    annotation: object,
    *,
    plan: _ConversionPlan | None = None,
) -> object:
    """
    Validate and convert a payload to its declared native type.

    Parameters
    ----------
    value : object
        Raw payload value to validate and convert.
    annotation : object
        Declared Schema subclass or msgspec-compatible target type.
    plan : orionis.mcp.server.schemas._ConversionPlan | None, optional
        Compiled conversion metadata, or None for a standalone conversion.

    Returns
    -------
    object
        Converted payload with native Schema rules applied when present.
    """
    from orionis.schemas.schema import Schema

    if isinstance(annotation, type) and issubclass(annotation, Schema):
        from orionis.schemas.validator import Schema as Validator

        return await Validator.validate(value, annotation)
    requires_preparation, rules = (
        compile_conversion(annotation) if plan is None else plan
    )
    if requires_preparation:
        from orionis.schemas.coercion import _coerce_value

        value = _coerce_value(value, annotation, enabled=False)
    converted = msgspec.convert(value, type=annotation, strict=True)
    if rules:
        await _validate_schemas(converted, rules)
    return converted
