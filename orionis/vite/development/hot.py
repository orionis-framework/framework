"""Run one local Vite server for the lifetime of the development command."""

from __future__ import annotations

import asyncio
import ipaddress
import os
import socket
import subprocess
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlsplit, urlunsplit
from filelock import FileLock, Timeout
from orionis.inertia.client.paths import client_directory, client_entry
from orionis.support.concurrency import complete_on_cancel
from orionis.vite.development.marker import live_origin, read_marker
from orionis.vite.assets.files import control_file, inside_project
from orionis.vite.development.frontend import prepare_hot
from orionis.vite.assets.paths import VitePaths
from orionis.vite.development.toolchain import find_tool, tool_environment

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator
    from orionis.foundation.contracts.application import IApplication


class HotServerError(RuntimeError):
    """Report a development server failure to the console."""


_VITE_HOST = "127.0.0.1"
"""Bind Vite to a private loopback socket."""

_HTTP_PORT = 80
"""Omit the default HTTP port from serialized browser origins."""

_DEFAULT_PORT = 5173
"""Start automatic Vite port selection at the upstream default."""

_MAX_PORT = 65_535
"""Bound the range of valid TCP ports."""


def _loopback_origin(host: str, port: int | None) -> str:
    """Serialize the HTTP origin of a local development listener.

    Parameters
    ----------
    host : str
        Validated loopback host with brackets around IPv6 addresses.
    port : int or None
        Explicit listener port or None to omit the default backend port.

    Returns
    -------
    str
        Browser origin without a trailing slash.
    """
    authority = host if port is None else f"{host}:{port}"
    return urlunsplit(("http", authority, "", "", ""))


def _backend_origin(host: str, port: int) -> str:
    """Build the exact browser origin for a local HTTP listener.

    Parameters
    ----------
    host : str
        Backend host passed to the HTTP worker.
    port : int
        Fixed backend TCP port.

    Returns
    -------
    str
        Canonical local origin for the Vite CORS policy.
    """
    if type(port) is not int or not 1 <= port <= _MAX_PORT:
        message = "--hot requires a fixed Orionis port between 1 and 65535."
        raise HotServerError(message)
    explicit_port = None if port == _HTTP_PORT else port
    if host.lower() == "localhost":
        return _loopback_origin("localhost", explicit_port)
    message = "--hot requires a loopback host such as 127.0.0.1."
    try:
        address = ipaddress.ip_address(host)
    except ValueError as exc:
        raise HotServerError(message) from exc
    if not address.is_loopback or "%" in host:
        raise HotServerError(message)
    name = f"[{address}]" if ":" in host else str(address)
    return _loopback_origin(name, explicit_port)


def _select_port(backend: int, requested: int | None) -> int:
    """Find a free loopback port while reserving the backend port for Orionis.

    Parameters
    ----------
    backend : int
        Orionis listener port.
    requested : int or None
        Explicit Vite port or None to search from the default.

    Returns
    -------
    int
        First usable candidate for Vite to bind.
    """
    if requested is not None and (
        type(requested) is not int or not 1 <= requested <= _MAX_PORT
    ):
        message = "The Vite port must be between 1 and 65535."
        raise HotServerError(message)
    candidates = (
        range(_DEFAULT_PORT, _MAX_PORT + 1) if requested is None else (requested,)
    )
    for port in candidates:
        if port == backend:
            continue
        with socket.socket() as probe:
            try:
                if os.name == "posix":
                    # Match Node after an HMR socket closes in TCP TIME_WAIT.
                    probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                probe.bind((_VITE_HOST, port))
            except OSError:
                continue
            return port
    message = (
        f"Vite port {requested} is unavailable. Choose a different --vite-port."
        if requested is not None
        else "No available Vite port found."
    )
    raise HotServerError(message)


