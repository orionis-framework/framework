# ruff: noqa: PLC0415, S606, SLF001, TC001
# Defer Granian imports and keep the application contract available to injection.
"""
Run the development server under Granian's native worker and reload supervisor.

The Windows debugger can run an embedded worker when reload is disabled.
"""

import asyncio
import os
import signal
import subprocess
import sys
from contextlib import suppress
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar
from orionis.console.args.argument import Argument
from orionis.console.base.command import BaseCommand
from orionis.console.commands.serve.launch import (
    ServeOptions,
    build_launch,
    shell_command,
)
from orionis.foundation.contracts.application import IApplication
from orionis.foundation.enums.runtimes import Runtime
from orionis.http.client.runtime import runtime_for
from orionis.support.concurrency import complete_on_cancel
from orionis.support.types.sentinel import MISSING

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable


class _RSGIProxy:
    """
    Delegate requests while the embedded server awaits lifecycle hooks explicitly.

    Granian invokes the proxy inside the debugger's existing event loop.

    Attributes
    ----------
    app : IApplication
        Application receiving RSGI requests from the embedded server.
    """

    def __init__(self, app: IApplication) -> None:
        """
        Retain the application serving embedded RSGI connections.

        Parameters
        ----------
        app : IApplication
            Application providing the RSGI request handler.

        Returns
        -------
        None
            Store the application used to handle incoming RSGI connections.
        """
        self.app = app

    async def __rsgi__(self, scope: object, protocol: object) -> object:
        """
        Forward a connection to its application handler.

        Parameters
        ----------
        scope : object
            Granian RSGI scope.
        protocol : object
            Granian protocol for this connection.

        Returns
        -------
        object
            Result produced by the application handler.
        """
        return await self.app.__rsgi__(scope, protocol)

    def __rsgi_init__(self, loop: asyncio.AbstractEventLoop) -> None:
        """
        Leave startup to the coroutine surrounding the embedded server.

        Parameters
        ----------
        loop : asyncio.AbstractEventLoop
            Running server loop.

        Returns
        -------
        None
            Let the surrounding coroutine run application startup.
        """

    def __rsgi_del__(self, loop: asyncio.AbstractEventLoop) -> None:
        """
        Leave shutdown to the coroutine surrounding the embedded server.

        Parameters
        ----------
        loop : asyncio.AbstractEventLoop
            Running server loop.

        Returns
        -------
        None
            Let the surrounding coroutine drain application resources.
        """


