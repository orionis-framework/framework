# ruff: noqa: PT009, PT027
"""Exercise Oracle's blocking execution path against a local SQLAlchemy engine."""

import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
from typing import Never
from unittest.mock import patch

from sqlalchemy import Column, Integer, MetaData, Table, create_engine, event
from sqlalchemy.exc import DatabaseError
from orionis.database.connection_manager import ConnectionManager
from orionis.database.exceptions import QueryException, TransactionException
from orionis.database.threaded.engine import ThreadedEngine
from orionis.orm.query_builder import QueryBuilder
from orionis.test import TestCase


class TestThreadedOracle(TestCase):
    """Exercise named queries and transaction control without an Oracle server."""

    async def asyncSetUp(self) -> None:
        """Supply a local synchronous pool when the named Thick connection is opened.

        Returns
        -------
        None
            Prepare the fixture for each test.
        """
        directory = self.enterContext(TemporaryDirectory())
        path = (Path(directory) / "items.sqlite").as_posix()
        self.engine = create_engine(f"sqlite:///{path}")
        settings = {"driver": "oracle", "thick_mode": True}
        config = {"database": {"default": "local", "connections": {"local": settings}}}
        manager = ConnectionManager(SimpleNamespace(config=config.get))
        self.connection = manager.connection("local")
        self.gateway = QueryBuilder(manager)
        with (
            patch("orionis.database.connection.initialize_oracle_driver") as initialize,
            patch(
                "orionis.database.connection.create_engine",
                return_value=self.engine,
            ),
        ):
            await self.connection.statement(
                "CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT)",
            )
        initialize.assert_called_once_with(settings)
        self.addAsyncCleanup(self.connection.disconnect)

    async def testNamedQueryAndNestedTransactions(self) -> None:
        """Commit and roll back individual levels and obtain ordinary ORM results.

        Returns
        -------
        None
            No return value.
        """
        items = self.gateway.connection("local").table("items")
        async with self.connection.transaction():
            await items.insert({"name": "outer"})
            async with self.connection.transaction():
                await items.insert({"name": "kept"})
            await self.connection.begin()
            await items.insert({"name": "discarded"})
            await self.connection.rollback()
        result = (
            await self.gateway.connection("local")
            .table("items")
            .where(
                "name",
                "kept",
            )
            .get()
        )
        self.assertEqual(result.all(), [{"id": 2, "name": "kept"}])
        self.assertEqual(await items.count(), 2)
        self.assertEqual(self.engine.pool.checkedout(), 0)

    async def testBufferedReturningRowsAndGeneratedPrimaryKeys(self) -> None:
        """Preserve RETURNING rows and generated keys after closing the cursor.

        Returns
        -------
        None
            No return value.
        """
        table = Table("items", MetaData(), Column("id", Integer, primary_key=True))
        async with ThreadedEngine(self.engine, "local").begin() as connection:
            generated = await connection.execute(table.insert().return_defaults())
            returned = await connection.execute(table.insert().returning(table.c.id))
        self.assertEqual(generated.inserted_primary_key, (1,))
        self.assertIsNone(returned.inserted_primary_key)
        self.assertEqual([dict(row) for row in returned.mappings()], [{"id": 2}])

    async def testOracleFailuresExposeOnlyThePublicClassAndCodes(self) -> None:
        """Preserve nested codes on query and transaction errors.

        Returns
        -------
        None
            Fail unless the operation raises ``QueryException``.
        """

        def driver_failure(*_args: object) -> Never:
            """Simulate two nested driver failures wrapped by SQLAlchemy.

            Parameters
            ----------
            *_args : object
                Unused positional arguments.

            Returns
            -------
            Never
                A database error wrapping the nested Oracle failures interrupts the
                call.
            """
            failure = RuntimeError(SimpleNamespace(full_code="DPY-6005", dsn="private"))
            failure.__cause__ = RuntimeError(
                SimpleNamespace(full_code="DPY-3001", message="private"),
            )
            failure.__cause__.__cause__ = RuntimeError(
                SimpleNamespace(full_code="ORA-" + "\N{FULLWIDTH DIGIT ONE}" * 5),
            )
            statement = "private SQL"
            raise DatabaseError(statement, {"private": "bind"}, failure)

        event.listen(self.engine, "before_cursor_execute", driver_failure)
        expected = "connection 'local' (DatabaseError: DPY-6005, DPY-3001)."
        with self.assertRaises(QueryException) as query_error:
            await self.connection.select("SELECT id FROM items")
        self.assertEqual(str(query_error.exception), "Query failed on " + expected)
        event.remove(self.engine, "before_cursor_execute", driver_failure)
        event.listen(self.engine, "begin", driver_failure)
        with self.assertRaises(TransactionException) as begin_error:
            await self.connection.begin()
        self.assertEqual(
            str(begin_error.exception),
            "Unable to begin transaction on " + expected,
        )

    async def testCancelledSavepointRollsBackBeforePoolRelease(self) -> None:
        """Drain a late worker savepoint and leave the next checkout usable.

        Returns
        -------
        None
            Fail unless the operation raises ``asyncio.CancelledError``.
        """
        started, release, rolled_back = Event(), Event(), Event()

        def pause_savepoint(*_args: object) -> None:
            """Hold worker execution until the caller cancels its savepoint.

            Parameters
            ----------
            *_args : object
                Unused positional arguments.

            Returns
            -------
            None
                No return value.
            """
            started.set()
            if not release.wait(5):
                message = "The savepoint was not released."
                raise TimeoutError(message)

        event.listen(self.engine, "savepoint", pause_savepoint)
        event.listen(self.engine, "rollback_savepoint", lambda *_: rolled_back.set())

        async def nested() -> None:
            """Open both transaction levels in their owning task.

            Returns
            -------
            None
                No return value.
            """
            async with self.connection.transaction():
                await self.connection.execute(
                    "INSERT INTO items (name) VALUES ('outer')",
                )
                await self.connection.begin()

        task = asyncio.create_task(nested())
        try:
            self.assertTrue(await asyncio.to_thread(started.wait, 3))
            task.cancel()
        finally:
            release.set()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertTrue(rolled_back.is_set())
        self.assertEqual(await self.connection.select("SELECT id FROM items"), [])
        self.assertEqual(self.engine.pool.checkedout(), 0)
