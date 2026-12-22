# ruff: noqa: PYI021
# Keep public facade methods documented alongside their static signatures.
"""Declare the typed facade for the database schema service."""

from collections.abc import Awaitable
from contextlib import AbstractAsyncContextManager
from typing import Protocol
from orionis.container.facades.facade import Facade
from orionis.database.contracts.schema import ISchema
from orionis.database.schema.blueprint import Blueprint
from orionis.database.schema.table_creation import TableCreation
from orionis.orm.model import Model
from orionis.orm.schema.table import TableDefinition

class _TableCreationDispatch(
    Awaitable[TableCreation],
    AbstractAsyncContextManager[Blueprint, bool],
    Protocol,
):
    """Expose table creation as an awaitable and an async blueprint context."""

class Schema(Facade):
    """Create and drop tables on the selected connection."""

    @classmethod
    def getFacadeAccessor(cls) -> type[ISchema]:
        """Return the container key for the database schema service.

        Returns
        -------
        type[ISchema]
            The ``ISchema`` interface registered with the application.
        """

    @classmethod
    async def resolve(cls, *args: object, **kwargs: object) -> ISchema:
        """Resolve the database schema service from the application container.

        Parameters
        ----------
        *args : object
            Positional arguments passed to the container when resolving the service.
        **kwargs : object
            Named arguments passed to the container when resolving the service.

        Returns
        -------
        ISchema
            The database schema service bound to the active application.
        """

    @classmethod
    def connection(cls, name: str | None = None) -> Awaitable[ISchema]:
        """Set the connection name for schema operations.

        Parameters
        ----------
        name : str | None, optional
            The connection name to use, by default None.

        Returns
        -------
        Awaitable[ISchema]
            The current Schema instance for method chaining.
        """

    @classmethod
    def create(cls, name: str) -> _TableCreationDispatch:
        """Start a fluent table declaration block.

        Parameters
        ----------
        name : str
            The name of the table to create. If the table belongs to a non-default
            schema, use the ``schema.table`` format.

        Returns
        -------
        _TableCreationDispatch
            Async context manager that collects definitions and creates the table
            after a successful block.
        """

    @classmethod
    def createFromDefinition(cls, definition: TableDefinition) -> Awaitable[bool]:
        """Create a table from its reusable, versioned definition.

        Parameters
        ----------
        definition : TableDefinition
            Definition shared by a model and a historical migration.

        Returns
        -------
        Awaitable[bool]
            Whether table creation completed successfully.
        """

    @classmethod
    def createFromModel(cls, model: type[Model]) -> Awaitable[bool]:
        """Create the current schema declared by a concrete model.

        Parameters
        ----------
        model : type[Model]
            Model providing precompiled table and connection metadata.

        Returns
        -------
        Awaitable[bool]
            Whether table creation completed successfully.
        """

    @classmethod
    def drop(cls, name: str) -> Awaitable[bool]:
        """Drop an existing table.

        Parameters
        ----------
        name : str
            The name of the table to drop. If the table belongs to a non-default
            schema, use the ``schema.table`` format.

        Returns
        -------
        Awaitable[bool]
            ``True`` when the table is dropped without errors.
        """
