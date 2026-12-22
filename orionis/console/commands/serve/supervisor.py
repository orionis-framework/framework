"""
Coordinate terminal signals, development reloads, and worker shutdown.

Keep the CLI alive while the active worker finishes its HTTP lifespan.
"""

from __future__ import annotations

import asyncio
import os
import signal
import subprocess
import sys
from contextlib import ExitStack, contextmanager, suppress
from threading import current_thread, main_thread
from typing import TYPE_CHECKING
from orionis.console.commands.serve.launch import (
    build_launch,
    child_environment,
    entry_point_for,
    watch_paths,
)
from orionis.support.concurrency import complete_on_cancel

if TYPE_CHECKING:
    from collections.abc import Generator
    from pathlib import Path
    from types import FrameType
    from orionis.console.commands.serve.launch import ServeOptions
    from orionis.foundation.contracts.application import IApplication


@contextmanager
def shutdown_signals(stop: asyncio.Event, force: asyncio.Event) -> Generator[None]:
    """
    Route terminal interrupts to the running server and restore the caller's handlers.

    Parameters
    ----------
    stop : asyncio.Event
        Request graceful shutdown on the first signal.
    force : asyncio.Event
        Release a stuck child on a repeated signal.

    Yields
    ------
    None
        Run the server while its terminal signal handlers are active on the main thread.
    """
    if current_thread() is not main_thread():
        yield
        return
    loop = asyncio.get_running_loop()

    def interrupt(_signum: int, _frame: FrameType | None) -> None:
        """
        Wake the event loop even when it is waiting for a process.

        Parameters
        ----------
        _signum : int
            Terminal signal number.
        _frame : FrameType or None
            Interrupted stack frame.

        Returns
        -------
        None
            Schedule the shutdown request on the serving loop.
        """
        loop.call_soon_threadsafe(request_stop)

    def request_stop() -> None:
        """
        Escalate a repeated interrupt after requesting graceful shutdown.

        Signal callbacks run in delivery order on the serving loop.

        Returns
        -------
        None
            Set the graceful or forced shutdown event.
        """
        (force if stop.is_set() else stop).set()

    signals = (signal.SIGINT, signal.SIGBREAK if os.name == "nt" else signal.SIGTERM)
    previous = {}
    try:
        for sig in signals:
            previous[sig] = signal.signal(sig, interrupt)
        yield
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


async def _watch(
    paths: tuple[Path, ...], ignored: tuple[Path, ...], changed: asyncio.Event,
) -> None:
    """
    Notify the launcher whenever a watched application source changes.

    Parameters
    ----------
    paths : tuple of Path
        Existing application files and directories to monitor.
    ignored : tuple of Path
        Framework output directories excluded from reload.
    changed : asyncio.Event
        Wake the active worker generation when a batch of changes arrives.

    Returns
    -------
    None
        Signal each batch of changes until the file watcher closes.
    """
    from watchfiles import DefaultFilter, awatch  # noqa: PLC0415

    async for _ in awatch(*paths, watch_filter=DefaultFilter(ignore_paths=ignored)):
        changed.set()


async def _drain(process: asyncio.subprocess.Process, force: asyncio.Event) -> int:
    """
    Ask a child to finish its lifecycle and reap it before the launcher returns.

    Parameters
    ----------
    process : asyncio.subprocess.Process
        Isolated Granian supervisor on POSIX or single HTTP worker on Windows.
    force : asyncio.Event
        Stop waiting for graceful shutdown after a repeated terminal interrupt.

    Returns
    -------
    int
        Child exit status, or 130 when the launcher forced it to stop.
    """
    if process.returncode is not None:
        return process.returncode
    if process.stdin is not None:
        process.stdin.close()
    else:
        with suppress(ProcessLookupError):
            process.terminate()

    killed = False
    async with asyncio.TaskGroup() as tasks:
        exited = tasks.create_task(process.wait())
        forced = tasks.create_task(force.wait())
        await asyncio.wait((exited, forced), return_when=asyncio.FIRST_COMPLETED)
        forced.cancel()
        if not exited.done():
            with suppress(ProcessLookupError):
                if os.name == "nt":
                    process.kill()
                else:
                    os.killpg(process.pid, signal.SIGKILL)
                killed = True
    return 128 + signal.SIGINT if killed else exited.result()


