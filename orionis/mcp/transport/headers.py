# ruff: noqa: TC001
# Runtime callers inspect the public header-validation signature.
"""Mirror a statically reachable argument into a lowercase HTTP header."""

from __future__ import annotations
import base64
import binascii
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, DecimalException
from typing import Literal, cast
import msgspec
from orionis.mcp.exceptions import McpInvalidParams, McpProtocolException
from orionis.mcp.protocol.constants import PROTOCOL_VERSION
from orionis.http.payload.estructures.headers import Headers
from orionis.mcp.protocol.requests import JsonRpcRequest, RequestParams

type HeaderKind = Literal["string", "integer", "boolean"]
"""Type alias for ``Literal['string', 'integer', 'boolean']``."""

_TOKEN = re.compile(r"[!#$%&'*+\-.^_`|~0-9A-Za-z]+\Z")
"""Compiled pattern used to recognize token."""
_PLAIN = re.compile(r"(?:[\x21-\x7e](?:[\x09\x20-\x7e]*[\x21-\x7e])?)?\Z")
"""Compiled pattern used to recognize plain."""
_NUMBER = re.compile(r"-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?\Z", re.ASCII)
"""Compiled pattern used to recognize number."""
_SAFE_INTEGER = 9007199254740991
"""Safe integer value used by ``headers``."""
_ANNOTATION = "x-mcp-header"
"""Annotation identifier: ``x-mcp-header``."""
_PREFIX = "=?base64?"
"""Prefix identifier: ``=?base64?``."""
_SUFFIX = "?="
"""Suffix identifier: ``?=``."""
_NAMED_METHODS = frozenset({"tools/call", "resources/read", "prompts/get"})
"""Named methods used by ``headers``."""


@dataclass(frozen=True, slots=True)
class HeaderBinding:
    """Mirror a statically reachable argument into a lowercase HTTP header."""

    path: tuple[str, ...]
    """Field path locating the value bound to the transport header."""
    name: str
    """Name identifying this declaration within its containing registry."""
    kind: HeaderKind
    """Primitive value kind used when decoding the transport header."""


def _contains_annotation(value: object) -> bool:
    """
    Locate annotations even inside unsupported schema constructs.

    Parameters
    ----------
    value : object
        Value to inspect, transform or validate.

    Returns
    -------
    bool
        Result of the operation described above.
    """
    if isinstance(value, Mapping):
        return _ANNOTATION in value or any(
            _contains_annotation(child) for child in value.values()
        )
    if isinstance(value, (list, tuple)):
        return any(_contains_annotation(child) for child in value)
    return False


def _binding(schema: Mapping[str, object], path: tuple[str, ...]) -> HeaderBinding:
    """
    Validate the name and primitive type at one reachable property.

    Parameters
    ----------
    schema : collections.abc.Mapping[str, object]
        Schema declaration used for conversion and validation.
    path : tuple[str, ``...``]
        Property names leading from the input object to this field.

    Returns
    -------
    orionis.mcp.transport.headers.HeaderBinding
        Result of the operation described above.
    """
    name = schema[_ANNOTATION]
    kind = schema.get("type")
    if not isinstance(name, str) or _TOKEN.fullmatch(name) is None:
        message = "x-mcp-header must contain a nonempty HTTP field-name token"
        raise ValueError(message)
    if kind not in ("string", "integer", "boolean"):
        message = "x-mcp-header requires a string, integer, or boolean property"
        raise ValueError(message)
    return HeaderBinding(path, "mcp-param-" + name.lower(), cast("HeaderKind", kind))


def _walk_schema(
    schema: Mapping[str, object],
    path: tuple[str, ...],
    bindings: list[HeaderBinding],
) -> None:
    """
    Visit properties chains and reject annotations hidden elsewhere.

    Parameters
    ----------
    schema : collections.abc.Mapping[str, object]
        Schema declaration used for conversion and validation.
    path : tuple[str, ``...``]
        Property names leading from the input object to this field.
    bindings : list[orionis.mcp.transport.headers.HeaderBinding]
        Declared bindings associated with this operation.

    Returns
    -------
    None
        The collected bindings cover the supported property paths.
    """
    for key, value in schema.items():
        if key == _ANNOTATION:
            if path:
                bindings.append(_binding(schema, path))
                continue
            message = "x-mcp-header is only valid on statically reachable properties"
            raise ValueError(message)
        if key == "properties" and isinstance(value, Mapping):
            _walk_properties(value, path, bindings)
        elif _contains_annotation(value):
            message = "x-mcp-header cannot occur outside a properties chain"
            raise ValueError(message)


