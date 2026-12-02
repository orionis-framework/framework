"""
Canonicalize and authorize outbound HTTP and HTTPS destinations.

Configuration and request builders compare the same normalized origins.
"""

from __future__ import annotations

import re
from ipaddress import IPv4Address, IPv6Address
from urllib.parse import quote, urlsplit

import idna

from orionis.http.client.exceptions import (
    HttpDestinationException,
    HttpSizeLimitException,
)

MAX_URL_BYTES = 8192
"""
Limit the length of an outgoing URL and its encoded request target.
"""
_DEFAULT_PORTS = {"http": 80, "https": 443}
"""
Omit each scheme's default port from its canonical origin.
"""
_HTTP_URL = re.compile(
    r"(?:(https?)://)?([^/?#]+)(/[^?#]*)?(?:\?(.*))?\Z",
    re.ASCII | re.IGNORECASE,
)
"""
Capture scheme, authority, path and query, including schemeless IP:port input.
"""
_AUTHORITY = re.compile(r"(?:\[([\da-fA-F:.]+)\]|[^:]+\b)(?::(\d{1,5}))?\Z")
"""
Match an authority and capture its ASCII-only IP literal and optional port.
"""
_INVALID_ESCAPE = re.compile(r"%(?![\da-fA-F]{2})", re.ASCII)
"""
Match percent signs that do not introduce two ASCII hexadecimal digits.
"""


def _check(value: str) -> None:
    """
    Reject empty, oversized or ambiguous destination strings.

    Parameters
    ----------
    value : str
        Destination to validate before parsing.

    Returns
    -------
    None
        Complete validation of the destination text before parsing.
    """
    if not isinstance(value, str) or not value:
        msg = "Invalid HTTP destination."
        raise HttpDestinationException(msg)
    if len(value) > MAX_URL_BYTES:
        msg = "request"
        raise HttpSizeLimitException(msg)
    if (
        "#" in value
        or "\\" in value
        or not value.isprintable()
        or value != value.strip()
    ):
        msg = "Invalid HTTP destination."
        raise HttpDestinationException(msg)


def _parts(value: str) -> tuple[str, str, str]:
    """
    Split a destination into its canonical origin, path and query.

    Parameters
    ----------
    value : str
        Absolute HTTP(S) URL or IP literal with an explicit port.

    Returns
    -------
    tuple[str, str, str]
        Canonical origin, path and unmodified query.
    """
    _check(value)
    matched = _HTTP_URL.fullmatch(value)
    if matched is None:
        msg = "Invalid HTTP URL."
        raise HttpDestinationException(msg)
    scheme, authority, path, query = matched.groups(default="")
    # Preserve Unicode host boundaries and require ASCII inside IP literals and ports.
    syntax = _AUTHORITY.fullmatch(authority)
    if (
        "@" in authority
        or "%" in authority
        or syntax is None
        or not all(part.isascii() for part in syntax.groups(default=""))
    ):
        msg = "Invalid HTTP authority."
        raise HttpDestinationException(msg)
    try:
        # urlsplit caches inputs. Only supply the public authority, never query values.
        parts = urlsplit("//" + authority)
        host = parts.hostname
        port = parts.port
        if not host or port == 0 or (not scheme and port is None):
            raise ValueError
        if parts.netloc.startswith("["):
            host = f"[{IPv6Address(host).compressed}]"
        elif not scheme:
            host = str(IPv4Address(host))
        else:
            host = idna.encode(host, uts46=True, std3_rules=True).decode("ascii")
    except ValueError:
        msg = "Invalid HTTP origin."
    else:
        scheme = scheme.lower() or "http"
        if port is not None and port != _DEFAULT_PORTS[scheme]:
            host = f"{host}:{port}"
        return f"{scheme}://{host}", path, query
    raise HttpDestinationException(msg)


def origin(value: str) -> str:
    """
    Extract the canonical origin of a configured base URL.

    Parameters
    ----------
    value : str
        Configured base URL, optionally including an integration path.

    Returns
    -------
    str
        Normalized scheme and authority.
    """
    return _base_parts(value)[0]


def base_url(value: str) -> str:
    """
    Normalize a configured base URL and retain its integration path.

    Parameters
    ----------
    value : str
        Absolute HTTP(S) URL or IP:port, optionally followed by a path.

    Returns
    -------
    str
        Canonical base ready for a request path beginning with a slash.
    """
    base, path = _base_parts(value)
    return base + path


def origin_of_url(value: str) -> str:
    """
    Return the origin of an absolute outgoing URL.

    Parameters
    ----------
    value : str
        Absolute outgoing URL.

    Returns
    -------
    str
        Normalized scheme and authority.
    """
    return _parts(value)[0]


def _normalize_path(path: str) -> str:
    """
    Encode a path and resolve literal dot segments, preserving encoded segments.

    Parameters
    ----------
    path : str
        Absolute URL path with literal or encoded segments.

    Returns
    -------
    str
        Encoded path with literal dot segments resolved.
    """
    if _INVALID_ESCAPE.search(path):
        msg = "Malformed percent escape in HTTP destination."
        raise HttpDestinationException(msg)
    segments: list[str] = []
    for part in path.split("/")[1:]:
        if part == "..":
            if segments:
                segments.pop()
        elif part != ".":
            segments.append(part)
    return quote("/" + "/".join(segments), safe="/!$&'()*+,;=:@%~-._")


def _base_parts(value: str) -> tuple[str, str]:
    """
    Split a configured base URL into its origin and path prefix.

    Parameters
    ----------
    value : str
        Configured HTTP(S) URL or IP address with a port and optional path.

    Returns
    -------
    tuple[str, str]
        Canonical origin and encoded path prefix. The prefix is empty for a root URL.
    """
    base, path, _ = _parts(value)
    if "?" in value:
        msg = "A base URL cannot contain a query."
        raise HttpDestinationException(msg)
    prefix = _normalize_path(path).rstrip("/")
    if len(base) + len(prefix) > MAX_URL_BYTES:
        msg = "request"
        raise HttpSizeLimitException(msg)
    return base, prefix


def destination(value: str, base: str | None, allowed: frozenset[str]) -> str:
    """
    Resolve one destination before attaching credentials.

    Parameters
    ----------
    value : str
        Absolute URL or integration-relative path.
    base : str | None
        Canonical base URL of the selected integration, if present.
    allowed : frozenset[str]
        Canonical HTTP and HTTPS origins permitted by the application.

    Returns
    -------
    str
        Canonical URL under an authorized origin.

    Raises
    ------
    HttpDestinationException
        If the URL is malformed or outside the configured origins.
    HttpSizeLimitException
        If the source URL or its encoded form exceeds the byte budget.
    """
    _check(value)
    if base is not None:
        if not value.startswith("/") or value.startswith("//"):
            msg = "A bound client requires an absolute path."
            raise HttpDestinationException(msg)
        value = base + value
    resolved_origin, path, query = _parts(value)
    if resolved_origin not in allowed:
        msg = "HTTP origin is not authorized."
        raise HttpDestinationException(msg)
    if _INVALID_ESCAPE.search(query):
        msg = "Malformed percent escape in HTTP destination."
        raise HttpDestinationException(msg)
    result = resolved_origin + _normalize_path(path)
    if query:
        result += "?" + quote(query, safe="/?!$&'()*+,;=:@%~-._")
    if len(result) > MAX_URL_BYTES:
        msg = "request"
        raise HttpSizeLimitException(msg)
    return result
