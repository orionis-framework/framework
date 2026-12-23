"""Project trusted native annotations into reusable JSON Schema components."""

from collections.abc import Iterable, Iterator, Mapping, MutableMapping, Sequence
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from enum import Enum
from fractions import Fraction
import json
import math
import re
from types import UnionType
from typing import (
    Annotated,
    Any,
    Literal,
    NewType,
    TypeAliasType,
    TypeVar,
    get_args,
    get_origin,
    get_type_hints,
    is_typeddict,
)
from uuid import UUID
import msgspec


type _Schema = dict[str, Any]
"""One generated schema node, independent of its location in the document."""

type _Node = _Schema | bool
"""A schema node or an unrestricted or prohibited collection element."""

type _Components = dict[str, _Schema]
"""Named schema definitions shared by a document's roots."""

_PREFIX = "#/components/schemas/"
"""Prefix for local component references in the generated document."""

_META_FIELDS = (
    "gt",
    "ge",
    "lt",
    "le",
    "multiple_of",
    "pattern",
    "min_length",
    "max_length",
    "tz",
    "title",
    "description",
    "examples",
    "extra",
)
"""Native fields retained when comparing a schema with its extensions."""

_COMMENT = "$comment"
"""JSON Schema annotation used internally and stripped before publication."""

_ANNOTATIONS = frozenset(
    {
        "title",
        "description",
        "examples",
        "deprecated",
        "readOnly",
        "writeOnly",
        "default",
        _COMMENT,
    },
)
"""Permitted annotations. Remove comments and defaults before publication."""

_FORMATS = {
    "uuid": UUID,
    "date": date,
    "date-time": Annotated[datetime, msgspec.Meta(tz=True)],
    "time": Annotated[time, msgspec.Meta(tz=True)],
    "partial-time": Annotated[time, msgspec.Meta(tz=False)],
    "duration": timedelta,
    "decimal": Decimal,
}
"""Native scalar formats checked without constructing any application model."""


class SchemaMetadataError(ValueError):
    """Reject deceptive schema extensions, unsafe references or invalid examples."""


def walk_annotations(annotations: Iterable[object]) -> Iterator[object]:
    """Visit each distinct annotation once, retaining metadata on nested fields.

    Parameters
    ----------
    annotations : collections.abc.Iterable[object]
        Trusted annotations to inspect, including recursive types.

    Yields
    ------
    object
        An annotation before its children, excluding literal data and metadata.
    """
    pending = list(annotations)
    # Keep an identity map. Annotated metadata can contain unhashable user data.
    seen: dict[int, object] = {}
    while pending:
        item = pending.pop()
        key = id(item)
        if key in seen:
            continue
        seen[key] = item
        yield item
        if isinstance(item, type) and issubclass(item, msgspec.Struct):
            pending.extend(field.type for field in msgspec.structs.fields(item))
        elif is_typeddict(item):
            pending.extend(get_type_hints(item, include_extras=True).values())
        elif isinstance(item, TypeAliasType):
            pending.append(item.__value__)
        elif isinstance(item, NewType):
            pending.append(item.__supertype__)
        elif get_origin(item) is Annotated:
            pending.append(get_args(item)[0])
        elif get_origin(item) is not Literal:
            pending.extend(get_args(item))


def schema_additions(annotation: object) -> tuple[object, list[_Schema]]:
    """Separate user-provided schema additions from native constraints.

    Parameters
    ----------
    annotation : object
        Annotation as resolved on the field or root.

    Returns
    -------
    tuple
        Equivalent native annotation and each set of additional keywords.
    """
    if get_origin(annotation) is not Annotated:
        return annotation, []
    base, *metadata = get_args(annotation)
    clean = [base]
    additions = []
    for item in metadata:
        if not isinstance(item, msgspec.Meta) or not item.extra_json_schema:
            clean.append(item)
            continue
        additions.append(item.extra_json_schema)
        fields = {
            name: value
            for name in _META_FIELDS
            if (value := getattr(item, name, None)) is not None
        }
        clean.append(msgspec.Meta(**fields))
    return (Annotated[tuple(clean)] if additions else annotation), additions


