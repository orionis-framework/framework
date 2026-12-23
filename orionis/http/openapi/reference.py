"""Serve Swagger UI and a worker-local OpenAPI contract over separate HTTP routes."""

from __future__ import annotations
import asyncio
import json
from copy import deepcopy
from dataclasses import dataclass
from functools import cache
from html import escape
from pathlib import Path
from typing import TYPE_CHECKING
from orionis.foundation.config.app import App
from orionis.foundation.config.openapi import OpenAPIConfig
from orionis.http.openapi.privacy import sensitive
from orionis.http.openapi.security import SecuritySettings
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


def _title(app: IApplication) -> str:
    """
    Read the public application name used by the HTML and JSON endpoints.

    Parameters
    ----------
    app : IApplication
        Application that owns the active configuration.

    Returns
    -------
    str
        Application title or a neutral label for an unset value.
    """
    value = app.config("app.name")
    title = value.strip() if isinstance(value, str) else ""
    return title or "API"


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
    title = _title(app)
    if sensitive(title):
        title = "API"
    page = _template().replace("{{lang}}", language).replace("{{title}}", escape(title))
    return HTMLResponse(page, headers=_PAGE_HEADERS.copy())


@dataclass(frozen=True, slots=True)
class _Publication:
    """Snapshot public settings before scheduling the build on another thread."""

    audience: str
    """Visibility selected from the current environment and debug flag."""
    title: str
    """Effective application name shared by Swagger UI and the contract."""
    version: str
    """Effective application version from app.version."""
    spec_version: str
    """Requested specification revision."""
    info: object
    """Only the public metadata section, detached on a cache miss."""


def _generate(auth: SecuritySettings, table: dict, key: _Publication) -> bytes | None:
    """
    Build the document without dispatching handlers or exposing diagnostics.

    Parameters
    ----------
    auth : SecuritySettings
        Snapshot of the authentication settings used for this document.
    table : dict
        Compiled route table for the current application.
    key : _Publication
        Publication settings captured for the build.

    Returns
    -------
    bytes or None
        Publishable OpenAPI JSON, or no document on a failed contract check.
    """
    from orionis.http.openapi.builder import build_document  # noqa: PLC0415

    result = build_document(
        table,
        app=auth,
        audience=key.audience,
        title=key.title,
        api_version=key.version,
        settings=OpenAPIConfig(spec_version=key.spec_version, info=key.info),
    )
    if result.has_errors:
        return None
    return json.dumps(
        result.document,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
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
        self._auth = SecuritySettings.capture(app)
        """Guards and cookie name bound with the kernel for this worker."""
        self._table = table
        """Already loaded HTTP routes."""
        self._lock = asyncio.Lock()
        """Coalesce concurrent cold requests."""
        self._key: _Publication | None = None
        """Keep an immutable snapshot, independent of mutable runtime dictionaries."""
        self._document: bytes | None = None
        """Immutable JSON payload for the active settings."""

    async def response(self) -> Response:
        """Return a fresh response without exposing inspection errors or secrets.

        Returns
        -------
        orionis.http.Response
            OpenAPI JSON or a generic 503 when the selected contract is invalid.
        """
        async with self._lock:
            try:
                config = self._app.config
                internal = (
                    config("app.env") == "development" and config("app.debug") is True
                )
                metadata = config("openapi")
                if metadata is None:
                    metadata = {}
                key = _Publication(
                    audience="internal" if internal else "public",
                    title=_title(self._app),
                    version=(
                        (config("app.version") or "").strip() or App.DEFAULT_VERSION
                    ),
                    spec_version=metadata.get(
                        "spec_version",
                        OpenAPIConfig.DEFAULT_SPEC_VERSION,
                    ),
                    info=metadata.get("info", {}),
                )
                if self._key != key:
                    # Detach only on a miss. Live settings can be edited in place.
                    snapshot = deepcopy(key)
                    document = await asyncio.to_thread(
                        _generate,
                        self._auth,
                        self._table,
                        snapshot,
                    )
                    self._document, self._key = document, snapshot
            except Exception:  # noqa: BLE001
                # Hide private details and allow a retry on the next request.
                return _unavailable()
            data = self._document
        if data is None:
            return _unavailable()
        return Response(
            content=data,
            headers={**_HEADERS, "content-type": "application/json; charset=utf-8"},
        )


def _unavailable() -> JSONResponse:
    """Withhold invalid contract data and private configuration errors.

    Returns
    -------
    JSONResponse
        Generic service unavailable response.
    """
    return JSONResponse(
        {"message": "API documentation is unavailable."},
        status_code=503,
        headers=_HEADERS.copy(),
    )
