# ruff: noqa: PT009, PT027, S603, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Run controlled Python child processes with the inherited isolation guard.
"""Exercise ``orionis.database.redshift``."""

from typing import Never

import asyncio
import os
import subprocess
import sys
import threading
from contextvars import ContextVar
from dataclasses import FrozenInstanceError
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Connection as SqlConnection
from sqlalchemy.exc import SQLAlchemyError
from config.database import BootstrapDatabase
from orionis.cache.stores.database import DatabaseCacheBackend
from orionis.console.tasks.store import ScheduleStore
from orionis.database.compiler import SQLCompiler
from orionis.database.connection import Connection
from orionis.database.dialect import build_engine_url, engine_options
from orionis.database.exceptions import QueryException, TransactionException
from orionis.database.seeders.runner import SeederRunner
from orionis.database.threaded.engine import ThreadedEngine
from orionis.foundation.config.database import (
    ConnectionName,
    Connections,
    Database,
    Redshift,
    RedshiftSSLMode,
)
from orionis.orm.query.expressions import (
    AggregateClause,
    AggregateFunction,
    DeletePlan,
    InsertPlan,
    LockMode,
    SelectPlan,
    SubQueryColumn,
    UpdatePlan,
)
from orionis.orm.schema.table import TableDefinition
from orionis.orm.schema.types import BigInteger, DateTime, Integer, String
from orionis.queues.drivers.database import DatabaseQueueDriver
from orionis.queues.exceptions import QueueStorageError
from orionis.session.stores.database import DatabaseSessionStore
from orionis.test import TestCase
from tests.foundation.config.test_environment import ConfigurationTestCase

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable


class TestRedshiftConfiguration(ConfigurationTestCase):
    """Verify lazy Redshift configuration without optional driver imports."""

    def testDefaultsUseTheOfficialConnectorTlsPolicy(self) -> None:
        """Keep a secure TLS policy and the native Redshift port.

        Returns
        -------
        None
            No return value.
        """
        settings = Redshift().toDict()
        self.assertEqual(settings["driver"], "redshift")
        self.assertEqual(settings["port"], 5439)
        self.assertEqual(settings["database"], "dev")
        self.assertTrue(settings["ssl"])
        self.assertEqual(settings["sslmode"], "verify-full")
        self.assertEqual(settings["timeout"], 30)
        self.assertFalse(settings["iam"])
        self.assertFalse(settings["is_serverless"])

    def testBothConfigurationLayersReadCurrentEnvironment(self) -> None:
        """Read the shared endpoint and Redshift-specific authentication options.

        Returns
        -------
        None
            No return value.
        """
        self.environment.values.update(
            DB_CONNECTION=ConnectionName.REDSHIFT,
            DB_HOST="warehouse.example.com",
            DB_PORT=5439,
            DB_DATABASE="analytics",
            DB_REDSHIFT_IAM=True,
            DB_REDSHIFT_REGION="us-east-1",
            DB_REDSHIFT_CLUSTER_IDENTIFIER="warehouse",
            DB_REDSHIFT_DB_USER="analyst",
            DB_REDSHIFT_PROFILE="development",
        )
        for config_type in (Database, BootstrapDatabase):
            config = config_type()
            self.assertEqual(config.default, "redshift")
            settings = config.connections.redshift
            self.assertEqual(settings.host, "warehouse.example.com")
            self.assertEqual(settings.database, "analytics")
            self.assertTrue(settings.iam)
            self.assertEqual(settings.region, "us-east-1")
            self.assertEqual(settings.cluster_identifier, "warehouse")
            self.assertEqual(settings.db_user, "analyst")
            self.assertEqual(settings.profile, "development")
        before = Redshift()
        self.environment.values["DB_REDSHIFT_REGION"] = "eu-west-1"
        self.assertEqual(before.region, "us-east-1")
        self.assertEqual(Redshift().region, "eu-west-1")

    def testPostgresqlSslModeDoesNotInvalidateRedshiftDefaults(self) -> None:
        """Keep libpq's SSL policy separate from the AWS connector policy.

        Returns
        -------
        None
            No return value.
        """
        self.environment.values.update(DB_CONNECTION="pgsql", DB_SSLMODE="prefer")
        for config_type in (Database, BootstrapDatabase):
            config = config_type()
            self.assertEqual(config.connections.pgsql.sslmode, "prefer")
            self.assertEqual(config.connections.redshift.sslmode, "verify-full")

    def testNamedDefaultAndDictionaryConnectionNormalize(self) -> None:
        """Normalize the new built-in name and its dictionary configuration.

        Returns
        -------
        None
            No return value.
        """
        config = Database(
            default=" REDSHIFT ",
            connections={"redshift": {"port": "5439", "sslmode": " VERIFY_CA "}},
        )
        self.assertEqual(config.default, "redshift")
        self.assertIsInstance(config.connections.redshift, Redshift)
        self.assertEqual(config.connections.redshift.sslmode, "verify-ca")
        self.assertEqual(RedshiftSSLMode.VERIFY_FULL.value, "verify-full")

    def testServerlessSettingsRemainConnectorFields(self) -> None:
        """Preserve IAM Serverless options and nullable endpoint credentials.

        Returns
        -------
        None
            No return value.
        """
        settings = Redshift(
            host=None,
            username=None,
            password=None,
            iam=True,
            is_serverless=True,
            serverless_work_group="analytics",
            serverless_acct_id="123456789012",
            timeout=None,
        ).toDict()
        self.assertIsNone(settings["host"])
        self.assertIsNone(settings["timeout"])
        self.assertTrue(settings["is_serverless"])
        self.assertEqual(settings["serverless_work_group"], "analytics")
        self.assertEqual(settings["serverless_acct_id"], "123456789012")

    def testInvalidSettingsFailBeforeNetworkAccess(self) -> None:
        """Reject values the connector cannot safely interpret.

        Returns
        -------
        None
            No return value.
        """
        for options in (
            {"driver": "pgsql"},
            {"port": 0},
            {"port": 65536},
            {"port": True},
            {"port": "invalid"},
            {"database": ""},
            {"username": 10},
            {"ssl": "true"},
            {"sslmode": "prefer"},
            {"iam": 1},
            {"timeout": 0},
            {"timeout": True},
            {"region": ""},
            {"is_serverless": "false"},
        ):
            with (
                self.subTest(options=options),
                self.assertRaises(
                    (TypeError, ValueError),
                ),
            ):
                Redshift(**options)
        with self.assertRaises(TypeError):
            Connections(redshift=object())

    def testConfigurationIsFrozen(self) -> None:
        """Keep Redshift settings immutable after validation.

        Returns
        -------
        None
            No return value.
        """
        settings = Redshift()
        with self.assertRaises(FrozenInstanceError):
            settings.port = 5432


