"""Resolve native Vite template assets once per application request."""

import asyncio
import hashlib
import os
from markupsafe import Markup
from orionis.vite.assets.files import inside_project
from orionis.vite.assets.manifest import (
    ViteError,
    read_manifest,
    relative_path,
    validate_outputs,
)
from orionis.vite.assets.paths import VitePaths  # noqa: TC001 - container injection
from orionis.vite.assets.snapshot import Snapshot, refresh_script
from orionis.vite.contracts.vite import IVite
from orionis.vite.development.marker import local_origin, read_marker


def _load(paths: VitePaths) -> Snapshot:
    """
    Load the active development marker or the compiled manifest.

    Parameters
    ----------
    paths : VitePaths
        Application paths and permission to use the development server.

    Returns
    -------
    Snapshot
        Asset metadata for one request.

    Raises
    ------
    ViteError
        If the required manifest is missing or invalid.
    """
    if paths.development:
        managed = os.environ.get("ORIONIS_SERVE_VITE_ORIGIN")
        if managed and (
            not local_origin(managed) or paths.dev_origin not in (None, managed)
        ):
            message = "Invalid managed Vite origin."
            raise ViteError(message)
        hot = read_marker(
            paths.root,
            paths.hot_file,
            origin=managed or paths.dev_origin,
        )
        if hot:
            return Snapshot(*hot, None, None)
        if managed:
            message = "The Vite marker does not match the managed server."
            raise ViteError(message)
    # Recheck the disk itself if a deployment replaced it after application boot.
    public = inside_project(paths.root, paths.public_path)
    build = inside_project(public, public / paths.build_directory)
    manifest = inside_project(build, build / paths.manifest_filename)
    try:
        raw, chunks = read_manifest(manifest)
        validate_outputs(None, chunks)
    except OSError as exc:
        action = "Run the Vite production build."
        if paths.development:
            action = "Start the Vite dev server or build the assets."
        message = f"Missing Vite manifest at {manifest}. {action}"
        raise ViteError(message) from exc
    entries = tuple(
        relative_path(key)
        for key, chunk in chunks.items()
        if chunk.get("isEntry") is True
    )
    return Snapshot(
        f"{paths.public_url.rstrip('/')}/{paths.build_directory}/",
        entries,
        chunks,
        hashlib.sha256(raw).hexdigest(),
    )


class Vite(IVite):
    """Resolve browser assets lazily within a single request scope."""

    def __init__(self, paths: VitePaths) -> None:
        """
        Initialize a request-scoped asset resolver.

        Parameters
        ----------
        paths : VitePaths
            Application asset locations and development mode.

        Returns
        -------
        None
            Prepare the lock and an empty snapshot for the first lookup.
        """
        self._paths = paths
        """Locate this application's development and production assets."""
        self._snapshot: Snapshot | None = None
        """Cache the selected assets until the request ends."""
        self._lock = asyncio.Lock()
        """Serialize concurrent attempts to load the first snapshot."""

    async def _current(self) -> Snapshot:
        """
        Load the request snapshot once across concurrent lookups.

        Returns
        -------
        Snapshot
            Shared metadata loaded outside the event loop.
        """
        if self._snapshot is None:
            async with self._lock:
                if self._snapshot is None:
                    self._snapshot = await asyncio.to_thread(_load, self._paths)
        return self._snapshot

    async def tags(self, *entries: str | list[str]) -> Markup:
        """
        Render HTML for the selected Vite entries.

        Parameters
        ----------
        *entries : str or list[str]
            Pass path strings or one flat list. Omit entries to select the
            sole configured entry. Pass an empty list to skip asset lookup.

        Returns
        -------
        ``markupsafe.Markup``
            Template-safe asset tags in dependency order.

        Raises
        ------
        TypeError
            If the selection mixes lists and strings or contains nonstrings.
        ViteError
            If an entry or dependency cannot be resolved.
        """
        if len(entries) == 1 and isinstance(entries[0], list):
            paths = tuple(entries[0])
            if not paths:
                return Markup("")
        else:
            paths = entries

        selected = []
        for index, path in enumerate(paths):
            if not isinstance(path, str):
                message = (
                    "Pass Vite entries as individual path strings "
                    "or one flat list of strings. "
                    f"Entry {index + 1} is {type(path).__name__}."
                )
                raise TypeError(message)
            selected.append(relative_path(path))
        return (await self._current()).tags(tuple(selected))

    async def version(self) -> str | None:
        """
        Return the version of the active build.

        Returns
        -------
        str or None
            SHA-256 digest of the manifest or None for live development.
        """
        return (await self._current()).version

    async def asset(self, path: str) -> str:
        """
        Resolve the browser URL of a source asset.

        Parameters
        ----------
        path : str
            Relative source path or explicit manifest key.

        Returns
        -------
        str
            Source URL in development or fingerprinted URL from the build.

        Raises
        ------
        ViteError
            If the path is invalid or the manifest cannot identify one file.
        """
        source = relative_path(path)
        return (await self._current()).asset(source)

    async def reactRefresh(self) -> Markup:
        """
        Generate the React Refresh preamble to place before entry scripts.

        Returns
        -------
        ``markupsafe.Markup``
            Module script for a live development server or empty markup.
        """
        if not self._paths.development:
            return Markup("")
        snapshot = await self._current()
        if snapshot.chunks is not None:
            return Markup("")
        return refresh_script(snapshot)