def validate_schema_additions(
    native: _Schema,
    additions: list[_Schema],
    allowed: frozenset[str],
    *,
    dialect: str | None = None,
) -> None:
    """Require each extra keyword to be intentional or enforced natively.

    Parameters
    ----------
    native : dict
        Generated schema before additional keywords.
    additions : list
        Extension dictionaries from the original annotation.
    allowed : frozenset[str]
        Annotation keywords recognized by this consumer.
    dialect : str or None, optional
        Exact dialect declaration allowed by the consumer.

    Returns
    -------
    None
        Leave the annotation and its generated schema unchanged.

    Raises
    ------
    SchemaMetadataError
        If a keyword supplies an unverified constraint or reference.
    """
    for extra in additions:
        for key, value in extra.items():
            if key in allowed:
                continue
            if dialect and key == "$schema" and value == dialect:
                continue
            if (
                not isinstance(key, str)
                or key.startswith("$")
                or key not in native
                or type(value) is not type(native[key])
                or value != native[key]
            ):
                message = (
                    "ExtraJsonSchema keyword is not enforced by the declared "
                    "native type."
                )
                raise SchemaMetadataError(message)


def _schema_hook(annotation: type, binary_type: type | None) -> _Schema:
    """Prevent descriptive metadata from hiding an unsupported custom class.

    Parameters
    ----------
    annotation : type
        Type without a native JSON Schema representation.
    binary_type : type or None
        Optional type that represents an unencoded binary part.

    Returns
    -------
    dict
        An unconstrained JSON value or the media type of a raw binary part.

    Raises
    ------
    TypeError
        If a custom class would require a codec.
    """
    if annotation is binary_type and binary_type is not None:
        return {"contentMediaType": "application/octet-stream"}
    if annotation is object:
        return {_COMMENT: "Any JSON value."}
    message = "Unsupported custom schema type."
    raise TypeError(message)


def _check_annotation(item: object, names: dict[str, type]) -> None:
    """Check public component identities and unsupported specializations.

    Parameters
    ----------
    item : object
        One annotation in the reachable graph.
    names : dict
        Named types already encountered in this batch.

    Returns
    -------
    None
        Record the short component name of supported models.

    Raises
    ------
    ValueError
        If a component name or specialization cannot be published safely.
    """
    origin = get_origin(item)
    if (
        isinstance(item, TypeVar)
        or isinstance(origin, TypeAliasType)
        or (
            isinstance(origin, type)
            and (issubclass(origin, msgspec.Struct) or is_typeddict(origin))
        )
    ):
        message = "Declare a concrete model before publishing a generic schema."
        raise ValueError(message)
    if origin in (dict, Mapping, MutableMapping) and (args := get_args(item)):
        key = args[0]
        if get_origin(key) is Annotated:
            key = get_args(key)[0]
        if key is not str:
            message = "JSON object keys must be strings."
            raise ValueError(message)
    if not isinstance(item, type):
        return
    if not issubclass(item, (msgspec.Struct, Enum)) and not is_typeddict(item):
        return
    name = item.__name__
    if (
        not re.fullmatch(r"[a-zA-Z0-9_-]+", name)
        or names.setdefault(name, item) is not item
    ):
        message = "Schema components require distinct, portable class names."
        raise ValueError(message)


def _project(
    types: Sequence[object],
    binary_type: type | None,
) -> tuple[tuple[_Schema, ...], _Components, dict[str, type]]:
    """Generate native roots and extension controls together in one pass.

    Parameters
    ----------
    types : collections.abc.Sequence[object]
        Root annotations in the caller's order.
    binary_type : type or None
        Type reserved for unencoded parts in a multipart request.

    Returns
    -------
    tuple
        Ordered roots, components and the corresponding model classes.

    Raises
    ------
    ValueError
        If a named component was not verified during traversal.
    """
    names: dict[str, type] = {}
    controls = []
    extras = []
    for annotation in walk_annotations(types):
        _check_annotation(annotation, names)
        clean, additions = schema_additions(annotation)
        if additions:
            controls.append(clean)
            extras.append(additions)
    roots, components = msgspec.json.schema_components(
        (*types, *controls),
        ref_template=_PREFIX + "{name}",
        schema_hook=lambda annotation: _schema_hook(annotation, binary_type),
    )
    for native, additions in zip(roots[len(types) :], extras, strict=True):
        validate_schema_additions(native, additions, _ANNOTATIONS)
    if any(name not in names for name in components):
        message = "Unsupported named component in generated schema."
        raise ValueError(message)
    return roots[: len(types)], components, names


