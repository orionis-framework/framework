"""Describe explicit HTTP contracts independently of request processing."""

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Literal

_TOKEN = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
"""HTTP token syntax for field names and media type segments."""

_MAX_DEPTH = 64
"""Bound nested JSON samples, including accidental cycles."""


def _text(value: str) -> None:
    """Require nonempty text without control characters in a name.

    Parameters
    ----------
    value : str
        Identifier provided by the route author.

    Returns
    -------
    None
        Leave valid text unchanged.
    """
    if not isinstance(value, str) or not value.strip() or not value.isprintable():
        message = "Documentation names must be nonempty printable strings."
        raise ValueError(message)


def _freeze(value: object, depth: int = 0) -> object:
    """Copy example values without invoking user serialization hooks.

    Parameters
    ----------
    value : object
        A JSON value from a named example.
    depth : int
        Current container depth.

    Returns
    -------
    object
        An immutable scalar, tuple or read-only mapping.
    """
    if depth > _MAX_DEPTH:
        message = "A documentation example is cyclic or too deeply nested."
        raise ValueError(message)
    if value is None or type(value) in (bool, str, int):
        return value
    if type(value) is float and math.isfinite(value):
        return value
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(item, depth + 1) for item in value)
    if isinstance(value, Mapping) and all(type(key) is str for key in value):
        return MappingProxyType(
            {key: _freeze(item, depth + 1) for key, item in value.items()},
        )
    message = "Examples must contain only finite JSON data with string keys."
    raise ValueError(message)


@dataclass(frozen=True, slots=True)
class MediaSpec:
    """Describe one representation and its optional named message examples."""

    schema: object = None
    """Python schema type, or None for an opaque representation."""
    examples: Mapping[str, object] = field(default_factory=dict, kw_only=True)
    """Explicit JSON examples keyed by a name."""

    def __post_init__(self) -> None:
        """Take a deeply immutable snapshot of the named examples.

        Returns
        -------
        None
            Keep mutations by the caller out of the description.
        """
        if not isinstance(self.examples, Mapping):
            message = "Media examples must be a mapping."
            raise TypeError(message)
        for name in self.examples:
            _text(name)
        object.__setattr__(self, "examples", _freeze(self.examples))


def _content(content: Mapping[str, MediaSpec]) -> Mapping[str, MediaSpec]:
    """Check and copy media type declarations.

    Parameters
    ----------
    content : collections.abc.Mapping
        Media names and specifications from a body or response.

    Returns
    -------
    collections.abc.Mapping
        Read-only content indexed by normalized media type.
    """
    if not isinstance(content, Mapping):
        message = "Content must map media types to MediaSpec instances."
        raise TypeError(message)
    result = {}
    for name, spec in content.items():
        _text(name)
        main, _, subtype = name.partition("/")
        if not _TOKEN.fullmatch(main) or not _TOKEN.fullmatch(subtype):
            message = "Expected a media type such as application/json."
            raise ValueError(message)
        if name.lower() in result:
            message = "Repeated media type."
            raise ValueError(message)
        if not isinstance(spec, MediaSpec):
            message = "Expected a MediaSpec for each media type."
            raise TypeError(message)
        result[name.lower()] = spec
    return MappingProxyType(result)


@dataclass(frozen=True, slots=True, kw_only=True)
class BodySpec:
    """Declare the representations accepted for the complete request body."""

    content: Mapping[str, MediaSpec]
    """One or more media types accepted by the operation."""
    required: bool = True
    """Whether the caller must send a body."""
    description: str | None = None
    """Public explanation of the submitted data."""

    def __post_init__(self) -> None:
        """Snapshot the supported request representations.

        Returns
        -------
        None
            Keep at least one accepted media type.
        """
        if not self.content:
            message = "A documented request body must include content."
            raise ValueError(message)
        _validate_field(required=self.required, description=self.description)
        object.__setattr__(self, "content", _content(self.content))


@dataclass(frozen=True, slots=True)
class ResponseSpec:
    """Declare a response for a status code or the default response."""

    description: str
    """Explain this response to API consumers."""
    content: Mapping[str, MediaSpec] | None = field(default=None, kw_only=True)
    """None leaves the representation open. An empty map means no body."""
    headers: Mapping[str, object] = field(default_factory=dict, kw_only=True)
    """Response header names and their Python schema types."""

    def __post_init__(self) -> None:
        """Snapshot headers and preserve the distinction between absent and empty.

        Returns
        -------
        None
            Keep an independent copy of each collection.
        """
        if not isinstance(self.description, str) or not self.description.strip():
            message = "A documented response requires a description."
            raise ValueError(message)
        if self.content is not None:
            object.__setattr__(self, "content", _content(self.content))
        if not isinstance(self.headers, Mapping):
            message = "Response headers must map names to types."
            raise TypeError(message)
        seen = set()
        for name in self.headers:
            if not isinstance(name, str) or not _TOKEN.fullmatch(name):
                message = "Invalid response header name."
                raise ValueError(message)
            if name.lower() in seen:
                message = "Repeated response header."
                raise ValueError(message)
            seen.add(name.lower())
        object.__setattr__(self, "headers", MappingProxyType(dict(self.headers)))


def _validate_field(*, required: bool, description: str | None) -> None:
    """Validate shared request field options.

    Parameters
    ----------
    required : bool
        Whether a missing value is a contract violation.
    description : str or None
        Optional public field documentation.

    Returns
    -------
    None
        Accept a boolean and optional text without implicit coercion.
    """
    if not isinstance(required, bool) or not isinstance(description, (str, type(None))):
        message = "Expected boolean required and optional description text."
        raise TypeError(message)


@dataclass(frozen=True, slots=True)
class ParameterSpec:
    """Describe an existing path variable or an explicitly read request field."""

    location: Literal["query", "header", "cookie", "path"]
    """Where the client supplies this value."""
    name: str
    """Name as sent by the client."""
    schema: object
    """Python type that describes the field."""
    required: bool = field(kw_only=True)
    """Whether the client must supply this field."""
    description: str | None = field(default=None, kw_only=True)
    """Field description for consumers."""

    def __post_init__(self) -> None:
        """Enforce the path and field-name conventions.

        Returns
        -------
        None
            Retain valid parameter declarations.
        """
        _text(self.name)
        _validate_field(required=self.required, description=self.description)
        if self.location not in ("query", "header", "cookie", "path"):
            message = "Invalid request parameter location."
            raise ValueError(message)
        if self.location == "path" and not self.required:
            message = "Path parameters are required."
            raise ValueError(message)
        if self.location in ("header", "cookie") and not _TOKEN.fullmatch(self.name):
            message = "Invalid header or cookie name."
            raise ValueError(message)
