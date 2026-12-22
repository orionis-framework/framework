"""Compile an immutable Vite asset catalogue during HTTP startup."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from hashlib import sha256
from typing import TYPE_CHECKING
from urllib.parse import quote, urlsplit

if TYPE_CHECKING:
    from pathlib import Path

_MAX_MANIFEST_BYTES = 8 * 1024 * 1024
"""Maximum size in bytes of the Vite manifest read at startup."""
_DEVELOPMENT_HOSTS = frozenset(("localhost", "127.0.0.1", "::1"))
"""Loopback host names allowed for a local development server."""
_INVALID_PATH = re.compile(r"[\x00-\x1f\x7f\\:%?#]")
"""Control characters and URL delimiters forbidden in asset paths."""


@dataclass(frozen=True, slots=True)
class Assets:
    """Hold the release ID and trusted head markup for one HTTP application."""

    version: str
    """Release identifier compared with the version supplied on visits."""
    tags: str
    """Trusted script, stylesheet and module preload markup."""


def _safe_path(value: object) -> str:
    """
    Require an unambiguous relative Vite path without URL controls.

    Parameters
    ----------
    value : object
        Candidate path relative to the application or build directory.

    Returns
    -------
    str
        The original path after validation of every segment.

    Raises
    ------
    ValueError
        If the path is ambiguous, absolute or contains URL controls.
    """
    if (
        not isinstance(value, str)
        or _INVALID_PATH.search(value)
        or any(
            part in ("", ".", "..") or part.endswith((" ", "."))
            for part in value.split("/")
        )
    ):
        msg = "Inertia requires a relative asset path inside the release."
        raise ValueError(msg)
    return value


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
    parts = urlsplit(origin)
    host = "[::1]" if parts.hostname == "::1" else parts.hostname
    if (
        not debug
        or parts.hostname not in _DEVELOPMENT_HOSTS
        or parts.scheme not in ("http", "https")
        or not parts.port
        or origin != f"{parts.scheme}://{host}:{parts.port}"
        or parts.username is not None
    ):
        msg = "Inertia dev_origin requires debug, loopback host and explicit port."
        raise ValueError(msg)
    preamble = ""
    if entry.endswith((".tsx", ".jsx")):
        preamble = (
            '<script type="module">'
            f'import RefreshRuntime from "{origin}/@react-refresh";'
            "RefreshRuntime.injectIntoGlobalHook(window);"
            "window.$RefreshReg$=()=>{};"
            "window.$RefreshSig$=()=>type=>type;"
            "window.__vite_plugin_react_preamble_installed__=true;"
            "</script>"
        )
    return (
        f'{preamble}<script type="module" src="{origin}/@vite/client"></script>'
        f'<script type="module" src="{origin}/{quote(entry)}"></script>'
    )


def _list(chunk: dict, key: str) -> list[str]:
    """
    Reject malformed manifest edges and lists of output files.

    Parameters
    ----------
    chunk : dict
        Manifest entry describing one output chunk.
    key : str
        Name of the field containing files or import references.

    Returns
    -------
    list[str]
        The field's strings in manifest order, or an empty list when the
        field is absent.
    """
    values = chunk.get(key, [])
    if not isinstance(values, list) or not all(isinstance(v, str) for v in values):
        msg = "Invalid Vite chunk metadata."
        raise ValueError(msg)
    return values


def _validate_output(build: Path, name: str) -> None:
    """Check that a public asset resolves to a file within the build directory.

    Parameters
    ----------
    build : Path
        Resolved root of the deployed frontend.
    name : str
        Safe relative path from the Vite manifest.

    Returns
    -------
    None
        Validation leaves the manifest and asset unchanged.

    Raises
    ------
    ValueError
        If the asset is hidden, missing or resolves outside the build.
    """
    actual = (build / name).resolve()
    if (
        not actual.is_relative_to(build)
        or any(part.startswith(".") for part in name.split("/"))
        or not actual.is_file()
    ):
        msg = "Vite asset missing or outside the build directory."
        raise ValueError(msg)


def _validate_outputs(build: Path, chunks: dict) -> None:
    """
    Verify static and lazy chunks once, including resolved symlink targets.

    Parameters
    ----------
    build : Path
        Resolved directory containing the deployed frontend assets.
    chunks : dict
        Manifest entries indexed by their Vite keys.

    Returns
    -------
    None
        Successful validation leaves the manifest and files unchanged.

    Raises
    ------
    TypeError
        If a manifest entry is not an object.
    ValueError
        If an output is missing or unsafe, or an import cannot be
        resolved.
    """
    seen: set[str] = set()
    for chunk in chunks.values():
        if not isinstance(chunk, dict):
            msg = "Invalid Vite manifest chunk."
            raise TypeError(msg)
        for path in (
            chunk.get("file"),
            *_list(chunk, "css"),
            *_list(chunk, "assets"),
        ):
            name = _safe_path(path)
            if name not in seen:
                _validate_output(build, name)
                seen.add(name)
        for key in (*_list(chunk, "imports"), *_list(chunk, "dynamicImports")):
            if key not in chunks:
                msg = "Vite manifest refers to a missing chunk."
                raise ValueError(msg)


def _production(chunks: dict, entry: str) -> str:
    """
    Walk static edges in Vite order, emitting shared styles and modules once.

    Parameters
    ----------
    chunks : dict
        Validated manifest entries indexed by Vite key.
    entry : str
        Manifest key for the active frontend entry.

    Returns
    -------
    str
        Stylesheet links, the entry script and module preloads for its
        static imports.
    """
    ordered: dict[str, None] = {}
    styles: dict[str, None] = {}
    visited: set[str] = set()
    pending = [entry]
    while pending:
        key = pending.pop()
        if key in visited:
            continue
        visited.add(key)
        chunk = chunks[key]
        ordered[chunk["file"]] = None
        for path in chunk.get("css", ()):
            styles[path] = None
        pending.extend(reversed(chunk.get("imports", ())))
    script = chunks[entry]["file"]
    del ordered[script]
    tags = [f'<link rel="stylesheet" href="/build/{quote(path)}">' for path in styles]
    tags.append(f'<script type="module" src="/build/{quote(script)}"></script>')
    tags.extend(
        f'<link rel="modulepreload" href="/build/{quote(path)}">' for path in ordered
    )
    return "".join(tags)


def load_assets(  # noqa: PLR0913
    root: Path,
    *,
    entry: str = "resources/js/app.ts",
    manifest: str = "public/build/.vite/manifest.json",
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
        Release-relative Vite manifest.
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
    _safe_path(entry)
    if version is not None and not re.fullmatch(r"[!-~]{1,256}", version):
        msg = "Inertia version must be a nonempty ASCII release identifier."
        raise ValueError(msg)
    if dev_origin is not None:
        return Assets(version or "", _development(entry, dev_origin, debug=debug))

    root = root.resolve()
    path = (root / _safe_path(manifest)).resolve()
    build = (root / "public" / "build").resolve()
    if not path.is_relative_to(root) or not build.is_relative_to(root):
        msg = "The Vite release must be inside the application directory."
        raise ValueError(msg)
    try:
        with path.open("rb") as stream:
            raw = stream.read(_MAX_MANIFEST_BYTES + 1)
        if len(raw) > _MAX_MANIFEST_BYTES:
            msg = "Vite manifest exceeds its byte limit."
            raise ValueError(msg)
        chunks = json.loads(raw)
    except (OSError, UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        msg = "Cannot load Inertia manifest. Run the Vite production build."
        raise ValueError(msg) from exc
    if not isinstance(chunks, dict):
        msg = "Vite manifest must be an object."
        raise TypeError(msg)
    _validate_outputs(build, chunks)
    if chunks.get(entry, {}).get("isEntry") is not True:
        msg = "Inertia entry missing. Check INERTIA_ENTRY and run the Vite build."
        raise ValueError(msg)
    identity = version or sha256(raw + b"\0" + entry.encode()).hexdigest()
    return Assets(identity, _production(chunks, entry))
