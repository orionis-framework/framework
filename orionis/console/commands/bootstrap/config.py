# ruff: noqa: TC001
# Keep runtime reflection annotations and intentionally deferred imports.
"""
Restore missing application configuration files.

Use the official manifest and the templates shipped with this release.
"""

from typing import ClassVar
from orionis.console.args.argument import Argument
from orionis.console.commands.bootstrap._base import BootstrapCommand
from orionis.console.commands.bootstrap._config import ConfigBootstrapper
from orionis.foundation.contracts.application import IApplication


class BootstrapConfigCommand(BootstrapCommand):
    """
    Restore missing files from official configuration templates.

    Applications can select one module or restore all missing configuration.
    """

    signature = "bootstrap:config"
    """
    Identify the Reactor command used to restore configuration.
    """
    description = "Restore missing configuration from the skeleton and release."
    """
    Describe recovery from the official master branch and the installed release.
    """
    arguments: ClassVar[list[Argument]] = [
        Argument(
            name_or_flags="file",
            type_=str,
            nargs="?",
            default=None,
            help=(
                "Configuration name without .py (for example, app or database). "
                "Omit to restore all missing files from master and this release."
            ),
        ),
    ]
    """
    Accept an optional configuration module name.
    """

    def bootstrap(self, app: IApplication) -> list[tuple[str, str]]:
        """
        Recover missing configuration without replacing existing files.

        Parameters
        ----------
        app : orionis.IApplication
            Application providing the effective config path.

        Returns
        -------
        list[tuple[str, str]]
            Completed resource actions.
        """
        # Recover the requested file, or all missing official configuration.
        return ConfigBootstrapper(app).bootstrap(self.getArgument("file"))
