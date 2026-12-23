# ruff: noqa: PLC0415, TC001
# Defer the debugger's server SDK and retain runtime injection annotations.
"""
Run the development server within the application's console lifecycle.

The launcher waits for HTTP shutdown before returning to the CLI kernel.
"""

import asyncio
import os
import sys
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

    def __hotError(self, app: IApplication, options: ServeOptions) -> str | None:
        """
        Check requested Vite options before starting either server.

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
        if not self.getArgument("hot"):
            return "--vite-port requires --hot." if port is not None else None
        if self.getArgument("export"):
            return "--hot cannot be combined with --export."
        from orionis.vite.assets.paths import local_development

        if not local_development(app):
            return "--hot requires the development environment with debug enabled."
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
            Server exit status, zero for an export or one for invalid Vite options.
        """
        sys.dont_write_bytecode = True
        os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
        try:
            options = self.__options(app)
            if error := self.__hotError(app, options):
                raise ServeOptionError(error)
        except ServeOptionError as exc:
            self.error(str(exc), timestamp=False)
            return 1
        reload = not options.production and not self.getArgument("no_reload")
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
        hot = self.getArgument("hot")
        if not hot and not options.production and getattr(app, "routePages", ()):
            from orionis.inertia.client.build import prepare_frontend

            await asyncio.to_thread(prepare_frontend, app)
        stop = asyncio.Event()
        force = asyncio.Event()

        async def run_backend(vite_origin: str | None = None) -> int:
            """Run the backend inside the active development server lifetime.

            Parameters
            ----------
            vite_origin : str or None, optional
                Verified local origin for the managed Vite server.

            Returns
            -------
            int
                Embedded server or worker supervisor exit status.
            """
            if os.name == "nt" and not reload and self.__isDebugMode():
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

        with shutdown_signals(stop, force):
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
