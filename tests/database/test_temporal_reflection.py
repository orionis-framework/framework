# ruff: noqa: PT009
# The native test runner uses unittest assertions and subtests.
"""Exercise metadata for temporal columns encountered by a model-less builder."""

from unittest.mock import Mock, patch
import sqlalchemy as sa
from sqlalchemy.dialects import mssql, mysql, oracle, postgresql
from orionis.database.temporal_reflection import reflect_columns
from orionis.orm.schema.types import ColumnType
from orionis.test import TestCase


class TestTemporalReflection(TestCase):
    """Read physical column order and distinguish native time representations."""

    def testPhysicalTypesSelectCompatibleAdapters(self) -> None:
        """
        Reflect concrete dialect types and preserve native non-temporal values.

        Returns
        -------
        None
            Check storage category and offset handling for each dialect.
        """
        cases = (
            (postgresql.TIMESTAMP(timezone=True), ColumnType.TIMESTAMP, True),
            (postgresql.DOMAIN("calendar_day", sa.Date()), ColumnType.DATE, False),
            (postgresql.TIME(timezone=True), ColumnType.TIME, True),
            (postgresql.INTERVAL(), None, None),
            (postgresql.ARRAY(sa.Date()), None, None),
        )
        connection = Mock()
        connection.dialect = postgresql.dialect()
        with patch("orionis.database.temporal_reflection.sa.inspect") as inspect:
            for physical, category, aware in cases:
                with self.subTest(physical=type(physical), aware=aware):
                    inspect.return_value.get_columns.return_value = [
                        {"name": "k", "type": physical},
                    ]
                    reflected = reflect_columns(connection, "driver", "t", "s")
                    [(key, column)] = reflected.columns
                    self.assertEqual(key, "k")
                    self.assertEqual(getattr(column, "column_type", None), category)
                    self.assertEqual(getattr(column, "timezone", None), aware)

    def testHiddenColumnsAreAddressableWithoutEnteringTheWildcard(self) -> None:
        """
        Read native visibility flags while retaining explicit temporal adapters.

        Returns
        -------
        None
            Check visible order, binary rowversion and hidden timestamps.
        """
        connection = Mock()
        connection.dialect = oracle.dialect()
        connection.execute.return_value = [
            ("CIVIL", "DATE", "NO", None, None),
            ("INSTANT", "TIMESTAMP(6) WITH TIME ZONE", "YES", None, None),
            ("LOCAL_STAMP", "TIMESTAMP(6) WITH LOCAL TIME ZONE", "YES", None, None),
            ("ID", "NUMBER", "NO", 19, 0),
            ("AMOUNT", "NUMBER", "NO", 8, -2),
            ("WHOLE", "NUMBER", "NO", None, 0),
            ("OPEN_NUMBER", "NUMBER", "NO", None, None),
        ]
        catalog = reflect_columns(connection, "oracle", "events", "owner")
        self.assertEqual(
            catalog.visible,
            ("civil", "id", "amount", "whole", "open_number"),
        )
        self.assertEqual(catalog.columns[0][1].column_type, ColumnType.DATETIME)
        self.assertTrue(catalog.columns[1][1].timezone)
        self.assertTrue(catalog.columns[2][1].timezone)
        self.assertEqual(catalog.physical_types["id"], "NUMBER(19,0)")
        self.assertEqual(catalog.physical_types["amount"], "NUMBER(8,-2)")
        self.assertEqual(catalog.physical_types["whole"], "NUMBER(*,0)")
        self.assertEqual(catalog.physical_types["open_number"], "NUMBER")
        self.assertEqual(
            catalog.physical_types["instant"],
            "TIMESTAMP(6) WITH TIME ZONE",
        )
        self.assertEqual(
            connection.execute.call_args.args[1],
            {"owner": "OWNER", "table": "EVENTS"},
        )

        connection.dialect = mssql.dialect()
        connection.dialect.server_version_info = (17, 0)
        connection.execute.return_value = [
            ("row_stamp", "timestamp", False),
            ("start", "datetime2", True),
            ("instant", "datetimeoffset", False),
        ]
        catalog = reflect_columns(connection, "sqlserver", "events", "audit")
        self.assertEqual(catalog.visible, ("row_stamp", "instant"))
        self.assertIsNone(catalog.columns[0][1])
        self.assertFalse(catalog.columns[1][1].timezone)
        self.assertTrue(catalog.columns[2][1].timezone)
        self.assertIn("c.is_hidden", str(connection.execute.call_args.args[0]))
        connection.dialect.server_version_info = (12, 0)
        reflect_columns(connection, "sqlserver", "#events", None)
        sql, params = connection.execute.call_args.args
        self.assertNotIn("c.is_hidden", str(sql))
        self.assertEqual(params, {"qualified": "tempdb..[#events]"})

        connection.dialect = mysql.dialect()
        connection.exec_driver_sql.return_value.mappings.return_value = [
            {"Field": "civil", "Type": "datetime(6)", "Extra": ""},
            {"Field": "stamp", "Type": "timestamp(6)", "Extra": "INVISIBLE"},
        ]
        catalog = reflect_columns(connection, "mysql", "order", "books")
        self.assertEqual(catalog.visible, ("civil",))
        self.assertFalse(catalog.columns[0][1].timezone)
        self.assertTrue(catalog.columns[1][1].timezone)
        self.assertEqual(catalog.physical_types["stamp"], "timestamp(6)")
        self.assertIn("books.`order`", connection.exec_driver_sql.call_args.args[0])

    def testSessionSchemaAndUnknownTable(self) -> None:
        """
        Reflect the physical SQL dialect when the configured driver differs.

        Returns
        -------
        None
            Check the effect of a local SQLite transport on an Oracle adapter.
        """
        engine = sa.create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        with engine.begin() as connection:
            connection.exec_driver_sql("CREATE TABLE events (id INTEGER, day DATE)")
            result = reflect_columns(connection, "oracle", "events", None)
            self.assertEqual(result.visible, ("id", "day"))
            self.assertEqual(result.columns[1][1].column_type, ColumnType.DATE)
            missing = reflect_columns(connection, "oracle", "absent", None)
            self.assertEqual(missing.columns, [])

    def testSQLiteInspectsDeclaredTypesWithoutInferringText(self) -> None:
        """
        Distinguish SQLite temporal declarations from plain and untyped columns.

        Returns
        -------
        None
            Verify the native catalog without opening a persistent database.
        """
        engine = sa.create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE TABLE moments "
                "(day DATE, at TIME, civil DATETIME, stamp TIMESTAMP, "
                "note TEXT, free, odd SOMETHING_ELSE)",
            )
            connection.exec_driver_sql(
                "INSERT INTO moments(note, free) VALUES "
                "('2024-11-03T01:30:00-05:00', '2024-11-03')",
            )
            columns = reflect_columns(connection, "sqlite", "moments", None).columns
            self.assertEqual(
                [(name, getattr(col, "column_type", None)) for name, col in columns],
                [
                    ("day", ColumnType.DATE),
                    ("at", ColumnType.TIME),
                    ("civil", ColumnType.DATETIME),
                    ("stamp", ColumnType.TIMESTAMP),
                    ("note", None),
                    ("free", None),
                    ("odd", None),
                ],
            )
            self.assertEqual(
                reflect_columns(connection, "sqlite", "absent", None).visible,
                (),
            )

    def testRedshiftSelectsFirstMatchingNamespaceInOrder(self) -> None:
        """
        Respect the physical search path, including quoted names and shadowing.

        Returns
        -------
        None
            Assert the effective schema, metadata binds and column order.
        """
        connection = Mock()
        connection.dialect.name = "redshift"
        connection.scalar.return_value = '{pg_catalog,"mine,first",public}'
        connection.execute.return_value = [
            ("public", "public_only", "interval"),
            ("mine,first", "id", "integer"),
            ("mine,first", "written", "timestamp with time zone"),
            ("mine,first", "wall", "timestamp without time zone"),
            ("mine,first", "day", "date"),
            ("mine,first", "at", "time with time zone"),
        ]
        columns = reflect_columns(connection, "redshift", "items", None).columns
        self.assertEqual(
            [name for name, _ in columns],
            ["id", "written", "wall", "day", "at"],
        )
        self.assertIsNone(columns[0][1])
        self.assertTrue(columns[1][1].timezone)
        self.assertFalse(columns[2][1].timezone)
        self.assertEqual(columns[3][1].column_type, ColumnType.DATE)
        self.assertTrue(columns[4][1].timezone)
        statement, params = connection.execute.call_args.args
        self.assertNotIn("mine,first", str(statement))
        self.assertEqual(params["table"], "items")
        self.assertEqual(params["schemas"], ["pg_catalog", "mine,first", "public"])
        connection.execute.return_value = []
        self.assertEqual(
            reflect_columns(connection, "redshift", "missing", "public").columns,
            [],
        )
        connection.scalar.assert_called_once()
