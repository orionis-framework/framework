# ruff: noqa: PLC0415, TC001
# Keep runtime reflection annotations and intentionally deferred imports.
"""Create the framework authentication tables without removing data."""

from itertools import combinations
from orionis.console.base.command import BaseCommand
from orionis.database.contracts.connection_manager import IConnectionManager
from orionis.database.exceptions import DatabaseException, QueryException
from orionis.foundation.config.auth.entities.jwt import Jwt
from orionis.foundation.contracts.application import IApplication
from orionis.orm.schema.table import TableDefinition


def _validate_tables(tables: tuple[TableDefinition, ...]) -> None:
    """
    Reject names that can refer to the same physical authentication table.

    Parameters
    ----------
    tables : tuple of orionis.orm.schema.TableDefinition
        Tables to be created on one connection.

    Returns
    -------
    None
        Return after checking every pair of names on this connection.

    Raises
    ------
    orionis.database.QueryException
        If two definitions can refer to the same table on the schema search path.
    """
    for left, right in combinations(tables, 2):
        if left.name.casefold() == right.name.casefold() and (
            left.schema is None or right.schema is None
            or left.schema.casefold() == right.schema.casefold()
        ):
            message = (
                "Authentication storage table names must be distinct, ignoring case."
            )
            raise QueryException(message)


class AuthMigrateCommand(BaseCommand):
    """Create the framework authentication tables without removing data."""

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    timestamps: bool = False
    """Print migration messages without timestamps."""
    signature: str = "auth:migrate"
    """Register the command as ``auth:migrate``."""
    description: str = (
        "Create auth tables and explicitly enabled JWT refresh storage."
    )
    """Describe the tables created by the command."""

    async def handle(self, app: IApplication, manager: IConnectionManager) -> int:
        """
        Create the authentication tables and any enabled issuer's refresh tables.

        Parameters
        ----------
        app : orionis.IApplication
            Application supplying token, password-reset and JWT storage settings.
        manager : orionis.database.contracts.IConnectionManager
            Manager resolving the default and configured JWT connections.

        Returns
        -------
        int
            Zero on success or one if database or table validation fails.
        """
        from orionis.auth.authorization.schema import build_authorization_tables
        from orionis.auth.passwords.schema import build_password_reset_table
        from orionis.auth.tokens.schema import build_tokens_table

        try:
            connection = manager.connection()
            if not connection.supportsUniqueConstraints():
                message = "Authentication storage requires enforced unique constraints."
                raise QueryException(message)
            token_table: str = (
                app.config("auth.tokens.table") or "personal_access_tokens"
            )
            reset_table: str = (
                app.config("auth.passwords.table") or "password_reset_tokens"
            )
            tables = (
                *build_authorization_tables(),
                build_tokens_table(token_table),
                build_password_reset_table(reset_table),
            )
            groups = {connection.getName(): tables}
            jwt = Jwt.fromConfig(app.config("auth.jwt"))
            if jwt.enabled and jwt.private_key is not None:
                from orionis.auth.jwt.storage import build_jwt_tables

                jwt_connection = manager.connection(jwt.connection)
                if not jwt_connection.supportsUniqueConstraints():
                    message = (
                        "JWT refresh storage requires enforced unique constraints."
                    )
                    raise QueryException(message)
                name = jwt_connection.getName()
                groups[name] = (*groups.get(name, ()), *build_jwt_tables(jwt))
            for definitions in groups.values():
                _validate_tables(definitions)
            for name, definitions in groups.items():
                target = manager.connection(name)
                for table in definitions:
                    await target.createTable(table)
        except DatabaseException as error:
            self.error(str(error), timestamp=False)
            return 1
        self.success("Auth tables migrated successfully.", timestamp=False)
        return 0
