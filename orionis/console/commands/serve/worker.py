"""
Run one development worker until its supervisor requests shutdown.

An inherited pipe ties the worker's lifetime to its launcher on Windows.
"""

from __future__ import annotations

import asyncio
import os
import sys
from contextlib import suppress
from importlib import import_module
from pathlib import Path
from threading import Thread
from typing import TYPE_CHECKING
from granian.constants import Interfaces
from granian.log import LogLevels
from granian.server import embed
from orionis.console.commands.serve.launch import ServeOptions
from orionis.support.concurrency import complete_on_cancel

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from orionis.foundation.contracts.application import IApplication


class _WorkerTarget:
    """
    Forward HTTP connections and track the embedded worker's lifespan.

    Attributes
    ----------
    app : IApplication
        Application that handles HTTP connections and lifespan events.
    ready : asyncio.Event
        Signal that startup has completed and Granian can stop the worker.
    failure : RuntimeError or None
        Failure acknowledged through the ASGI lifespan protocol.
    """

    def __init__(self, app: IApplication) -> None:
        """
        Retain the application and track when its worker can accept a stop.

        Parameters
        ----------
        app : IApplication
            Created application for this worker.

        Returns
        -------
        None
            Store the application and initialize its readiness and failure state.
        """
        self.app = app
        self.ready = asyncio.Event()
        self.failure: RuntimeError | None = None

    def __rsgi__(self, scope: object, protocol: object) -> Awaitable[object]:
        """
        Delegate an RSGI connection to the application.

        Parameters
        ----------
        scope : object
            Granian connection scope.
        protocol : object
            Granian transport for the connection.

        Returns
        -------
        Awaitable[object]
            Application handler for this connection.
        """
        return self.app.__rsgi__(scope, protocol)

    def __rsgi_init__(self, loop: asyncio.AbstractEventLoop) -> None:
        """
        Mark the RSGI worker ready to receive Granian's stop notification.

        Parameters
        ----------
        loop : asyncio.AbstractEventLoop
            Event loop supplied by the RSGI protocol.

        Returns
        -------
        None
            Signal that Granian can receive a stop request.
        """
        self.ready.set()

    def __call__(
        self,
        scope: dict,
        receive: Callable,
        send: Callable,
    ) -> Awaitable[object]:
        """
        Forward ASGI traffic and observe acknowledgements on lifespan scopes.

        Parameters
        ----------
        scope : dict
            ASGI connection or lifespan scope.
        receive : Callable
            Coroutine that receives messages from Granian.
        send : Callable
            Coroutine that sends messages to Granian.

        Returns
        -------
        Awaitable[object]
            Application handler for the scope.
        """
        if scope["type"] != "lifespan":
            return self.app(scope, receive, send)

        async def acknowledge(message: dict) -> None:
            """
            Deliver an ASGI lifespan acknowledgement and retain any failure.

            Parameters
            ----------
            message : dict
                Startup or shutdown response sent by the application.

            Returns
            -------
            None
                Forward the acknowledgement and remember startup or shutdown failures.
            """
            event = message["type"]
            if event in {"lifespan.startup.failed", "lifespan.shutdown.failed"}:
                self.failure = RuntimeError(f"{event}: {message.get('message', '')}")
            await send(message)
            if event == "lifespan.startup.complete":
                self.ready.set()

        return self.app(scope, receive, acknowledge)


async def _serve(
    server: embed.Server,
    target: _WorkerTarget,
    *,
    rsgi: bool,
) -> None:
    """
    Run the worker through its protocol's complete application lifecycle.

    Parameters
    ----------
    server : Server
        Embedded Granian server bound to this worker.
    target : _WorkerTarget
        Application adapter observing the protocol lifecycle.
    rsgi : bool
        Whether to await Orionis' asynchronous RSGI hooks on the running loop.

    Returns
    -------
    None
        Finish serving after the application completes its shutdown hooks.
    """
    if rsgi:
        await target.app._Application__startRsgi()  # noqa: SLF001
    try:
        await server.serve()
    except Exception as error:
        if target.failure is not None:
            raise target.failure from error
        raise
    finally:
        if rsgi:
            primary = sys.exception()
            try:
                await complete_on_cancel(target.app._Application__stopRsgi())  # noqa: SLF001
            except Exception as error:
                if primary is None:
                    raise
                primary.add_note(f"RSGI shutdown also failed: {error!r}")
    if target.failure is not None:
        raise target.failure