class TestRedshiftDialect(TestCase):
    """Compile real connector statements without reaching an AWS endpoint."""

    def setUp(self) -> None:
        """Skip only the optional driver checks when the extra is not installed.

        Returns
        -------
        None
            No return value.
        """
        if any(
            find_spec(package) is None
            for package in ("redshift_connector", "sqlalchemy_redshift")
        ):
            self.skipTest("Install orionis[redshift] to inspect the official driver.")
        self._redshift_connector = import_module("redshift_connector")

    def testSyncEngineUsesTheOfficialConnectorWithoutOpeningSockets(self) -> None:
        """Build the actual dialect with no implicit network or PostgreSQL fallback.

        Returns
        -------
        None
            No return value.
        """
        settings = {"driver": "redshift", "host": "warehouse.example.com"}
        engine = create_engine(
            build_engine_url(settings, sync=True),
            **engine_options(settings, sync=True),
        )
        try:
            self.assertIs(engine.dialect.dbapi, self._redshift_connector)
            self.assertEqual(engine.dialect.name, "redshift")
            self.assertFalse(engine.dialect.is_async)
            self.assertFalse(engine.dialect.insert_returning)
            self.assertFalse(engine.dialect.update_returning)
            self.assertFalse(engine.dialect.delete_returning)
            self.assertEqual(engine.pool.checkedout(), 0)
        finally:
            engine.dispose()

    async def testAsyncConnectionUsesALazyThreadedOfficialEngine(self) -> None:
        """Keep the asynchronous API while using the real blocking AWS DBAPI.

        Returns
        -------
        None
            No return value.
        """
        connection = Connection(
            "warehouse",
            {"driver": "redshift", "host": "warehouse.example.com"},
        )
        self.assertIsNone(connection._engine)
        try:
            engine = connection._getEngine()
            self.assertIsInstance(engine, ThreadedEngine)
            self.assertIs(engine.sync_engine.dialect.dbapi, self._redshift_connector)
            self.assertEqual(engine.sync_engine.pool.checkedout(), 0)
        finally:
            await connection.disconnect()

    def testIdentityDdlAndInsertDoNotUsePostgresqlSequences(self) -> None:
        """Generate native IDENTITY and omit unavailable sequence and RETURNING SQL.

        Returns
        -------
        None
            No return value.
        """
        settings = {"driver": "redshift"}
        engine = create_engine(build_engine_url(settings), **engine_options(settings))
        try:
            table = TableDefinition(
                name="items",
                primary_key="id",
                columns={
                    "id": BigInteger().primary().autoIncrement(),
                    "name": String(),
                },
            )
            compiler = SQLCompiler(driver="redshift")
            ddl = str(
                compiler.compileCreateTable(table).compile(
                    dialect=engine.dialect,
                ),
            )
            self.assertIn("BIGINT IDENTITY(1,1)", ddl)
            self.assertNotIn("SERIAL", ddl)
            insert = compiler.compileInsert(
                InsertPlan(
                    table=table,
                    values=[{"name": "alpha"}],
                ),
            ).compile(dialect=engine.dialect)
            self.assertNotIn("RETURNING", str(insert))
            self.assertNotIn("nextval", str(insert))
            self.assertNotIn("id", insert.params)
        finally:
            engine.dispose()

    def testRawTimestampDefaultEmitsRedshiftGetdate(self) -> None:
        """Keep the Redshift clock expression in the physical column default.

        Returns
        -------
        None
            Verify the server default in DDL and its omission from an INSERT.
        """
        dialect = import_module("orionis.database.redshift").RedshiftDialect()
        compiler = SQLCompiler(driver="redshift")
        table = TableDefinition(
            name="events",
            columns={
                "created_at": DateTime().defaultRaw("GETDATE()"),
                "name": String(),
            },
        )
        ddl = compiler.compileCreateTable(table).compile(dialect=dialect)
        self.assertIn("DEFAULT GETDATE()", str(ddl))
        insert = compiler.compileInsert(
            InsertPlan(table=table, values=[{"name": "event"}]),
        ).compile(dialect=dialect)
        self.assertNotIn("created_at", str(insert))

    def testCheckfirstUsesBindingsForQuotedAndMaliciousIdentifiers(self) -> None:
        """Keep catalog lookups separate from identifier values.

        Returns
        -------
        None
            No return value.
        """
        dialect = import_module("orionis.database.redshift").RedshiftDialect()
        connection = MagicMock(spec=SqlConnection)
        connection.execute.return_value.scalar.return_value = True
        schema = "owned' OR 1=1 --"
        table = "items'; DROP TABLE existing_data; --"
        self.assertTrue(dialect.has_table(connection, table, schema=schema))
        statement, bindings = connection.execute.call_args.args
        sql = str(statement)
        self.assertEqual(bindings, {"schema": schema, "table_name": table})
        self.assertNotIn(schema, sql)
        self.assertNotIn(table, sql)
        self.assertIn("current_database()", sql)
        self.assertIn("COALESCE(:schema, current_schema())", sql)


