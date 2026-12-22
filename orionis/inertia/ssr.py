"""Render an authorized page via a fixed private Inertia v3 service."""

from __future__ import annotations

import asyncio
import logging
from contextlib import suppress
from html.parser import HTMLParser
from ipaddress import ip_address, ip_network
from typing import TYPE_CHECKING
from urllib.parse import urlsplit
import msgspec

from orionis.http.client.exceptions import HttpClientException, HttpRequestException
from orionis.http.client.urls import origin as canonical_origin
from orionis.inertia.document import RenderedPage, validate_root

if TYPE_CHECKING:
    from orionis.http.client import IHttpManager

_LOG = logging.getLogger(__name__)
"""Logger for bounded renderer failure categories."""
_PRIVATE = tuple(
    ip_network(block)
    for block in (
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "fc00::/7",
    )
)
"""Private networks eligible for a configured HTTPS renderer."""
_MAX_HTML_BYTES = 2 * 1024 * 1024
"""Maximum renderer response size in bytes, including JSON framing."""
_MAX_INPUT_BYTES = 1024 * 1024
"""Maximum byte count accepted for an authorized page payload."""
_RENDER_BUDGET = 0.8
"""Time budget in seconds for a single render attempt."""


class RenderError(RuntimeError):
    """Signal that a required SSR renderer could not produce the page."""


def _private_origin(url: str) -> str:
    """Reject ambiguous URLs, public destinations and insecure remote origins.

    Parameters
    ----------
    url : str
        Configured renderer origin without a path or query.

    Returns
    -------
    str
        Canonical loopback or private HTTPS origin.
    """
    origin = canonical_origin(url)
    if origin != url:
        msg = "Inertia SSR requires a canonical HTTP origin without path or query."
        raise ValueError(msg)
    parts = urlsplit(origin)
    if parts.hostname == "localhost":
        return origin
    address = ip_address(parts.hostname)
    if address.is_loopback:
        return origin
    if parts.scheme == "https" and any(address in block for block in _PRIVATE):
        return origin
    msg = "Inertia SSR must use loopback or a private IP with TLS."
    raise ValueError(msg)


class _SSRResponse(msgspec.Struct):
    """Read only the head and body of the official renderer response."""

    head: list[str]
    """Trusted fragments to insert into the document head."""
    body: str
    """Hydrated markup containing the bootstrap script and mount."""


