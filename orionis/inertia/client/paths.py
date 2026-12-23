"""Resolve client sources and the local Vite server at application startup."""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING

from orionis.vite.assets.files import inside_project
from orionis.vite.assets.manifest import relative_path
from orionis.vite.assets.paths import ApplicationVitePaths, local_development
from orionis.vite.development.marker import live_origin, loopback_port, read_marker

if TYPE_CHECKING:
    from orionis.foundation.contracts.application import IApplication


def client_directory(app: IApplication) -> Path:
    """Resolve the configured client directory inside the current project.

    Parameters
    ----------
    app : orionis.IApplication
        Application owning the client sources.

    Returns
    -------
    pathlib.Path
        Absolute client directory under the application root.

    Raises
    ------
    ValueError
        If the client path is absolute, redirected or escapes the project.
    """
    root = Path(app.path("root")).resolve()
    location = app.config("inertia.client_path")
    if location is not None and not isinstance(location, str):
        message = "Inertia client_path must be a relative directory name."
        raise ValueError(message)
    client = Path(location or ".")
    if client.anchor or ".." in client.parts:
        message = "Inertia client_path must stay inside the application."
        raise ValueError(message)
    return inside_project(root, root / client)


def client_build(app: IApplication) -> Path:
    """
    Resolve the Inertia build using the public disk reported to Vite.

    Parameters
    ----------
    app : IApplication
        Application that owns the public disk and client configuration.

    Returns
    -------
    pathlib.Path
        Absolute browser output directory within the application.

    Raises
    ------
    ValueError
        If the public disk overlaps private Inertia files or redirects writes.
    """
    paths = ApplicationVitePaths(app)
    public = paths.public_path
    client = client_directory(app)
    manifest = app.config("inertia.manifest")
    if manifest is not None and (paths.root / relative_path(manifest)).is_relative_to(
        public,
    ):
        message = "Keep the Inertia manifest outside the public disk."
        raise ValueError(message)
    private = (
        paths.root / "storage/inertia",
        paths.root / "storage/framework",
        client / "storage/inertia/ssr",
    )
    if client.is_relative_to(public) or any(
        public.is_relative_to(folder) or folder.is_relative_to(public)
        for folder in private
    ):
        message = "Keep the Inertia public disk separate from private storage."
        raise ValueError(message)
    return inside_project(public, public / paths.build_directory)


def client_entry(app: IApplication) -> str:
    """Resolve the browser entry used to match the current Vite marker.

    Parameters
    ----------
    app : orionis.IApplication
        Application that owns the active Inertia configuration.

    Returns
    -------
    str
        Configured entry or the default TypeScript entry.
    """
    value = app.config("inertia.entry")
    return value if isinstance(value, str) and value else "resources/js/app.ts"


def development_origin(app: IApplication) -> str | None:
    """Prefer an explicit origin or discover a live local Vite client.

    Parameters
    ----------
    app : orionis.IApplication
        Application providing the environment and private storage path.

    Returns
    -------
    str or None
        Configured origin or verified server in local debug mode. Ignore
        missing, redirected or stale markers.
    """
    if not local_development(app):
        return None
    origin = app.config("inertia.dev_origin")
    if isinstance(origin, str):
        return origin
    entry = client_entry(app)
    managed = os.environ.get("ORIONIS_SERVE_VITE_ORIGIN")
    marker = read_marker(
        Path(app.path("root")).resolve(),
        Path(app.path("storage_framework")) / "vite.hot",
    )
    # The supervisor has already probed the managed client. Pin its exact
    # loopback origin to the matching plugin entry for every worker generation.
    if managed:
        if loopback_port(managed) is None or marker != (managed + "/", (entry,)):
            message = "The Vite marker does not match the managed Inertia client."
            raise RuntimeError(message)
        return managed
    if marker is None or marker[1] != (entry,):
        return None
    return live_origin(marker[0])