class TestRedshiftConsumerCapabilities(TestCase):
    """Reject consumers whose correctness requires enforced unique keys."""

    async def testCacheAndSeederClaimsRejectBeforeAnyDatabaseAccess(self) -> None:
        """Keep unsafe atomic claims from creating tables or running seeders.

        Returns
        -------
        None
            No return value.
        """
        connection = Connection("warehouse", {"driver": "redshift"})
        self.assertFalse(connection.supportsUniqueConstraints())
        with self.assertRaisesRegex(QueryException, "enforced unique constraints"):
            DatabaseCacheBackend(connection, "cache")
        with self.assertRaisesRegex(QueryException, "one row per session"):
            DatabaseSessionStore(connection, "sessions")
        with self.assertRaisesRegex(QueueStorageError, "exclusive reservations"):
            DatabaseQueueDriver(connection, "jobs")
        application = MagicMock()
        manager = MagicMock()
        manager.connection.return_value = connection
        runner = SeederRunner(application, manager)
        with self.assertRaisesRegex(QueryException, "exclusive seeder claims"):
            await runner.seed(connection="warehouse")
        application.build.assert_not_called()
        application.path.assert_not_called()
        self.assertIsNone(connection._engine)
        self.assertTrue(
            Connection(
                "sqlite",
                {"driver": "sqlite", "database": ":memory:"},
            ).supportsUniqueConstraints(),
        )

    def testSchedulerRejectsTheWarehouseBeforeConstructingASyncEngine(self) -> None:
        """Keep unsupported job-store uniqueness and indexes from reaching Redshift.

        Returns
        -------
        None
            No return value.
        """
        application = MagicMock()
        application.config.return_value = {
            "store": "database",
            "stores": {"database": {"connection": "warehouse", "table": "jobs"}},
        }
        manager = MagicMock()
        manager.configFor.return_value = {"driver": "redshift"}
        store = ScheduleStore(application, manager)
        with (
            patch("apscheduler.jobstores.sqlalchemy.SQLAlchemyJobStore") as factory,
            self.assertRaisesRegex(RuntimeError, "unique constraints and indexes"),
        ):
            store.database()
        factory.assert_not_called()

    async def testUnsupportedRowLocksRejectAllPlanFormsBeforeCheckout(self) -> None:
        """Prevent warehouse SELECT plans from silently discarding requested locks.

        Returns
        -------
        None
            No return value.
        """
        connection = Connection("warehouse", {"driver": "redshift"})
        table = TableDefinition(name="items", columns={"id": Integer().primary()})
        for mode in (LockMode.UPDATE, LockMode.SHARE):
            plans = (
                SelectPlan(table=table, lock=mode),
                SelectPlan(
                    table=table,
                    lock=mode,
                    distinct=True,
                    aggregate=AggregateClause(AggregateFunction.COUNT),
                ),
                SelectPlan(
                    table=table,
                    columns=(
                        SubQueryColumn(
                            SelectPlan(table=table, columns=("id",), lock=mode),
                            "value",
                        ),
                    ),
                ),
            )
            for plan in plans:
                with (
                    self.subTest(mode=mode, plan=plan),
                    self.assertRaisesRegex(
                        QueryException,
                        "row-level SELECT locks",
                    ),
                ):
                    await connection.select(plan)
        self.assertIsNone(connection._engine)


