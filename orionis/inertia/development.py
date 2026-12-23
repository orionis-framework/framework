"""Resolve client sources and the local Vite server at application startup."""

from __future__ import annotations

import os
from contextlib import closing
from http import HTTPStatus
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from typing import TYPE_CHECKING

from orionis.vite.development import local_origin, read_marker
from orionis.vite.files import inside_project
from orionis.vite.paths import ApplicationVitePaths

if TYPE_CHECKING:
    from orionis.foundation.contracts.application import IApplication


def _loopback_port(origin: str) -> int | None:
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
    public = inside_project(paths.root, paths.public_path)
    client = client_directory(app)
    manifest = app.config("inertia.manifest")
    if manifest and (paths.root / manifest).is_relative_to(public):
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


def local_development(app: IApplication) -> bool:
    """Check whether the application permits local Vite integration.

    Parameters
    ----------
    app : orionis.IApplication
        Current application.

    Returns
    -------
    bool
        True only in local development with debugging enabled.
    """
    return (
        app.config("app.env") == "development"
        and app.isDebug()
        and not app.isProduction()
    )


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
    try:
        marker = read_marker(
            Path(app.path("root")).resolve(),
            Path(app.path("storage_framework")) / "vite.hot",
            legacy_entry=None if managed else entry,
        )
    except OSError, ValueError:
        marker = None
    # The supervisor has already probed the managed client. Pin its exact
    # loopback origin to the matching plugin entry for every worker generation.
    if managed:
        if _loopback_port(managed) is None or marker != (managed + "/", (entry,)):
            message = "The Vite marker does not match the managed Inertia client."
            raise RuntimeError(message)
        return managed
    if marker is None or marker[1] != (entry,):
        return None
    return live_origin(marker[0])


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
    port = _loopback_port(origin)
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