def schema_components(
    types: Sequence[object],
    *,
    output_indices: frozenset[int] = frozenset(),
    binary_type: type | None = None,
) -> tuple[tuple[_Schema, ...], _Components]:
    """Generate sanitized reusable schemas for a batch of trusted annotations.

    Parameters
    ----------
    types : collections.abc.Sequence[object]
        Only the roots selected for this document. Resolving annotations may
        import trusted application definitions.
    output_indices : frozenset[int], optional
        Zero-based indices describing encoded output instead of accepted input.
        Shared models keep one component unless their wire shapes differ.
    binary_type : type or None, optional
        Accepted raw multipart part type. JSON-only callers omit this.

    Returns
    -------
    tuple
        Ordered root schemas and components keyed by unique public name.

    Raises
    ------
    SchemaMetadataError
        If metadata, references or examples do not match the native contract.
    ValueError
        If a declaration has no supported, unambiguous JSON representation.
    """
    if any(type(i) is not int or not 0 <= i < len(types) for i in output_indices):
        message = "An output index does not identify a schema root."
        raise ValueError(message)
    if not types:
        return (), {}
    try:
        roots, components, names = _project(types, binary_type)
        for component in components.values():
            # Only component definitions receive implicit class docstrings.
            component.pop("description", None)
        samples = False
        for node in _nodes((*roots, *components.values())):
            _clean(node, components)
            samples |= "examples" in node
        if output_indices and components:
            _project_outputs(roots, components, names, output_indices)
        if samples:
            pairs = (
                (node, example)
                for node in _nodes((*roots, *components.values()))
                for example in node.get("examples", ())
            )
            for node, example in pairs:
                validate_example(example, node, components)
    except SchemaMetadataError:
        raise
    except TypeError, ValueError, NameError, LookupError, RuntimeError, OverflowError:
        message = "Use supported JSON types with distinct, concrete model names."
        raise ValueError(message) from None
    return roots, components


def _resolve(reference: str, components: _Components) -> _Schema:
    """Resolve a single local reference, keeping recursive links intact.

    Parameters
    ----------
    reference : str
        Pointer to a generated component.
    components : dict
        Complete collection of generated definitions.

    Returns
    -------
    dict
        Referenced definition.

    Raises
    ------
    SchemaMetadataError
        If a reference is external or cannot resolve.
    """
    name = reference.removeprefix(_PREFIX)
    if name == reference or name not in components:
        message = "A schema reference does not identify a local component."
        raise SchemaMetadataError(message)
    return components[name]


def _clean(node: _Schema, components: _Components) -> None:
    """Strip private annotations only where a schema keyword is expected.

    Parameters
    ----------
    node : dict
        Generated schema node to sanitize in place.
    components : dict
        Local component definitions, including recursive targets.

    Returns
    -------
    None
        Retain application property names and explicit field descriptions.

    Raises
    ------
    SchemaMetadataError
        If an annotation or reference is invalid.
    """
    node.pop("default", None)
    node.pop(_COMMENT, None)
    for key, expected in (
        ("title", str),
        ("description", str),
        ("examples", list),
        ("deprecated", bool),
        ("readOnly", bool),
        ("writeOnly", bool),
    ):
        if key in node and not isinstance(node[key], expected):
            message = "A schema annotation has an invalid JSON type."
            raise SchemaMetadataError(message)
    if "$ref" in node:
        _resolve(node["$ref"], components)
    if "discriminator" in node:
        discriminator = node["discriminator"]
        mapping = discriminator["mapping"]
        for reference in mapping.values():
            _resolve(reference, components)
        discriminator["mapping"] = {str(k): v for k, v in mapping.items()}
    if "examples" in node:
        if not _valid_json(node["examples"]):
            message = "Examples require finite JSON values and string keys."
            raise SchemaMetadataError(message)
        # Native field examples otherwise retain the model's mutable list.
        node["examples"] = json.loads(json.dumps(node["examples"], allow_nan=False))


