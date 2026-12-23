"""Build the negotiated HTTP representation for a rendered page."""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

from orionis.http.responses import Response
from orionis.inertia.rendering.document import render_document
from orionis.inertia.rendering.serialization import encode_page

if TYPE_CHECKING:
    from orionis.inertia.http.visit import Visit


async def respond(
    visit: Visit,
    page: dict,
    *,
    status: int,
    headers: dict[str, str],
) -> Response:
    """
    Use the same JSON bytes for HTML, hydration and regular visits.

    Parameters
    ----------
    visit : Visit
        Current page visit and its request state.
    page : dict
        Authorized page data prepared for the client.
    status : int
        HTTP status code of the response.
    headers : dict[str, str]
        Application headers to add to the page response.

    Returns
    -------
    orionis.http.Response
        Document, JSON page or unavailable-renderer response.
    """
    runtime = visit.runtime
    config = runtime.config
    payload = encode_page(
        page,
        max_bytes=config.max_page_bytes,
        preserve_big_integers=config.preserve_big_integers,
    )
    if visit.inertia:
        headers["X-Inertia"] = "true"
        headers["Content-Type"] = "application/json; charset=utf-8"
        return Response(payload, status, headers, media_type="application/json")
    rendered = None
    if (
        runtime.renderer
        and status == HTTPStatus.OK
        and (not visit.nonce or config.ssr_required)
    ):
        from orionis.inertia.rendering.ssr import RenderError  # noqa: PLC0415

        try:
            rendered = await runtime.renderer.render(payload, root_id=config.root_id)
        except RenderError:
            return Response(status_code=503)
    document = render_document(
        payload,
        runtime.assets,
        root_id=config.root_id,
        ssr=rendered,
        clean_visit=bool(visit.nonce),
        head=visit.head,
        wrapper=await runtime.root_view.render() if runtime.root_view else None,
    )
    headers["Content-Type"] = "text/html; charset=utf-8"
    return Response(document, status, headers, media_type="text/html")
