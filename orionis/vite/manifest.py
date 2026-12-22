"""Read bounded manifests and resolve ordered browser assets for Jinja and Inertia."""

from __future__ import annotations

import json
from dataclasses import dataclass
from itertools import chain
from pathlib import PurePosixPath
from typing import TYPE_CHECKING
from urllib.parse import quote
from markupsafe import Markup
from orionis.foundation.config.vite.validation import is_relative_path
from orionis.vite.files import inside_project

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path


class ViteError(ValueError):
    """Report an invalid asset path or an unusable Vite manifest."""


_MAX_MANIFEST_BYTES = 8 * 1024 * 1024
"""Maximum size in bytes of the Vite manifest read at startup."""

_STYLE_EXTENSIONS = {
    ".css",
    ".scss",
    ".sass",
    ".less",
    ".styl",
    ".stylus",
    ".pcss",
    ".postcss",
    ".sss",
}
"""Identify inputs that require a stylesheet link during development."""


def relative_path(value: object) -> str:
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
    if not isinstance(value, str) or not is_relative_path(value):
        msg = "Expected a relative POSIX asset path within the build."
        raise ViteError(msg)
    return value


def unique_fields(fields: list[tuple[str, object]]) -> dict[str, object]:
    """Require unique JSON keys in each manifest object.

    Parameters
    ----------
    fields : list[tuple[str, object]]
        Properties in their original order, including any duplicates.

    Returns
    -------
    dict[str, object]
        Unambiguous metadata for the entry or chunk.

    Raises
    ------
    ValueError
        If duplicate fields would silently replace a manifest value.
    """
    obj = dict(fields)
    if len(obj) != len(fields):
        msg = "Duplicate key in Vite JSON document."
        raise ViteError(msg)
    return obj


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
        raise ViteError(msg)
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
    path = inside_project(build, build / name)
    if any(part.startswith(".") for part in name.split("/")) or not path.is_file():
        msg = "Vite asset missing or outside the build directory."
        raise ViteError(msg)


def _is_stylesheet(entry: str) -> bool:
    """Recognize style entry points served by the development server.

    Parameters
    ----------
    entry : str
        Source file name from the development marker.

    Returns
    -------
    bool
        Whether the browser should load this entry as a stylesheet.
    """
    return PurePosixPath(entry).suffix.lower() in _STYLE_EXTENSIONS


def _chunk_outputs(chunk: dict) -> Iterator[str]:
    """Validate and enumerate a chunk's output paths.

    Parameters
    ----------
    chunk : dict
        Manifest entry containing a primary file and optional styles and assets.

    Yields
    ------
    str
        Safe release-relative file name.
    """
    css = _list(chunk, "css")
    if any(not path.lower().endswith(".css") for path in css):
        msg = "Vite stylesheets must be CSS files."
        raise ViteError(msg)
    for path in chain((chunk.get("file"),), css, _list(chunk, "assets")):
        yield relative_path(path)


