"""Validate browser destinations and encode document or fragment transitions."""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING
from urllib.parse import parse_qs, urlsplit

from orionis.http.responses import RedirectResponse, Response
from orionis.http.routes.entities.compiled_route import CompiledPageRoute
from orionis.http.routes.exceptions.method_not_allowed import MethodNotAllowed
from orionis.http.routes.exceptions.route_not_found import RouteNotFound
from orionis.inertia.http.protocol import VisitError, local_target, transfer_url

if TYPE_CHECKING:
    from orionis.inertia.http.visit import Visit

_REDIRECTS = (301, 302, 303, 307, 308)
"""Redirect statuses recognized at the page boundary."""
_PRESERVED = (307, 308)
"""Redirect statuses that retain the original HTTP method and body."""
_UNSAFE = ("PUT", "PATCH", "DELETE", "QUERY")
"""Methods requiring a follow-up GET after a 302 response."""


def page_target(visit: Visit, path: str) -> bool:
    """
    Check whether a safe return target has a registered GET page.

    Parameters
    ----------
    visit : Visit
        Current page visit and its request state.
    path : str
        Application-relative path of the destination.

    Returns
    -------
    bool
        Whether the local path resolves to a compiled GET page.
    """
    try:
        resolved = visit.runtime.routes.resolve(
            "GET",
            urlsplit(local_target(path)).path,
        )
    except MethodNotAllowed, RouteNotFound:
        return False
    return isinstance(resolved.route, CompiledPageRoute)


def _internal(visit: Visit, target: str) -> str:
    """
    Reduce a trusted absolute URL to its application-local path.

    Parameters
    ----------
    visit : Visit
        Current page visit and its request state.
    target : str
        Local path or absolute URL supplied by the application.

    Returns
    -------
    str
        Validated application path, including any query or fragment.
    """
    base = visit.request.baseUrl.rstrip("/")
    if target.startswith(f"{base}/"):
        target = target[len(base) :]
    if "_orionis_visit" in parse_qs(urlsplit(target).query, keep_blank_values=True):
        message = "Private visit parameters cannot be supplied in a redirect."
        raise VisitError(message)
    return local_target(target)


def back(visit: Visit, fallback: str) -> str:
    """
    Prefer a valid same-application GET reference to the explicit fallback.

    Parameters
    ----------
    visit : Visit
        Current page visit and its request state.
    fallback : str
        Local path to use when no valid referrer is available.

    Returns
    -------
    str
        A local GET page from the referrer or the validated fallback path.
    """
    source = visit.request.headers.get("referer")
    if source:
        try:
            path = _internal(visit, source)
            if page_target(visit, path):
                return path
        except ValueError:
            pass
    return _internal(visit, fallback)


def _control(target: str, header: str) -> Response:
    """
    Construct a bodyless control response with no Inertia visit marker.

    Parameters
    ----------
    target : str
        Validated destination for the client.
    header : str
        Inertia response header that carries the destination.

    Returns
    -------
    Response
        An empty HTTP 409 carrying the requested navigation header.
    """
    return Response(b"", status_code=409, headers={header: target})


def location(visit: Visit, path: str, *, fragment: bool = False) -> Response:
    """
    Request a full navigation or a fragment-only follow-up.

    Parameters
    ----------
    visit : Visit
        Current page visit and its request state.
    path : str
        Local target or explicitly allowed HTTPS URL.
    fragment : bool, optional
        Whether to request a same-site fragment redirect.

    Returns
    -------
    Response
        An Inertia control response or an HTTP 303 for document navigation.
    """
    if path.startswith(visit.request.baseUrl.rstrip("/") + "/"):
        path = _internal(visit, path)
    if path.startswith("https://") and not fragment:
        parts = urlsplit(path)
        if (
            f"https://{parts.netloc}" not in visit.runtime.config.external_origins
            or not path.isascii()
            or not path.isprintable()
            or "\\" in path
        ):
            message = "External redirect origin is not explicitly allowed."
            raise VisitError(message)
        target = path
    else:
        target = visit.request.baseUrl.rstrip("/") + _internal(visit, path)
    if visit.inertia and not (fragment and visit.prefetch):
        name = "X-Inertia-Redirect" if fragment else "X-Inertia-Location"
        return _control(target, name)
    response = RedirectResponse(target, status_code=303)
    visit.document_redirect = response
    return response


