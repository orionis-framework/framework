"""Build a locked Vite client once before starting local Inertia workers."""

from __future__ import annotations

import json
import os
import sys
from hashlib import sha256
from typing import TYPE_CHECKING
from filelock import FileLock
from orionis.foundation.config.inertia import CLIENT_MANIFEST
from orionis.inertia.assets import load_assets
from orionis.inertia.development import (
    client_build,
    client_directory,
    client_entry,
    development_origin,
    local_development,
)
from orionis.vite.files import control_file, inside_project
from orionis.vite.frontend import ensure_vite, project_lock, read_stamp
from orionis.vite.toolchain import run_tool

if TYPE_CHECKING:
    from pathlib import Path
    from orionis.foundation.contracts.application import IApplication


def client_sources(client: Path) -> tuple[Path, ...]:
    """Collect the Vite project's inputs without expanding source trees.

    Parameters
    ----------
    client : pathlib.Path
        Absolute frontend project directory.

    Returns
    -------
    tuple[pathlib.Path, ``...``]
        Existing inputs without linked paths, dependencies or generated bundles.
    """
    files = [
        client / name
        for name in (
            "package.json",
            "package-lock.json",
            ".env",
            ".env.local",
            ".env.production",
            ".env.production.local",
        )
    ]
    for pattern in (
        "vite.config.*",
        "tsconfig*.json",
        "postcss.config.*",
        "tailwind.config.*",
        "svelte.config.*",
    ):
        files.extend(client.glob(pattern))
    sources = (
        "resources/js",
        "resources/css",
        "resources/images",
        "resources/fonts",
        "src",
    )
    candidates = [path for path in files if path.is_file()]
    candidates.extend(client / name for name in sources if (client / name).is_dir())
    return tuple(sorted(path for path in candidates if path.resolve() == path))


def _fingerprint(root: Path, client: Path, lock: str) -> str:
    """Identify edits, additions and removals in conventional frontend sources.

    Parameters
    ----------
    root : pathlib.Path
        Application root containing the selected Vite project.
    client : pathlib.Path
        Directory containing the selected Vite project.
    lock : str
        Digest of the client definition and dependency lock.

    Returns
    -------
    str
        Source fingerprint based on paths, file sizes and nanosecond timestamps.
    """
    digest = sha256(lock.encode())
    settings = sorted(
        (key, value) for key, value in os.environ.items() if key.startswith("VITE_")
    )
    digest.update(json.dumps(settings).encode())
    for source in client_sources(client):
        paths = sorted(source.rglob("*")) if source.is_dir() else (source,)
        for path in paths:
            if path.is_symlink() or not path.is_file():
                continue
            details = path.stat()
            fingerprint = (
                f"{path.relative_to(root)}\0{details.st_size}:{details.st_mtime_ns}\0"
            )
            digest.update(fingerprint.encode())
    return digest.hexdigest()


def _build(client: Path, output: Path, lock: str) -> None:
    """Install managed dependencies and invoke the native Vite configuration.

    Parameters
    ----------
    client : pathlib.Path
        Trusted directory containing the client package and npm lock.
    output : pathlib.Path
        Expected browser build directory.
    lock : str
        Fingerprint of the package metadata and lockfile.

    Returns
    -------
    None
        Preserve existing unrelated files in the output directory.

    Raises
    ------
    RuntimeError
        If a developer-managed installation lacks Vite or a tool fails.
    ValueError
        If generated paths redirect outside the selected directories.
    """
    vite = ensure_vite(client, lock)
    for path in output.rglob("*"):
        if path.is_junction() or path.is_symlink():
            message = "Refusing to build into a redirected Vite output directory."
            raise ValueError(message)
        if not path.is_dir():
            control_file(path.parent, path)
    # The plugin owns outDir and the manifest, including nested appRoot layouts.
    run_tool(client, "node", str(vite), "build", "--no-emptyOutDir")


def _valid_release(root: Path, entry: str, build: Path) -> bool:
    """Verify the stored manifest and all referenced files before reuse.

    Parameters
    ----------
    root : pathlib.Path
        Application directory containing the conventional Vite build.
    entry : str
        Required client entry.
    build : pathlib.Path
        Configured browser output directory.

    Returns
    -------
    bool
        Whether the worker can load the existing build.
    """
    try:
        load_assets(root, entry=entry, build=build)
    except OSError, TypeError, ValueError:
        return False
    return True


def prepare_frontend(app: IApplication) -> None:
    """Prepare a conventional Vite release for the local development server.

    Parameters
    ----------
    app : orionis.IApplication
        Debug application with Inertia route declarations.

    Returns
    -------
    None
        Reuse a deployment or rebuild changed sources before starting workers.
        Leave hot servers, custom build scripts and external releases alone.
    """
    if (
        not app.routePages
        or not local_development(app)
        or app.config("inertia.auto_build") is False
        or app.config("inertia.manifest") != CLIENT_MANIFEST
        or development_origin(app) is not None
    ):
        return
    root = app.path("root").resolve()
    client = client_directory(app)
    lock = project_lock(client, build=True, inertia=True)
    if lock is None:
        return

    storage = inside_project(root, app.path("storage_framework"))
    storage.mkdir(parents=True, exist_ok=True)
    mutex = control_file(storage, storage / "inertia-client.lock")
    with FileLock(mutex, timeout=300):
        output = client_build(app)
        manifest = control_file(root, root / CLIENT_MANIFEST)
        marker = control_file(storage, storage / "inertia-client.sha256")
        current = _fingerprint(root, client, lock)
        previous = read_stamp(marker)
        entry = client_entry(app)
        if (
            previous not in (None, current)
            or not manifest.is_file()
            or not _valid_release(root, entry, output)
        ):
            sys.stderr.write("Preparing the Inertia client...\n")
            _build(client, output, lock)
            load_assets(root, entry=entry, build=output)
        if previous != current:
            control_file(storage, marker).write_text(current, encoding="ascii")
