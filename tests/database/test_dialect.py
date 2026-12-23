# ruff: noqa: PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.database.dialect``."""

from __future__ import annotations
from contextlib import closing
from importlib import import_module
from importlib.util import find_spec
from types import SimpleNamespace
from unittest.mock import Mock, patch
from sqlalchemy import create_pool_from_url
from orionis.database.dialect import (
    _mysql_session_commands,
    configure_session_timezone,
    build_engine_url,
    engine_options,
    initialize_oracle_driver,
    missing_dependency_error,
    resolve_driver,
    uses_threaded_engine,
)
from orionis.database.exceptions import (
    DatabaseException,
    MissingDatabaseDependencyException,
    UnsupportedDriverException,
)
from orionis.test import TestCase


class TestDialect(TestCase):
    # ── Driver resolution ─────────────────────────────────────────────────────
    """
    Verify database URLs and per-driver connection settings.

    Exercise the connection options used by the async and sync drivers.
    """

    def testResolveDriverAcceptsSupportedDrivers(self) -> None:
        """Resolve every supported driver name.

        Validates the normalization and acceptance of the six
        first-party drivers.

        Returns
        -------
        None
            No return value.
        """
        for driver in (
            "sqlite",
            "mysql",
            "pgsql",
            "oracle",
            "sqlserver",
            "redshift",
        ):
            self.assertEqual(resolve_driver({"driver": driver}), driver)

    def testResolveDriverRejectsUnknownDriver(self) -> None:
        """Raise UnsupportedDriverException for unknown drivers.

        Validates the fail-fast contract for misconfigured connections.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(UnsupportedDriverException):
            resolve_driver({"driver": "mssql"})

    def testResolveDriverRejectsMissingDriver(self) -> None:
        """Raise UnsupportedDriverException when the driver key is absent.

        Validates that empty configurations are rejected.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(UnsupportedDriverException):
            resolve_driver({})

    # ── URL building ──────────────────────────────────────────────────────────

    def testSqliteUrlUsesAiosqliteDialect(self) -> None:
        """Build the SQLite URL with the aiosqlite async dialect.

        Validates dialect selection and database path propagation.

        Returns
        -------
        None
            No return value.
        """
        url = build_engine_url({"driver": "sqlite", "database": "db.sqlite"})
        self.assertEqual(url.drivername, "sqlite+aiosqlite")
        self.assertEqual(url.database, "db.sqlite")

    def testSqliteEmptyDatabaseBecomesMemory(self) -> None:
        """Map empty database names to the in-memory marker.

        Validates the in-memory normalization rule.

        Returns
        -------
        None
            No return value.
        """
        url = build_engine_url({"driver": "sqlite", "database": ""})
        self.assertEqual(url.database, ":memory:")

    def testMysqlUrlCarriesCredentialsAndCharset(self) -> None:
        """Build the MySQL URL with credentials, host, port, and charset.

        Validates the server-style URL construction for MySQL.

        Returns
        -------
        None
            No return value.
        """
        url = build_engine_url(
            {
                "driver": "mysql",
                "host": "127.0.0.1",
                "port": 3306,
                "database": "orionis",
                "username": "root",
                "password": "secret",
                "charset": "utf8mb4",
            },
        )
        self.assertEqual(url.drivername, "mysql+aiomysql")
        self.assertEqual(url.host, "127.0.0.1")
        self.assertEqual(url.port, 3306)
        self.assertEqual(url.database, "orionis")
        self.assertEqual(url.username, "root")
        self.assertEqual(url.query.get("charset"), "utf8mb4")

    def testMysqlUnixSocketTravelsInQuery(self) -> None:
        """Forward the unix socket path through the URL query.

        Validates the socket addressing mode for MySQL.

        Returns
        -------
        None
            No return value.
        """
        url = build_engine_url(
            {
                "driver": "mysql",
                "host": "localhost",
                "database": "orionis",
                "unix_socket": "/var/run/mysqld/mysqld.sock",
            },
        )
        self.assertEqual(
            url.query.get("unix_socket"),
            "/var/run/mysqld/mysqld.sock",
        )

    def testPgsqlUrlUsesAsyncpgDialect(self) -> None:
        """Build the PostgreSQL URL with the asyncpg async dialect.

        Validates dialect selection for PostgreSQL.

        Returns
        -------
        None
            No return value.
        """
        url = build_engine_url(
            {
                "driver": "pgsql",
                "host": "localhost",
                "port": 5432,
                "database": "orionis",
                "username": "postgres",
                "password": "",
            },
        )
        self.assertEqual(url.drivername, "postgresql+asyncpg")
        self.assertEqual(url.port, 5432)

    def testOracleUrlUsesServiceName(self) -> None:
        """Build the Oracle URL carrying the service name in the query.

        Validates the service-name addressing mode.

        Returns
        -------
        None
            No return value.
        """
        url = build_engine_url(
            {
                "driver": "oracle",
                "host": "localhost",
                "port": 1521,
                "username": "sys",
                "password": "",
                "service_name": "ORCL",
            },
        )
        self.assertEqual(url.drivername, "oracle+oracledb_async")
        self.assertEqual(url.query.get("service_name"), "ORCL")

    def testOracleThickUsesSyncDialectAndKeepsTheServiceAddress(self) -> None:
        """Select the blocking dialect and preserve named-service and DSN routing.

        Returns
        -------
        None
            No return value.
        """
        config = {"driver": "oracle", "host": "localhost", "service_name": "ORCL"}
        self.assertFalse(uses_threaded_engine(config))
        thick = {**config, "thick_mode": True}
        self.assertTrue(uses_threaded_engine(thick))
        url = build_engine_url(thick)
        self.assertEqual(url.drivername, "oracle+oracledb")
        self.assertEqual(url.query["service_name"], "ORCL")
        self.assertEqual(url, build_engine_url(thick, sync=True))
        self.assertEqual(
            engine_options({**thick, "dsn": "ALIAS"})["connect_args"],
            {"dsn": "ALIAS"},
        )

    def testOracleChecksIdleConnectionsInEveryEngineMode(self) -> None:
        """
        Verify that Oracle enables ``pool_pre_ping`` in Thin and Thick modes.

        Returns
        -------
        None
            No return value.
        """
        for thick in (False, True):
            settings = {"driver": "oracle", "thick_mode": thick}
            for sync in (False, True):
                with self.subTest(thick=thick, sync=sync):
                    options = engine_options(settings, sync=sync)
                    self.assertTrue(options.get("pool_pre_ping"))

    def testOracleReplacesDisconnectedIdleSessionBeforeNextQuery(self) -> None:
        """
        Verify that the Oracle pool replaces a connection after ``DPY-4011``.

        Returns
        -------
        None
            No return value.
        """
        if find_spec("oracledb") is None:
            self.skipTest("Install orionis[oracle] to exercise the Oracle dialect.")
        oracle = import_module("oracledb")
        stale = Mock(spec=oracle.Connection)
        replacement = Mock(spec=oracle.Connection)
        settings = {"driver": "oracle", "thick_mode": True}
        pool = create_pool_from_url(
            build_engine_url(settings),
            **engine_options(settings),
            creator=Mock(side_effect=[stale, replacement]),
        )
        self.addCleanup(pool.dispose)

        with closing(pool.connect()) as first:
            self.assertIs(first.driver_connection, stale)

        stale.cursor.side_effect = oracle.DatabaseError("DPY-4011: connection closed")
        query = "SELECT 42 FROM DUAL"
        with closing(pool.connect()) as second:
            self.assertIs(second.driver_connection, replacement)
            with closing(second.cursor()) as cursor:
                cursor.execute(query)

        stale.close.assert_called_once_with()
        replacement.cursor.return_value.execute.assert_called_once_with(query)

    def testOracleReusesAnInitializedThickClient(self) -> None:
        """Share an Oracle Client previously initialized by the host application.

        Returns
        -------
        None
            No return value.
        """
        driver = Mock()
        driver.is_thin_mode.side_effect = [True, False]
        with patch("orionis.database.dialect.import_module", return_value=driver):
            initialize_oracle_driver({"driver": "oracle", "thick_mode": True})
            initialize_oracle_driver({"driver": "oracle", "thick_mode": True})
        driver.init_oracle_client.assert_called_once_with()
        driver.enable_thin_mode.assert_not_called()

    def testOracleModeErrorsKeepTheCodeAndHideDriverDetails(self) -> None:
        """Report missing libraries and process-mode conflicts without raw details.

        Returns
        -------
        None
            Fail unless the operation raises ``exception``.
        """
        for thick, code, exception in (
            (True, "DPI-1047", MissingDatabaseDependencyException),
            (True, "DPY-2019", DatabaseException),
            (False, "DPY-2053", DatabaseException),
        ):
            with self.subTest(code=code):
                driver = Mock(Error=RuntimeError)
                driver.is_thin_mode.return_value = True
                initialize = (
                    driver.init_oracle_client if thick else driver.enable_thin_mode
                )
                initialize.side_effect = RuntimeError(
                    SimpleNamespace(full_code=code, message="private driver detail"),
                )
                with (
                    patch(
                        "orionis.database.dialect.import_module",
                        return_value=driver,
                    ),
                    self.assertRaises(exception) as failure,
                ):
                    initialize_oracle_driver({"driver": "oracle", "thick_mode": thick})
                self.assertIn(code, str(failure.exception))
                self.assertNotIn("private driver detail", str(failure.exception))
                self.assertIsNone(failure.exception.__context__)

    def testOracleUrlWithSidUsesDatabaseSlot(self) -> None:
        """Route SID addressing through the database URL component.

        Validates the SID addressing mode for Oracle.

        Returns
        -------
        None
            No return value.
        """
        url = build_engine_url(
            {
                "driver": "oracle",
                "host": "localhost",
                "port": 1521,
                "username": "sys",
                "password": "",
                "service_name": "ORCL",
                "sid": "XE",
            },
        )
        self.assertEqual(url.database, "XE")
        self.assertNotIn("service_name", url.query)

    def testOracleUrlWithDsnOmitsHost(self) -> None:
        """Route DSN-based Oracle connections through connect args.

        Validates that the URL only carries credentials while the DSN
        travels via engine options.

        Returns
        -------
        None
            No return value.
        """
        config = {
            "driver": "oracle",
            "username": "sys",
            "password": "x",
            "dsn": "mydsn",
        }
        url = build_engine_url(config)
        self.assertIsNone(url.host)
        options = engine_options(config)
        self.assertEqual(options["connect_args"]["dsn"], "mydsn")

    # ── Engine options ────────────────────────────────────────────────────────

    def testPgsqlSslModeTravelsAsConnectArg(self) -> None:
        """Forward the ssl mode to asyncpg through connect args.

        Validates the ssl translation rule for PostgreSQL.

        Returns
        -------
        None
            No return value.
        """
        options = engine_options(
            {
                "driver": "pgsql",
                "sslmode": "require",
            },
        )
        self.assertEqual(options["connect_args"]["ssl"], "require")

    def testPgsqlCharsetAndSearchPathTravelAsServerSettings(self) -> None:
        """Forward charset and search_path as asyncpg server settings.

        Validates the PostgreSQL session configuration mapping.

        Returns
        -------
        None
            No return value.
        """
        options = engine_options(
            {
                "driver": "pgsql",
                "charset": "UTF8",
                "search_path": "public",
            },
        )
        settings = options["connect_args"]["server_settings"]
        self.assertEqual(settings["client_encoding"], "UTF8")
        self.assertEqual(settings["search_path"], "public")

    def testPgsqlWithoutSessionOptionsHasNoConnectArgs(self) -> None:
        """Omit connect args when no session options are configured.

        Validates the empty configuration path for PostgreSQL.

        Returns
        -------
        None
            No return value.
        """
        options = engine_options({"driver": "pgsql"})
        self.assertNotIn("connect_args", options)

    # ── MySQL session commands ────────────────────────────────────────────────

    def testMysqlSessionAppliesCharsetCollationAndStrictMode(self) -> None:
        """
        Verify the MySQL charset, collation and SQL mode settings.

        Returns
        -------
        None
            No return value.
        """
        commands = _mysql_session_commands(
            {
                "driver": "mysql",
                "charset": "utf8mb4",
                "collation": "utf8mb4_unicode_ci",
                "strict": True,
            },
        )
        self.assertIn("SET NAMES utf8mb4 COLLATE utf8mb4_unicode_ci", commands)
        self.assertTrue(
            any("STRICT_TRANS_TABLES" in command for command in commands),
        )

    def testPooledSessionFollowsApplicationTimezone(self) -> None:
        """Set the application zone on checkout and refresh it after a config change.

        Returns
        -------
        None
            No return value.
        """
        for driver, statement in (
            ("mysql", "SET SESSION time_zone='America/New_York'"),
            ("postgresql", "SET TIME ZONE 'America/New_York'"),
            ("redshift", "SET timezone TO 'America/New_York'"),
            ("oracle", "ALTER SESSION SET TIME_ZONE='America/New_York'"),
        ):
            with (
                self.subTest(driver=driver),
                patch("orionis.database.dialect.event.listens_for") as listens,
                patch("orionis.database.dialect.DateTime.getTimezone") as timezone,
            ):
                engine = Mock()
                engine.dialect.name = driver
                configure_session_timezone(engine)
                listens.assert_called_once_with(engine, "checkout")
                checkout = listens.return_value.call_args.args[0]
                connection, record = Mock(), Mock(info={})
                timezone.return_value = "America/New_York"
                checkout(connection, record, None)
                checkout(connection, record, None)
                executed = connection.cursor.return_value.execute
                self.assertEqual(executed.call_count, 2)
                self.assertEqual(
                    [call.args for call in executed.call_args_list],
                    [(statement,), (statement,)],
                )
                timezone.return_value = "UTC"
                checkout(connection, record, None)
                expected = "+00:00" if driver == "mysql" else "UTC"
                connection.cursor.return_value.execute.assert_called_with(
                    statement.replace("America/New_York", expected),
                )
                self.assertEqual(connection.cursor.return_value.close.call_count, 3)
                self.assertEqual(
                    connection.commit.call_count,
                    3 if driver in {"postgresql", "redshift"} else 0,
                )

    def testMysqlRelaxedModeWhenStrictDisabled(self) -> None:
        """Apply the relaxed sql_mode preset when strict is disabled.

        Validates the strict switch translation.

        Returns
        -------
        None
            No return value.
        """
        commands = _mysql_session_commands(
            {
                "driver": "mysql",
                "strict": False,
            },
        )
        self.assertIn("SET SESSION sql_mode='NO_ENGINE_SUBSTITUTION'", commands)

    def testMysqlSessionRejectsMalformedIdentifiers(self) -> None:
        """Skip charset/collation values that are not plain identifiers.

        Validates the session command injection guard.

        Returns
        -------
        None
            No return value.
        """
        commands = _mysql_session_commands(
            {
                "driver": "mysql",
                "charset": "utf8; DROP TABLE users",
            },
        )
        self.assertFalse(any("SET NAMES" in command for command in commands))

    # ── SQL Server ─────────────────────────────────────────────────────────────────

    def testSqlServerUrlUsesAioodbcDialect(self) -> None:
        """Build the SQL Server URL with the aioodbc async dialect.

        Validates dialect selection and endpoint propagation.

        Returns
        -------
        None
            No return value.
        """
        url = build_engine_url(
            {
                "driver": "sqlserver",
                "host": "127.0.0.1",
                "port": 1433,
                "database": "orionis",
                "username": "sa",
                "password": "secret",
            },
        )
        self.assertEqual(url.drivername, "mssql+aioodbc")
        self.assertEqual(url.port, 1433)
        self.assertEqual(url.database, "orionis")

    def testSqlServerUrlCarriesOdbcDriver(self) -> None:
        """Forward the ODBC driver name through the URL query.

        Validates the default and explicit ODBC driver selection.

        Returns
        -------
        None
            No return value.
        """
        default_url = build_engine_url(
            {
                "driver": "sqlserver",
                "host": "h",
                "database": "d",
            },
        )
        self.assertEqual(
            default_url.query.get("driver"),
            "ODBC Driver 18 for SQL Server",
        )

        explicit_url = build_engine_url(
            {
                "driver": "sqlserver",
                "host": "h",
                "database": "d",
                "odbc_driver": "ODBC Driver 17 for SQL Server",
            },
        )
        self.assertEqual(
            explicit_url.query.get("driver"),
            "ODBC Driver 17 for SQL Server",
        )

    def testSqlServerEncryptionFlagsAreNormalized(self) -> None:
        """Normalize encryption switches to the yes/no ODBC convention.

        Validates boolean and textual switch normalization.

        Returns
        -------
        None
            No return value.
        """
        url = build_engine_url(
            {
                "driver": "sqlserver",
                "host": "h",
                "database": "d",
                "encrypt": True,
                "trust_server_certificate": False,
            },
        )
        self.assertEqual(url.query.get("Encrypt"), "yes")
        self.assertEqual(url.query.get("TrustServerCertificate"), "no")

        textual = build_engine_url(
            {
                "driver": "sqlserver",
                "host": "h",
                "database": "d",
                "encrypt": "no",
                "trust_server_certificate": "YES",
            },
        )
        self.assertEqual(textual.query.get("Encrypt"), "no")
        self.assertEqual(textual.query.get("TrustServerCertificate"), "yes")

    # ── Dependency hints ─────────────────────────────────────────────────────────

    def testMissingDependencyErrorCarriesInstallHint(self) -> None:
        """Build actionable errors for missing async driver packages.

        Validate the package name and uv command for the install extra.

        Returns
        -------
        None
            No return value.
        """
        cause = ModuleNotFoundError("No module named 'aioodbc'")
        error = missing_dependency_error("sqlserver", cause)
        self.assertIsInstance(error, MissingDatabaseDependencyException)
        self.assertIn("aioodbc", str(error))
        self.assertIn("uv add 'orionis[sqlserver]'", str(error))

    def testMissingDependencyErrorForEveryDriver(self) -> None:
        """Provide hints for every supported driver.

        Validate the hint registry and its uv installation commands.

        Returns
        -------
        None
            No return value.
        """
        cause = ModuleNotFoundError("boom")
        for driver, package in (
            ("sqlite", "aiosqlite"),
            ("mysql", "aiomysql"),
            ("pgsql", "asyncpg"),
            ("oracle", "oracledb"),
            ("sqlserver", "aioodbc"),
            ("redshift", "redshift_connector"),
        ):
            error = missing_dependency_error(driver, cause)
            requirement = "orionis" if driver == "sqlite" else f"orionis[{driver}]"
            self.assertIn(package, str(error))
            self.assertIn(f"uv add '{requirement}'", str(error))

    def testMissingDependencyErrorForSyncDriver(self) -> None:
        """Report the synchronous package name for a missing sync driver.

        Validate uv install hints for the optional APScheduler DBAPI drivers.

        Returns
        -------
        None
            No return value.
        """
        cause = ModuleNotFoundError("Missing DBAPI driver")
        for driver, package in (
            ("mysql", "pymysql"),
            ("pgsql", "psycopg2"),
            ("oracle", "oracledb"),
            ("sqlserver", "pyodbc"),
            ("redshift", "redshift_connector"),
        ):
            error = missing_dependency_error(driver, cause, sync=True)
            self.assertIn(package, str(error))
            self.assertIn(f"uv add 'orionis[{driver}]'", str(error))

    # ── Synchronous engine (APScheduler jobstore) ────────────────────────────

    def testBuildEngineUrlSyncUsesBlockingDialects(self) -> None:
        """Select the blocking DBAPI dialect when sync is requested.

        Validates every first-party driver against its synchronous
        SQLAlchemy dialect, used by the APScheduler jobstore.

        Returns
        -------
        None
            No return value.
        """
        expectations = {
            "sqlite": "sqlite",
            "mysql": "mysql+pymysql",
            "pgsql": "postgresql+psycopg2",
            "oracle": "oracle+oracledb",
            "sqlserver": "mssql+pyodbc",
            "redshift": "redshift+redshift_connector",
        }
        for driver, drivername in expectations.items():
            config = {
                "driver": driver,
                "host": "localhost",
                "database": "orionis",
                "username": "user",
                "password": "secret",
            }
            url = build_engine_url(config, sync=True)
            self.assertEqual(url.drivername, drivername)

    def testPgsqlSyncUsesLibpqOptionsAndOmitsAsyncOnlyArgs(self) -> None:
        """Apply PostgreSQL session options in the blocking libpq dialect.

        Validates TLS, encoding and escaped search_path without forwarding
        the asyncpg-only ssl and server_settings keywords.

        Returns
        -------
        None
            No return value.
        """
        options = engine_options(
            {
                "driver": "pgsql",
                "sslmode": "require",
                "charset": "UTF8",
                "search_path": "orionis_it_suite, pg_catalog",
            },
            sync=True,
        )
        self.assertEqual(
            options["connect_args"],
            {
                "sslmode": "require",
                "client_encoding": "UTF8",
                "options": "-csearch_path=orionis_it_suite,\\ pg_catalog",
            },
        )
        self.assertNotIn("ssl", options["connect_args"])
        self.assertNotIn("server_settings", options["connect_args"])

    def testRedshiftUrlUsesTheOfficialDriverAndPreservesCredentials(self) -> None:
        """Build both Redshift modes with the AWS connector without rewriting secrets.

        Returns
        -------
        None
            No return value.
        """
        credential = " leading @:/?#% trailing "
        config = {
            "driver": "redshift",
            "host": "warehouse.example.com",
            "port": 5439,
            "database": "analytics",
            "username": "analyst",
            "password": credential,
        }
        for sync in (False, True):
            url = build_engine_url(config, sync=sync)
            self.assertEqual(url.drivername, "redshift+redshift_connector")
            self.assertEqual(url.host, "warehouse.example.com")
            self.assertEqual(url.port, 5439)
            self.assertEqual(url.database, "analytics")
            self.assertEqual(url.username, "analyst")
            self.assertEqual(url.password, credential)

    def testRedshiftOptionsForwardNativeAuthenticationAndTlsFields(self) -> None:
        """Pass connector options identically in blocking and asynchronous modes.

        Returns
        -------
        None
            No return value.
        """
        settings = {
            "ssl": False,
            "sslmode": "verify-ca",
            "timeout": None,
            "iam": True,
            "region": "us-east-1",
            "cluster_identifier": "warehouse",
            "db_user": "analyst",
            "profile": "development",
            "is_serverless": True,
            "serverless_work_group": "analytics",
            "serverless_acct_id": "123456789012",
        }
        for sync in (False, True):
            options = engine_options({"driver": "redshift", **settings}, sync=sync)
            self.assertEqual(options["connect_args"], settings)
            self.assertTrue(options["hide_parameters"])
        self.assertEqual(
            engine_options({"driver": "redshift"})["connect_args"],
            {"ssl": True, "sslmode": "verify-full", "timeout": 30},
        )