async def serve_embedded(
    app: IApplication,
    options: ServeOptions,
    stop: asyncio.Event,
) -> None:
    """
    Serve until requested to stop and await the worker's shutdown hooks.

    Parameters
    ----------
    app : IApplication
        Created application receiving all connections.
    options : ServeOptions
        Effective socket, protocol, logging and static settings.
    stop : asyncio.Event
        Signal from the launcher or debugger to end this worker.

    Returns
    -------
    None
        Wait for the worker to stop and release its shutdown watcher.
    """
    target = _WorkerTarget(app)
    interface = Interfaces(options.interface)
    server = embed.Server(
        target=target,
        address=options.host,
        port=options.port,
        interface=interface,
        log_enabled=options.log_level is not None,
        log_level=LogLevels(options.log_level or "warning"),
        static_path_mount=[options.mount] if options.mount else None,
        static_path_route=[options.route] if options.mount else None,
        static_path_dir_to_file="index.html",
    )

    async def stop_when_ready() -> None:
        """
        Wait until startup finishes before asking Granian to drain the worker.

        Granian installs its ASGI stop callback after the startup acknowledgement.

        Returns
        -------
        None
            Request a graceful shutdown after startup completes.
        """
        await stop.wait()
        await target.ready.wait()
        server.stop()

    watcher = asyncio.create_task(stop_when_ready())
    try:
        await complete_on_cancel(
            _serve(server, target, rsgi=interface is Interfaces.RSGI),
            on_cancel=stop.set,
        )
    finally:
        watcher.cancel()
        with suppress(asyncio.CancelledError):
            await watcher


def _watch_supervisor(stop: asyncio.Event) -> None:
    """
    Reserve the inherited control pipe and give the application an empty stdin.

    A pending read on the Windows standard input handle can block native
    extensions that inspect stdin. Detach it before importing the application.

    Parameters
    ----------
    stop : asyncio.Event
        Signal to set on a control byte or when the supervisor closes its end.

    Returns
    -------
    None
        Leave the control reader owned by a daemon thread for this worker.
    """
    loop = asyncio.get_running_loop()
    stdin_fd = sys.stdin.fileno()
    control = os.fdopen(os.dup(stdin_fd), "rb", buffering=0)

    def watch_parent() -> None:
        """
        Notify the serving loop and release the private pipe after the read.

        Returns
        -------
        None
            Notify the worker loop when the parent closes the pipe.
        """
        try:
            with control:
                control.read(1)
        finally:
            with suppress(RuntimeError):
                loop.call_soon_threadsafe(stop.set)

    try:
        os.set_inheritable(control.fileno(), False)  # noqa: FBT003 - positional-only
        with Path(os.devnull).open("rb") as empty:
            os.dup2(empty.fileno(), stdin_fd)
        Thread(target=watch_parent, name="orionis-serve-control", daemon=True).start()
    except BaseException:
        control.close()
        raise


async def _main(entry_point: str) -> None:
    """
    Load the project and stop its worker when the parent closes the pipe.

    Parameters
    ----------
    entry_point : str
        Dotted module and application attribute resolved by the launcher.

    Returns
    -------
    None
        Return control to the worker process after the embedded server stops.
    """
    stop = asyncio.Event()
    _watch_supervisor(stop)
    module, attribute = entry_point.split(":", 1)
    app = getattr(import_module(module), attribute)
    mount = os.environ["GRANIAN_STATIC_PATH_MOUNT"]
    options = ServeOptions(
        root=Path(os.environ["ORIONIS_APP_ROOT_PATH"]),
        host=os.environ["GRANIAN_HOST"],
        port=int(os.environ["GRANIAN_PORT"]),
        interface=os.environ["GRANIAN_INTERFACE"],
        log_level=(
            os.environ["GRANIAN_LOG_LEVEL"]
            if os.environ["GRANIAN_LOG_ENABLED"] == "1"
            else None
        ),
        mount=Path(mount) if mount else None,
        route=os.environ["GRANIAN_STATIC_PATH_ROUTE"],
        production=app.isProduction(),
    )
    await serve_embedded(app, options, stop)


if __name__ == "__main__":
    import signal
    from granian import loops
    from setproctitle import setproctitle

    if sys.platform == "win32":
        # A console-wide Ctrl+Break also reaches new Windows process groups.
        # The launcher delivers the stop through the worker's control pipe.
        signal.signal(signal.SIGBREAK, signal.SIG_IGN)
    setproctitle(f"{os.environ['GRANIAN_PROCESS_NAME']} worker-1")
    with asyncio.Runner(
        loop_factory=lambda: loops.get(os.environ["GRANIAN_LOOP"]),
    ) as runner:
        runner.run(_main(sys.argv[1]))
