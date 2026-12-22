# ruff: noqa: TC001
# Keep the public URI compiler's resource annotation resolvable at runtime.
"""Compile expansion once and verify every inverse result by expansion."""

import inspect
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from urllib.parse import quote, unquote
from uritemplate import URITemplate
from orionis.mcp.server.primitives import Resource

_VARNAME = r"(?:\w|%[0-9A-Fa-f]{2})++(?:\.(?:\w|%[0-9A-Fa-f]{2})++)*+"
"""
Varname identifier: ``(?:\\w|%[0-9A-Fa-f]{2})++(?:\\.(?:\\w|%[0-9A-Fa-f]{2})++)*+``.
"""
_MODIFIER = r"(?::[1-9]\d{0,3}|\*)?"
"""Modifier identifier: ``(?::[1-9]\\d{0,3}|\\*)?``."""
_EXPRESSION = re.compile(
    rf"[+#./;?&]?{_VARNAME}{_MODIFIER}(?:,{_VARNAME}{_MODIFIER})*+",
    re.ASCII,
)
"""Compiled pattern used to recognize expression."""
_SIMPLE = re.compile(_VARNAME, re.ASCII)
"""Compiled pattern used to recognize simple."""
_PART = re.compile(r"\{([^{}]*)\}")
"""Compiled pattern used to recognize part."""
_INVALID_LITERAL = re.compile(
    r'[\x00-\x20\x7f"<>\\^`{}]|%(?![0-9A-Fa-f]{2})|[\ud800-\udfff]',
)
"""Compiled pattern used to recognize invalid literal."""
_SCHEME = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:")
"""Compiled pattern used to recognize scheme."""
_ESCAPE = re.compile(r"%[0-9a-fA-F]{2}")
"""Compiled pattern used to recognize escape."""


def _uppercase_escape(match: re.Match[str]) -> str:
    """
    Normalize the hexadecimal digits of one percent escape.

    Parameters
    ----------
    match : ``re.Match[str]``
        Matched percent escape.

    Returns
    -------
    str
        Escape with uppercase hexadecimal digits.
    """
    return match[0].upper()


def _decode_captures(
    captures: tuple[str, ...],
    groups: tuple[str, ...],
) -> dict[str, object] | None:
    """
    Decode URI variables while checking repeated variable consistency.

    Parameters
    ----------
    captures : tuple[str, ``...``]
        Variable names in capture order.
    groups : tuple[str, ``...``]
        Values captured by the compiled inverse pattern.

    Returns
    -------
    dict[str, object] | None
        Decoded variables, or None when repeated variables disagree.
    """
    values: dict[str, object] = {}
    for name, value in zip(captures, groups, strict=True):
        decoded = unquote(value, encoding="utf-8", errors="strict")
        if name in values and values[name] != decoded:
            return None
        values[name] = decoded
    return values


def validate_uri(uri: str) -> None:
    """
    Require an absolute URI without malformed escapes or literal controls.

    Parameters
    ----------
    uri : str
        Absolute resource URI to validate.

    Returns
    -------
    None
        The URI is absolute and contains valid escape sequences.
    """
    if (
        not isinstance(uri, str)
        or not _SCHEME.match(uri)
        or _INVALID_LITERAL.search(uri)
    ):
        message = "MCP resource URIs must be valid absolute URIs."
        raise ValueError(message)


def _validate_template(template: str) -> None:
    """
    Require RFC 6570 syntax before compiling a resource template.

    Parameters
    ----------
    template : str
        RFC 6570 resource template to inspect.

    Returns
    -------
    None
        The resource template has valid RFC 6570 syntax.
    """
    position = 0
    for match in _PART.finditer(template):
        if _INVALID_LITERAL.search(
            template[position : match.start()],
        ) or not _EXPRESSION.fullmatch(match[1]):
            message = f"Invalid RFC 6570 URI template {template!r}."
            raise ValueError(message)
        position = match.end()
    if _INVALID_LITERAL.search(template[position:]) or not _SCHEME.match(template):
        message = f"Invalid absolute RFC 6570 URI template {template!r}."
        raise ValueError(message)


def _simple_pattern(template: str) -> tuple[re.Pattern[str], tuple[str, ...]] | None:
    """
    Compile safe simple-string inverses; other expressions need a match hook.

    Parameters
    ----------
    template : str
        RFC 6570 resource template to inspect.

    Returns
    -------
    ``tuple[re.Pattern[str], tuple[str, ...]] | None``
        Result of the operation described above.
    """
    pieces: list[str] = []
    names: list[str] = []
    position = 0
    for match in _PART.finditer(template):
        literal = template[position : match.start()]
        if not _SIMPLE.fullmatch(match[1]) or (
            names and not any(separator in literal for separator in "/?#&;")
        ):
            return None
        pieces.extend((re.escape(literal), r"([^/?#&;]*)"))
        names.append(match[1])
        position = match.end()
    pieces.append(re.escape(template[position:]))
    return re.compile("".join(pieces)), tuple(names)


