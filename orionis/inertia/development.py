"""Resolve client sources and the local Vite server at application startup."""

from __future__ import annotations

import os
import re
from contextlib import closing
from http import HTTPStatus
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from typing import TYPE_CHECKING

from orionis.vite.development import local_origin, read_marker
from orionis.vite.files import inside_project

if TYPE_CHECKING:
    from orionis.foundation.contracts.application import IApplication

_MAX_PORT = 65_535
"""Limit local development traffic to a valid TCP port."""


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
    except (OSError, ValueError):
        marker = None
    # The supervisor has already probed the managed client. Pin its exact
    # loopback origin to the matching plugin entry for every worker generation.
    if managed:
        if (
            not managed.startswith("http://127.0.0.1:")
            or not local_origin(managed)
            or marker != (managed + "/", (entry,))
        ):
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
    try:
        match = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})/", base)
        if match is None or (port := int(match[1])) > _MAX_PORT:
            return None
        # Probe only the fixed loopback endpoint. Never follow redirects or
        # use proxy settings, request credentials or a host read from disk.
        with closing(HTTPConnection("127.0.0.1", port, timeout=0.5)) as connection:
            connection.request("GET", "/@vite/client")
            with closing(connection.getresponse()) as response:
                if response.status == HTTPStatus.OK and (
                    response.headers.get_content_type()
                    in {"text/javascript", "application/javascript"}
                ):
                    return f"http://127.0.0.1:{port}"
    except (HTTPException, OSError, ValueError):
        pass
    return None