async def _launch(
    client: Path,
    script: Path,
    origin: str,
    selected: int,
    *,
    strict: bool,
) -> asyncio.subprocess.Process:
    """Start the project's Vite API with a private control pipe.

    Parameters
    ----------
    client : pathlib.Path
        Application directory containing the Vite project.
    script : pathlib.Path
        Checked local Vite entry point.
    origin : str
        Exact browser origin authorized for the backend.
    selected : int
        First local port to bind.
    strict : bool
        Fail on a port conflict when the user specified a port.

    Returns
    -------
    asyncio.subprocess.Process
        Node process owned by this CLI invocation.
    """
    env = tool_environment("hot")
    env.update(BACKEND_ORIGIN=origin, VITE_PORT=str(selected))
    return await asyncio.create_subprocess_exec(
        find_tool("node"),
        str(Path(__file__).with_suffix(".mjs")),
        str(script),
        "strict" if strict else "auto",
        cwd=client,
        env=env,
        stdin=asyncio.subprocess.PIPE,
        start_new_session=os.name != "nt",
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
    )


@dataclass(frozen=True, slots=True)
class _Project:
    """Describe the files and browser entry owned by one development server.

    Attributes
    ----------
    root : pathlib.Path
        Absolute Orionis application directory.
    client : pathlib.Path
        Working directory of the Vite project.
    marker : pathlib.Path
        Private file where the plugin advertises the active server.
    lock : pathlib.Path
        Lock file shared by commands that manage the client.
    entry : str or None
        Required Inertia entry or None for Jinja templates.
    override : str or None
        Configured development origin or None for automatic selection.
    """

    root: Path
    client: Path
    marker: Path
    lock: Path
    entry: str | None
    override: str | None


def _project(app: IApplication, paths: VitePaths | None) -> _Project:
    """Resolve the selected integration without trusting redirected paths.

    Parameters
    ----------
    app : orionis.IApplication
        Development application.
    paths : VitePaths or None
        Public disk settings for Jinja or None for a native Inertia client.

    Returns
    -------
    _Project
        Validated client and private control paths.
    """
    root = Path(app.path("root")).resolve()
    storage = inside_project(root, app.path("storage_framework"))
    storage.mkdir(parents=True, exist_ok=True)
    override = paths.dev_origin if paths else app.config("inertia.dev_origin")
    if override is not None and not isinstance(override, str):
        message = "The Vite development origin must be a string."
        raise HotServerError(message)
    return _Project(
        root=root,
        client=root if paths else client_directory(app),
        marker=control_file(root, paths.hot_file if paths else storage / "vite.hot"),
        lock=control_file(storage, storage / "inertia-client.lock"),
        entry=None if paths else client_entry(app),
        override=override,
    )


def _prepare(
    project: _Project,
    backend: int,
    requested: int | None,
) -> tuple[Path, int]:
    """Check project ownership and select the Vite executable and port.

    Parameters
    ----------
    project : _Project
        Paths for the selected integration.
    backend : int
        Port reserved for Orionis.
    requested : int or None
        Vite port supplied to the command, if present.

    Returns
    -------
    tuple[pathlib.Path, int]
        Verified local Vite executable and candidate port.
    """
    if read_marker(project.root, project.marker):
        message = "A Vite server already owns this project. Stop it first."
        raise HotServerError(message)
    selected = _select_port(backend, requested)
    address = _loopback_origin(_VITE_HOST, selected)
    if project.override and project.override != address:
        message = f"Unset the configured Vite origin or use {address}."
        raise HotServerError(message)
    return prepare_hot(project.client, inertia=project.entry is not None), selected


def _published_origin(project: _Project, address: str | None) -> str | None:
    """Validate the plugin marker and probe the Inertia client when required.

    Parameters
    ----------
    project : _Project
        Project that owns the marker and the expected browser entry.
    address : str or None
        Required origin for a fixed Vite port.

    Returns
    -------
    str or None
        Published origin or None while the marker or client is unavailable.

    Raises
    ------
    HotServerError
        If Vite advertises a conflicting origin, asset base or Inertia entry.
    """
    published = read_marker(project.root, project.marker)
    if not published:
        return None
    base, entries = published
    if address and not base.startswith(address + "/"):
        message = f"Vite must publish the configured origin {address}."
        raise HotServerError(message)
    parts = urlsplit(base)
    if not project.entry:
        # Jinja may serve assets from a subpath. Display only the listener.
        return urlunsplit((parts.scheme, parts.netloc, "", "", ""))
    if entries != (project.entry,) or parts.path != "/":
        message = "Vite must serve the configured Inertia entry at its root."
        raise HotServerError(message)
    # The marker can precede optimization of the Inertia client on a cold start.
    return live_origin(base)