def _walk_properties(
    properties: Mapping[str, object],
    path: tuple[str, ...],
    bindings: list[HeaderBinding],
) -> None:
    """
    Visit named object properties with statically known extraction paths.

    Parameters
    ----------
    properties : collections.abc.Mapping[str, object]
        Named child schemas.
    path : tuple[str, ``...``]
        Parent property path.
    bindings : list[orionis.mcp.transport.headers.HeaderBinding]
        Accumulator for mirrored header declarations.

    Returns
    -------
    None
        Valid child mappings have been visited in declaration order.
    """
    for name, child in properties.items():
        if isinstance(name, str) and isinstance(child, Mapping):
            _walk_schema(child, (*path, name), bindings)


def compile_header_bindings(
    input_schema: Mapping[str, object],
) -> tuple[HeaderBinding, ...]:
    """
    Validate tool schema annotations once and freeze extraction paths.

    Parameters
    ----------
    input_schema : collections.abc.Mapping[str, object]
        Tool input schema containing header binding annotations.

    Returns
    -------
    tuple[orionis.mcp.transport.headers.HeaderBinding, ``...``]
        Result of the operation described above.
    """
    bindings: list[HeaderBinding] = []
    _walk_schema(input_schema, (), bindings)
    names = {binding.name for binding in bindings}
    if len(names) != len(bindings):
        message = "x-mcp-header names must be case-insensitively unique"
        raise ValueError(message)
    return tuple(bindings)


def _mismatch(name: str) -> McpProtocolException:
    """
    Report the failing header without reflecting untrusted field values.

    Parameters
    ----------
    name : str
        HTTP header name used for validation and error reporting.

    Returns
    -------
    orionis.mcp.exceptions.McpProtocolException
        Result of the operation described above.
    """
    return McpProtocolException(-32020, f"Header mismatch: {name}", status=400)


def _decode_value(value: str, name: str, *, encoded: bool) -> str:
    """
    Validate ASCII transport syntax and decode the exact Base64 sentinel.

    Parameters
    ----------
    value : str
        Value to inspect, transform or validate.
    name : str
        HTTP header name used for validation and error reporting.
    encoded : bool
        Allow the MCP Base64 wrapper for encoded header values.

    Returns
    -------
    str
        Result of the operation described above.
    """
    if _PLAIN.fullmatch(value) is None:
        raise _mismatch(name)
    if encoded and value.startswith(_PREFIX) and value.endswith(_SUFFIX):
        try:
            return base64.b64decode(
                value[len(_PREFIX) : -len(_SUFFIX)],
                validate=True,
            ).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError) as exc:
            raise _mismatch(name) from exc
    return value


def _single_header(headers: Headers, name: str, *, encoded: bool = False) -> str:
    """
    Require one field occurrence, including case-insensitive duplicates.

    Parameters
    ----------
    headers : orionis.http.payload.estructures.headers.Headers
        Incoming HTTP fields, including repeated occurrences.
    name : str
        HTTP header name used for validation and error reporting.
    encoded : bool
        Allow the MCP Base64 wrapper for encoded header values.

    Returns
    -------
    str
        Result of the operation described above.
    """
    if headers.count(name) != 1:
        raise _mismatch(name)
    value = headers.get(name)
    if value is None:
        raise _mismatch(name)
    return _decode_value(value, name, encoded=encoded)


def _parameter(params: RequestParams | Mapping[str, object], name: str) -> object:
    """
    Read either decoded protocol structs or an unknown method's raw mapping.

    Parameters
    ----------
    params : RequestParams | Mapping[str, object]
        Parameters decoded for the requested operation.
    name : str
        Parameter name to read from the JSON-RPC request.

    Returns
    -------
    object
        Result of the operation described above.
    """
    if isinstance(params, Mapping):
        return params.get(name)
    return getattr(params, "meta" if name == "_meta" else name, None)


def _argument(arguments: object, path: tuple[str, ...]) -> object:
    """
    Read the exact compiled property path without interpreting dotted keys.

    Parameters
    ----------
    arguments : object
        Arguments supplied for this operation.
    path : tuple[str, ``...``]
        Property names leading from the input object to this field.

    Returns
    -------
    object
        Result of the operation described above.
    """
    value = arguments
    for name in path:
        if not isinstance(value, Mapping):
            return None
        value = value.get(name)
    return value


