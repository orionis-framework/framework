"""Resolve browser URLs and render Vite asset tags from a request snapshot."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cached_property
from pathlib import PurePosixPath
from typing import TYPE_CHECKING
from urllib.parse import quote
from markupsafe import Markup
from orionis.vite.assets.manifest import ViteError, relative_path

if TYPE_CHECKING:
    from collections.abc import Iterator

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


def _static_chunks(
    chunks: dict,
    entries: tuple[str, ...],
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


@dataclass(frozen=True)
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

    @cached_property
    def _sources(self) -> dict[str, str | None]:
        """Index source aliases only when a lookup misses the manifest key.

        Returns
        -------
        dict[str, str or None]
            Output per source, using None for ambiguous aliases.
        """
        sources: dict[str, str | None] = {}
        for asset in (self.chunks or {}).values():
            source = asset.get("src")
            if isinstance(source, str):
                file = asset["file"]
                if sources.setdefault(source, file) != file:
                    sources[source] = None
        return sources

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
        if source in self._sources:
            file = self._sources[source]
            if file is not None:
                return self.url(relative_path(file))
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
        selected = tuple(dict.fromkeys(entries))
        allowed = self.entries if len(selected) == 1 else set(self.entries)
        for entry in selected:
            if entry not in allowed:
                message = (
                    f"Unknown Vite entry {entry!r}. "
                    f"Available entries: {', '.join(self.entries)}"
                )
                raise ViteError(message)
        return selected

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
