# ruff: noqa: PLC0415, TC001
# Defer the debugger's server SDK and retain runtime injection annotations.
"""
Run the development server within the application's console lifecycle.

The launcher waits for HTTP shutdown before returning to the CLI kernel.
"""

import asyncio
import os
import sys
from contextlib import nullcontext
from typing import ClassVar
from orionis.console.args.argument import Argument
from orionis.console.base.command import BaseCommand
from orionis.console.commands.serve.launch import (
    ServeOptionError,
    ServeOptions,
    build_launch,
    shell_command,
)
from orionis.console.commands.serve.supervisor import (
    debugger_environment,
    shutdown_signals,
    supervise,
)
from orionis.console.debugging import Debugger, DebuggerError
from orionis.foundation.contracts.application import IApplication
from orionis.support.concurrency import complete_on_cancel
from orionis.support.types.sentinel import MISSING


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
            help="Override APP_HOST for the Orionis listener.",
            dest="host",
            default=MISSING,
            required=False,
        ),
        Argument(
            name_or_flags=["--port", "-p"],
            type_=int,
            help="Override APP_PORT for the Orionis listener.",
            dest="port",
            default=MISSING,
            required=False,
        ),
        Argument(
            name_or_flags=["--hot"],
            help="Start Vite with hot module replacement alongside Orionis.",
            action="store_true",
            default=False,
        ),
        Argument(
            name_or_flags=["--vite-port"],
            type_=int,
            help="Override VITE_PORT for --hot (1-65535). Default: automatic.",
            dest="vite_port",
            default=None,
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
            name_or_flags=["--debugger"],
            help="Enable local debugpy breakpoints and disable Python reload.",
            action="store_true",
            default=False,
        ),
        Argument(
            name_or_flags=["--debug-port"],
            type_=int,
            help="Set the loopback port for --debugger (1-65535). Default: 5678.",
            dest="debug_port",
            default=None,
        ),
        Argument(
            name_or_flags=["--debug-wait"],
            help="Wait for the editor before starting HTTP. Requires --debugger.",
            action="store_true",
            dest="debug_wait",
            default=False,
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
                for key in (
                    "host",
                    "port",
                    "interface",
                    "log_enabled",
                    "hot",
                    "vite_port",
                    "debugger",
                    "debug_port",
                    "debug_wait",
                )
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

    def __developmentError(
        self,
        app: IApplication,
        options: ServeOptions,
    ) -> str | None:
        """
        Check developer tools before starting any listener.

        Parameters
        ----------
        app : IApplication
            Application supplying the development and debug settings.
        options : ServeOptions
            Resolved backend address and port.

        Returns
        -------
        str or None
            A CLI diagnostic for an invalid combination, otherwise None.
        """
        port = self.getArgument("vite_port")
        hot = self.getArgument("hot")
        if not hot and port is not None:
            return "--vite-port requires --hot."
        if not hot and options.debug_port is None:
            return None
        flag = "--debugger" if options.debug_port is not None else "--hot"
        if self.getArgument("export"):
            return f"{flag} cannot be combined with --export."
        from orionis.vite.assets.paths import local_development

        if not local_development(app):
            return f"{flag} requires the development environment with debug enabled."
        if options.vite_port == options.port:
            source = "--vite-port" if port is not None else "VITE_PORT"
            return f"{source} must differ from the Orionis port."
        return None

    # Reactor injects the application from the concrete command signature.
    async def handle(  # pyright: ignore[reportIncompatibleMethodOverride]
        self,
        app: IApplication,
    ) -> int:
        """
        Export or launch the development server with the current application.

        Parameters
        ----------
        app : IApplication
            Created application resolved through the command container.

        Returns
        -------
        int
            Server exit status or one for invalid options or debugger startup errors.
        """
        sys.dont_write_bytecode = True
        os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
        try:
            options = self.__options(app)
            if error := self.__developmentError(app, options):
                raise ServeOptionError(error)
        except ServeOptionError as exc:
            self.error(str(exc), timestamp=False)
            return 1
        reload = (
            not options.production
            and options.debug_port is None
            and not self.getArgument("no_reload")
        )
        if self.getArgument("export"):
            argv, _ = build_launch(app, options, reload=reload)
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
            return 0
        stop = asyncio.Event()
        force = asyncio.Event()
        session = (
            Debugger(
                options.debug_port,
                wait=bool(self.getArgument("debug_wait")),
            ).session(self, stop)
            if options.debug_port is not None
            else nullcontext()
        )
        try:
            with shutdown_signals(stop, force):
                async with session:
                    if stop.is_set():
                        return 0
                    return await self.__serve(app, options, stop, force, reload=reload)
        except DebuggerError as exc:
            self.error(str(exc), timestamp=False)
            return 1

    async def __serve(
        self,
        app: IApplication,
        options: ServeOptions,
        stop: asyncio.Event,
        force: asyncio.Event,
        *,
        reload: bool,
    ) -> int:
        """
        Run the HTTP backend alongside the requested frontend services.

        Parameters
        ----------
        app : IApplication
            Created application to serve.
        options : ServeOptions
            Validated listener settings.
        stop : asyncio.Event
            Graceful shutdown signal shared by both services.
        force : asyncio.Event
            Repeated interrupt for the worker supervisor.
        reload : bool
            Whether to watch Python sources for changes.

        Returns
        -------
        int
            Backend exit status or one for a Vite failure.
        """
        hot = self.getArgument("hot")
        if not hot and not options.production and getattr(app, "routePages", ()):
            from orionis.inertia.client.build import prepare_frontend

            await asyncio.to_thread(prepare_frontend, app)
        if stop.is_set():
            return 0

        async def run_backend(vite_origin: str | None = None) -> int:
            """
            Run the backend inside the active development server lifetime.

            Parameters
            ----------
            vite_origin : str or None, optional
                Verified local origin for the managed Vite server.

            Returns
            -------
            int
                Embedded server or worker supervisor exit status.
            """
            if options.debug_port is not None or (
                os.name == "nt" and not reload and self.__isDebugMode()
            ):
                from orionis.console.commands.serve.worker import serve_embedded

                with debugger_environment(options, vite_origin):
                    await serve_embedded(app, options, stop)
                return 0
            return await complete_on_cancel(
                supervise(
                    app,
                    options,
                    reload=reload,
                    stop=stop,
                    force=force,
                    vite_origin=vite_origin,
                ),
                on_cancel=stop.set,
            )

        if not hot:
            return await run_backend()
        from orionis.vite.development.hot import HotServerError, hot_server

        try:
            async with hot_server(
                app,
                host=options.host,
                port=options.port,
                vite_port=options.vite_port,
                stop=stop,
            ) as vite_origin:
                if stop.is_set():
                    return 0
                return await run_backend(vite_origin)
        except HotServerError as exc:
            self.error(str(exc), timestamp=False)
            return 1
