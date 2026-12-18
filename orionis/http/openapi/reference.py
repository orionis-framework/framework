"""Serve Swagger UI and a worker-local OpenAPI contract over separate HTTP routes."""

from __future__ import annotations
import asyncio
import json
from functools import cache
from html import escape
from pathlib import Path
from typing import TYPE_CHECKING
from orionis.http.responses import HTMLResponse, JSONResponse, Response

if TYPE_CHECKING:
    from orionis.foundation.contracts.application import IApplication

_HEADERS = {
    "cache-control": "private, no-store",
    "x-content-type-options": "nosniff",
    "x-robots-tag": "noindex, nofollow",
    "referrer-policy": "no-referrer",
    "content-security-policy": "default-src 'none'; base-uri 'none'; "
    "frame-ancestors 'none'; form-action 'none'",
}
"""Keep responses private and prevent framing of authenticated operations."""

_PAGE_HEADERS = {
    **_HEADERS,
    "content-security-policy": _HEADERS["content-security-policy"]
    + "; img-src 'self' data:; font-src 'self'; script-src 'self'; "
    "style-src 'self'; connect-src 'self'",
}
"""Allow only the local viewer, local requests and inline image data."""


@cache
def _template() -> str:
    """Read the packaged page without loading the schema generator.

    Returns
    -------
    str
        Application-independent shell.
    """
    return Path(__file__).with_name("reference.html").read_text(encoding="utf-8")


def swagger_ui(app: IApplication) -> HTMLResponse:
    """Render the Swagger UI shell independently of the API contract.

    Parameters
    ----------
    app : orionis.foundation.contracts.application.IApplication
        Application supplying the localized page title.

    Returns
    -------
    orionis.http.HTMLResponse
        Documentation page with no inline scripts or operation data.
    """
    language = "es" if str(app.config("app.locale")).lower().startswith("es") else "en"
    title = (app.config("app.name") or "").strip() or "API"
    page = _template().replace("{{lang}}", language).replace("{{title}}", escape(title))
    return HTMLResponse(page, headers=_PAGE_HEADERS.copy())


def _generate(
    app: IApplication, table: dict, audience: str, title: str,
) -> bytes | None:
    """Build the document without dispatching handlers or exposing diagnostics.

    Returns
    -------
    bytes or None
        Publishable OpenAPI JSON, or no document on a failed contract check.
    """
    from orionis.http.openapi.builder import build_document  # noqa: PLC0415

    result = build_document(table, app=app, audience=audience, title=title)
    if result.has_errors:
        return None
    return json.dumps(
        result.document, ensure_ascii=False, allow_nan=False, separators=(",", ":"),
    ).encode()


class RouteReference:
    """Generate the current worker's document on the first schema request."""

    def __init__(self, app: IApplication, table: dict) -> None:
        """Retain the active worker's compiled routes.

        Parameters
        ----------
        app : orionis.foundation.contracts.application.IApplication
            Application supplying effective visibility and authentication settings.
        table : dict
            The same route inventory used for dispatch.

        Returns
        -------
        None
            Initialize an empty document cache for this worker.
        """
        self._app = app
        """Application that owns this service."""
        self._table = table
        """Already loaded HTTP routes."""
        self._lock = asyncio.Lock()
        """Coalesce concurrent cold requests."""
        self._key: tuple[str, str] | None = None
        """Effective audience and application title."""
        self._document: bytes | None = None
        """Immutable JSON payload for the active settings."""

    async def response(self) -> Response:
        """Return a fresh response without exposing inspection errors or secrets.

        Returns
        -------
        orionis.http.Response
            OpenAPI JSON or a generic 503 when the selected contract is invalid.
        """
        config = self._app.config
        development = config("app.env") == "development" and config("app.debug") is True
        audience = "internal" if development else "public"
        title = (config("app.name") or "").strip() or "API"
        key = audience, title
        async with self._lock:
            if self._key != key:
                try:
                    document = await asyncio.to_thread(
                        _generate, self._app, self._table, *key,
                    )
                except Exception:  # noqa: BLE001 - never publish application exceptions
                    document = None
                self._document, self._key = document, key
            data = self._document
        if data is None:
            return JSONResponse(
                {"message": "API documentation is unavailable."},
                status_code=503,
                headers=_HEADERS.copy(),
            )
        return Response(
            content=data,
            headers={**_HEADERS, "content-type": "application/json; charset=utf-8"},
        )
