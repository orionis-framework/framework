"""Serve bounded, opt-in local diagnostics without storing request data."""

import re
import secrets
from datetime import UTC, datetime
from hashlib import sha256
from html import escape
from time import monotonic
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from orionis.http.request import Request  # noqa: TC001
from orionis.http.responses import JSONResponse, Response

if TYPE_CHECKING:
    from orionis.inertia.http.visit import Visit

BASE = "/_inertia/devtools/entries"
"""Base path for local diagnostic summaries and individual entries."""
_ID = re.compile(r"[A-Za-z0-9_.:-]{1,256}")
"""Allowed syntax and maximum length for client correlation identifiers."""
_CAPACITY = 100
"""Maximum number of recent diagnostic records in a worker."""
_TTL = 300
"""Lifetime of each diagnostic record in seconds."""


def _local(request: Request) -> bool:
    """
    Require both a local connection and a local host for diagnostic access.

    Parameters
    ----------
    request : Request
        Incoming HTTP request being processed.

    Returns
    -------
    bool
        Whether both the peer address and the requested host are local.
    """
    return request.ip in {"::1", "127.0.0.1"} and urlsplit(
        request.baseUrl,
    ).hostname in {
        "127.0.0.1",
        "::1",
        "localhost",
    }


def _session(request: Request) -> bytes:
    """
    Use only a non-reversible session reference as the in-memory owner.

    Parameters
    ----------
    request : Request
        Incoming HTTP request being processed.

    Returns
    -------
    bytes
        A digest identifying the owner of entries in this worker.
    """
    return sha256((request.state.session.id or "").encode()).digest()


def _kind(visit: Visit) -> str:
    """
    Classify the request according to the DevTools protocol.

    Parameters
    ----------
    visit : Visit
        Current page visit and its request state.

    Returns
    -------
    str
        The request category displayed in the diagnostic timeline.
    """
    headers = visit.request.headers
    if "precognition" in headers:
        return "precognition"
    if not visit.inertia:
        return "initial" if visit.rendered else "http"
    for flag in ("deferred", "poll"):
        if headers.get(f"x-inertia-devtools-{flag}") == "1":
            return flag
    if "x-inertia-partial-component" in headers:
        return "partial"
    return "prefetch" if visit.prefetch else "navigate"


def _correlation(request: Request, field: str) -> str | None:
    """
    Keep bounded correlation identifiers independent from authorization.

    Parameters
    ----------
    request : Request
        Incoming HTTP request being processed.
    field : str
        DevTools correlation field to read from the request headers.

    Returns
    -------
    str or None
        A validated correlation value, or None when missing or invalid.
    """
    value = request.headers.get(f"x-inertia-devtools-{field}", "")
    return value if _ID.fullmatch(value) else None


