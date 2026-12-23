"""Validate plugin markers and probe the local development server."""

from __future__ import annotations

import json
import os
import time
from contextlib import closing
from http import HTTPStatus
from http.client import HTTPConnection, HTTPException
from typing import TYPE_CHECKING
from urllib.parse import urlsplit
from orionis.foundation.config.vite.validation import is_relative_path
from orionis.vite.assets.files import control_file
from orionis.vite.assets.manifest import relative_path, unique_fields

if TYPE_CHECKING:
    from pathlib import Path

_MAX_MARKER_BYTES = 64 * 1024
"""Limit startup and per-request reads of development metadata."""

_HOT_TTL = 20
"""Accept up to four missed five-second heartbeats."""

_LOOPBACK = frozenset(("localhost", "127.0.0.1", "::1"))
"""Allow local browser origins by default."""


def local_origin(origin: str) -> bool:
    """Check a browser origin against the loopback HTTP policy.

    Parameters
    ----------
    origin : str
        Exact HTTP or HTTPS origin including its port.

    Returns
    -------
    bool
        Whether the URL has no credentials, path or URL controls.
    """
    try:
        parts = urlsplit(origin)
        host = "[::1]" if parts.hostname == "::1" else parts.hostname
        return (
            parts.hostname in _LOOPBACK
            and parts.scheme in ("http", "https")
            and bool(parts.port)
            and origin == f"{parts.scheme}://{host}:{parts.port}"
        )
    except ValueError:
        return False


def read_marker(
    root: Path,
    marker: Path,
    *,
    origin: str | None = None,
) -> tuple[str, tuple[str, ...]] | None:
    """Read a fresh JSON development marker published by the Vite plugin.

    Parameters
    ----------
    root : pathlib.Path
        Trusted application directory.
    marker : pathlib.Path
        Private file published by the Vite plugin.
    origin : str or None, optional
        Explicitly trusted origin for a proxied Jinja development server.

    Returns
    -------
    tuple[str, tuple[str, ``...``]] or None
        Trusted base URL and entries, or None for absent or invalid metadata.
    """
    try:
        control_file(root, marker)
        with marker.open("rb") as stream:
            age = time.time() - os.fstat(stream.fileno()).st_mtime
            raw = stream.read(_MAX_MARKER_BYTES + 1)
        if len(raw) > _MAX_MARKER_BYTES or not 0 <= age <= _HOT_TTL:
            return None
        value = json.loads(raw, object_pairs_hook=unique_fields)
        if (
            not isinstance(value, dict)
            or type(value.get("schema")) is not int
            or value["schema"] != 1
            or not isinstance(value.get("instance"), str)
            or not value["instance"].strip()
            or not isinstance(value.get("entries"), list)
            or not value["entries"]
            or not isinstance(base := value.get("baseUrl"), str)
            or not base.endswith("/")
            or not base.isprintable()
        ):
            return None
        parts = urlsplit(base)
        site = f"{parts.scheme}://{parts.netloc}"
        if (
            (site != origin if origin is not None else not local_origin(site))
            or parts.query
            or parts.fragment
            or base != site + parts.path
            or (parts.path != "/" and not is_relative_path(parts.path[1:-1]))
            or any(c.isspace() for c in base)
        ):
            return None
        return base, tuple(dict.fromkeys(relative_path(k) for k in value["entries"]))
    except OSError, ValueError, RecursionError:
        return None


def loopback_port(origin: str) -> int | None:
    """Validate the exact HTTP origin used by the local Vite supervisor.

    Parameters
    ----------
    origin : str
        Candidate origin without a trailing slash.

    Returns
    -------
    int or None
        Canonical TCP port for IPv4 loopback or None for any other origin.
    """
    if not origin.startswith("http://127.0.0.1:") or not local_origin(origin):
        return None
    return int(origin.rpartition(":")[2])


def live_origin(base: str) -> str | None:
    """Check whether the local Vite client is ready for Inertia.

    Parameters
    ----------
    base : str
        Development URL from the Orionis plugin.

    Returns
    -------
    str or None
        Verified origin once Vite can serve its client as JavaScript.
    """
    if not base.endswith("/"):
        return None
    origin = base[:-1]
    port = loopback_port(origin)
    if port is None:
        return None
    try:
        # Probe only the fixed loopback endpoint. Never follow redirects or
        # use proxy settings, request credentials or a host read from disk.
        with closing(HTTPConnection("127.0.0.1", port, timeout=0.5)) as connection:
            connection.request("GET", "/@vite/client")
            with closing(connection.getresponse()) as response:
                if response.status == HTTPStatus.OK and (
                    response.headers.get_content_type()
                    in {"text/javascript", "application/javascript"}
                ):
                    return origin
    except HTTPException, OSError, ValueError:
        pass
    return None