def _matches_integer(header: str, value: object) -> bool:
    """
    Compare safe JSON integers numerically, accepting equivalent 42.0 values.

    Parameters
    ----------
    header : str
        Decoded header text to compare with the argument value.
    value : object
        Value to inspect, transform or validate.

    Returns
    -------
    bool
        Result of the operation described above.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    if isinstance(value, float) and (
        not math.isfinite(value) or not value.is_integer()
    ):
        return False
    if abs(value) > _SAFE_INTEGER or _NUMBER.fullmatch(header) is None:
        return False
    try:
        return Decimal(header) == value
    except DecimalException:
        return False


def _matches_value(binding: HeaderBinding, header: str, value: object) -> bool:
    """
    Compare mirrored parameters without coercing booleans into integers.

    Parameters
    ----------
    binding : orionis.mcp.transport.headers.HeaderBinding
        Compiled mapping from an input property to its HTTP header.
    header : str
        Decoded header text to compare with the argument value.
    value : object
        Value to inspect, transform or validate.

    Returns
    -------
    bool
        Result of the operation described above.
    """
    if binding.kind == "integer":
        return _matches_integer(header, value)
    if binding.kind == "boolean":
        return isinstance(value, bool) and header == ("true" if value else "false")
    return isinstance(value, str) and header == value


def _validate_binding(
    headers: Headers,
    binding: HeaderBinding,
    arguments: object,
) -> None:
    """
    Require mirrored values precisely when their argument is present and non-null.

    Parameters
    ----------
    headers : orionis.http.payload.estructures.headers.Headers
        Incoming HTTP fields, including repeated occurrences.
    binding : orionis.mcp.transport.headers.HeaderBinding
        Compiled mapping from an input property to its HTTP header.
    arguments : object
        Arguments supplied for this operation.

    Returns
    -------
    None
        The mirrored header agrees with the corresponding argument.
    """
    value = _argument(arguments, binding.path)
    if value is None:
        if headers.count(binding.name):
            raise _mismatch(binding.name)
        return
    header = _single_header(headers, binding.name, encoded=True)
    if not _matches_value(binding, header, value):
        raise _mismatch(binding.name)


def _validate_standard(
    headers: Headers,
    name: str,
    expected: object,
    *,
    encoded: bool = False,
) -> None:
    """
    Compare one required standard header with its corresponding body field.

    Parameters
    ----------
    headers : orionis.http.payload.estructures.headers.Headers
        Incoming HTTP fields, including repeated occurrences.
    name : str
        HTTP header name used for validation and error reporting.
    expected : object
        Value required by the corresponding JSON-RPC field.
    encoded : bool
        Allow the MCP Base64 wrapper for encoded header values.

    Returns
    -------
    None
        The single required header matches its JSON-RPC counterpart.
    """
    if _single_header(headers, name, encoded=encoded) != expected:
        raise _mismatch(name)


def _validate_version(headers: Headers, metadata: object) -> None:
    """
    Distinguish invalid body metadata from a missing or disagreeing header.

    Parameters
    ----------
    headers : orionis.http.payload.estructures.headers.Headers
        Incoming HTTP fields, including repeated occurrences.
    metadata : object
        Metadata associated with the current operation.

    Returns
    -------
    None
        The version header agrees with the request metadata.
    """
    name = "mcp-protocol-version"
    header = _single_header(headers, name)
    version = metadata.get(PROTOCOL_VERSION) if isinstance(metadata, Mapping) else None
    if not isinstance(version, str):
        raise McpInvalidParams
    if header != version:
        raise _mismatch(name)


def validate_headers(
    headers: Headers,
    envelope: JsonRpcRequest,
    params: RequestParams | Mapping[str, object] | None = None,
    bindings: tuple[HeaderBinding, ...] = (),
) -> None:
    """
    Enforce mirrored request metadata before protocol method dispatch.

    Unknown methods may omit ``params`` here to decode only their raw mapping.
    Notifications have no metadata-header requirements in this protocol revision.

    Parameters
    ----------
    headers : orionis.http.payload.estructures.headers.Headers
        Incoming HTTP fields, including repeated occurrences.
    envelope : orionis.mcp.protocol.requests.JsonRpcRequest
        JSON-RPC request whose fields must agree with HTTP metadata.
    params : RequestParams | Mapping[str, object] | None
        Parameters decoded for the requested operation.
    bindings : tuple[orionis.mcp.transport.headers.HeaderBinding, ``...``]
        Declared bindings associated with this operation.

    Returns
    -------
    None
        The applicable metadata and argument headers agree with the body.
    """
    if envelope.id is msgspec.UNSET:
        return
    if params is None:
        raw: object = msgspec.json.decode(envelope.params)
        params = raw if isinstance(raw, Mapping) else {}
    metadata = _parameter(params, "_meta")
    _validate_version(headers, metadata)
    _validate_standard(headers, "mcp-method", envelope.method)
    if envelope.method in _NAMED_METHODS:
        name = _parameter(
            params,
            "uri" if envelope.method == "resources/read" else "name",
        )
        _validate_standard(headers, "mcp-name", name, encoded=True)
    if envelope.method == "tools/call":
        arguments = _parameter(params, "arguments")
        for binding in bindings:
            _validate_binding(headers, binding, arguments)