class DevTools:
    """Retain a small, worker-local history for a short diagnostic session."""

    __slots__ = ("_entries",)
    """Storage reserved for the bounded in-memory history."""

    def __init__(self) -> None:
        """Start without a background task or persistent storage.

        Returns
        -------
        None
            The diagnostic history starts empty.
        """
        self._entries: dict[str, tuple[float, bytes, dict]] = {}
        """Expiry, session digest and sanitized metadata indexed by entry ID."""

    def begin(self, visit: Visit) -> None:
        """
        Emit discovery markup only for eligible local page requests.

        Parameters
        ----------
        visit : Visit
            Current page visit and its request state.

        Returns
        -------
        None
            Eligible visits receive a request identifier and discovery markup.
        """
        if visit.path.startswith(BASE) or not _local(visit.request):
            return
        key = secrets.token_urlsafe()
        visit.diagnostic = {"id": key, "start": monotonic()}
        prefix = urlsplit(visit.request.baseUrl).path.rstrip("/")
        attr = f' data-inertia-devtools-base-path="{escape(prefix)}"' if prefix else ""
        visit.head = (
            f'<script data-inertia-devtools-id{attr} type="application/json">'
            f'"{key}"</script>'
        )

    def _expire(self) -> None:
        """Drop expired entries in insertion order.

        Returns
        -------
        None
            Expired entries are removed from this worker's history.
        """
        while self._entries:
            key = next(iter(self._entries))
            if self._entries[key][0] > monotonic():
                break
            self._entries.pop(key)

    def record(self, visit: Visit, response: Response) -> None:
        """
        Record metadata only, omitting URL queries, payloads and credentials.

        Parameters
        ----------
        visit : Visit
            Current page visit and its request state.
        response : Response
            HTTP response produced for the current visit.

        Returns
        -------
        None
            Eligible responses receive correlation headers and a history entry.
        """
        info = visit.diagnostic
        request = visit.request
        if not info or not request.state.session.id:
            return
        key = info["id"]
        parent = _correlation(request, "parent") if not visit.prefetch else None
        response.setHeader("X-Inertia-Devtools-Id", key)
        response.setHeader("X-Inertia-Devtools-Parent-Out", parent or key)
        prefix = urlsplit(request.baseUrl).path.rstrip("/")
        if prefix:
            response.setHeader("X-Inertia-Devtools-Base-Path", prefix)
        now = datetime.now(UTC)
        meta = {
            "id": key,
            "method": request.method,
            "url": request.baseUrl.rstrip("/") + visit.route.path,
            "status": response.getStatusCode(),
            "requestType": _kind(visit),
            "component": info.get("component"),
            "timestamp": now.isoformat(),
            "utime": now.timestamp(),
            "tabUuid": _correlation(request, "tab"),
            "batchId": parent or key,
            "visitId": _correlation(request, "visit"),
            "serverTimingMs": (monotonic() - info["start"]) * 1000,
        }
        omitted = {"status": "omitted", "reason": "privacy"}
        entry = {
            "__meta": meta,
            "http": {
                "requestHeaders": {},
                "responseHeaders": {},
                "requestBody": omitted,
                "responseBody": omitted,
            },
            "props": info.get("props", {}),
            "route": {
                "uri": visit.route.path,
                "name": visit.route.name,
                "action": None,
            },
            "renderSource": None,
            "componentPath": None,
        }
        self._expire()
        if len(self._entries) >= _CAPACITY:
            self._entries.pop(next(iter(self._entries)))
        self._entries[key] = (monotonic() + _TTL, _session(request), entry)

    def lookup(self, request: Request, key: str | None = None) -> Response:
        """
        Require the original local session even when an ID is known.

        Parameters
        ----------
        request : Request
            Incoming HTTP request being processed.
        key : str or None, optional
            Entry identifier, or None to list recent summaries.

        Returns
        -------
        Response
            Session-scoped summaries, a single record or a 404 for denied access.
        """
        if not _local(request) or not request.state.session.id:
            return Response(status_code=404)
        self._expire()
        owner = _session(request)
        if key is not None:
            item = self._entries.get(key)
            if not item or item[1] != owner:
                return Response(status_code=404)
            return JSONResponse(content=item[2])
        return JSONResponse(
            content=[
                data["__meta"]
                for _, token, data in reversed(self._entries.values())
                if token == owner
            ],
        )


def entries(request: Request, tools: DevTools) -> Response:
    """
    Return diagnostic summaries for the calling developer.

    Parameters
    ----------
    request : Request
        Incoming HTTP request being processed.
    tools : DevTools
        Diagnostic store bound to the current page request.

    Returns
    -------
    Response
        Recent metadata for this local session or a 404 response.
    """
    return tools.lookup(request)


def entry(request: Request, entry_id: str, tools: DevTools) -> Response:
    """
    Return one diagnostic record for the calling developer.

    Parameters
    ----------
    request : Request
        Incoming HTTP request being processed.
    entry_id : str
        Identifier of the diagnostic record to retrieve.
    tools : DevTools
        Diagnostic store bound to the current page request.

    Returns
    -------
    Response
        The requested entry or a 404 if unavailable to this session.
    """
    return tools.lookup(request, entry_id)