def _nodes(roots: Iterable[_Schema]) -> Iterator[_Schema]:
    """Visit schema-bearing positions without traversing example data.

    Parameters
    ----------
    roots : collections.abc.Iterable
        Schema nodes produced by msgspec.

    Yields
    ------
    dict
        Each inline schema, stopping at reference boundaries.
    """
    pending = list(roots)
    while pending:
        node = pending.pop()
        yield node
        pending.extend(node.get("properties", {}).values())
        pending.extend(
            child
            for key in ("items", "additionalProperties", "propertyNames")
            if isinstance(child := node.get(key), dict)
        )
        for key in ("anyOf", "prefixItems"):
            pending.extend(node.get(key, ()))


def _allows_unset(annotation: object) -> bool:
    """Detect omission markers on a field without inspecting its children.

    Parameters
    ----------
    annotation : object
        Field annotation, possibly a union or alias.

    Returns
    -------
    bool
        Whether a field may hold the native omission sentinel.
    """
    if isinstance(annotation, TypeAliasType):
        return _allows_unset(annotation.__value__)
    if get_origin(annotation) is Annotated:
        return _allows_unset(get_args(annotation)[0])
    if get_origin(annotation) is UnionType:
        return any(_allows_unset(arg) for arg in get_args(annotation))
    return annotation is msgspec.UnsetType


def _encoded_shape(model: type, schema: _Schema) -> _Schema:
    """Compute field presence in JSON emitted by a native struct.

    Parameters
    ----------
    model : type
        Component class, including enums and typed dictionaries.
    schema : dict
        Native input definition.

    Returns
    -------
    dict
        Only the keywords that must change for serialization.
    """
    if not issubclass(model, msgspec.Struct):
        return {}
    config = model.__struct_config__
    if config.array_like:
        size = len(schema["prefixItems"])
        if schema["minItems"] == schema.get("maxItems") == size:
            return {}
        return {"minItems": size, "maxItems": size}
    required = [config.tag_field] if config.tag is not None else []
    for field in msgspec.structs.fields(model):
        if field.default is msgspec.UNSET or _allows_unset(field.type):
            continue
        # Only native collection factories produce elidable empty defaults.
        # A custom factory is never invoked by the encoder.
        factory = field.default_factory
        if (
            config.omit_defaults
            and not field.required
            and (
                factory is msgspec.NODEFAULT
                or any(factory is native for native in (list, dict, set))
            )
        ):
            continue
        required.append(field.encode_name)
    return {} if required == schema["required"] else {"required": required}


def _references(roots: Iterable[_Schema]) -> set[str]:
    """Index direct targets of a schema without following recursive references.

    Parameters
    ----------
    roots : collections.abc.Iterable
        Schemas with verified local references.

    Returns
    -------
    set[str]
        Component names used by these roots. Tagged alternatives already
        reference the targets of their discriminator mapping.
    """
    return {
        node["$ref"].removeprefix(_PREFIX) for node in _nodes(roots) if "$ref" in node
    }


def _reachable(graph: dict[str, set[str]], seeds: set[str]) -> set[str]:
    """Traverse a schema graph iteratively in either direction.

    Parameters
    ----------
    graph : dict
        Dependencies or their reverse index.
    seeds : set[str]
        Initial component names.

    Returns
    -------
    set[str]
        All reachable names, including the seeds.
    """
    found = seeds.copy()
    pending = list(seeds)
    while pending:
        for name in graph[pending.pop()]:
            if name not in found:
                found.add(name)
                pending.append(name)
    return found


def _split_components(components: _Components, split: set[str]) -> dict[str, str]:
    """Isolate changed outputs without exposing implementation names.

    Parameters
    ----------
    components : dict
        Original definitions, already stripped of default data.
    split : set[str]
        Components that require both an input and an output definition.

    Returns
    -------
    dict
        Map from original names to collision-free output names.
    """
    aliases = {}
    for name in sorted(split):
        base = f"{name}Output"
        target = base
        suffix = 2
        while target in components:
            target = f"{base}{suffix}"
            suffix += 1
        aliases[name] = target
        # Isolate nested schema data without application copy hooks.
        components[target] = json.loads(json.dumps(components[name], allow_nan=False))
        components[target]["title"] = target
    return aliases


