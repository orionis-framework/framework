# ruff: noqa: PYI021
# Keep public facade methods documented alongside their static signatures.
"""Declare the typed facade for the database query builder."""

from orionis.orm.schema.table import TableDefinition
from orionis.container.facades.facade import Facade
from orionis.database.contracts.transaction import ITransaction
from orionis.orm.contracts.query_builder import IQueryBuilder
from orionis.orm.contracts.raw_builder import IRawQueryBuilder

class DB(Facade):
    """Run table queries, SQL statements and transactions by connection."""

    @classmethod
    def getFacadeAccessor(cls) -> type[IQueryBuilder]:
        """Return the container key for the database query builder.

        Returns
        -------
        type[IQueryBuilder]
            The ``IQueryBuilder`` interface registered with the application.
        """

    @classmethod
    async def resolve(cls, *args: object, **kwargs: object) -> IQueryBuilder:
        """Resolve the database query builder from the application container.

        Parameters
        ----------
        *args : object
            Positional arguments passed to the container when resolving the service.
        **kwargs : object
            Named arguments passed to the container when resolving the service.

        Returns
        -------
        IQueryBuilder
            The database query builder bound to the active application.
        """

    @classmethod
    def connection(cls, name: str | None = None) -> IQueryBuilder:
        """Return a gateway scoped to the connection with the given name.

        Parameters
        ----------
        name : str | None, optional
            Connection name as declared in the database configuration, or ``None``
            for the default connection.

        Returns
        -------
        IQueryBuilder
            Gateway bound to the requested connection.
        """

    @classmethod
    def table(
        cls,
        name: str | TableDefinition,
        *,
        alias: str | None = None,
        connection: str | None = None,
    ) -> IRawQueryBuilder:
        """Build a fluent, model-less query over a plain table name.

        Parameters
        ----------
        name : str | TableDefinition
            Logical table name or its schema with typed columns.
        alias : str | None, optional
            Alias the table is referred to by inside the query.
        connection : str | None, optional
            Named connection to run the query against. Defaults to the connection
            this gateway is scoped to.

        Returns
        -------
        IRawQueryBuilder
            Fluent, model-less query builder over the table.
        """

    @classmethod
    def getDefaultName(cls) -> str:
        """Return the name of the default connection.

        Returns
        -------
        str
            Name of the connection used when none is specified.
        """

    @classmethod
    def setDefaultName(cls, name: str) -> None:
        """Change the connection used when none is specified.

        Parameters
        ----------
        name : str
            Connection name as declared in the database configuration.

        Returns
        -------
        None
            Subsequent queries use this connection unless another is selected.
        """

    @classmethod
    async def select(
        cls,
        sql: str,
        bindings: dict[str, object] | None = None,
        name: str | None = None,
    ) -> list[dict[str, object]]:
        """Run a raw SELECT statement and return its rows.

        Parameters
        ----------
        sql : str
            Raw SQL using named ``:param`` placeholders.
        bindings : dict[str, object] | None, optional
            Values bound to the placeholders of the statement.
        name : str | None, optional
            Named connection to run the statement on. Defaults to the connection
            this gateway is scoped to.

        Returns
        -------
        list[dict[str, object]]
            One dictionary per row keyed by column name.
        """

    @classmethod
    async def execute(
        cls,
        sql: str,
        bindings: dict[str, object] | None = None,
        name: str | None = None,
    ) -> int:
        """Run a raw data-modifying statement and return the affected rows.

        Parameters
        ----------
        sql : str
            Raw SQL using named ``:param`` placeholders.
        bindings : dict[str, object] | None, optional
            Values bound to the placeholders of the statement.
        name : str | None, optional
            Named connection to run the statement on. Defaults to the connection
            this gateway is scoped to.

        Returns
        -------
        int
            Number of affected rows.
        """

    @classmethod
    async def statement(
        cls,
        sql: str,
        bindings: dict[str, object] | None = None,
        name: str | None = None,
    ) -> bool:
        """Run a raw statement without inspecting its result.

        Parameters
        ----------
        sql : str
            Raw SQL statement, typically DDL or a maintenance command.
        bindings : dict[str, object] | None, optional
            Values bound to the placeholders of the statement.
        name : str | None, optional
            Named connection to run the statement on. Defaults to the connection
            this gateway is scoped to.

        Returns
        -------
        bool
            ``True`` when the statement executes without errors.
        """

    @classmethod
    async def beginTransaction(cls, name: str | None = None) -> None:
        """Begin a transaction, or a savepoint when one is already active.

        Parameters
        ----------
        name : str | None, optional
            Named connection to start the transaction on, or ``None`` for the
            default connection.

        Returns
        -------
        None
            The selected connection opens a transaction or nested savepoint.
        """

    @classmethod
    async def commit(cls, name: str | None = None) -> None:
        """Commit the innermost active transaction or savepoint.

        Parameters
        ----------
        name : str | None, optional
            Named connection to commit, or ``None`` for the default connection.

        Returns
        -------
        None
            The innermost transaction or savepoint is committed.
        """

    @classmethod
    async def rollback(cls, name: str | None = None) -> None:
        """Roll back the innermost active transaction or savepoint.

        Parameters
        ----------
        name : str | None, optional
            Named connection to roll back, or ``None`` for the default connection.

        Returns
        -------
        None
            Changes since the current transaction or savepoint are discarded.
        """

    @classmethod
    def transaction(cls, name: str | None = None) -> ITransaction:
        """Return a transaction usable as an async context manager.

        Parameters
        ----------
        name : str | None, optional
            Named connection the transaction runs against, or ``None`` for the
            default connection.

        Returns
        -------
        ITransaction
            Context manager committing on success and rolling back on error.
        """
