# ruff: noqa: TC001
# Keep runtime reflection annotations and intentionally deferred imports.
"""Generate a migration named for its creation date and time."""

from orionis.console.commands.make._base import MakeStubCommand
from orionis.foundation.contracts.application import IApplication


class MakeDatabaseMigration(MakeStubCommand):
    """Generate a migration named for its creation date and time."""

    timestamps: bool = False
    """Timestamps flag used by ``MakeDatabaseMigration``."""
    signature: str = "make:database-migration"
    """Signature identifier: ``make:database-migration``."""
    description: str = "Creates a timestamped database migration."
    """Description identifier: ``Creates a timestamped database migration.``."""
    template_name: str = "database_migration"
    """Template name identifier: ``database_migration``."""
    path_key: str = "database_migrations"
    """Path key identifier: ``database_migrations``."""
    success_label: str = "Database migration"
    """Success label identifier: ``Database migration``."""
    timestamp_prefix = "m"
    """Prefix for timestamped migration modules."""

    def createFiles(
        self,
        app: IApplication,
        name: str,
    ) -> tuple[tuple[str, str], ...]:
        """
        Create a migration with a timestamp from the application timezone.

        Parameters
        ----------
        app : orionis.IApplication
            Application that resolves the migrations directory.
        name : str
            Migration name and optional nested directory path.

        Returns
        -------
        tuple[tuple[str, str], ``...``]
            Label and application-relative path of the new migration.

        Raises
        ------
        ValueError
            If the migration name cannot form a Python module name.
        """
        # Migration class names capitalize each underscore-delimited word.
        return super().createFiles(app, name.lower())