def _expansion_value(value: object) -> object:
    """
    Preserve Orionis scalar formatting and mapping order during RFC expansion.

    Parameters
    ----------
    value : object
        One value returned by the resource inverse.

    Returns
    -------
    object
        Library-compatible value with booleans formatted as lowercase strings.
    """
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, Mapping):
        return [(str(key), _expansion_value(item)) for key, item in value.items()]
    if isinstance(value, Sequence) and not isinstance(value, str):
        return [_expansion_value(item) for item in value]
    return value if value is None or isinstance(value, str) else str(value)


@dataclass(frozen=True, slots=True)
class UriMatcher:
    """Compile expansion once and verify every inverse result by expansion."""

    template: str
    """URI template from which the matcher was compiled."""
    variable_names: tuple[str, ...]
    """Names of variables referenced by the URI template."""
    expander: URITemplate
    """Callable used to expand a URI template with variable values."""
    pattern: re.Pattern[str] | None
    """Compiled pattern used to match the declared URI template."""
    captures: tuple[str, ...]
    """Capture metadata used to extract template variable values."""
    custom: Callable[[str], Mapping[str, object] | None] | None
    """Custom implementations registered by the application."""

    @classmethod
    def compile(cls, definition: type[Resource]) -> UriMatcher:
        """
        Require an explicit inverse for RFC operators with ambiguous matching.

        Parameters
        ----------
        definition : type[orionis.mcp.Resource]
            Class declaration whose metadata is being inspected.

        Returns
        -------
        orionis.mcp.server.templates.UriMatcher
            Result of the operation described above.
        """
        template = definition.uri_template
        _validate_template(template)
        # The library preserves literal text. Encode Unicode literals while
        # retaining URI delimiters, existing escapes and validated expressions.
        compiled_template = quote(template, safe=":/?#[]@!$&'()*+,;=%{}")
        expander = URITemplate(compiled_template)
        custom = None
        if hasattr(definition, "match"):
            descriptor = inspect.getattr_static(definition, "match")
            if not isinstance(descriptor, (classmethod, staticmethod)):
                message = "Resource.match must be a staticmethod or classmethod."
                raise TypeError(message)
            custom = descriptor.__get__(None, definition)
            if (
                inspect.iscoroutinefunction(custom)
                or len(inspect.signature(custom).parameters) != 1
            ):
                message = "Resource.match must synchronously accept exactly one URI."
                raise TypeError(message)
        simple = _simple_pattern(compiled_template)
        if custom is None and simple is None:
            message = (
                "This RFC 6570 template needs an explicit Resource.match(uri) inverse."
            )
            raise ValueError(message)
        pattern, captures = simple if simple is not None else (None, ())
        return cls(
            template,
            tuple(expander.variable_names),
            expander,
            pattern,
            captures,
            custom,
        )

    def _customVariables(
        self,
        uri: str,
        custom: Callable[[str], Mapping[str, object] | None],
    ) -> dict[str, object] | None:
        """
        Validate the result of a configured custom inverse matcher.

        Parameters
        ----------
        uri : str
            URI already validated by the public matching entry point.
        custom : collections.abc.Callable
            Configured inverse matcher, already narrowed to a callable.

        Returns
        -------
        dict[str, object] or None
            Copied declared variables, or None when the custom matcher declines.
        """
        values = custom(uri)
        if values is None:
            return None
        if not isinstance(values, Mapping) or not set(
            self.variable_names,
        ).issuperset(values):
            message = "Resource.match must return only declared URI variables."
            raise ValueError(message)
        return dict(values)

    def match(self, uri: str) -> dict[str, object] | None:
        """
        Return validated URI variables without loading any resource or file.

        Parameters
        ----------
        uri : str
            Concrete resource URI to match against the compiled template.

        Returns
        -------
        dict[str, object] | None
            Validated URI variables without loading any resource or file.
        """
        validate_uri(uri)
        if self.custom is not None:
            values = self._customVariables(uri, self.custom)
            if values is None:
                return None
        else:
            pattern = self.pattern
            if pattern is None:
                message = "A compiled URI matcher has no inverse implementation."
                raise RuntimeError(message)
            match = pattern.fullmatch(uri)
            if match is None:
                return None
            values = _decode_captures(self.captures, match.groups())
            if values is None:
                return None
        prefix_values = (
            values.get(name)
            for expression in self.expander.variables
            for name, options in expression.variables
            if options["prefix"]
        )
        if any(
            isinstance(value, Mapping)
            or (isinstance(value, Sequence) and not isinstance(value, str))
            for value in prefix_values
        ):
            message = "URI template prefix modifiers require scalar values."
            raise ValueError(message)
        expanded = self.expander.expand(
            {name: _expansion_value(value) for name, value in values.items()},
        )
        if _ESCAPE.sub(_uppercase_escape, expanded) != _ESCAPE.sub(
            _uppercase_escape,
            uri,
        ):
            return None
        return values
