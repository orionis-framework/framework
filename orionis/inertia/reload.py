"""Coordinate the development server's client and Python reloads."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from watchfiles import Change, DefaultFilter, awatch
from orionis.inertia.development import (
    client_directory, client_entry, development_origin,
)
from orionis.inertia.frontend import client_sources, prepare_frontend
from orionis.vite.development import read_marker
from orionis.vite.files import inside_project

if TYPE_CHECKING:
    from orionis.foundation.contracts.application import IApplication


async def watch_client(
    app: IApplication,
    paths: tuple[Path, ...],
    changed: asyncio.Event,
) -> None:
    """Refresh the client before a worker restart and leave live edits to Vite.

    Parameters
    ----------
    app : orionis.IApplication
        Debug application with active page routes.
    paths : tuple[pathlib.Path, ``...``]
        Existing source paths selected for ordinary Python reloads.
    changed : asyncio.Event
        Notification consumed by the development server supervisor.

    Returns
    -------
    None
        Keep serving the previous build on compilation errors until the next edit.
    """
    client = client_directory(app)
    root = app.path("root").resolve()
    storage = inside_project(root, app.path("storage_framework"))
    marker = storage / "vite.hot"
    entry = client_entry(app)
    published = await asyncio.to_thread(read_marker, root, marker, legacy_entry=entry)
    sources = client_sources(client)
    parents = {client, client / "resources"}
    ignored = (
        storage, app.path("storage_logs"), root / "public/build",
        client / "storage/inertia", client / "node_modules",
    )
    regular = DefaultFilter(ignore_paths=ignored)
    targets = set(paths)
    targets.update(
        source for source in (*sources, storage)
        if source.exists() and not any(source.is_relative_to(p) for p in paths)
    )

    async for batch in awatch(*targets, watch_filter=None):
        files = {
            Path(name)
            for event, name in batch
            if Path(name) == marker or regular(event, name)
        }
        if marker in files:
            latest = await asyncio.to_thread(
                read_marker, root, marker, legacy_entry=entry,
            )
            # The plugin refreshes the timestamp every five seconds.
            if latest is not None and latest == published:
                files.remove(marker)
            published = latest
        if not files:
            continue
        hot = marker in files
        # A Vite config, source tree or environment file can appear after
        # startup. Count removed inputs for this batch before forgetting them.
        inputs = sources
        if any(
            event != Change.modified and Path(name).parent in parents
            for event, name in batch
        ):
            sources = client_sources(client)
            inputs += sources
        edits = {p for p in files if any(p.is_relative_to(s) for s in inputs)}
        if hot or edits:
            if (
                not hot
                and root / ".env" not in files
                and edits == files
                and await asyncio.to_thread(development_origin, app)
            ):
                continue
            try:
                await asyncio.to_thread(prepare_frontend, app)
            except (OSError, TypeError, ValueError, RuntimeError) as error:
                sys.stderr.write(f"Inertia reload failed: {error}\n")
                continue
        changed.set()