def validate_outputs(build: Path | None, chunks: dict) -> frozenset[str]:
    """
    Verify each static and lazy output once without following redirects.

    Parameters
    ----------
    build : Path or None
        Browser files to verify locally, or None for a public disk or CDN.
    chunks : dict
        Manifest entries indexed by their Vite keys.

    Returns
    -------
    frozenset[str]
        Exact release-relative names of every verified output.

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
        seen.update(_chunk_outputs(chunk))
        for key in chain(_list(chunk, "imports"), _list(chunk, "dynamicImports")):
            if key not in chunks:
                msg = "Missing manifest chunk referenced by a Vite import."
                raise ViteError(msg)
    if build is not None:
        for name in seen:
            _validate_output(build, name)
    return frozenset(seen)


def read_manifest(path: Path) -> tuple[bytes, dict]:
    """Read one regular manifest, rejecting duplicate keys and excessive input.

    Parameters
    ----------
    path : pathlib.Path
        Manifest path validated against its application or public disk.

    Returns
    -------
    tuple[bytes, dict]
        Original release bytes and decoded chunk records.

    Raises
    ------
    FileNotFoundError
        If the manifest is missing or not a regular file.
    ViteError
        If the document is oversized or cannot be decoded.
    TypeError
        If the JSON root is not an object.
    """
    if not path.is_file(follow_symlinks=False):
        raise FileNotFoundError(path)
    with path.open("rb") as stream:
        raw = stream.read(_MAX_MANIFEST_BYTES + 1)
    if len(raw) > _MAX_MANIFEST_BYTES:
        msg = "Vite manifest exceeds its byte limit."
        raise ViteError(msg)
    try:
        chunks = json.loads(raw, object_pairs_hook=unique_fields)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        msg = "Invalid JSON in Vite manifest."
        raise ViteError(msg) from exc
    if not isinstance(chunks, dict):
        msg = "Vite manifest must be an object."
        raise TypeError(msg)
    return raw, chunks


def _static_chunks(
    chunks: dict, entries: tuple[str, ...],
) -> Iterator[tuple[dict, bool]]:
    """
    Traverse static imports in manifest order without following cycles.

    Parameters
    ----------
    chunks : dict
        Parsed manifest indexed by source keys.
    entries : tuple[str, ``...``]
        Selected entry points in rendering order.

    Yields
    ------
    tuple[dict, bool]
        Manifest chunk and whether the caller selected it explicitly.

    Raises
    ------
    ViteError
        If a static dependency is missing or malformed.
    """
    visited: set[str] = set()
    pending = [(key, True) for key in reversed(entries)]
    while pending:
        key, entry = pending.pop()
        if not entry and key in visited:
            continue
        chunk = chunks.get(key)
        if not isinstance(chunk, dict):
            message = f"Missing or invalid manifest chunk {key!r}."
            raise ViteError(message)
        # An earlier import can also be a requested script in its own right.
        yield chunk, entry
        if key not in visited:
            visited.add(key)
            imports = chunk.get("imports", ())
            pending.extend((dependency, False) for dependency in reversed(imports))


@dataclass(frozen=True, slots=True)
class Snapshot:
    """
    Keep a request's development marker or build manifest consistent.

    Attributes
    ----------
    base : str
        URL prefix for this set of assets.
    entries : tuple[str, ``...``]
        Available entry paths in discovery order.
    chunks : dict or None
        Manifest records or None when using a live server.
    version : str or None
        Manifest digest or None for live development.
    """

    base: str
    entries: tuple[str, ...]
    chunks: dict | None
    version: str | None

    def url(self, file: str) -> str:
        """
        Encode an asset path relative to this snapshot's base URL.

        Parameters
        ----------
        file : str
            Validated relative path.

        Returns
        -------
        str
            Browser URL with path separators preserved.
        """
        return self.base + quote(file, safe="/@-._~")

    def asset(self, source: str) -> str:
        """
        Resolve an asset by manifest key or unique source path.

        Parameters
        ----------
        source : str
            Validated relative source path.

        Returns
        -------
        str
            Asset URL for the current snapshot.

        Raises
        ------
        ViteError
            If the source is missing, ambiguous or mapped to an invalid file.
        """
        if self.chunks is None:
            return self.url(source)
        chunk = self.chunks.get(source)
        if isinstance(chunk, dict):
            return self.url(relative_path(chunk.get("file")))
        # Vite can use a separate manifest key for a source asset.
        files = {
            relative_path(asset.get("file"))
            for asset in self.chunks.values()
            if isinstance(asset, dict) and asset.get("src") == source
        }
        if len(files) == 1:
            return self.url(files.pop())
        if files:
            message = (
                f"Multiple manifest files have source {source!r}. "
                "Select an explicit manifest key."
            )
        else:
            message = (
                f"Unknown Vite asset {source!r}. "
                "Include the source in the build as an emitted asset."
            )
        raise ViteError(message)

    def selected(self, entries: tuple[str, ...]) -> tuple[str, ...]:
        """
        Validate requested entries and select the only default when available.

        Parameters
        ----------
        entries : tuple[str, ``...``]
            Requested entry paths, possibly empty.

        Returns
        -------
        tuple[str, ``...``]
            Unique entry paths in request order.

        Raises
        ------
        ViteError
            If the default is ambiguous or a requested entry is unknown.
        """
        if not entries:
            if len(self.entries) == 1:
                return self.entries
            message = (
                "Select an explicit Vite entry. "
                f"Available entries: {', '.join(self.entries) or '(none)'}"
            )
            raise ViteError(message)
        for entry in entries:
            if entry not in self.entries:
                message = (
                    f"Unknown Vite entry {entry!r}. "
                    f"Available entries: {', '.join(self.entries)}"
                )
                raise ViteError(message)
        return tuple(dict.fromkeys(entries))

    def tags(self, entries: tuple[str, ...], *, modules_only: bool = False) -> Markup:
        """
        Render tags for the selected entries and their static dependencies.

        Parameters
        ----------
        entries : tuple[str, ``...``]
            Entry paths in the requested rendering order.
        modules_only : bool, optional
            Require JavaScript entry chunks for native Inertia.

        Returns
        -------
        ``markupsafe.Markup``
            Deduplicated stylesheets, module preloads and scripts.
        """
        selected = self.selected(entries)
        # Keep each group in discovery order and load styles before scripts.
        styles: dict[str, None] = {}
        scripts: dict[str, None] = {}
        preloads: dict[str, None] = {}
        if self.chunks is None:
            scripts["@vite/client"] = None
            styles.update(dict.fromkeys(filter(_is_stylesheet, selected)))
            scripts.update(dict.fromkeys(e for e in selected if e not in styles))
        else:
            for chunk, entry in _static_chunks(self.chunks, selected):
                file = relative_path(chunk.get("file"))
                if not modules_only and file.lower().endswith(".css"):
                    styles[file] = None
                elif not file.lower().endswith((".js", ".mjs")):
                    message = "Expected a JavaScript module in the Vite build."
                    raise ViteError(message)
                else:
                    (scripts if entry else preloads)[file] = None
                styles.update(dict.fromkeys(chunk.get("css", ())))

        tags = [
            *(
                Markup('<link rel="stylesheet" href="{}">').format(self.url(path))
                for path in styles
            ),
            *(
                Markup('<link rel="modulepreload" href="{}">').format(self.url(path))
                for path in preloads
                if path not in scripts
            ),
            *(
                Markup('<script type="module" src="{}"></script>').format(
                    self.url(path),
                )
                for path in scripts
            ),
        ]
        return Markup("\n").join(tags)


def refresh_script(snapshot: Snapshot) -> Markup:
    """Build a safe React Refresh preamble for a validated development server.

    Parameters
    ----------
    snapshot : Snapshot
        Live browser asset URL and entries.

    Returns
    -------
    ``markupsafe.Markup``
        Trusted script with its module specifier encoded as a string.
    """
    # Encode a JavaScript string and prevent URL text from closing the script.
    runtime = json.dumps(snapshot.url("@react-refresh")).replace("<", "\\u003c")
    return Markup(  # noqa: S704 - the only variable is the escaped JSON string.
        '<script type="module">\n'
        f"import RefreshRuntime from {runtime};\n"
        "RefreshRuntime.injectIntoGlobalHook(window);\n"
        "window.$RefreshReg$ = () => {};\n"
        "window.$RefreshSig$ = () => (type) => type;\n"
        "window.__vite_plugin_react_preamble_installed__ = true;\n"
        "</script>",
    )
