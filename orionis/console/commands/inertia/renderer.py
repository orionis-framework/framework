"""Supervise one foreground Node renderer with local, project-scoped control."""

from __future__ import annotations
import asyncio
import os
import subprocess
from contextlib import ExitStack, suppress
from typing import TYPE_CHECKING
from filelock import FileLock, Timeout
from orionis.console.commands.serve.supervisor import shutdown_signals
from orionis.inertia.client.paths import client_directory
from orionis.support.concurrency import complete_on_cancel

from orionis.vite.assets.files import control_file, inside_project
from orionis.vite.development.toolchain import find_tool, tool_environment

if TYPE_CHECKING:
    from pathlib import Path
    from orionis.foundation.contracts.application import IApplication


def _running(lock: FileLock) -> bool:
    """
    Probe the live supervisor lock independently of stale files.

    Parameters
    ----------
    lock : ``filelock.FileLock``
        Nonblocking lock owned for the renderer's lifetime.

    Returns
    -------
    bool
        Whether another supervisor holds the lock.
    """
    try:
        with lock.acquire(timeout=0):
            return False
    except Timeout:
        return True


def _stop(lock: FileLock, request: Path) -> None:
    """
    Ask the foreground supervisor to reap its own child.

    Parameters
    ----------
    lock : ``filelock.FileLock``
        Lifetime lock released after child cleanup.
    request : pathlib.Path
        Local stop marker observed only by this project.

    Returns
    -------
    None
        Wait for shutdown without sending a signal to any stored PID.
    """
    with ExitStack() as cleanup:
        request.touch(mode=0o600, exist_ok=False)
        cleanup.callback(request.unlink, missing_ok=True)
        # The supervisor releases this lock only after reaping its child.
        cleanup.enter_context(lock.acquire(timeout=10))


async def _reap(process: asyncio.subprocess.Process, force: asyncio.Event) -> None:
    """
    Stop and collect only the process launched by this supervisor.

    Parameters
    ----------
    process : asyncio.subprocess.Process
        Node child process.
    force : asyncio.Event
        Signal immediate termination after a repeated interrupt.

    Returns
    -------
    None
        Reap the child after a bounded grace period.
    """
    if process.returncode is not None:
        return
    with suppress(ProcessLookupError):
        process.terminate()
    async with asyncio.TaskGroup() as tasks:
        finished = tasks.create_task(process.wait())
        forced = tasks.create_task(force.wait())
        await asyncio.wait(
            (finished, forced),
            return_when=asyncio.FIRST_COMPLETED,
            timeout=5,
        )
        forced.cancel()
        if not finished.done():
            with suppress(ProcessLookupError):
                process.kill()


async def _render(
    directory: Path,
    request: Path,
    stop: asyncio.Event,
    force: asyncio.Event,
) -> int:
    """
    Launch Node with production dependencies and supervise the renderer.

    Parameters
    ----------
    directory : pathlib.Path
        Validated client root containing the Vite SSR bundle.
    request : pathlib.Path
        File created by the local stop command.
    stop : asyncio.Event
        Interrupt or cancellation request.
    force : asyncio.Event
        Repeated terminal interrupt.

    Returns
    -------
    int
        Child exit code on spontaneous exit or zero after requested shutdown.
    """
    bundle = inside_project(directory, directory / "storage/inertia/ssr/server.mjs")
    if not bundle.is_file():
        message = "Missing or unsafe SSR bundle. Run npm run build:ssr in the client."
        raise ValueError(message)
    try:
        node = find_tool("node")
    except RuntimeError as error:
        message = "Install Node.js to run the local Inertia SSR renderer."
        raise ValueError(message) from error
    # The Vite plugin embeds the loopback port at build time. Runtime variables
    # such as NODE_OPTIONS and SSR_PORT must never change the renderer launch.
    process = await asyncio.create_subprocess_exec(
        node,
        "--optimize-for-size",
        str(bundle),
        cwd=directory,
        env=tool_environment("ssr"),
        stdin=asyncio.subprocess.DEVNULL,
        start_new_session=os.name != "nt",
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
    )
    try:
        while process.returncode is None:
            if stop.is_set() or await asyncio.to_thread(
                request.is_file,
                follow_symlinks=False,
            ):
                return 0
            await asyncio.sleep(0.25)
        return process.returncode
    finally:
        await _reap(process, force)


async def manage(app: IApplication, signature: str) -> tuple[int, str]:
    """
    Serialize local SSR operations without contacting a network endpoint.

    Parameters
    ----------
    app : orionis.IApplication
        Inertia application containing this renderer's private control state.
    signature : str
        Registered start, stop or status command.

    Returns
    -------
    tuple[int, str]
        Command exit code and message for the caller.
    """
    storage = inside_project(app.path("root").resolve(), app.path("storage_framework"))
    control = control_file(storage, storage / ".inertia-ssr.control.lock")
    lock = control_file(storage, storage / ".inertia-ssr.lock")
    request = control_file(storage, storage / ".inertia-ssr.stop")
    storage.mkdir(parents=True, exist_ok=True)
    owner = FileLock(lock, timeout=0)
    with ExitStack() as lifetime:
        # Hold the gate through a stop so a replacement cannot consume an old request.
        with FileLock(control, timeout=0):
            if signature == "inertia:status":
                running = _running(owner)
                state = "running" if running else "stopped"
                return int(not running), f"Inertia SSR supervisor is {state}."
            if signature == "inertia:stop-ssr":
                if _running(owner):
                    try:
                        await complete_on_cancel(
                            asyncio.to_thread(_stop, owner, request),
                        )
                    except TimeoutError:
                        return 1, "Timed out waiting for Inertia SSR to stop."
                return 0, "Inertia SSR supervisor is stopped."
            if signature != "inertia:start-ssr":
                message = "Unknown Inertia command."
                raise ValueError(message)
            try:
                lifetime.enter_context(owner)
            except Timeout:
                return 1, "Inertia SSR is already running for this application."
            request.unlink(missing_ok=True)

        stop = asyncio.Event()
        force = asyncio.Event()
        with shutdown_signals(stop, force):
            code = await complete_on_cancel(
                _render(client_directory(app), request, stop, force),
                on_cancel=stop.set,
            )
        if code:
            return code, f"Inertia SSR renderer exited with code {code}."
        return 0, "Inertia SSR renderer stopped."