class _BlockingQuery:
    """Pause real DBAPI work until the asynchronous test releases it."""

    __slots__ = ("entered", "fail", "release")

    def __init__(self, *, fail: bool = False) -> None:
        """Prepare independent start and release notifications.

        Parameters
        ----------
        fail : bool, optional
            Raise after release to exercise exception collection during cancellation.

        Returns
        -------
        None
            No return value.
        """
        self.entered = threading.Event()
        self.release = threading.Event()
        self.fail = fail

    def wait(self) -> int:
        """Block the worker and return or fail only after an explicit release.

        Returns
        -------
        int
            Fixed query value after release.

        Raises
        ------
        TimeoutError
            If the test fails to release the worker within its safety deadline.
        RuntimeError
            If this gate represents a failing driver operation.
        """
        self.entered.set()
        if not self.release.wait(5):
            message = "The test did not release its blocking query."
            raise TimeoutError(message)
        if self.fail:
            message = "The blocked query failed."
            raise RuntimeError(message)
        return 7


class TestThreadedRedshiftConnection(TestCase):
    """Exercise the async adapter with real SQLite Core I/O instead of AWS services."""

    async def asyncSetUp(self) -> None:
        """Create an isolated blocking engine and run schema work through the adapter.

        Returns
        -------
        None
            No return value.
        """
        self._directory = TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self._engine = ThreadedEngine(
            create_engine(
                "sqlite:///"
                + (Path(self._directory.name) / "warehouse.sqlite").as_posix(),
                connect_args={"check_same_thread": False},
            ),
            "warehouse",
        )
        self._connection = Connection("warehouse", {"driver": "redshift"})
        self._connection._engine = self._engine
        self._table = TableDefinition(
            name="items",
            primary_key="id",
            columns={"id": Integer().primary(), "name": String()},
        )
        self.addAsyncCleanup(self._connection.disconnect)
        await self._connection.createTable(self._table)

    async def testCoreCrudAndBatchResultsUseTheSameConnectionApi(self) -> None:
        """Run compiled plans, batch bindings and scalar reads through blocking Core.

        Returns
        -------
        None
            No return value.
        """
        inserted = await self._connection.insert(
            InsertPlan(
                table=self._table,
                values=[{"name": "first"}],
            ),
        )
        self.assertEqual(inserted.last_insert_id, 1)
        self.assertEqual(inserted.row_count, 1)
        batch = await self._connection.insert(
            InsertPlan(
                table=self._table,
                values=[{"name": "second"}, {"name": "third"}],
            ),
        )
        self.assertEqual(batch.row_count, 2)
        self.assertIsNone(batch.last_insert_id)
        rows = await self._connection.select(SelectPlan(table=self._table))
        self.assertEqual([row["name"] for row in rows], ["first", "second", "third"])
        self.assertEqual(
            await self._connection.scalar(
                SelectPlan(
                    table=self._table,
                    columns=("name",),
                ),
            ),
            "first",
        )
        self.assertEqual(
            await self._connection.update(
                UpdatePlan(
                    table=self._table,
                    values={"name": "updated"},
                ),
            ),
            3,
        )
        deleted = await self._connection.delete(DeletePlan(table=self._table))
        self.assertEqual(deleted, 3)
        self.assertIsNone(await self._connection.scalar(SelectPlan(table=self._table)))

    async def testRawBindingsAndSanitizedErrorsSurviveThreadExecution(self) -> None:
        """Retain named bindings and exclude driver payloads from query failures.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(
            await self._connection.statement(
                "INSERT INTO items (name) VALUES (:name)",
                {"name": "bound"},
            ),
        )
        self.assertEqual(
            await self._connection.select(
                "SELECT name FROM items WHERE name = :value",
                {"value": "bound"},
            ),
            [{"name": "bound"}],
        )
        self.assertEqual(
            await self._connection.execute(
                "UPDATE items SET name = :name",
                {"name": "changed"},
            ),
            1,
        )
        credential = "private-bound-value"
        with self.assertRaises(QueryException) as caught:
            await self._connection.execute(
                "INSERT INTO missing_table (name) VALUES (:name)",
                {"name": credential},
            )
        self.assertNotIn(credential, str(caught.exception))
        self.assertTrue(caught.exception.__suppress_context__)

    async def testRootTransactionsCommitAndRollBackOnTheirReservedWorker(self) -> None:
        """Persist successful work and discard a failed root transaction.

        Returns
        -------
        None
            No return value.
        """
        async with self._connection.transaction():
            self.assertTrue(self._connection.inTransaction())
            await self._connection.execute(
                "INSERT INTO items (name) VALUES (:name)",
                {"name": "kept"},
            )
        with self.assertRaises(RuntimeError):
            async with self._connection.transaction():
                await self._connection.execute(
                    "INSERT INTO items (name) VALUES (:name)",
                    {"name": "discarded"},
                )
                message = "Roll back this transaction."
                raise RuntimeError(message)
        self.assertFalse(self._connection.inTransaction())
        self.assertEqual(
            await self._connection.select("SELECT name FROM items"),
            [
                {"name": "kept"},
            ],
        )
        self.assertEqual(self._engine.sync_engine.pool.checkedout(), 0)

    async def testNestedTransactionsFailWithoutLosingTheOuterTransaction(self) -> None:
        """Reject Redshift savepoints explicitly before sending unsupported SQL.

        Returns
        -------
        None
            No return value.
        """
        async with self._connection.transaction():
            with self.assertRaisesRegex(TransactionException, "nested transactions"):
                await self._connection.begin()
            self.assertTrue(self._connection.inTransaction())
            await self._connection.execute(
                "INSERT INTO items (name) VALUES (:name)",
                {"name": "outer"},
            )
        self.assertEqual(
            await self._connection.select("SELECT name FROM items"),
            [
                {"name": "outer"},
            ],
        )

    async def testCheckoutKeepsItsThreadAndResultsOutliveTheCursor(self) -> None:
        """Keep worker affinity through a checkout and materialize rows before close.

        Returns
        -------
        None
            No return value.
        """
        raw = await self._engine.connect()
        try:
            first = await raw.runSync(lambda _connection: threading.get_ident())
            second = await raw.runSync(lambda _connection: threading.get_ident())
            self.assertEqual(first, second)
            self.assertNotEqual(first, threading.get_ident())
            result = await raw.execute(text("SELECT :value AS value"), {"value": "row"})
        finally:
            await raw.close()
        self.assertEqual([dict(row) for row in result.mappings()], [{"value": "row"}])
        self.assertNotIn(first, {thread.ident for thread in threading.enumerate()})

    async def testCheckoutPropagatesTheAsyncContext(self) -> None:
        """Preserve caller context for defaults and Core callbacks on the worker.

        Returns
        -------
        None
            No return value.
        """
        marker = ContextVar("orionis_threaded_test_marker", default="missing")
        context = marker.set("request-value")
        raw = await self._engine.connect()
        try:
            value = await raw.runSync(lambda _raw: marker.get())
            self.assertEqual(value, "request-value")
        finally:
            await raw.close()
            marker.reset(context)

    async def testParallelQueriesOwnIndependentCheckouts(self) -> None:
        """Allow concurrent callers without sharing transaction or worker state.

        Returns
        -------
        None
            No return value.
        """
        rows = await asyncio.gather(
            *(
                self._connection.select("SELECT :value AS value", {"value": value})
                for value in range(12)
            ),
        )
        self.assertEqual(rows, [[{"value": value}] for value in range(12)])
        self.assertEqual(self._engine.sync_engine.pool.checkedout(), 0)

    async def testCancellationDrainsQueriesWithoutUnhandledWorkerFailures(self) -> None:
        """Keep the loop responsive and collect failures after repeated cancellation.

        Returns
        -------
        None
            No return value.
        """
        loop = asyncio.get_running_loop()
        original_handler = loop.get_exception_handler()
        errors = []
        loop.set_exception_handler(lambda _loop, context: errors.append(context))
        try:
            for fail in (False, True):
                gate = _BlockingQuery(fail=fail)
                raw = await self._engine.connect()
                try:
                    await raw.runSync(
                        lambda connection, callback=gate.wait: (
                            connection.connection.driver_connection.create_function(
                                "wait_for_release",
                                0,
                                callback,
                            )
                        ),
                    )
                    task = asyncio.create_task(
                        raw.execute(
                            text("SELECT wait_for_release() AS value"),
                        ),
                    )
                    self.assertTrue(await asyncio.to_thread(gate.entered.wait, 2))
                    self.assertFalse(task.done())
                    task.cancel()
                    await asyncio.sleep(0)
                    self.assertFalse(task.done())
                    task.cancel()
                    gate.release.set()
                    with self.assertRaises(asyncio.CancelledError):
                        await task
                finally:
                    gate.release.set()
                    await raw.close()
            await asyncio.sleep(0)
            self.assertEqual(errors, [])
            self.assertEqual(self._engine.sync_engine.pool.checkedout(), 0)
        finally:
            loop.set_exception_handler(original_handler)

    async def testCancelledOpeningReturnsItsLateCheckoutToThePool(self) -> None:
        """Clean up a blocking connection that finishes opening after cancellation.

        Returns
        -------
        None
            No return value.
        """
        await self._engine.dispose()
        gate = _BlockingQuery()
        event.listen(
            self._engine.sync_engine,
            "connect",
            lambda _dbapi, _record: gate.wait(),
        )
        task = asyncio.create_task(self._engine.connect())
        try:
            self.assertTrue(await asyncio.to_thread(gate.entered.wait, 2))
            task.cancel()
            await asyncio.sleep(0)
            self.assertFalse(task.done())
        finally:
            gate.release.set()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertEqual(self._engine.sync_engine.pool.checkedout(), 0)

    async def testSchemaDropAndRepeatedDisconnectReleaseTheBlockingPool(self) -> None:
        """Run schema helpers and allow repeated disconnects without live resources.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(await self._connection.dropTable("items"))
        with self.assertRaises(QueryException):
            await self._connection.select("SELECT * FROM items")
        await self._connection.disconnect()
        await self._connection.disconnect()

    async def testCancelledBeginRollsBackLateTransactionAndClosesWorker(self) -> None:
        """Drain BEGIN and discard its late result before releasing the checkout.

        Returns
        -------
        None
            No return value.
        """
        gate = _BlockingQuery()
        threads_before = {thread.ident for thread in threading.enumerate()}
        event.listen(self._engine.sync_engine, "begin", lambda _raw: gate.wait())
        task = asyncio.create_task(self._connection.begin())
        try:
            self.assertTrue(await asyncio.to_thread(gate.entered.wait, 2))
            task.cancel()
            await asyncio.sleep(0)
            task.cancel()
            self.assertFalse(task.done())
        finally:
            gate.release.set()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertEqual(self._engine.sync_engine.pool.checkedout(), 0)
        self.assertFalse(self._connection.inTransaction())
        self.assertEqual(
            [
                thread
                for thread in threading.enumerate()
                if thread.name.startswith("orionis-database")
                and thread.ident not in threads_before
            ],
            [],
        )

    async def testCancelledCommitAndRollbackDrainBeforeConnectionRelease(self) -> None:
        """Keep transaction control outside the loop and drain repeated cancellation.

        Returns
        -------
        None
            No return value.
        """
        dialect = self._engine.sync_engine.dialect
        for control, persisted in (("commit", True), ("rollback", False)):
            with self.subTest(control=control):
                gate = _BlockingQuery()
                reached_control = asyncio.Event()
                operation = getattr(dialect, "do_" + control)

                def blocked(
                    raw: object,
                    callback: Callable[[object], object] = operation,
                    blocker: _BlockingQuery = gate,
                ) -> object:
                    """
                    Block transaction control until the test releases its gate.

                    Parameters
                    ----------
                    raw : object
                        Driver connection passed to transaction control.
                    callback : Callable[[object], object], optional
                        Original transaction-control callback captured for this case.
                    blocker : _BlockingQuery, optional
                        Gate delaying the driver callback.

                    Returns
                    -------
                    object
                        Result of the original transaction-control callback.
                    """
                    blocker.wait()
                    return callback(raw)

                async def transaction(
                    operation: str = control,
                    ready: asyncio.Event = reached_control,
                ) -> None:
                    """
                    Apply transaction control when the suspended task is cancelled.

                    Parameters
                    ----------
                    operation : str, optional
                        Commit or rollback method captured for this case.
                    ready : asyncio.Event, optional
                        Signal set after the insert and before waiting for cancellation.

                    Returns
                    -------
                    None
                        No return value.
                    """
                    await self._connection.begin()
                    try:
                        await self._connection.execute(
                            "INSERT INTO items (name) VALUES (:name)",
                            {"name": operation},
                        )
                        ready.set()
                        await asyncio.Event().wait()
                    except asyncio.CancelledError:
                        await getattr(self._connection, operation)()

                task = asyncio.create_task(transaction())
                try:
                    await asyncio.wait_for(reached_control.wait(), 2)
                    with patch.object(dialect, "do_" + control, blocked):
                        task.cancel()
                        self.assertTrue(await asyncio.to_thread(gate.entered.wait, 2))
                        task.cancel()
                        await asyncio.sleep(0)
                        task.cancel()
                        self.assertFalse(task.done())
                        gate.release.set()
                        with self.assertRaises(asyncio.CancelledError):
                            await task
                finally:
                    gate.release.set()
                    if not task.done():
                        task.cancel()
                        await asyncio.gather(task, return_exceptions=True)
                self.assertEqual(self._engine.sync_engine.pool.checkedout(), 0)
                rows = await self._connection.select(
                    "SELECT name FROM items WHERE name = :name",
                    {"name": control},
                )
                self.assertEqual(rows, [{"name": control}] if persisted else [])

    async def testCancelledCloseDrainsPoolReleaseAndJoinsTheWorker(self) -> None:
        """Wait for the blocking rollback of CLOSE before releasing its worker.

        Returns
        -------
        None
            No return value.
        """
        raw = await self._engine.connect()
        await raw.execute(text("SELECT 1"))
        gate = _BlockingQuery()
        dialect = self._engine.sync_engine.dialect
        rollback = dialect.do_rollback

        def blocked(connection: object) -> object:
            """Block rollback until the cancellation test releases its gate.

            Parameters
            ----------
            connection : object
                DBAPI connection passed to the original rollback callback.

            Returns
            -------
            object
                Result of the original rollback callback.
            """
            gate.wait()
            return rollback(connection)

        with patch.object(dialect, "do_rollback", blocked):
            task = asyncio.create_task(raw.close())
            try:
                self.assertTrue(await asyncio.to_thread(gate.entered.wait, 2))
                task.cancel()
                await asyncio.sleep(0)
                task.cancel()
                self.assertFalse(task.done())
            finally:
                gate.release.set()
            with self.assertRaises(asyncio.CancelledError):
                await task
        self.assertEqual(self._engine.sync_engine.pool.checkedout(), 0)

    async def testImplicitTransactionControlErrorsAreSanitizedAndRecover(self) -> None:
        """Hide blocking-driver payloads from BEGIN, COMMIT and ROLLBACK errors.

        Returns
        -------
        None
            No return value.
        """
        driver_payload = "private-credential-and-statement-payload"
        dialect = self._engine.sync_engine.dialect
        for control in ("begin", "commit", "rollback"):
            with self.subTest(control=control):
                if control == "begin":

                    def fail_begin(_raw: object) -> Never:
                        """
                        Simulate a driver failure while beginning a transaction.

                        Parameters
                        ----------
                        _raw : object
                            Unused connection supplied to the begin event.

                        Returns
                        -------
                        Never
                            A driver error prevents the transaction from starting.

                        Raises
                        ------
                        SQLAlchemyError
                            Always raised with the private driver payload.
                        """
                        raise SQLAlchemyError(driver_payload)

                    event.listen(self._engine.sync_engine, "begin", fail_begin)
                    try:
                        with self.assertRaises(QueryException) as caught:
                            await self._connection.select("SELECT 1 AS value")
                    finally:
                        event.remove(self._engine.sync_engine, "begin", fail_begin)
                else:
                    original = getattr(dialect, "do_" + control)

                    def fail_control(
                        raw: object,
                        callback: Callable[[object], object] = original,
                    ) -> Never:
                        """
                        Raise a driver error after completing transaction control.

                        Parameters
                        ----------
                        raw : object
                            Driver connection passed to transaction control.
                        callback : Callable[[object], object], optional
                            Original transaction-control callback captured for this
                            case.

                        Returns
                        -------
                        Never
                            The driver raises an error after the transaction callback
                            runs.

                        Raises
                        ------
                        SQLAlchemyError
                            Always raised after the original callback completes.
                        """
                        callback(raw)
                        raise SQLAlchemyError(driver_payload)

                    with (
                        patch.object(dialect, "do_" + control, fail_control),
                        self.assertNoLogs("sqlalchemy.pool", level="ERROR"),
                        self.assertRaises(QueryException) as caught,
                    ):
                        if control == "commit":
                            await self._connection.select("SELECT 1 AS value")
                        else:
                            await self._connection.select("SELECT * FROM missing")
                self.assertNotIn(driver_payload, str(caught.exception))
                self.assertTrue(caught.exception.__suppress_context__)
                self.assertEqual(self._engine.sync_engine.pool.checkedout(), 0)
                self.assertEqual(
                    await self._connection.select("SELECT 1 AS value"),
                    [
                        {"value": 1},
                    ],
                )

    async def testFailedManualControlInvalidatesWithoutDriverLogs(self) -> None:
        """Discard unsettled blocking transactions before pool reset can log errors.

        Returns
        -------
        None
            No return value.
        """
        dialect = self._engine.sync_engine.dialect
        for control in ("commit", "rollback"):
            with self.subTest(control=control):
                await self._connection.begin()
                await self._connection.execute(
                    "INSERT INTO items (name) VALUES (:name)",
                    {"name": control},
                )
                original = getattr(dialect, "do_" + control)

                def fail_control(
                    raw: object,
                    callback: Callable[[object], object] = original,
                ) -> Never:
                    """
                    Simulate a driver failure after manual transaction control.

                    Parameters
                    ----------
                    raw : object
                        Driver connection passed to transaction control.
                    callback : Callable[[object], object], optional
                        Original transaction-control callback captured for this case.

                    Returns
                    -------
                    Never
                        An error carrying the private driver payload follows the manual
                        operation.

                    Raises
                    ------
                    SQLAlchemyError
                        Always raised with a private driver message.
                    """
                    callback(raw)
                    message = "private-driver-payload"
                    raise SQLAlchemyError(message)

                with (
                    patch.object(dialect, "do_" + control, fail_control),
                    self.assertNoLogs("sqlalchemy.pool", level="ERROR"),
                    self.assertRaises(TransactionException) as caught,
                ):
                    await getattr(self._connection, control)()
                self.assertNotIn("private-driver-payload", str(caught.exception))
                self.assertTrue(caught.exception.__suppress_context__)
                self.assertFalse(self._connection.inTransaction())
                self.assertEqual(self._engine.sync_engine.pool.checkedout(), 0)
                self.assertEqual(
                    await self._connection.select("SELECT 1 AS value"),
                    [
                        {"value": 1},
                    ],
                )