def version_change(visit: Visit) -> Response | None:
    """
    Check asset version after permission checks, before resolving props.

    Parameters
    ----------
    visit : Visit
        Current page visit and its request state.

    Returns
    -------
    Response or None
        A full reload instruction for an outdated GET, otherwise None.
    """
    version = visit.runtime.assets.version
    if (
        not visit.inertia
        or visit.request.method != "GET"
        or visit.request.headers.get("x-inertia-version", "") == version
    ):
        return None
    target = visit.request.baseUrl.rstrip("/") + visit.path
    if visit.nonce:
        target = transfer_url(target, visit.nonce)
    response = _control(target, "X-Inertia-Location")
    response.setHeader("X-Inertia-Version", version)
    return response


def inherit(
    response: Response,
    original: Response,
    *,
    cookies: bool = True,
) -> Response:
    """
    Keep cookies, challenges and background work while replacing the body.

    Parameters
    ----------
    response : Response
        Replacement response that receives the preserved metadata.
    original : Response
        Response whose headers and background work should survive.
    cookies : bool, optional
        Whether to copy cookies from the original response.

    Returns
    -------
    Response
        Replacement response retaining permitted headers and background work.
    """
    for key, value in original.getStringHeaders():
        if not cookies and key.lower() == "set-cookie":
            continue
        if key.lower() in {
            "set-cookie",
            "vary",
            "www-authenticate",
            "retry-after",
            "content-security-policy",
            "strict-transport-security",
        }:
            response.addHeader(key, value)
    return response.withBackground(original.background)


def _redirect_target(visit: Visit, response: Response) -> str:
    """
    Validate a single local redirect and preserve the application mount path.

    Parameters
    ----------
    visit : Visit
        Current page visit and its request state.
    response : Response
        HTTP response produced for the current visit.

    Returns
    -------
    str
        The application-relative destination used for page resolution.
    """
    locations = response.getHeader("location")
    if not locations or len(locations) != 1:
        message = "Missing or ambiguous navigation destination."
        raise VisitError(message)
    target = _internal(visit, locations[0])
    base = visit.request.baseUrl.rstrip("/")
    if urlsplit(base).path:
        response.setHeader("Location", base + target)
    return target


def normalize(visit: Visit, response: Response) -> Response:
    """
    Normalize safe action returns and convert redirects at the web boundary.

    Parameters
    ----------
    visit : Visit
        Current page visit and its request state.
    response : Response
        HTTP response produced for the current visit.

    Returns
    -------
    Response
        The action result with any required navigation adjustments.
    """
    status = response.getStatusCode()
    if (
        visit.inertia
        and status == HTTPStatus.OK
        and not response.getBody()
        and not response.hasStream()
    ):
        target = visit.returnPath()
        if visit.request.method == "GET" and target == visit.path:
            return inherit(Response(status_code=204), response)
        response = inherit(RedirectResponse(target, status_code=303), response)
        status = HTTPStatus.SEE_OTHER
    if status not in _REDIRECTS or response is visit.document_redirect:
        return response
    target = _redirect_target(visit, response)
    if not visit.inertia or status in _PRESERVED:
        return response
    if "#" in target and not visit.prefetch:
        return inherit(location(visit, target, fragment=True), response)
    if status == HTTPStatus.FOUND and visit.request.method in _UNSAFE:
        response.withStatusCode(303)
    if not page_target(visit, target):
        return inherit(location(visit, target), response)
    return response
