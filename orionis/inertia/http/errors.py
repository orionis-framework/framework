"""Keep private exception details out of browser history and error pages."""

from __future__ import annotations

from contextlib import suppress
from http import HTTPStatus
from typing import TYPE_CHECKING

from orionis.http.responses import Response
from orionis.inertia.http.navigation import inherit
from orionis.inertia.rendering.response import respond
from orionis.view.exceptions import ViewException

if TYPE_CHECKING:
    from orionis.inertia.http.visit import Visit


async def error_page(visit: Visit, response: Response) -> Response:
    """
    Replace a failed page with a restricted error component without SSR.

    Parameters
    ----------
    visit : Visit
        Current page visit and its request state.
    response : Response
        Failure response whose status and headers should be preserved.

    Returns
    -------
    Response
        A page or plain-text fallback preserving the original HTTP status.
    """
    status = response.getStatusCode()
    try:
        label = HTTPStatus(status).phrase
    except ValueError:
        label = "Request failed"
    page = {
        "component": "Error",
        "props": {"errors": {}, "status": status, "message": label},
        "url": visit.publicUrl(),
        "version": visit.runtime.assets.version,
    }
    if visit.runtime.translations:
        # A failed catalog or an oversized translation must not hide the HTTP error.
        with suppress(Exception):
            catalog = await visit.runtime.translations()
            localized = {**page, "props": {**page["props"], "i18n": catalog}}
            rendered = await respond(visit, localized, status=status, headers={})
            return inherit(rendered, response)
    try:
        rendered = await respond(visit, page, status=status, headers={})
    except TypeError, ValueError, OverflowError, ViewException:
        rendered = Response(label, status_code=status, media_type="text/plain")
    return inherit(rendered, response)
