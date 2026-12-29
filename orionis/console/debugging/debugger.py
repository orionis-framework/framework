"""
Manage a local debugpy session for a single console process.

The editor may attach before or after the command starts serving.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, suppress
from contextvars import ContextVar
from dataclasses import dataclass
from importlib import import_module
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Callable
    from orionis.console.output.contracts.console import IConsole

_HOST = "127.0.0.1"
"""
Restrict debugger access independently of the application bind address.
"""

debugger_status: ContextVar[str | None] = ContextVar("debugger_status", default=None)
"""
Share the current session label with the HTTP startup panel.
"""


class DebuggerError(RuntimeError):
    """
    Report a debugger startup failure suitable for the command line.

    Preserve the original exception as the cause for troubleshooting.
    """


@dataclass(frozen=True, slots=True)
class Debugger:
    """
    Attach an editor to the current Python interpreter.

    Attributes
    ----------
    port : int
        Validated loopback port for a new session.
    wait : bool
        Delay application work until the editor connects.
    """

    port: int
    wait: bool

    def _listen(self) -> Callable[[], bool] | None:
        """
        Reuse an attached editor or start a process-scoped listener.

        Returns
        -------
        callable or None
            Connection probe for a new listener or None for an attached editor.

        Raises
        ------
        DebuggerError
            If the optional package is missing or the adapter cannot start.
        """
        try:
            sdk = import_module("debugpy")
        except ImportError as exc:
            message = "The Python debugger is not installed. Run: uv add --dev debugpy"
            raise DebuggerError(message) from exc

        try:
            if sdk.is_client_connected():
                return None
            # Keep Vite and unrelated child processes outside the debug session.
            sdk.configure(subProcess=False)
            sdk.listen((_HOST, self.port))
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            message = f"Could not start debugpy on {_HOST}:{self.port}. "
            message += "Check for an existing debugger or choose another --debug-port."
            raise DebuggerError(message) from exc
        return sdk.is_client_connected

    @asynccontextmanager
    async def session(
        self,
        console: IConsole,
        stop: asyncio.Event,
    ) -> AsyncGenerator[None]:
        """
        Report the editor connection without blocking the event loop.

        Parameters
        ----------
        console : IConsole
            Destination for debugger diagnostics.
        stop : asyncio.Event
            Shutdown request shared with the command.

        Yields
        ------
        None
            Let the caller check for shutdown before starting application work.
        """
        connected = self._listen()
        console.textInfoBold("Python Debugger")
        if connected is None:
            console.textSuccess("Reusing the attached debugger.")
            with debugger_status.set("Editor attached"):
                yield
            return

        address = f"{_HOST}:{self.port}"
        console.textInfo(f"debugpy listening on {address}")
        if self.wait:
            console.textMuted("Waiting for debugger. Press Ctrl+C to cancel.")
        with debugger_status.set(address):
            watcher = asyncio.create_task(_watch_connection(connected, stop, console))
            try:
                if self.wait:
                    await watcher
                yield
            finally:
                watcher.cancel()
                with suppress(asyncio.CancelledError):
                    await watcher


async def _watch_connection(
    connected: Callable[[], bool],
    stop: asyncio.Event,
    console: IConsole,
) -> None:
    """
    Wait for a client or a shutdown signal without a blocking debugpy thread.

    Parameters
    ----------
    connected : callable
        Check whether an editor has attached.
    stop : asyncio.Event
        Stop waiting on command shutdown.
    console : IConsole
        Destination for the connection notice.

    Returns
    -------
    None
        Report the first connection and stop polling.
    """
    while not stop.is_set():
        if connected():
            console.textSuccess("Debugger connected successfully.")
            return
        await asyncio.sleep(0.1)
