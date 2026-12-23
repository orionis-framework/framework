"""Compile immutable Inertia assets from the shared Vite manifest."""

from __future__ import annotations

import re
from dataclasses import dataclass
from hashlib import sha256
from typing import TYPE_CHECKING
from orionis.foundation.config.inertia import CLIENT_MANIFEST
from orionis.vite.assets.files import inside_project
from orionis.vite.assets.manifest import (
    read_manifest,
    relative_path,
    validate_outputs,
)
from orionis.vite.assets.snapshot import Snapshot, refresh_script
from orionis.vite.development.marker import local_origin

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class Assets:
    """Hold the release ID and trusted head markup for one HTTP application."""

    version: str
    """Release identifier compared with the version supplied on visits."""
    tags: str
    """Trusted script, stylesheet and module preload markup."""
    files: frozenset[str] = frozenset()
    """Index the verified build outputs, including lazy chunks and their assets."""
    build: Path | None = None
    """Keep the verified output directory with its immutable catalogue."""


def _development(entry: str, origin: str, *, debug: bool) -> str:
    """
    Render development scripts only for an explicit local Vite origin.

    Parameters
    ----------
    entry : str
        Validated path of the frontend entry.
    origin : str
        Exact development server origin including the port.
    debug : bool
        Whether the application allows development scripts.

    Returns
    -------
    str
        Vite client and entry scripts, with the React Refresh preamble for
        JSX and TSX entries.
    """
    if not debug or not local_origin(origin):
        msg = "Inertia dev_origin requires debug, loopback host and explicit port."
        raise ValueError(msg)
    snapshot = Snapshot(f"{origin}/", (entry,), None, None)
    preamble = refresh_script(snapshot) if entry.endswith((".tsx", ".jsx")) else ""
    return f"{preamble}{snapshot.tags((entry,), modules_only=True)}"


def load_assets(  # noqa: PLR0913
    root: Path,
    *,
    entry: str = "resources/js/app.ts",
    manifest: str = CLIENT_MANIFEST,
    build: Path | None = None,
    dev_origin: str | None = None,
    debug: bool = False,
    version: str | None = None,
) -> Assets:
    """
    Resolve a Vite entry once for a page-enabled application.

    Parameters
    ----------
    root : Path
        Application root.
    entry : str
        Exact client entry key.
    manifest : str
        Private Vite manifest relative to the application root.
    build : pathlib.Path or None
        Directory containing browser assets on the public disk.
    dev_origin : str or None
        Local development origin, explicitly enabled by the application.
    debug : bool
        Whether local debug assets are permitted.
    version : str or None
        Optional immutable release label.

    Returns
    -------
    Assets
        HTML tags and version common to the entire application.

    Raises
    ------
    ValueError
        If the development profile or production release is invalid.
    """
    relative_path(entry)
    if version is not None and not re.fullmatch(r"[!-~]{1,256}", version):
        msg = "Inertia version must be a nonempty ASCII release identifier."
        raise ValueError(msg)
    if dev_origin is not None:
        return Assets(version or "", _development(entry, dev_origin, debug=debug))

    root = root.resolve()
    path = inside_project(root, root / relative_path(manifest))
    build = inside_project(root, build or root / "storage/app/public/build")
    if path.is_relative_to(build) or path.is_relative_to(root / "storage/app/public"):
        msg = "Keep the Inertia manifest outside the public disk."
        raise ValueError(msg)
    failure = "Cannot load Inertia manifest. Run the Vite production build."
    try:
        raw, chunks = read_manifest(path)
    except OSError as exc:
        raise ValueError(failure) from exc
    files = validate_outputs(build, chunks)
    if chunks.get(entry, {}).get("isEntry") is not True:
        msg = "Inertia entry missing. Check INERTIA_ENTRY and run the Vite build."
        raise ValueError(msg)
    identity = version or sha256(raw + b"\0" + entry.encode()).hexdigest()
    snapshot = Snapshot("/build/", (entry,), chunks, identity)
    tags = snapshot.tags((entry,), modules_only=True)
    return Assets(identity, str(tags), files, build)
