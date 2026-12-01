"""
Canonicalize and authorize outbound HTTPS destinations.

Configuration and request builders compare the same normalized origins.
"""

from __future__ import annotations

import re
from ipaddress import IPv6Address
from urllib.parse import quote, urlsplit, urlunsplit

import idna

from orionis.http.client.exceptions import (
    HttpDestinationException,
    HttpSizeLimitException,
)

MAX_URL_BYTES = 8192
"""
Limit the length of an outgoing URL and its encoded request target.
"""
_HTTPS_PREFIX = "https://"
"""
Define the canonical HTTPS prefix for every authorized authority.
"""
_HTTPS_URL = re.compile(
    r"https://([^/?#]+)(/[^?#]*)?(?:\?(.*))?\Z",
    re.ASCII | re.IGNORECASE,
)
"""
Match an absolute HTTPS URL and capture its authority, path and optional query.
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
    Split an HTTPS URL into normalized authority, path and query.

    Parameters
    ----------
    value : str
        Absolute HTTPS URL to split.

    Returns
    -------
    tuple[str, str, str]
        Normalized authority, path and unmodified query.
    """
    _check(value)
    matched = _HTTPS_URL.fullmatch(value)
    if matched is None:
        msg = "Invalid HTTPS URL."
        raise HttpDestinationException(msg)
    authority, path, query = matched.groups(default="")
    # Preserve Unicode host boundaries and require ASCII inside IP literals and ports.
    syntax = _AUTHORITY.fullmatch(authority)
    if (
        "@" in authority
        or "%" in authority
        or syntax is None
        or not all(part.isascii() for part in syntax.groups(default=""))
    ):
        msg = "Invalid HTTPS authority."
        raise HttpDestinationException(msg)
    try:
        # urlsplit caches inputs. Only supply the public authority, never query values.
        parts = urlsplit(_HTTPS_PREFIX + authority)
        host = parts.hostname
        if not host:
            raise ValueError
        if parts.netloc.startswith("["):
            host = f"[{IPv6Address(host).compressed}]"
        else:
            host = idna.encode(host, uts46=True, std3_rules=True).decode("ascii")
        port = parts.port
        if port == 0:
            raise ValueError
    except ValueError:
        msg = "Invalid HTTPS origin."
    else:
        authority = host if port in (443, None) else f"{host}:{port}"
        return authority, path, query
    raise HttpDestinationException(msg)


def origin(value: str) -> str:
    """
    Return a normalized, path-free HTTPS origin.

    Parameters
    ----------
    value : str
        HTTPS URL that must identify only an origin.

    Returns
    -------
    str
        Normalized scheme and authority.
    """
    authority, path, _ = _parts(value)
    if path not in ("", "/") or "?" in value:
        msg = "A base URL must be an HTTPS origin."
        raise HttpDestinationException(msg)
    return _HTTPS_PREFIX + authority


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
    return _HTTPS_PREFIX + _parts(value)[0]


def _normalize_path(path: str) -> str:
    """
    Resolve literal dot segments without modifying encoded segments or slashes.

    Parameters
    ----------
    path : str
        Absolute URL path with literal or encoded segments.

    Returns
    -------
    str
        Path with literal dot segments resolved.
    """
    segments: list[str] = []
    for part in path.split("/")[1:]:
        if part == "..":
            if segments:
                segments.pop()
        elif part != ".":
            segments.append(part)
    return "/" + "/".join(segments)


def destination(value: str, base: str | None, allowed: frozenset[str]) -> str:
    """
    Resolve one destination before attaching credentials.

    Parameters
    ----------
    value : str
        Absolute URL or integration-relative path.
    base : str | None
        Selected integration origin, if present.
    allowed : frozenset[str]
        Canonical HTTPS origins permitted by the application.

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
    authority, path, query = _parts(value)
    if _HTTPS_PREFIX + authority not in allowed:
        msg = "HTTP origin is not authorized."
        raise HttpDestinationException(msg)
    if _INVALID_ESCAPE.search(path + query):
        msg = "Malformed percent escape in HTTP destination."
        raise HttpDestinationException(msg)
    path = quote(_normalize_path(path), safe="/!$&'()*+,;=:@%~-._")
    query = quote(query, safe="/?!$&'()*+,;=:@%~-._")
    result = urlunsplit(("https", authority, path, query, ""))
    if len(result) > MAX_URL_BYTES:
        msg = "request"
        raise HttpSizeLimitException(msg)
    return result