async def _run_child(
    argv: list[str], env: dict[str, str],
    stop: asyncio.Event, force: asyncio.Event, changed: asyncio.Event,
) -> int:
    """
    Run one generation until it exits, receives an interrupt, or needs reloading.

    Parameters
    ----------
    argv : list of str
        Native executable and arguments.
    env : dict of str
        Child process environment.
    stop, force, changed : asyncio.Event
        Graceful shutdown, forced shutdown, and source-change notifications.

    Returns
    -------
    int
        Exit status after collecting the child.
    """
    root = env["ORIONIS_APP_ROOT_PATH"]
    process = None

    def reload_workers(signum: int, _frame: FrameType | None) -> None:
        """
        Forward a POSIX hangup to the active Granian supervisor.

        Parameters
        ----------
        signum : int
            Reload signal received by the launcher.
        _frame : FrameType or None
            Interrupted stack frame.

        Returns
        -------
        None
            Signal the active supervisor to reload the workers.
        """
        if process is not None and not stop.is_set():
            with suppress(ProcessLookupError):
                process.send_signal(signum)

    with ExitStack() as handlers:
        if os.name == "nt":
            process = await asyncio.create_subprocess_exec(
                *argv, cwd=root, env=env, stdin=asyncio.subprocess.PIPE,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
            )
        else:
            if current_thread() is main_thread():
                previous = signal.signal(signal.SIGHUP, reload_workers)
                handlers.callback(signal.signal, signal.SIGHUP, previous)
            process = await asyncio.create_subprocess_exec(
                *argv, cwd=root, env=env, start_new_session=True,
            )
        try:
            async with asyncio.TaskGroup() as tasks:
                exited = tasks.create_task(process.wait())
                stopped = tasks.create_task(stop.wait())
                reload_requested = tasks.create_task(changed.wait())
                try:
                    await asyncio.wait(
                        (exited, stopped, reload_requested),
                        return_when=asyncio.FIRST_COMPLETED,
                    )
                finally:
                    for task in (exited, stopped, reload_requested):
                        task.cancel()
        finally:
            status = await complete_on_cancel(_drain(process, force))
    return status


async def supervise( # NOSONAR
    app: IApplication, options: ServeOptions, *, reload: bool,
    stop: asyncio.Event, force: asyncio.Event,
) -> int:
    """
    Serve successive worker generations within the lifetime of the CLI application.

    Parameters
    ----------
    app : IApplication
        Created application supplying paths, lifecycle metadata and import target.
    options : ServeOptions
        Effective server configuration for this invocation.
    reload : bool
        Whether source changes should replace the active worker.
    stop, force : asyncio.Event
        Terminal requests to drain or forcibly stop the active child.

    Returns
    -------
    int
        Shell exit status for the CLI kernel to report after shutdown.
    """
    changed = asyncio.Event()
    watcher = None
    if os.name == "nt":
        paths = watch_paths(app, options.root) if reload else ()
        env = child_environment(app, options, paths)
        argv = [
            sys.executable, "-B", "-m", "orionis.console.commands.serve.worker",
            entry_point_for(app),
        ]
        if paths:
            ignored = (app.path("storage_framework"), app.path("storage_logs"))
            watcher = asyncio.create_task(_watch(paths, ignored, changed))
            watcher.add_done_callback(lambda _: stop.set())
    else:
        argv, env = build_launch(app, options, reload=reload)
    try:
        while not stop.is_set():
            changed.clear()
            status = await _run_child(argv, env, stop, force, changed)
            if os.name != "nt" and stop.is_set() and status == -signal.SIGTERM:
                # The interrupt arrived before Granian installed its own handlers.
                return 0
            if status or not changed.is_set():
                return status if status >= 0 else 128 - status
    finally:
        if watcher is not None:
            watcher.cancel()
            with suppress(asyncio.CancelledError):
                await watcher
    return 0