async def _wait_ready(
    process: asyncio.subprocess.Process,
    stop: asyncio.Event,
    project: _Project,
    address: str | None,
) -> str | None:
    """Wait for the Orionis plugin to publish a usable development marker.

    Parameters
    ----------
    process : asyncio.subprocess.Process
        Managed Vite process.
    stop : asyncio.Event
        Interrupt received while the client is starting.
    project : _Project
        Marker location and entry expected by the HTTP worker.
    address : str or None
        Required origin for a fixed Vite port.

    Returns
    -------
    str or None
        Actual Vite origin, or None when startup was interrupted.
    """
    deadline = asyncio.get_running_loop().time() + 45
    while not stop.is_set():
        if process.returncode is not None:
            message = f"Vite failed to start (exit code {process.returncode})."
            raise HotServerError(message)
        if origin := await asyncio.to_thread(_published_origin, project, address):
            return origin
        if asyncio.get_running_loop().time() >= deadline:
            message = (
                "Vite did not become ready. Check the Orionis Vite plugin "
                f"and its marker at {project.marker}."
            )
            raise HotServerError(message)
        await asyncio.sleep(0.1)
    return None


async def _close(process: asyncio.subprocess.Process) -> None:
    """Close Vite through its control pipe and reap an unresponsive process.

    Parameters
    ----------
    process : asyncio.subprocess.Process
        Node process created by this invocation.

    Returns
    -------
    None
        Wait for plugin cleanup before returning to the shell.
    """
    if process.stdin is not None:
        process.stdin.close()
    try:
        async with asyncio.timeout(5):
            await process.wait()
    except TimeoutError:
        with suppress(ProcessLookupError):
            process.kill()
        await process.wait()


async def _watch_exit(
    process: asyncio.subprocess.Process,
    stop: asyncio.Event,
) -> None:
    """Request HTTP shutdown if the managed Vite process exits first.

    Parameters
    ----------
    process : asyncio.subprocess.Process
        Active Vite process.
    stop : asyncio.Event
        Shared HTTP supervisor stop event.

    Returns
    -------
    None
        Stop the backend when HMR becomes unavailable.
    """
    await process.wait()
    stop.set()


@asynccontextmanager
async def hot_server(
    app: IApplication,
    *,
    host: str,
    port: int,
    vite_port: int | None,
    stop: asyncio.Event,
) -> AsyncGenerator[str | None]:
    """
    Start Vite once and keep it alive across Python worker reloads.

    Parameters
    ----------
    app : orionis.IApplication
        Local development application.
    host : str
        Backend interface for the browser origin.
    port : int
        HTTP port reserved by Orionis.
    vite_port : int or None
        Exact Vite port or None for automatic selection.
    stop : asyncio.Event
        Terminal and worker shutdown event.

    Yields
    ------
    str or None
        Pass the verified Vite origin to the HTTP supervisor when present.
    """
    origin = _backend_origin(host, port)
    managed_origin = None
    process = None
    watcher = None
    try:
        try:
            paths = None if app.routePages else await app.make(VitePaths)
            project = await asyncio.to_thread(_project, app, paths)
            with FileLock(project.lock, timeout=0):
                script, selected = await asyncio.to_thread(
                    _prepare,
                    project,
                    port,
                    vite_port,
                )
                if not stop.is_set():
                    strict = vite_port is not None or bool(project.override)
                    process = await _launch(
                        project.client,
                        script,
                        origin,
                        selected,
                        strict=strict,
                    )
                    managed_origin = await _wait_ready(
                        process,
                        stop,
                        project,
                        _loopback_origin(_VITE_HOST, selected) if strict else None,
                    )
        except Timeout as exc:
            message = "Another Orionis command is preparing the frontend."
            raise HotServerError(message) from exc
        except (OSError, ValueError, RuntimeError) as exc:
            raise HotServerError(str(exc)) from exc
        if process is not None and not stop.is_set():
            watcher = asyncio.create_task(_watch_exit(process, stop))
        yield managed_origin
        if watcher is not None and watcher.done() and process is not None:
            message = f"Vite exited unexpectedly (code {process.returncode})."
            raise HotServerError(message)
    finally:
        if watcher is not None:
            watcher.cancel()
            with suppress(asyncio.CancelledError):
                await watcher
        if process is not None:
            await complete_on_cancel(_close(process))
