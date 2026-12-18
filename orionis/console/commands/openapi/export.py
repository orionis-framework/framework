# ruff: noqa: TC001
# The application container resolves these annotations at runtime.
"""Expose OpenAPI generation without loading it during command discovery."""

from typing import ClassVar
from orionis.console.args.argument import Argument
from orionis.console.base.command import BaseCommand
from orionis.foundation.contracts.application import IApplication
from orionis.http.routes.loader import RouteLoader


class OpenApiExportCommand(BaseCommand):
    """Export or check a deterministic description of the compiled HTTP routes."""

    timestamps = False
    """Keep command output independent of the application clock."""
    signature = "openapi:export"
    """Register the OpenAPI export command."""
    description = "Export or check an OpenAPI 3.2.1 document for this application."
    """Describe this command in Reactor."""
    arguments: ClassVar[list[Argument]] = [
        Argument(
            name_or_flags="--audience", choices=("internal", "public"),
            default="internal", help="Select routes. Public requires strict checks.",
        ),
        Argument(
            name_or_flags="--title", default=None,
            help="API title. Defaults to app.name or API.",
        ),
        Argument(
            name_or_flags="--api-version", default=None,
            help="API version. Required for public.",
        ),
        Argument(
            name_or_flags="--server", default=None,
            help="HTTP(S) base URL or origin-relative path.",
        ),
        Argument(
            name_or_flags="--output", default=None,
            help="JSON output path. Defaults to private application storage.",
        ),
        Argument(
            name_or_flags="--strict", action="store_true", default=False,
            help="Fail on unresolved contracts and empty inventories.",
        ),
        Argument(
            name_or_flags="--check", action="store_true", default=False,
            help="Compare with the existing JSON file without changing it.",
        ),
        Argument(
            name_or_flags="--report", action="store_true", default=False,
            help="Write a separate report.json in private application storage.",
        ),
        Argument(
            name_or_flags="--ui-assets", metavar="DIR", default=None,
            help="Build a read-only site from local swagger-ui-dist 5.36.0 assets.",
        ),
    ]
    """Declare the stable command-line options for cached and fresh discovery."""

    async def handle(self, app: IApplication, route_loader: RouteLoader) -> int:
        """Inspect the application once and produce the requested local artifacts.

        Parameters
        ----------
        app : orionis.IApplication
            Bootstrapped application with its configuration and storage paths.
        route_loader : orionis.http.routes.loader.RouteLoader
            Source of the compiled route table, including restored routes.

        Returns
        -------
        int
            Zero on success, one on a contract error or mismatch, two on invalid
            options, or three on a loading or storage failure.
        """
        from orionis.console.commands.openapi._run import export_routes  # noqa: PLC0415

        return export_routes(self, app, route_loader)
