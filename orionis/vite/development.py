"""Read Vite development markers without sending requests to untrusted hosts."""

from __future__ import annotations

import json
import os
import re
import time
from typing import TYPE_CHECKING
from urllib.parse import urlsplit
from orionis.vite.files import control_file
from orionis.vite.manifest import relative_path, unique_fields

if TYPE_CHECKING:
    from collections.abc import Callable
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
    root: Path, marker: Path, *, origin: str | None = None,
    legacy_entry: str | None = None,
    legacy_probe: Callable[[str], str | None] | None = None,
) -> tuple[str, tuple[str, ...]] | None:
    """Read a fresh plugin marker or a legacy Inertia loopback address.

    Parameters
    ----------
    root : pathlib.Path
        Trusted application directory.
    marker : pathlib.Path
        Private file published by the Vite plugin.
    origin : str or None, optional
        Explicitly trusted origin for a proxied Jinja development server.
    legacy_entry : str or None, optional
        Inertia entry for the old text format, which needs a separate live probe.
    legacy_probe : callable or None, optional
        Check ownership of text markers at startup. JSON markers use a heartbeat.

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
        if legacy_entry and re.fullmatch(
            # Legacy markers only accept IPv4 loopback before the live probe.
            rb"http://127\.0\.0\.1:[1-9]\d{0,4}\r?\n?", raw,  # NOSONAR
        ):
            base = raw.rstrip().decode("ascii") + "/"
            active = legacy_probe is None or legacy_probe(base) is not None
            return (base, (legacy_entry,)) if active else None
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
            or "\\" in base
        ):
            return None
        parts = urlsplit(base)
        site = f"{parts.scheme}://{parts.netloc}"
        if (
            (site != origin if origin is not None else not local_origin(site))
            or parts.query or parts.fragment
            or base != site + parts.path
            or any(c.isspace() or c < " " for c in base)
        ):
            return None
        return base, tuple(dict.fromkeys(relative_path(k) for k in value["entries"]))
    except (OSError, ValueError, RecursionError):
        return None
