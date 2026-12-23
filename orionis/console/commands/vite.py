"""Expose the public disk and asset paths to the Vite plugin."""

import json
from typing import ClassVar
from orionis.console.args.argument import Argument
from orionis.console.base.command import BaseCommand
from orionis.vite.assets.paths import VitePaths  # noqa: TC001 - Reactor injects paths.


class VitePathsCommand(BaseCommand):
    """Report the locations shared by the Jinja and Inertia Vite plugins."""

    signature = "vite:paths"
    """Identify the command used by the Vite plugin."""
    description = "Show Vite asset paths for the current application."
    """Describe the path query in the command catalogue."""
    timestamps = False
    """Keep stdout machine-readable."""
    arguments: ClassVar[list[Argument]] = [
        Argument(
            name_or_flags=["--json"],
            action="store_true",
            dest="as_json",
            help="Write compact JSON for the Vite plugin.",
        ),
    ]
    """Select the JSON layout."""

    # Reactor inspects each concrete signature to inject the declared services.
    def handle(  # pyright: ignore[reportIncompatibleMethodOverride]
        self,
        paths: VitePaths,
    ) -> int:
        """Write only the frontend path contract to standard output.

        Parameters
        ----------
        paths : VitePaths
            Public disk, build directory and marker resolved by Orionis.

        Returns
        -------
        int
            Zero after writing the path document.
        """
        indent = None if self.getArgument("as_json") else 2
        print(json.dumps(paths.asDict(), indent=indent))  # noqa: T201 - JSON protocol
        return 0