class ServerCommand(BaseCommand):
    """
    Serve a development application with optional live reload.

    Each invocation resolves options from the current application and arguments.

    Attributes
    ----------
    timestamps : bool
        Whether the command framework prints timing information.
    signature : str
        Name used to invoke the command from the console.
    description : str
        Summary displayed by the console help command.
    """

    timestamps = False
    signature = "serve"
    description = "Start the Orionis development server with Granian."
    arguments: ClassVar[list[Argument]] = [
        Argument(
            name_or_flags=["--interface", "-i"],
            type_=str,
            help="Interface type to use (ASGI or RSGI).",
            choices=["rsgi", "asgi"],
            dest="interface",
            default=MISSING,
            required=False,
        ),
        Argument(
            name_or_flags=["--host"],
            type_=str,
            help="Host address to bind the server to.",
            dest="host",
            default=MISSING,
            required=False,
        ),
        Argument(
            name_or_flags=["--port", "-p"],
            type_=int,
            help="Port number to bind the server to.",
            dest="port",
            default=MISSING,
            required=False,
        ),
        Argument(
            name_or_flags=["--log"],
            help="Enable logging in production mode.",
            action="store_true",
            dest="log_enabled",
            default=False,
            required=False,
        ),
        Argument(
            name_or_flags=["--no-reload"],
            help="Disable automatic worker reload, including for in-process debugging.",
            action="store_true",
            dest="no_reload",
            default=False,
            required=False,
        ),
        Argument(
            name_or_flags=["--export"],
            help="Export the resolved Granian command in console.",
            action="store_true",
            dest="export",
            default=False,
            required=False,
        ),
    ]
    """
    Declare the command-line options accepted by the development server.
    """

    def __options(self, app: IApplication) -> ServeOptions:
        """
        Resolve the current argument values for one invocation.

        Parameters
        ----------
        app : IApplication
            Application supplying configuration defaults.

        Returns
        -------
        ServeOptions
            Snapshot independent of later command invocations.
        """
        return ServeOptions.resolve(
            app,
            {
                key: self.getArgument(key)
                for key in ("host", "port", "interface", "log_enabled")
            },
        )

    @staticmethod
    def __isDebugMode() -> bool:
        """
        Detect an attached Python debugger.

        Returns
        -------
        bool
            Whether in-process debugging is available.
        """
        return sys.gettrace() is not None or "pydevd" in sys.modules

    @staticmethod
    async def __runEmbeddedRsgi(
        app: IApplication, serve: Callable[[], Awaitable[None]],
    ) -> None:
        """
        Retain RSGI resource ownership through startup, serving and shutdown.

        Parameters
        ----------
        app : IApplication
            Application that defines the HTTP lifecycle.
        serve : Callable[[], Awaitable[None]]
            Embedded Granian serving coroutine.

        Returns
        -------
        None
            Complete and drain the server lifecycle on the current event loop.
        """
        async with runtime_for(app).scope("http"):
            await app._Application__onStartup(
                runtime=Runtime.HTTP, http_interface="rsgi",
            )
            try:
                await serve()
            except BaseException:
                with suppress(Exception, asyncio.CancelledError):
                    await complete_on_cancel(
                        app._Application__onShutdown(runtime=Runtime.HTTP),
                    )
                raise
            else:
                await complete_on_cancel(
                    app._Application__onShutdown(runtime=Runtime.HTTP),
                )

    async def __embeddedServe(
        self, app: IApplication, options: ServeOptions | None = None,
    ) -> None:
        """
        Run a single worker inside an attached debugger on Windows.

        Parameters
        ----------
        app : IApplication
            Application serving incoming connections.
        options : ServeOptions or None
            Resolved launch options or the current command's configuration.

        Returns
        -------
        None
            Finish the ASGI or RSGI lifecycle before returning.
        """
        from granian.constants import Interfaces
        from granian.log import LogLevels
        from granian.server.embed import Server

        options = options or self.__options(app)
        interface = Interfaces(options.interface)
        server = Server(
            target=app if interface is Interfaces.ASGI else _RSGIProxy(app),
            address=options.host,
            port=options.port,
            interface=interface,
            log_enabled=options.log_level is not None,
            log_level=LogLevels(options.log_level or "warning"),
            static_path_mount=[options.mount] if options.mount else None,
            static_path_route=[options.route] if options.mount else None,
            static_path_dir_to_file="index.html",
        )
        if interface is Interfaces.ASGI:
            await server.serve()
        else:
            await self.__runEmbeddedRsgi(app, server.serve)

    @staticmethod
    def __unixServe(argv: list[str], env: dict[str, str], root: Path) -> None:
        """
        Replace the launcher with Granian in the project directory.

        Parameters
        ----------
        argv : list[str]
            Native arguments with filesystem paths kept as separate items.
        env : dict[str, str]
            Child environment.
        root : Path
            Absolute application directory.

        Returns
        -------
        None
            Transfer process ownership to the supervisor.
        """
        sys.stdout.flush()
        sys.stderr.flush()
        previous = Path.cwd()
        os.chdir(root)
        try:
            os.execvpe(argv[0], argv, env)
        finally:
            os.chdir(previous)

    @staticmethod
    async def __stopWindowsProcess(process: asyncio.subprocess.Process) -> None:
        """
        Stop the supervisor and its worker tree after cancellation.

        Parameters
        ----------
        process : asyncio.subprocess.Process
            Supervisor created in its own Windows process group.

        Returns
        -------
        None
            Wait for graceful shutdown or reap the process after forced termination.
        """
        if process.returncode is not None:
            return
        try:
            process.send_signal(signal.CTRL_BREAK_EVENT)
            await asyncio.wait_for(process.wait(), timeout=5)
            return
        except OSError:
            pass
        if process.returncode is None:
            taskkill = Path(os.environ["SYSTEMROOT"]) / "System32" / "taskkill.exe"
            try:
                killer = await asyncio.create_subprocess_exec(
                    str(taskkill),
                    "/F",
                    "/T",
                    "/PID",
                    str(process.pid),
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.DEVNULL,
                )
                await asyncio.wait_for(killer.wait(), timeout=5)
            finally:
                if process.returncode is None:
                    with suppress(ProcessLookupError):
                        process.kill()
                await process.wait()

    @classmethod
    async def __windowsServe(
        cls, argv: list[str], env: dict[str, str], root: Path,
    ) -> None:
        """
        Start and supervise the native Granian executable on Windows.

        Parameters
        ----------
        argv : list[str]
            Native arguments to the Python interpreter.
        env : dict[str, str]
            Child environment.
        root : Path
            Absolute project directory used by the supervisor and its workers.

        Returns
        -------
        None
            Wait for normal exit or propagate cancellation after cleanup.
        """
        process = await asyncio.create_subprocess_exec(
            *argv,
            cwd=root,
            env=env,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
        )
        try:
            status = await process.wait()
        except asyncio.CancelledError:
            await complete_on_cancel(cls.__stopWindowsProcess(process))
            raise
        if status:
            message = f"Granian exited with code {status}."
            raise RuntimeError(message)

    async def handle(self, app: IApplication) -> None:
        """
        Export or launch the development server with the current application.

        Parameters
        ----------
        app : IApplication
            Created application resolved through the command container.

        Returns
        -------
        None
            Start the supervisor or display the shell-quoted command.
        """
        sys.dont_write_bytecode = True
        os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
        options = self.__options(app)
        reload = not options.production and not self.getArgument("no_reload")
        if (
            os.name == "nt"
            and not reload
            and not self.getArgument("export")
            and self.__isDebugMode()
        ):
            await self.__embeddedServe(app, options)
            return
        argv, env = build_launch(app, options, reload=reload)
        if self.getArgument("export"):
            self.newLine()
            self.textInfoBold("Resolved Granian command")
            self.textInfo(
                "Run this command in PowerShell."
                if os.name == "nt"
                else "Run this command in your shell.",
            )
            self.textMuted(shell_command(argv, windows=os.name == "nt"))
            self.newLine()
            self.exitSuccess()
            return
        if os.name == "nt":
            await self.__windowsServe(argv, env, options.root)
        else:
            self.__unixServe(argv, env, options.root)
