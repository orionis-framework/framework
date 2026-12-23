"""Prepare Vite dependencies for development servers and browser builds."""

from __future__ import annotations

from hashlib import sha256
from typing import TYPE_CHECKING
from orionis.vite.assets.files import control_file, inside_project
from orionis.vite.assets.manifest import read_manifest
from orionis.vite.development.toolchain import run_tool

if TYPE_CHECKING:
    from pathlib import Path

_VITE_TOOLS = ("vite", "@orionis-framework/vite-plugin")
"""Identify the required direct dependencies for Vite with Jinja."""

_INERTIA_TOOLS = (*_VITE_TOOLS, "@inertiajs/vite")
"""Require the official Vite transform for native Inertia projects."""

_STAMP_LENGTH = sha256().digest_size * 2
"""Limit marker reads to one hexadecimal SHA-256 digest."""

_MAX_PROJECT_BYTES = 32 * 1024 * 1024
"""Limit each npm project document before loading its dependency records."""


def read_stamp(path: Path) -> str | None:
    """Read a generated build digest without trusting unrelated files.

    Parameters
    ----------
    path : pathlib.Path
        Validated ownership or source marker path.

    Returns
    -------
    str or None
        Valid SHA-256 text or None for a missing or malformed marker.
    """
    try:
        with path.open("rb") as stream:
            value = stream.read(_STAMP_LENGTH + 1)
    except FileNotFoundError:
        return None
    if len(value) != _STAMP_LENGTH or not all(
        byte in b"0123456789abcdef" for byte in value
    ):
        return None
    return value.decode("ascii")


def _has_text(value: object) -> bool:
    """Check a package version or integrity field for nonblank text.

    Parameters
    ----------
    value : object
        Field read from an npm JSON document.

    Returns
    -------
    bool
        Whether the field contains a nonempty string after trimming.
    """
    return isinstance(value, str) and bool(value.strip())


def _lock_digest(
    lockfile: Path,
    definition: bytes,
    tools: tuple[str, ...],
) -> str | None:
    """Check the integrity records of every required npm package.

    Parameters
    ----------
    lockfile : pathlib.Path
        Path to the project lockfile.
    definition : bytes
        Original package definition used in the dependency fingerprint.
    tools : tuple[str, ``...``]
        Required direct dependencies of the selected integration.

    Returns
    -------
    str or None
        Fingerprint for locked dependencies or None for a manual installation.
    """
    if not lockfile.is_file():
        return None
    locked, data = read_manifest(lockfile, max_bytes=_MAX_PROJECT_BYTES)
    packages = data.get("packages")
    if not isinstance(packages, dict):
        return None
    for name in tools:
        item = packages.get(f"node_modules/{name}")
        if (
            not isinstance(item, dict)
            or item.get("link")
            or not _has_text(item.get("integrity"))
        ):
            return None
    digest = sha256(definition)
    digest.update(b"\0")
    digest.update(locked)
    return digest.hexdigest()


def project_lock(client: Path, *, build: bool, inertia: bool) -> str | None:
    """Identify a Vite project without executing its scripts.

    Parameters
    ----------
    client : pathlib.Path
        Project containing the browser entry and Vite configuration.
    build : bool
        Require the conventional build script for automatic compilation.
    inertia : bool
        Require the native Inertia transform in addition to the Orionis plugin.

    Returns
    -------
    str or None
        Dependency fingerprint or None for a manually managed client.

    Raises
    ------
    ValueError
        If package metadata is malformed or required hot dependencies are absent.
    """
    package = inside_project(client, client / "package.json")
    lockfile = inside_project(client, client / "package-lock.json")
    if not package.is_file():
        if build:
            return None
        message = f"Missing package.json in {client}. Configure Vite to use --hot."
        raise ValueError(message)
    if build and not lockfile.is_file():
        return None
    definition, project = read_manifest(package, max_bytes=_MAX_PROJECT_BYTES)
    if any(
        not isinstance(project.get(key, {}), dict)
        for key in ("scripts", "dependencies", "devDependencies")
    ):
        message = "Invalid package.json or dependency declarations."
        raise ValueError(message)
    if build and project.get("scripts", {}).get("build") != "vite build":
        return None
    tools = _INERTIA_TOOLS if inertia else _VITE_TOOLS
    declared = project.get("dependencies", {}) | project.get("devDependencies", {})
    for name in tools:
        if not _has_text(declared.get(name)):
            if build:
                return None
            message = f"Declare {name} in {package} to use --hot."
            raise ValueError(message)
    return _lock_digest(lockfile, definition, tools)


def ensure_vite(client: Path, lock: str | None) -> Path:
    """Reuse a local Vite installation or install a verified npm dependency tree.

    Parameters
    ----------
    client : pathlib.Path
        Trusted Vite client directory.
    lock : str or None
        Package fingerprint or None to require a developer-managed installation.

    Returns
    -------
    pathlib.Path
        Checked path to the local Vite executable.

    Raises
    ------
    RuntimeError
        If the installation fails or Vite is missing.
    ValueError
        If a local dependency or ownership marker redirects outside the client.
    """
    modules = inside_project(client, client / "node_modules")
    owner = control_file(client, modules / ".orionis-lock")
    vite = inside_project(client, modules / "vite/bin/vite.js")
    installed = read_stamp(owner)
    # npm ci replaces node_modules. Never replace a developer-managed tree.
    outdated = installed is not None and (installed != lock or not vite.is_file())
    if lock is not None and (not modules.exists() or outdated):
        run_tool(
            client,
            "npm",
            "ci",
            "--ignore-scripts",
            "--include=dev",
            "--no-audit",
            "--no-fund",
            "--workspaces=false",
        )
        inside_project(client, vite)
        if vite.is_file():
            control_file(client, owner).write_text(lock, encoding="ascii")
    if not vite.is_file():
        message = f"Vite is missing in {client}. Install the client dependencies."
        raise RuntimeError(message)
    return vite


def prepare_hot(client: Path, *, inertia: bool) -> Path:
    """Resolve a local Vite server and its plugins without building the client.

    Parameters
    ----------
    client : pathlib.Path
        Absolute Vite directory selected by the application.
    inertia : bool
        Check the additional transform used by native Inertia pages.

    Returns
    -------
    pathlib.Path
        Local Vite script for direct execution with Node.

    Raises
    ------
    ValueError
        If the project definition or a dependency path is invalid.
    RuntimeError
        If a tool is missing or locked installation fails.
    """
    lock = project_lock(client, build=False, inertia=inertia)
    vite = ensure_vite(client, lock)
    modules = client / "node_modules"
    for name in _INERTIA_TOOLS if inertia else _VITE_TOOLS:
        package = inside_project(client, modules / name / "package.json")
        if not package.is_file():
            message = f"Missing {name} in {client}. Install the client dependencies."
            raise RuntimeError(message)
    return vite
