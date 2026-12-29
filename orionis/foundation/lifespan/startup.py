# ruff: noqa: S104
# Keep the existing boundary behavior and deliberately shaped fixtures.
"""Provide foundation lifespan operations.

Includes ``before_startup_orionis_generator``, ``after_startup_orionis_generator``,
``startup_orionis_generator``.
"""

from __future__ import annotations
import asyncio
import os
from typing import TYPE_CHECKING
from orionis.console.debugging import debugger_status
from orionis.support.facades.datetime import DateTime
from rich.console import Console
from rich.panel import Panel
from rich.text import Text

if TYPE_CHECKING:
    from collections.abc import Generator
    from orionis.foundation.contracts.application import IApplication

# Shared terminal output interface reused across all startup display functions
_console = Console()
"""Shared terminal output interface reused across all startup display functions."""

_ADDRESS_STYLE = "bold cyan"
"""
Highlight local endpoints in the development server panel.
"""

# Pre-built static splash panel displayed before server initialization begins
_BEFORE_STARTUP_PANEL: Panel = Panel(
    Text("⚡ Starting the Orionis server...", style="bold green"),
    title="Orionis Startup",
    border_style="green",
    padding=(1, 1),
)
"""Pre-built static splash panel displayed before server initialization begins."""

# Mapping of GRANIAN_INTERFACE values to their human-readable display labels
_INTERFACE_LABELS: dict[str, str] = {
    "rsgi": "🦀 RSGI: Rust Network Protocol Servers",
    "asgi": "⚡ ASGI: Asynchronous Server Gateway Interface",
    "default": "🔧 Auto-detected",
}
"""Mapping of GRANIAN_INTERFACE values to their human-readable display labels."""


def before_startup_orionis_generator() -> None:
    """
    Render a brief startup panel before the server begins accepting requests.

    Returns
    -------
    None
        Leave the startup panel visible while lifecycle hooks execute.
    """
    _console.print(_BEFORE_STARTUP_PANEL)


def after_startup_orionis_generator(host: str, port: int) -> None:
    """
    Render the server status panel after a successful startup.

    Parameters
    ----------
    host : str
        Hostname used to bind the server.
    port : int
        Port number used to bind the server.

    Returns
    -------
    None
        Prints the status panel to stdout and returns nothing.
    """
    # Clear the terminal and print a blank line for spacing
    _console.clear()
    _console.line()
    dt_now = DateTime.now()
    now: str = dt_now.strftime("%Y-%m-%d %H:%M:%S")
    tz = dt_now.tzname()
    pid: int = os.getpid()

    # Keep the browser origin identical to the one authorized by Vite.
    host = os.environ.get("GRANIAN_HOST", host)
    service_port = os.environ.get("GRANIAN_PORT", str(port))
    if host == "0.0.0.0":
        host = "localhost"
    elif ":" in host and not host.startswith("["):
        host = f"[{host}]"

    # Resolve the active event loop name and server interface label
    loop = asyncio.get_running_loop()
    _cls = type(loop)
    loop_name = f"{_cls.__module__.title()}.{_cls.__name__.title()}"
    interface = _INTERFACE_LABELS.get(os.environ.get("GRANIAN_INTERFACE", "default"))

    # Use the managed listener after port selection, including automatic ports.
    vite_row: tuple[tuple[str, str], ...] = ()
    if vite_origin := os.environ.get("ORIONIS_SERVE_VITE_ORIGIN"):
        from orionis.vite.development.marker import local_origin  # noqa: PLC0415

        if local_origin(vite_origin):
            vite_row = (
                ("⚡ Vite HMR: ", "white"),
                (f"{vite_origin}/\n", _ADDRESS_STYLE),
            )

    debugger_row: tuple[tuple[str, str], ...] = ()
    if debugger := debugger_status.get():
        debugger_row = (
            ("🐞 Python Debugger: ", "white"),
            (f"{debugger} (Python reload disabled)\n", _ADDRESS_STYLE),
        )

    # Assemble the rich panel content
    panel_content: Text = Text.assemble(
        (" 🚀 Orionis HTTP Server \n", "bold white on green"),
        ("\n", ""),
        ("✅ The HTTP server has started successfully.\n", "bold green"),
        ("🔗 Service running at: ", "white"),
        (f"http://{host}:{service_port}\n", _ADDRESS_STYLE),  # NOSONAR
        *vite_row,
        *debugger_row,
        (f"🕒 Started at: {tz} - {now}   ", "dim"),
        (f"🆔 PID: {pid}\n", "dim"),
        ("⚡ Orionis Loop: ", "cyan"),
        (f"{loop_name}\n", "bold magenta"),
        ("🌐 Server Interface: ", "cyan"),
        (f"{interface}\n", "bold magenta"),
        ("\n", ""),
        ("🛑 To stop the server, press ", "white"),
        ("Ctrl+C", "bold yellow"),
    )

    _console.print(
        Panel(
            panel_content,
            border_style="green",
            padding=(1, 2),
        ),
    )
    _console.line()


def startup_orionis_generator(app: IApplication) -> Generator[None]:
    """
    Yield control between the pre- and post-startup display steps.

    Parameters
    ----------
    app : orionis.IApplication
        Application instance used to read config values and mode flags.

    Returns
    -------
    collections.abc.Generator[None, None, None]
        Yields once; pre-startup runs before the yield, post-startup after.
    """
    # Only show panels in debug mode outside of production
    print_panel: bool = app.isDebug() and not app.isProduction()

    if print_panel:
        before_startup_orionis_generator()

    yield

    if print_panel:
        after_startup_orionis_generator(
            host="127.0.0.1",
            port=8000,
        )
