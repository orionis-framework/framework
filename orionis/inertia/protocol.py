"""Classify trusted routes, parse visit headers and finalize HTTP metadata."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING
from urllib.parse import quote, unquote, urlsplit

if TYPE_CHECKING:
    from orionis.http import Request, Response

_VISIT = "_orionis_visit"
"""Private query parameter correlating a redirect with its destination."""
_BAG = re.compile(r"[a-zA-Z0-9_-]{1,64}")
"""Allowed characters and maximum length of a form error bag."""
_NONCE = re.compile(r"[a-zA-Z0-9_-]{43}")
"""Shape of the URL-safe token carried between authorized visits."""
_CONTROL = re.compile(r"[\x00-\x1f\x7f\\]")
"""Control characters and backslashes forbidden in redirect targets."""
_MAX_HEADER = 8192
"""Maximum accepted length of one visit negotiation header."""
_MAX_DECODES = 4
"""Maximum decoding passes when checking a local redirect target."""
_RESERVED = frozenset(("__proto__", "prototype", "constructor"))
"""Object property names reserved by the browser runtime."""


class VisitError(ValueError):
    """Reject an invalid negotiation request without exposing private details."""


def validate_visit(request: Request) -> None:
    """
    Validate singleton headers once, including on control-only actions.

    Parameters
    ----------
    request : Request
        Incoming HTTP request being processed.

    Returns
    -------
    None
        Validation completes without changing the request headers.
    """
    headers = request.headers
    for key in headers.keys():  # noqa: SIM118 - Headers iterates pairs.
        if key.startswith(("x-inertia", "precognition")) and (
            headers.count(key) != 1 or len(headers[key]) > _MAX_HEADER
        ):
            message = "Invalid or duplicate visit header."
            raise VisitError(message)
    for flag in ("x-inertia", "precognition"):
        if flag in headers and headers[flag].lower() != "true":
            message = "Unsupported visit flag."
            raise VisitError(message)
    bag = headers.get("x-inertia-error-bag", "")
    if bag:
        validate_bag(bag)


def validate_bag(bag: str) -> None:
    """
    Require a bounded, safe form name for both application and visit errors.

    Parameters
    ----------
    bag : str
        Name of the form error bag.

    Returns
    -------
    None
        The bag name is accepted for use in the page error mapping.
    """
    if not isinstance(bag, str) or not _BAG.fullmatch(bag) or bag in _RESERVED:
        message = "Invalid error bag."
        raise VisitError(message)


def clean_url(request: Request) -> tuple[str, str | None]:
    """
    Extract a private correlation key and return an unambiguous public URL.

    Parameters
    ----------
    request : Request
        Incoming HTTP request being processed.

    Returns
    -------
    tuple[str, str or None]
        The public path with its query and the optional private visit key.
    """
    parts = urlsplit(request.url)
    path = quote(request.path, safe="/:@-._~!$&'()*+,;=%")
    if not path.startswith("/") or path.startswith("//") or "\\" in path:
        message = "Invalid request path."
        raise VisitError(message)
    query = []
    nonce = None
    for part in parts.query.split("&") if parts.query else ():
        key, _, value = part.partition("=")
        if unquote(key) != _VISIT:
            query.append(part)
        elif nonce is not None or not _NONCE.fullmatch(value):
            message = "Invalid visit identifier."
            raise VisitError(message)
        else:
            nonce = value
    suffix = "&".join(query)
    path += f"?{suffix}" if suffix else ""
    if nonce:
        request._setPageQuery(path, suffix)  # noqa: SLF001
    return path, nonce


def local_target(value: str) -> str:
    """
    Require a same-site absolute path, including after URL decoding.

    Parameters
    ----------
    value : str
        Proposed path, including any query string or fragment.

    Returns
    -------
    str
        The original path after validating each decoded representation.
    """
    decoded = value
    for _ in range(_MAX_DECODES):
        if (
            not decoded.startswith("/")
            or decoded.startswith("//")
            or _CONTROL.search(decoded)
        ):
            message = "Unsafe page destination."
            raise VisitError(message)
        plain = unquote(decoded)
        if decoded == plain:
            return value
        decoded = plain
    message = "Invalid nested encoding in page destination."
    raise VisitError(message)


def transfer_url(target: str, nonce: str) -> str:
    """
    Append the opaque transfer key before any fragment.

    Parameters
    ----------
    target : str
        Local redirect destination.
    nonce : str
        Opaque key for a single-use session transfer.

    Returns
    -------
    str
        Destination with its private key added before the fragment.
    """
    path, separator, fragment = target.partition("#")
    joiner = "&" if "?" in path else "?"
    return f"{path}{joiner}{_VISIT}={nonce}{separator}{fragment}"


def finish(response: Response, *, form: bool = False) -> Response:
    """
    Protect every representation without erasing existing Vary tokens.

    Parameters
    ----------
    response : Response
        HTTP response produced for the current visit.
    form : bool, optional
        Whether the route accepts a validation-only form request.

    Returns
    -------
    Response
        The same response with cache and negotiation headers applied.
    """
    vary = {
        token.strip().lower(): token.strip()
        for line in response.getHeader("vary") or ()
        for token in line.split(",")
        if token.strip()
    }
    vary["x-inertia"] = "X-Inertia"
    if form:
        vary["precognition"] = "Precognition"
    response.setHeader("Vary", "*" if "*" in vary else ", ".join(vary.values()))
    response.setHeader("Cache-Control", "private, no-store")
    response.setHeader("Referrer-Policy", "no-referrer")
    return response