def _project_outputs(
    roots: tuple[_Schema, ...],
    components: _Components,
    names: dict[str, type],
    output_indices: frozenset[int],
) -> None:
    """Propagate wire-shape changes through shared parents and recursive types.

    Parameters
    ----------
    roots : tuple
        Ordered schemas to link to the correct direction.
    components : dict
        Generated schema definitions.
    names : dict
        Verified native classes by component name.
    output_indices : frozenset[int]
        Indices of serialized roots.

    Returns
    -------
    None
        Update output-only models in place and clone only shared ancestors of
        changed components. The original input graph remains intact.
    """
    outputs = [roots[i] for i in output_indices]
    graph = {name: _references((node,)) for name, node in components.items()}
    outgoing = _reachable(graph, _references(outputs))
    changes = {
        name: shape
        for name in outgoing
        if (shape := _encoded_shape(names[name], components[name]))
    }
    if not changes:
        return
    inputs = (root for i, root in enumerate(roots) if i not in output_indices)
    shared = outgoing & _reachable(graph, _references(inputs))
    parents = {name: set() for name in shared}
    for name in shared:
        for target in graph[name]:
            parents[target].add(name)
    split = _reachable(parents, shared & changes.keys())
    aliases = _split_components(components, split)
    for name, shape in changes.items():
        components[aliases.get(name, name)].update(shape)
    if aliases:
        # Every shared ancestor of a changed definition has its own output.
        outputs.extend(components[name] for name in outgoing - shared)
        outputs.extend(components[name] for name in aliases.values())
        redirects = {_PREFIX + old: _PREFIX + new for old, new in aliases.items()}
        for node in _nodes(outputs):
            if "$ref" in node:
                node["$ref"] = redirects.get(node["$ref"], node["$ref"])
            mapping = node.get("discriminator", {}).get("mapping", {})
            for tag, reference in mapping.items():
                mapping[tag] = redirects.get(reference, reference)


def _valid_json(value: object) -> bool:
    """Require finite JSON data with string keys even at open schema nodes.

    Parameters
    ----------
    value : object
        Explicit example data.

    Returns
    -------
    bool
        Whether all values are JSON primitives and containers.
    """
    if type(value) is dict:
        return all(type(k) is str and _valid_json(v) for k, v in value.items())
    if type(value) is list:
        return all(map(_valid_json, value))
    if type(value) is float:
        return math.isfinite(value)
    return value is None or type(value) in (str, int, bool)


def _matches_string(value: str, schema: _Schema) -> bool:
    """Check native string length, pattern and format constraints.

    Parameters
    ----------
    value : str
        JSON string to check.
    schema : dict
        Generated scalar definition.

    Returns
    -------
    bool
        Whether the string satisfies the declared constraints.
    """
    if "pattern" in schema and not re.search(schema["pattern"], value):
        return False
    scalar = _FORMATS.get(schema.get("format"))
    if schema.get("contentEncoding") == "base64":
        scalar = bytes
    if scalar is not None:
        try:
            msgspec.convert(value, type=scalar)
        except msgspec.ValidationError:
            return False
    return schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", math.inf)


def _matches_number(value: float, schema: _Schema) -> bool:
    """Check inclusive and exclusive numeric bounds and exact decimal steps.

    Parameters
    ----------
    value : int or float
        Finite JSON number.
    schema : dict
        Generated numeric definition.

    Returns
    -------
    bool
        Whether all numerical restrictions hold.
    """
    return (
        schema.get("minimum", -math.inf) <= value <= schema.get("maximum", math.inf)
        and schema.get("exclusiveMinimum", -math.inf) < value
        and value < schema.get("exclusiveMaximum", math.inf)
        and (
            "multipleOf" not in schema
            or Fraction(str(value)) % Fraction(str(schema["multipleOf"])) == 0
        )
    )


def _matches_object(value: dict, schema: _Schema, components: _Components) -> bool:
    """Check encoded field names and arbitrary map entries.

    Parameters
    ----------
    value : dict
        JSON object to check.
    schema : dict
        Generated object definition.
    components : dict
        Generated component definitions.

    Returns
    -------
    bool
        Whether all required properties are present and entries are valid.
    """
    if not (
        schema.get("minProperties", 0)
        <= len(value)
        <= schema.get("maxProperties", math.inf)
        and value.keys() >= set(schema.get("required", ()))
    ):
        return False
    properties = schema.get("properties", {})
    additional = schema.get("additionalProperties", True)
    return all(
        _matches(key, schema.get("propertyNames", True), components)
        and _matches(item, properties.get(key, additional), components)
        for key, item in value.items()
    )


