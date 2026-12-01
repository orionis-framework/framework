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
    ServeOptions,
    build_launch,
    shell_command,
)
from orionis.console.commands.serve.supervisor import shutdown_signals, supervise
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

    async def handle(self, app: IApplication) -> int:
        """
        Export or launch the development server with the current application.

        Parameters
        ----------
        app : IApplication
            Created application resolved through the command container.

        Returns
        -------
        int
            Return the server's exit status or zero after exporting the command.
        """
        sys.dont_write_bytecode = True
        os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
        options = self.__options(app)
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
        stop = asyncio.Event()
        force = asyncio.Event()
        with shutdown_signals(stop, force):
            if os.name == "nt" and not reload and self.__isDebugMode():
                from orionis.console.commands.serve.worker import serve_embedded

                await serve_embedded(app, options, stop)
                return 0
            return await complete_on_cancel(
                supervise(
                    app, options, reload=reload, stop=stop, force=force,
                ),
                on_cancel=stop.set,
            )
