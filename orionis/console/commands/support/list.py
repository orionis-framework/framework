# ruff: noqa: TC001, TC002
# Keep runtime reflection annotations and intentionally deferred imports.
"""
Display available commands and their usage information.

Include the interactive launcher alongside the standard CLI syntax.
"""

from rich.console import Console
from rich.panel import Panel
from orionis.console.base.command import BaseCommand
from orionis.console.core.contracts.reactor import IReactor
from orionis.console.core.reactor import _command_labels

# Show usage, an example, and the available command list heading.
_USAGE_HEADER: str = (
    "[bold cyan]Usage:[/]\n  orionis <command> <params/flags>\n\n"
    "[bold cyan]Example:[/]\n  orionis make:http-controller --help\n\n"
    "[bold cyan]Interactive explorer:[/]  orionis reactor\n\n"
    "[bold cyan]Available Commands:[/]\n"
)
"""
Show usage, an example, and the available command list heading.
"""

# Show the help option after the registered commands.
_USAGE_FOOTER: str = (
    "\n[bold cyan]Options:[/]\n  -h, --help    Show this help message and exit"
)
"""
Show the help option after the registered commands.
"""


class HelpCommand(BaseCommand):
    # Control whether this command includes timestamps in its output.
    """
    Display available commands and their usage information.

    Read descriptions from the active command registry.
    """

    timestamps: bool = False
    """
    Control whether this command includes timestamps in its output.
    """

    # Identify the command in the CLI registry.
    signature: str = "list"
    """
    Identify the command in the CLI registry.
    """

    # Describe the information displayed by this command.
    description: str = "Show available commands and usage."
    """
    Describe the information displayed by this command.
    """

    # Reactor reads this concrete signature to inject the two services.
    async def handle(  # pyright: ignore[reportIncompatibleMethodOverride]
        self,
        reactor: IReactor,
        console: Console,
    ) -> None:
        """
        Display usage information and available commands for the Orionis CLI.

        Parameters
        ----------
        reactor : orionis.console.core.contracts.reactor.IReactor
            Reactor providing the visible command signatures and descriptions.
        console : orionis.console.Console
            Rich console instance for output.

        Returns
        -------
        None
            This method outputs help information to the console and returns None.
        """
        pairs = await _command_labels(reactor)
        max_sig_len = max((len(sig) for sig, _ in pairs), default=0)

        # Format one aligned help row for each registered command.
        rows: list[str] = [
            f"  [bold yellow]{sig:<{max_sig_len}}[/]  {desc}\n" for sig, desc in pairs
        ]
        usage = _USAGE_HEADER + "".join(rows) + _USAGE_FOOTER

        # Build the panel containing usage information and command rows.
        panel = Panel(
            usage,
            title="[bold green]Orionis CLI[/]",
            expand=False,
            border_style="bright_blue",
            padding=(1, 2),
        )

        # Display the help panel between blank lines.
        console.print()
        console.print(panel)
        console.print()
