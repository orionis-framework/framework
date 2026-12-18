"""Serve a read-only OpenAPI reference from the running worker's route table."""

from __future__ import annotations
import asyncio
import json
from base64 import b64encode
from dataclasses import dataclass
from functools import cache
from hashlib import sha256
from html import escape
from pathlib import Path
from typing import TYPE_CHECKING
from orionis.http.openapi.builder import build_document
from orionis.http.responses import HTMLResponse, JSONResponse, Response

if TYPE_CHECKING:
    from orionis.foundation.contracts.application import IApplication


_HEADERS = {
    "cache-control": "private, no-store",
    "vary": "Accept",
    "x-content-type-options": "nosniff",
    "x-robots-tag": "noindex, nofollow",
    "referrer-policy": "no-referrer",
    "content-security-policy": "default-src 'none'; base-uri 'none'; "
    "frame-ancestors 'none'; form-action 'none'",
}
"""Prevent browser and intermediary caches from retaining the contract."""


@cache
def _template() -> tuple[str, str]:
    """Permit only the exact packaged script and stylesheet, independent of user data.

    Returns
    -------
    tuple
        The application-independent HTML and its content security policy.
    """
    page = Path(__file__).with_name("reference.html").read_text(encoding="utf-8")
    policy = _HEADERS["content-security-policy"] + "; img-src 'self'; font-src 'self'"
    for tag in ("style", "script"):
        block = page.split(f"<{tag}>", 1)[1].split(f"</{tag}>", 1)[0]
        digest = b64encode(sha256(block.encode()).digest()).decode("ascii")
        local = "'self' " if tag == "style" else ""
        policy += f"; {tag}-src {local}'sha256-{digest}'"
    return page, policy


@dataclass(frozen=True, slots=True)
class _Reference:
    """Keep only immutable, publishable bytes and the static browser policy."""

    document: bytes
    """Canonical OpenAPI document."""
    page: bytes
    """Read-only view using the application's favicon and default styles."""
    policy: str
    """Content security policy for the HTML representation."""


def _generate(
    app: IApplication, table: dict, audience: str, title: str, language: str,
) -> _Reference | None:
    """Prepare both representations without reading files from application storage.

    Returns
    -------
    _Reference or None
        Safe response bodies, or no document if any publication check fails.
    """
    result = build_document(
        table, app=app, audience=audience, title=title, allow_empty=True,
    )
    if result.has_errors:
        return None
    data = json.dumps(
        result.document, ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2,
    ) + "\n"
    template, policy = _template()
    # Insert the payload last. Escape every '<' in the inert JSON block so
    # neither an example nor a description can close its script element.
    prefix, suffix = template.split("{{document}}")
    prefix = (
        prefix.replace("{{lang}}", language)
        .replace("{{audience}}", audience)
        .replace("{{title}}", escape(title))
    )
    html = prefix + data.replace("<", r"\u003c") + suffix
    return _Reference(data.encode(), html.encode(), policy)


class RouteReference:
    """Build once on demand for an application, away from the event loop."""

    def __init__(self, app: IApplication, table: dict) -> None:
        """Retain the active worker's inventory without resolving any action.

        Returns
        -------
        None
            Initialize a worker-local lazy cache.
        """
        self._app = app
        """Application that owns this service."""
        self._table = table
        """Already loaded HTTP routes."""
        self._lock = asyncio.Lock()
        """Serialize simultaneous cold requests."""
        self._key: tuple[str, str, str] | None = None
        """Effective audience, application title and language."""
        self._value: _Reference | None = None
        """Cached result. A rejected build remains unavailable until reloaded."""

    async def _load(self) -> _Reference | None:
        """Select visibility from effective server settings alone.

        Returns
        -------
        _Reference or None
            The representation for this configuration or a blocked result.
        """
        config = self._app.config
        development = config("app.env") == "development" and config("app.debug") is True
        audience = "internal" if development else "public"
        title = (config("app.name") or "").strip() or "API"
        language = "es" if str(config("app.locale")).lower().startswith("es") else "en"
        key = audience, title, language
        async with self._lock:
            if self._key != key:
                try:
                    value = await asyncio.to_thread(
                        _generate, self._app, self._table, *key,
                    )
                except Exception:  # noqa: BLE001 - redact application import errors
                    value = None
                self._value, self._key = value, key
            return self._value

    async def response(self, *, wants_json: bool) -> Response:
        """Serve a fresh response without exposing diagnostics or application settings.

        Returns
        -------
        orionis.http.Response
            HTML or JSON on success, or a generic 503 for an invalid contract.
        """
        reference = await self._load()
        if reference is None:
            message = "API documentation is unavailable."
            if wants_json:
                return JSONResponse(
                    {"message": message}, status_code=503, headers=_HEADERS,
                )
            return HTMLResponse(message, status_code=503, headers=_HEADERS)
        if wants_json:
            return Response(
                content=reference.document,
                headers={**_HEADERS, "content-type": "application/json; charset=utf-8"},
            )
        return HTMLResponse(
            reference.page,
            headers={**_HEADERS, "content-security-policy": reference.policy},
        )