def _json_key(value: object) -> object:
    """Compare JSON numbers by value while keeping booleans distinct.

    Parameters
    ----------
    value : object
        Validated JSON data from a set example.

    Returns
    -------
    object
        Hashable identity following JSON Schema equality.
    """
    if isinstance(value, dict):
        return frozenset((key, _json_key(v)) for key, v in value.items())
    if isinstance(value, list):
        return tuple(_json_key(item) for item in value)
    if isinstance(value, bool):
        return bool, value
    return value


def _matches_array(value: list, schema: _Schema, components: _Components) -> bool:
    """Check array sizes, uniqueness and positional or homogeneous items.

    Parameters
    ----------
    value : list
        Array example.
    schema : dict
        Generated array definition.
    components : dict
        Generated component definitions.

    Returns
    -------
    bool
        Whether each position satisfies its schema.
    """
    if not schema.get("minItems", 0) <= len(value) <= schema.get("maxItems", math.inf):
        return False
    if schema.get("uniqueItems"):
        distinct = {_json_key(v) for v in value}
        if len(distinct) != len(value):
            return False
    prefix = schema.get("prefixItems", ())
    items = schema.get("items", True)
    return all(
        _matches(item, prefix[i] if i < len(prefix) else items, components)
        for i, item in enumerate(value)
    )


def _matches(value: object, schema: _Node, components: _Components) -> bool:
    """Match a JSON example against the subset emitted by the native generator.

    Parameters
    ----------
    value : object
        A JSON value from an example.
    schema : dict or bool
        Generated node, including boolean schemas for items and properties.
    components : dict
        Local definitions used to follow recursive references.

    Returns
    -------
    bool
        Whether the example matches this node.
    """
    if isinstance(schema, bool):
        return schema
    if "$ref" in schema:
        schema = _resolve(schema["$ref"], components)
    if "anyOf" in schema:
        return any(_matches(value, option, components) for option in schema["anyOf"])
    if "enum" in schema:
        return any(
            isinstance(value, bool) == isinstance(option, bool) and value == option
            for option in schema["enum"]
        )
    kind = schema.get("type")
    if isinstance(value, dict):
        return kind in (None, "object") and _matches_object(value, schema, components)
    if isinstance(value, list):
        return kind in (None, "array") and _matches_array(value, schema, components)
    return _matches_scalar(value, schema)


def _matches_scalar(value: object, schema: _Schema) -> bool:
    """Check JSON scalar kinds without treating booleans as integers.

    Parameters
    ----------
    value : object
        Scalar from a JSON example.
    schema : dict
        Native schema after resolving any references or union.

    Returns
    -------
    bool
        Whether the scalar matches the schema.
    """
    kind = schema.get("type")
    if isinstance(value, str):
        return kind in (None, "string") and _matches_string(value, schema)
    if isinstance(value, bool):
        return kind in (None, "boolean")
    if value is None:
        return kind in (None, "null")
    return (
        isinstance(value, (int, float))
        and (kind in (None, "number") or (kind == "integer" and value.is_integer()))
        and _matches_number(value, schema)
    )


def validate_example(value: object, schema: _Schema, components: _Components) -> None:
    """Validate explicit JSON examples without instantiating application types.

    Parameters
    ----------
    value : object
        JSON value supplied by the author.
    schema : dict
        Root or field produced by the native schema generator.
    components : dict
        Definitions returned alongside the root.

    Returns
    -------
    None
        Accept a valid example without coercing its contents.

    Raises
    ------
    SchemaMetadataError
        If the example is invalid. Diagnostic messages omit the data.
    """
    try:
        if _valid_json(value) and _matches(value, schema, components):
            return
    except ValueError, RecursionError, re.PatternError, OverflowError:
        pass
    message = "An example does not conform to the generated JSON schema."
    raise SchemaMetadataError(message)