class _Mounts(HTMLParser):
    """Count actual mount elements and scripts, ignoring comments and text."""

    def __init__(self, root_id: str) -> None:
        """Inspect one SSR document without sharing state across visits.

        Parameters
        ----------
        root_id : str
            Mount identifier shared by the server and client.

        Returns
        -------
        None
            Initialize the counters for this document.
        """
        super().__init__(convert_charrefs=False)
        self.root_id = root_id
        """Expected client mount identifier."""
        self.mounts = 0
        """Number of elements using the expected mount identifier."""
        self.scripts = 0
        """Number of bootstrap scripts with a page data attribute."""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Match decoded attributes independently of quoting, order and casing.

        Parameters
        ----------
        tag : str
            Normalized element name.
        attrs : list[tuple[str, str | None]]
            Attribute names and their decoded values.

        Returns
        -------
        None
            Update the mount and script counters for the parsed element.
        """
        for name, value in attrs:
            if name == "id" and value == self.root_id:
                self.mounts += 1
            if tag == "script" and name == "data-page":
                self.scripts += 1


def _same_json(actual: object, expected: object) -> bool:
    """Match JSON types recursively, treating integers and floats as JS numbers.

    Parameters
    ----------
    actual : object
        State decoded from the renderer response.
    expected : object
        State authorized for the browser.

    Returns
    -------
    bool
        Whether both JSON trees have matching types and values.
    """
    if type(expected) in (int, float):
        return type(actual) in (int, float) and actual == expected
    if type(actual) is not type(expected):
        return False
    if isinstance(actual, dict) and isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(
            _same_json(actual[key], value) for key, value in expected.items()
        )
    if isinstance(actual, list) and isinstance(expected, list):
        return len(actual) == len(expected) and all(
            _same_json(a, b) for a, b in zip(actual, expected, strict=True)
        )
    return actual == expected


def _verify(response: bytes, root_id: str, payload: bytes) -> RenderedPage:
    """Check the official v3 bootstrap and its identity before hydration.

    Parameters
    ----------
    response : bytes
        Complete JSON reply from the approved renderer.
    root_id : str
        Expected mount and data script identifier.
    payload : bytes
        Authorized page bytes sent to the renderer.

    Returns
    -------
    RenderedPage
        Verified head and body for a single hydration root.
    """
    output = msgspec.json.decode(response, type=_SSRResponse)
    script = f'<script data-page="{root_id}" type="application/json">'
    root = f'<div data-server-rendered="true" id="{root_id}">'
    data, closing, html = output.body.partition("</script>")
    bootstrap = data[len(script) :]
    if (
        not closing
        or not data.startswith(script)
        or not html.startswith(root)
        or not html.endswith("</div>")
        or "<" in bootstrap
    ):
        msg = "Invalid Inertia SSR root."
        raise ValueError(msg)
    head = "".join(output.head)
    parser = _Mounts(root_id)
    parser.feed(head)
    parser.feed(output.body)
    parser.close()
    if parser.mounts != 1 or parser.scripts != 1:
        msg = "Ambiguous Inertia SSR root or data script."
        raise ValueError(msg)
    hydrated = msgspec.json.decode(bootstrap)
    # Only a trusted, application-owned bundle may produce HTML. Reject stale
    # state even if the renderer successfully returned an HTTP response.
    if not _same_json(hydrated, msgspec.json.decode(payload)):
        msg = "SSR state differs from the authorized page."
        raise ValueError(msg)
    return RenderedPage(head=head, body=output.body)


class Renderer:
    """Use the existing application HTTP pool with bounded, non-queued admission."""

    __slots__ = ("_client", "_path", "_required", "_slots")
    """Bound HTTP settings, failure policy and capacity limiter."""

    def __init__(
        self,
        origin: str,
        *,
        http: IHttpManager,
        dev_origin: str | None = None,
        required: bool = False,
    ) -> None:
        """
        Bind the renderer to one authorized endpoint and application lifetime.

        Parameters
        ----------
        origin : str
            Private canonical origin, also listed in the HTTP client allowlist.
        http : IHttpManager
            Application manager whose transport owns connections and cancellation.
        dev_origin : str or None
            Trusted Vite development origin when enabled.
        required : bool
            Raise RenderError instead of falling back to a client-only document.

        Returns
        -------
        None
            Prepare a single renderer with bounded concurrency.
        """
        destination = _private_origin(origin)
        self._path = "/__inertia_ssr" if destination == dev_origin else "/render"
        """Render endpoint for the active Vite or standalone service."""
        self._required = required
        """Whether unavailable rendering must fail the document request."""
        self._slots = asyncio.Semaphore(8)
        """Available slots for simultaneous requests to this service."""
        client = (
            http.baseUrl(destination)
            .acceptJson()
            .withHeaders({"Content-Type": "application/json"})
            .maxResponseBytes(_MAX_HTML_BYTES)
        )
        # The base chain already has the application's configured ceilings.
        # A stricter existing ceiling must remain in force.
        with suppress(HttpRequestException):
            client = client.connectTimeout(0.1)
        with suppress(HttpRequestException):
            client = client.deadline(_RENDER_BUDGET)
        self._client = client
        """Configured HTTP chain restricted to the approved renderer."""

    def _unavailable(self, reason: str) -> None:
        """Report a bounded reason code without URLs, page data or credentials.

        Parameters
        ----------
        reason : str
            Bounded failure category without request or page data.

        Returns
        -------
        None
            Allow client rendering when server rendering is optional.
        """
        _LOG.warning("Inertia SSR unavailable (%s)", reason)
        if self._required:
            msg = "Required Inertia renderer unavailable."
            raise RenderError(msg) from None

    async def render(
        self,
        payload: bytes,
        *,
        root_id: str = "app",
    ) -> RenderedPage | None:
        """
        Make at most one render request with no request cookies or credentials.

        Parameters
        ----------
        payload : bytes
            Complete JSON page already authorized and encoded for the browser.
        root_id : str
            Configured client mount identifier.

        Returns
        -------
        RenderedPage or None
            Validated hydration markup, or None for a client-rendered fallback.

        Raises
        ------
        RenderError
            If a required renderer fails or has no capacity.
        """
        validate_root(root_id)
        if len(payload) > _MAX_INPUT_BYTES:
            return self._unavailable("input_limit")
        if self._slots.locked():
            return self._unavailable("capacity")
        async with self._slots:
            try:
                async with asyncio.timeout(_RENDER_BUDGET):
                    response = await self._client.post(self._path, content=payload)
                    if not response.ok():
                        return self._unavailable("status")
                    return _verify(response.body(), root_id, payload)
            except (
                HttpClientException,
                TimeoutError,
                ValueError,
                RecursionError,
            ) as exc:
                return self._unavailable(type(exc).__name__)