class TestRedshiftOptionalDependencies(TestCase):
    """Keep ordinary framework imports independent of the optional AWS packages."""

    def testMissingExtraFailsOnlyWhenTheRedshiftEngineIsRequested(self) -> None:
        """Reject missing dialect or driver lazily with the official extra hint.

        Returns
        -------
        None
            No return value.
        """
        root = Path(__file__).resolve().parents[2]
        script = '''import asyncio
import importlib.abc
import sys

class BlockPackage(importlib.abc.MetaPathFinder):
    def findSpec(
        self, fullname: str, path: object = None, target: object = None,
    ) -> None:
        """Reject imports from the selected optional package.

        Parameters
        ----------
        fullname : str
            Fully qualified module name requested by the importer.
        path : Sequence[str] | None, optional
            Parent package search paths, unused by this blocker.
        target : ModuleType | None, optional
            Reload target, unused by this blocker.

        Returns
        -------
        None
            Allow other finders to resolve packages that are not blocked.

        Raises
        ------
        ModuleNotFoundError
            If the module belongs to the selected optional package.
        """
        if fullname.split('.')[0] == sys.argv[1]:
            raise ModuleNotFoundError('Optional package unavailable', name=fullname)
        return None

    # Preserve the importlib finder protocol name.
    find_spec = findSpec

sys.meta_path.insert(0, BlockPackage())
from orionis.database.connection import Connection
from orionis.database.exceptions import MissingDatabaseDependencyException
from orionis.orm.schema.table import TableDefinition
from orionis.orm.schema.types import Integer

sqlite = Connection('default', {'driver': 'sqlite', 'database': ':memory:'})
assert sqlite._engine is None
assert sys.argv[1] not in sys.modules
redshift = Connection('warehouse', {'driver': 'redshift'})
assert redshift._engine is None
try:
    redshift._getEngine()
except MissingDatabaseDependencyException as error:
    assert "uv add 'orionis[redshift]'" in str(error)
else:
    raise AssertionError('The missing optional dependency was not reported')

async def check_schema() -> None:
    """Verify schema creation reports the missing optional dependency.

    Returns
    -------
    None
        No return value.
    """
    table = TableDefinition(
        name='items', columns={'id': Integer().primary().autoIncrement()},
    )
    try:
        await redshift.createTable(table)
    except MissingDatabaseDependencyException as error:
        assert "uv add 'orionis[redshift]'" in str(error)
    else:
        raise AssertionError('Schema creation did not report the optional extra')
    finally:
        await redshift.disconnect()

asyncio.run(check_schema())
print('Optional dependency isolation passed')
'''
        for package in ("sqlalchemy_redshift", "redshift_connector"):
            with self.subTest(package=package), TemporaryDirectory() as directory:
                result = subprocess.run(
                    [sys.executable, "-B", "-c", script, package],
                    cwd=directory,
                    env={
                        **os.environ,
                        "PYTHONPATH": os.pathsep.join(
                            filter(None, (os.environ.get("PYTHONPATH"), str(root))),
                        ),
                    },
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    timeout=30,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("Optional dependency isolation passed", result.stdout)
