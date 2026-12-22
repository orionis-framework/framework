"""Compose Inertia v3 documents without requiring a template engine."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from orionis.inertia.assets import Assets

_CLEAN_VISIT = (
    "<script>(()=>{const url=new URL(location.href);"
    "url.searchParams.delete('_orionis_visit');"
    "history.replaceState(history.state,'',url.href)})()</script>"
)
"""Inline script that removes transfer data from the current URL."""
_ROOT_ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}")
"""Allowed characters and length of the application mount ID."""


@dataclass(frozen=True, slots=True)
class RenderedPage:
    """Hold the trusted head and hydrated body of a private SSR response."""

    head: str
    """Trusted markup supplied for the document head."""
    body: str
    """Rendered application root and its serialized page data."""


def validate_root(root_id: str) -> None:
    """
    Require an unambiguous identifier shared with the frontend adapter.

    Parameters
    ----------
    root_id : str
        DOM identifier configured for both the renderer and browser.

    Returns
    -------
    None
        A valid identifier passes unchanged and requires no normalization.

    Raises
    ------
    ValueError
        If the identifier exceeds 64 characters or has an invalid format.
    """
    if not _ROOT_ID.fullmatch(root_id):
        msg = "Invalid Inertia root identifier."
        raise ValueError(msg)


def _script_data(payload: bytes) -> bytes:
    """
    Escape raw-text HTML metacharacters without changing the parsed JSON.

    Parameters
    ----------
    payload : bytes
        Page JSON produced by the strict serializer.

    Returns
    -------
    bytes
        UTF-8 JSON suitable for embedding in an HTML script element.
    """
    return (
        payload.replace(b"&", b"\\u0026")
        .replace(b"<", b"\\u003c")
        .replace(b">", b"\\u003e")
        .replace(b"\xe2\x80\xa8", b"\\u2028")
        .replace(b"\xe2\x80\xa9", b"\\u2029")
    )


def render_document(  # noqa: PLR0913
    payload: bytes,
    assets: Assets,
    *,
    root_id: str = "app",
    ssr: RenderedPage | None = None,
    head: str = "",
    clean_visit: bool = False,
    nonce: str | None = None,
) -> bytes:
    """
    Produce a single bootstrap script and application mount point.

    Parameters
    ----------
    payload : bytes
        Strictly encoded page JSON.
    assets : Assets
        Trusted markup from the release asset catalogue.
    root_id : str
        Mount ID configured in the frontend adapter.
    ssr : RenderedPage or None
        Validated server-rendered output, already containing the page script.
    head : str
        Internal trusted metadata only.
    clean_visit : bool
        Remove transfer correlation before executing application code.
    nonce : str or None
        Application-generated CSP nonce for this document.

    Returns
    -------
    bytes
        UTF-8 HTML ready for the HTTP adapter.
    """
    validate_root(root_id)
    nonce_attr = ""
    if nonce is not None:
        if not re.fullmatch(r"[a-zA-Z0-9+/_-]{1,256}={0,2}", nonce):
            msg = "Invalid Inertia document nonce."
            raise ValueError(msg)
        nonce_attr = f' nonce="{nonce}"'
    code = (_CLEAN_VISIT if clean_visit else "") + assets.tags
    if nonce:
        code = code.replace("<script", f"<script{nonce_attr}")
    prefix = (
        '<!doctype html><html><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"{code}{head}{ssr.head if ssr else ''}</head><body>"
    )
    if ssr is not None:
        body = ssr.body.encode()
    else:
        start = f'<script type="application/json" data-page="{root_id}"{nonce_attr}>'
        body = b"".join(
            (
                start.encode(),
                _script_data(payload),
                f'</script><div id="{root_id}"></div>'.encode(),
            ),
        )
    return b"".join((prefix.encode(), body, b"</body></html>"))
