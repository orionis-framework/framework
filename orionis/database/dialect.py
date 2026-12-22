# ruff: noqa: TC002, TC003
# Retain engine and callback types for runtime annotation resolution.
"""Provide database operations.

Includes ``resolve_driver``, ``missing_dependency_error``, ``build_engine_url``,
``engine_options``.
"""

from __future__ import annotations
from asyncio import create_task, ensure_future
from importlib import import_module
import re
from threading import Lock
from typing import Any, Protocol
from sqlalchemy import URL, Engine, event
from sqlalchemy.dialects import registry
from sqlalchemy.pool import AsyncAdaptedQueuePool, ConnectionPoolEntry, QueuePool
from orionis.database.exceptions import (
    DatabaseException,
    MissingDatabaseDependencyException,
    UnsupportedDriverException,
    oracle_error_code,
)
from orionis.database.threaded.worker import _wait_for_completion
from collections.abc import Awaitable, Callable
from sqlalchemy.engine import Connection as SqlConnection
from sqlalchemy.engine.interfaces import DBAPIConnection, Dialect
from sqlalchemy.exc import NoSuchModuleError
from sqlalchemy.ext.asyncio import AsyncEngine
from orionis.database.threaded.engine import ThreadedEngine
from orionis.support.facades.datetime import DateTime

# Map of Orionis driver names to SQLAlchemy async dialect names.
_ASYNC_DIALECTS: dict[str, str] = {
    "sqlite": "sqlite+aiosqlite",
    "mysql": "mysql+aiomysql",
    "pgsql": "postgresql+asyncpg",
    "oracle": "oracle+oracledb_async",
    "sqlserver": "mssql+aioodbc",
    "redshift": "redshift+redshift_connector",
}
"""Map of Orionis driver names to SQLAlchemy async dialect names."""

# Map of Orionis driver names to (driver package, install extra) hints.
_ASYNC_DRIVER_PACKAGES: dict[str, tuple[str, str]] = {
    "sqlite": ("aiosqlite", "orionis"),
    "mysql": ("aiomysql", "orionis[mysql]"),
    "pgsql": ("asyncpg", "orionis[pgsql]"),
    "oracle": ("oracledb", "orionis[oracle]"),
    "sqlserver": ("aioodbc", "orionis[sqlserver]"),
    "redshift": ("redshift_connector", "orionis[redshift]"),
}
"""Map of Orionis driver names to (driver package, install extra) hints."""

# Map of Orionis driver names to SQLAlchemy dialects backed by a blocking
# (synchronous) DBAPI driver. Used to build engines for consumers that
# cannot use the async engine, such as APScheduler's scheduleTaskStore.
_SYNC_DIALECTS: dict[str, str] = {
    "sqlite": "sqlite",
    "mysql": "mysql+pymysql",
    "pgsql": "postgresql+psycopg2",
    "oracle": "oracle+oracledb",
    "sqlserver": "mssql+pyodbc",
    "redshift": "redshift+redshift_connector",
}
"""
Map of Orionis driver names to SQLAlchemy dialects backed by a blocking
(synchronous) DBAPI driver. Used to build engines for consumers that cannot use the
async engine, such as APScheduler's scheduleTaskStore.
"""

# Map of Orionis driver names to (driver package, install extra) hints for the
# synchronous DBAPI drivers above. SQLite needs nothing extra (stdlib
# sqlite3); Oracle reuses the async package, which also works synchronously.
# The other extras install both the async and sync driver together.
_SYNC_DRIVER_PACKAGES: dict[str, tuple[str, str]] = {
    "sqlite": ("sqlite3", "the Python standard library"),
    "mysql": ("pymysql", "orionis[mysql]"),
    "pgsql": ("psycopg2", "orionis[pgsql]"),
    "oracle": ("oracledb", "orionis[oracle]"),
    "sqlserver": ("pyodbc", "orionis[sqlserver]"),
    "redshift": ("redshift_connector", "orionis[redshift]"),
}
"""
Map of Orionis driver names to (driver package, install extra) hints for the
synchronous DBAPI drivers above. SQLite needs nothing extra (stdlib sqlite3); Oracle
reuses the async package, which also works synchronously. The other extras install
both the async and sync driver together.
"""

# Default ODBC driver used for SQL Server connections.
_DEFAULT_ODBC_DRIVER: str = "ODBC Driver 18 for SQL Server"
"""Default ODBC driver used for SQL Server connections."""

_ORACLE_MODE_LOCK = Lock()
"""Serialize mode selection for concurrent Oracle engine factories."""

# Charset and collation identifiers accepted in session commands.
_IDENTIFIER_PATTERN: re.Pattern[str] = re.compile(r"^\w+$", re.ASCII)
"""Charset and collation identifiers accepted in session commands."""

# MySQL strict sql_mode flags.
_MYSQL_STRICT_MODE: str = (
    "ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,"
    "NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION"
)
"""MySQL strict sql_mode flags."""

# MySQL relaxed sql_mode applied when strict mode is disabled.
_MYSQL_RELAXED_MODE: str = "NO_ENGINE_SUBSTITUTION"
"""MySQL relaxed sql_mode applied when strict mode is disabled."""

_SESSION_TIMEZONE_SQL = {
    "mysql": "SET SESSION time_zone='{}'",
    "postgresql": "SET TIME ZONE '{}'",
    "redshift": "SET timezone TO '{}'",
    "oracle": "ALTER SESSION SET TIME_ZONE='{}'",
}
"""Per-connection SQL for installing a validated application timezone."""

# SQLite database markers that identify an in-memory database.
_SQLITE_MEMORY_MARKERS: frozenset[str] = frozenset({":memory:", ""})
"""SQLite database markers that identify an in-memory database."""

_REDSHIFT_CONNECT_OPTIONS: tuple[str, ...] = (
    "ssl",
    "sslmode",
    "timeout",
    "iam",
    "region",
    "cluster_identifier",
    "db_user",
    "profile",
    "is_serverless",
    "serverless_work_group",
    "serverless_acct_id",
)
"""Redshift connect options definitions used by ``dialect``."""


class _MySQLParameterEscaper:
    """Escape binary parameters independently of aiomysql's removed converter."""

    __slots__ = ("_original",)
    """Declare the instance attribute slots reserved by this class."""

    def __init__(self, original: Callable[[object], object]) -> None:
        """
        Retain the connection's existing nonbinary parameter conversion.

        Parameters
        ----------
        original : collections.abc.Callable
            Original escape method owned by this connection.

        Returns
        -------
        None
            No return value.
        """
        self._original = original
        """Original escape method owned by this connection."""

    def __call__(self, value: object) -> object:
        """
        Convert binary values to charset-independent MySQL hex literals.

        Parameters
        ----------
        value : object
            One bound DBAPI parameter.

        Returns
        -------
        object
            Binary hex literal or the original nonbinary conversion result.
        """
        if isinstance(value, (bytes, bytearray, memoryview)):
            return "_binary X'" + bytes(value).hex() + "'"
        return self._original(value)


def _configure_mysql_binary_parameters(dbapi_connection: object) -> None:
    """
    Install safe binary conversion on one adapted aiomysql connection.

    PyMySQL 1.2.3 keeps ``escape_bytes_prefixed`` as a noncallable import alias;
    aiomysql 0.3.2 calls that alias for every bytes parameter. Hex literals keep
    binary storage working without downgrading PyMySQL or patching its modules.

    Parameters
    ----------
    dbapi_connection : object
        SQLAlchemy DBAPI adapter exposing its underlying driver connection.

    Returns
    -------
    None
        No return value.
    """
    connection = getattr(dbapi_connection, "driver_connection", None)
    if connection is None:
        return
    original = getattr(connection, "escape", None)
    if callable(original) and not isinstance(original, _MySQLParameterEscaper):
        connection.escape = _MySQLParameterEscaper(original)


def resolve_driver(config: dict[str, Any]) -> str:
    """
    Extract and validate the driver name from a connection configuration.

    Parameters
    ----------
    config : dict
        Connection configuration containing a ``driver`` key.

    Returns
    -------
    str
        Normalized driver name.

    Raises
    ------
    orionis.database.UnsupportedDriverException
        If the driver is missing or has no registered dialect.
    """
    driver = str(config.get("driver", "")).strip().lower()
    if driver not in _ASYNC_DIALECTS:
        supported = ", ".join(sorted(_ASYNC_DIALECTS))
        error_msg = (
            f"Unsupported database driver '{driver}'. Supported drivers: {supported}."
        )
        raise UnsupportedDriverException(error_msg)
    return driver


def uses_threaded_engine(config: dict[str, Any]) -> bool:
    """
    Select the worker-backed engine for drivers using a blocking DBAPI.

    Parameters
    ----------
    config : dict
        Validated connection configuration.

    Returns
    -------
    bool
        Whether the asynchronous connection API needs a worker-backed engine.
    """
    driver = resolve_driver(config)
    return driver == "redshift" or (
        driver == "oracle" and config.get("thick_mode") is True
    )


def initialize_oracle_driver(config: dict[str, Any]) -> None:
    """
    Select the process-wide python-oracledb mode when creating an Oracle engine.

    Parameters
    ----------
    config : dict
        Validated connection configuration.

    Returns
    -------
    None
        Complete when the driver is ready or another database was selected.

    Raises
    ------
    orionis.database.DatabaseException
        If the Oracle Client cannot load or the process already uses another mode.
    """
    if resolve_driver(config) != "oracle":
        return
    oracle = import_module("oracledb")
    thick = config.get("thick_mode") is True
    try:
        with _ORACLE_MODE_LOCK:
            if not thick:
                oracle.enable_thin_mode()
            elif oracle.is_thin_mode():
                # Reuse any OCI client initialized by the host application.
                oracle.init_oracle_client()
    except oracle.Error as exc:
        code = oracle_error_code(exc)
    else:
        return

    if code == "DPI-1047":
        message = (
            "Oracle Thick mode could not load the Oracle Client libraries (DPI-1047). "
            "Make a compatible Oracle Client available to the process."
        )
        raise MissingDatabaseDependencyException(message)
    mode = "Thick" if thick else "Thin"
    diagnostic = f" ({code})" if code else ""
    message = (
        f"Cannot initialize Oracle {mode} mode{diagnostic}. "
        "All Oracle connections in one process must use the same driver mode."
    )
    raise DatabaseException(message)


def missing_dependency_error(
    driver: str,
    cause: ImportError | NoSuchModuleError,
    *,
    sync: bool = False,
) -> MissingDatabaseDependencyException:
    """
    Build the exception raised when a DB driver package is absent.

    Parameters
    ----------
    driver : str
        Orionis driver name whose package is missing.
    cause : ImportError | ``sqlalchemy.exc.NoSuchModuleError``
        Original missing driver or dialect error raised by the engine.
    sync : bool, optional
        Whether the missing package is the blocking (synchronous) driver
        instead of the default async one.

    Returns
    -------
    orionis.database.MissingDatabaseDependencyException
        Exception with an actionable uv installation hint.
    """
    packages: dict[str, tuple[str, str]] = (
        _SYNC_DRIVER_PACKAGES if sync else _ASYNC_DRIVER_PACKAGES
    )
    package, extra = packages.get(driver, (driver, "orionis"))
    error_msg = (
        f"The '{driver}' connection requires the '{package}' package "
        f"({cause}). Install it with: uv add '{extra}'"
    )
    return MissingDatabaseDependencyException(error_msg)


def build_engine_url(
    config: dict[str, Any],
    *,
    sync: bool = False,
) -> URL:
    """
    Build the engine URL for a connection configuration.

    Parameters
    ----------
    config : dict
        Connection configuration produced by the database config entities.
    sync : bool, optional
        Whether to select the blocking DBAPI dialect instead of the async
        one.

    Returns
    -------
    ``sqlalchemy.URL``
        Engine URL for the configured driver.

    Raises
    ------
    orionis.database.UnsupportedDriverException
        If the driver has no registered dialect.
    """
    driver = resolve_driver(config)
    if driver == "redshift":
        registry.register(
            "redshift.redshift_connector",
            "orionis.database.redshift",
            "RedshiftDialect",
        )
    blocking = sync or uses_threaded_engine(config)
    dialects = _SYNC_DIALECTS if blocking else _ASYNC_DIALECTS
    dialect = dialects[driver]
    if driver == "sqlite":
        return _sqlite_url(config, dialect)
    if driver == "oracle":
        return _oracle_url(config, dialect)
    return _server_url(driver, config, dialect)


def engine_options(
    config: dict[str, Any],
    *,
    sync: bool = False,
) -> dict[str, Any]:
    """
    Build SQLAlchemy engine options for the configured database driver.

    For Oracle, enable ``pool_pre_ping`` to validate connections before reuse.

    Parameters
    ----------
    config : dict[str, Any]
        Database driver name and connection settings.
    sync : bool, optional
        Select options for a synchronous engine when true.

    Returns
    -------
    dict[str, Any]
        Keyword arguments for the engine factory.

    Raises
    ------
    orionis.database.UnsupportedDriverException
        If the configuration names an unsupported driver.
    """
    driver = resolve_driver(config)
    options: dict[str, Any] = {
        "echo": False,
        "future": True,
        "hide_parameters": True,
    }

    if driver == "sqlite" and _is_sqlite_memory(config):
        # In-memory databases retain one connection with exclusive checkout.
        options["poolclass"] = QueuePool if sync else AsyncAdaptedQueuePool
        options["pool_size"] = 1
        options["max_overflow"] = 0
        options["connect_args"] = {"check_same_thread": False}
        return options

    if driver == "redshift":
        connect_args = {"ssl": True, "sslmode": "verify-full", "timeout": 30}
        connect_args.update(
            {
                name: config[name]
                for name in _REDSHIFT_CONNECT_OPTIONS
                if name in config
            },
        )
        connect_args["sslmode"] = _enum_value(connect_args["sslmode"])
        options["connect_args"] = connect_args
        return options

    if driver == "pgsql":
        connect_args = _pgsql_connect_args(config, sync=sync)
        if connect_args:
            options["connect_args"] = connect_args
        return options

    if driver == "oracle":
        options["pool_pre_ping"] = True
        # A full DSN bypasses the host/port URL components entirely.
        dsn = config.get("dsn") or config.get("tns_name")
        if dsn:
            options["connect_args"] = {"dsn": str(dsn)}
        return options

    return options


def _pgsql_connect_args(
    config: dict[str, Any],
    *,
    sync: bool = False,
) -> dict[str, Any]:
    """
    Build asyncpg or libpq connect arguments for PostgreSQL.

    Maps ``sslmode`` to the driver ``ssl`` argument and forwards the
    configured ``search_path`` and ``charset`` as server settings.

    Parameters
    ----------
    config : dict
        PostgreSQL connection configuration.
    sync : bool, optional
        Whether to build the blocking libpq options instead of asyncpg settings.

    Returns
    -------
    dict
        Driver connect arguments; empty when nothing is configured.
    """
    if sync:
        return _pgsql_sync_connect_args(config)
    connect_args: dict[str, Any] = {}

    # asyncpg accepts libpq-style ssl mode strings directly.
    sslmode = _config_text(config, "sslmode")
    if sslmode:
        connect_args["ssl"] = sslmode

    server_settings: dict[str, str] = {}
    search_path = _config_text(config, "search_path")
    if search_path:
        server_settings["search_path"] = search_path
    charset = _config_text(config, "charset")
    if charset:
        server_settings["client_encoding"] = charset
    if server_settings:
        connect_args["server_settings"] = server_settings

    return connect_args


def _pgsql_sync_connect_args(config: dict[str, Any]) -> dict[str, Any]:
    """Build libpq connection arguments with one escaped search-path option.

    Parameters
    ----------
    config : dict[str, typing.Any]
        PostgreSQL connection settings for the blocking driver.

    Returns
    -------
    dict[str, typing.Any]
        SSL, client encoding and safely escaped startup options.
    """
    connect_args: dict[str, Any] = {}
    for key, source in (("sslmode", "sslmode"), ("client_encoding", "charset")):
        value = _config_text(config, source)
        if value:
            connect_args[key] = value
    search_path = _config_text(config, "search_path")
    if search_path:
        escaped = "".join(
            "\\" + character if character == "\\" or character.isspace() else character
            for character in search_path
        )
        connect_args["options"] = "-csearch_path=" + escaped
    return connect_args


def configure_session_timezone(engine: Engine) -> None:
    """
    Apply the active application zone before using a pooled SQL session.

    Parameters
    ----------
    engine : ``Engine``
        SQLAlchemy engine whose pooled sessions need a time zone.

    Returns
    -------
    None
        Register a checkout listener on dialects with session timezones.
    """
    driver = engine.dialect.name
    template = _SESSION_TIMEZONE_SQL.get(driver)
    if template is None:
        return

    @event.listens_for(engine, "checkout")
    def _apply_timezone(
        dbapi_connection: DBAPIConnection,
        _record: ConnectionPoolEntry,
        _proxy: object,
    ) -> None:
        """
        Set the application time zone on each pooled connection checkout.

        Parameters
        ----------
        dbapi_connection : DBAPIConnection
            Native connection checked out of the pool.
        _record : ConnectionPoolEntry
            Pool entry associated with the connection.
        _proxy : object
            Checkout proxy supplied by SQLAlchemy.

        Returns
        -------
        None
            Apply the configured time zone to the database session.
        """
        zone = DateTime.getTimezone()
        # A previous borrower can change the SQL session directly. Reapply
        # the zone on every lease even if application configuration is stable.
        # SET/ALTER SESSION do not uniformly accept parameter markers. IANA
        # keys use ASCII letters, digits and a small set of punctuation marks.
        if re.fullmatch(r"[a-zA-Z0-9_./+-]+", zone) is None:
            message = f"Invalid SQL session timezone name {zone!r}."
            raise ValueError(message)
        # MySQL accepts UTC by offset even without named timezone tables.
        value = "+00:00" if driver == "mysql" and zone == "UTC" else zone
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute(template.format(value))
        finally:
            cursor.close()
        if driver in {"postgresql", "redshift"}:
            # These drivers begin a transaction for SET. Persist the setting
            # before the caller starts its own transaction or rolls it back.
            dbapi_connection.commit()


def configure_engine(
    engine: AsyncEngine | ThreadedEngine,
    config: dict[str, Any],
) -> None:
    """
    Apply driver-specific session settings to a freshly built engine.

    Apply SQLite PRAGMAs when connecting. Set the timezone, charset,
    collation and SQL mode for each new MySQL connection.

    Parameters
    ----------
    engine : ``AsyncEngine`` | ThreadedEngine
        Engine to configure.
    config : dict
        Connection configuration.

    Returns
    -------
    None
        Install connection event handlers on the supplied engine.

    Raises
    ------
    orionis.database.UnsupportedDriverException
        If the configuration names an unsupported driver.
    """
    statements = _session_statements(config)
    driver = resolve_driver(config)
    configure_session_timezone(engine.sync_engine)
    native_creator = (driver, engine.sync_engine.dialect.driver) in {
        ("sqlserver", "aioodbc"),
        ("oracle", "oracledb"),
    }
    if native_creator and not isinstance(engine, ThreadedEngine):
        _configure_async_native_creation(engine, driver)
    sqlite = driver == "sqlite"
    mysql_async = driver == "mysql" and engine.sync_engine.dialect.driver == "aiomysql"
    if not statements and not sqlite and not mysql_async:
        return

    if sqlite:
        event.listen(engine.sync_engine, "begin", _begin_sqlite_transaction)
        event.listen(engine.sync_engine, "before_cursor_execute", _begin_pending_sqlite)

    # Register a Core pool event on the underlying sync engine; the async
    # adapters expose a synchronous cursor facade suitable for session setup.
    @event.listens_for(engine.sync_engine, "connect")
    def _apply_session_statements(
        dbapi_connection: object,
        _record: object,
    ) -> None:
        """
        Apply configured session settings to a new pooled connection.

        Parameters
        ----------
        dbapi_connection : object
            Synchronous DBAPI connection receiving the session settings.
        _record : object
            Pool record associated with the new connection; unused.

        Returns
        -------
        None
            No return value.
        """
        if sqlite:
            dbapi_connection.isolation_level = None
        if mysql_async:
            _configure_mysql_binary_parameters(dbapi_connection)
        if not statements:
            return
        cursor = dbapi_connection.cursor()
        try:
            for statement in statements:
                cursor.execute(statement)
        finally:
            cursor.close()


def _begin_sqlite_transaction(connection: SqlConnection) -> None:
    """
    Start a SQLite transaction using the requested write reservation.

    Parameters
    ----------
    connection : ``sqlalchemy.engine.Connection``
        Connection whose execution options select the transaction mode.

    Returns
    -------
    None
        No return value.
    """
    options = connection.get_execution_options()
    pending = options.get("orionis_sqlite_begin")
    if pending is None:
        connection.exec_driver_sql(
            "BEGIN IMMEDIATE" if options.get("sqlite_begin_immediate") else "BEGIN",
        )
    else:
        pending["begin"] = True


def _begin_pending_sqlite(connection: SqlConnection, *_details: object) -> None:
    """
    Start an explicit SQLite transaction before its first cursor operation.

    Parameters
    ----------
    connection : ``SqlConnection``
        Connection used for the current statement.
    *_details : object
        Additional event arguments supplied by SQLAlchemy.

    Returns
    -------
    None
        Acquire the requested reservation before SQLite reads its catalog.
    """
    options = connection.get_execution_options()
    pending = options.get("orionis_sqlite_begin")
    if pending and pending.pop("begin", False):
        try:
            connection.exec_driver_sql(
                "BEGIN IMMEDIATE" if options.get("sqlite_begin_immediate") else "BEGIN",
            )
        except BaseException:
            pending["begin"] = True
            connection.execution_options(sqlite_begin_immediate=False)
            raise


class _AsyncDBAPIClient(Protocol):
    """Keep the native async client alive until close finishes after cancellation."""

    async def close(self) -> None:
        """
        Release the underlying native database handle.

        Returns
        -------
        None
            No return value.
        """
        ...


class _AsyncNativeCreator:
    """Collect a late native client before propagating caller cancellation."""

    __slots__ = ("_creator",)
    """Declare the instance attribute slots reserved by this class."""

    def __init__(
        self,
        creator: Callable[..., Awaitable[_AsyncDBAPIClient]],
    ) -> None:
        """
        Store the native database client factory.

        Parameters
        ----------
        creator : collections.abc.Callable
            Factory that asynchronously creates a native database client.

        Returns
        -------
        None
            No return value.
        """
        self._creator = creator
        """Factory that asynchronously creates a native database client."""

    async def __call__(
        self,
        *args: object,
        **kwargs: object,
    ) -> _AsyncDBAPIClient:
        """
        Create a native client and collect it if cancellation arrives late.

        Parameters
        ----------
        *args : object
            Positional arguments passed to the native creator.
        **kwargs : object
            Keyword arguments passed to the native creator.

        Returns
        -------
        orionis.database.dialect._AsyncDBAPIClient
            Created native database client.
        """

        async def close_late(client: _AsyncDBAPIClient) -> None:
            """
            Close a client created after its caller was cancelled.

            Parameters
            ----------
            client : orionis.database.dialect._AsyncDBAPIClient
                Late result from the native creator.

            Returns
            -------
            None
                No return value.
            """
            await _wait_for_completion(create_task(client.close()))

        return await _wait_for_completion(
            ensure_future(self._creator(*args, **kwargs)),
            on_cancel=close_late,
        )


def _configure_async_native_creation(engine: AsyncEngine, driver: str) -> None:
    """
    Protect native client creation while keeping pool waiters cancellable.

    Parameters
    ----------
    engine : ``sqlalchemy.ext.asyncio.AsyncEngine``
        Engine whose native creator will be wrapped.
    driver : str
        Orionis driver name used to select the native creator.

    Returns
    -------
    None
        No return value.
    """

    @event.listens_for(engine.sync_engine, "do_connect")
    def protect_native_creator(
        dialect: Dialect,
        _record: object,
        _args: list[Any],
        parameters: dict[str, Any],
    ) -> None:
        """
        Wrap the dialect's native creator for cancellation-safe cleanup.

        Parameters
        ----------
        dialect : ``sqlalchemy.engine.interfaces.Dialect``
            SQLAlchemy dialect creating the native connection.
        _record : object
            Pool record supplied by SQLAlchemy; unused.
        _args : list of typing.Any
            Positional arguments supplied by the dialect; unused.
        parameters : dict of str ``to`` typing.Any
            Connection parameters containing the native creator.

        Returns
        -------
        None
            No return value.
        """
        creator = parameters.get("async_creator_fn")
        if not isinstance(creator, _AsyncNativeCreator):
            if creator is None:
                creator = (
                    dialect.loaded_dbapi.aioodbc.connect
                    if driver == "sqlserver"
                    else dialect.loaded_dbapi.oracledb.connect_async
                )
            parameters["async_creator_fn"] = _AsyncNativeCreator(creator)


def _session_statements(config: dict[str, Any]) -> tuple[str, ...]:
    """
    Build the per-connection session statements for a configuration.

    Parameters
    ----------
    config : dict
        Connection configuration.

    Returns
    -------
    tuple of str
        Statements to run on each new pooled connection.
    """
    driver = resolve_driver(config)
    if driver == "sqlite":
        return _sqlite_pragmas(config)
    if driver == "mysql":
        return _mysql_session_commands(config)
    return ()


def _mysql_session_commands(config: dict[str, Any]) -> tuple[str, ...]:
    """
    Build the MySQL session commands for a configuration.

    Apply the configured charset, collation and SQL mode.

    Parameters
    ----------
    config : dict
        MySQL connection configuration.

    Returns
    -------
    tuple of str
        Session commands to run on each new pooled connection.
    """
    commands: list[str] = []

    # Charset and collation are validated as identifiers before being
    # embedded; both originate from trusted configuration entities.
    charset = _config_text(config, "charset")
    if charset and _IDENTIFIER_PATTERN.fullmatch(charset):
        command = f"SET NAMES {charset}"
        collation = _config_text(config, "collation")
        if collation and _IDENTIFIER_PATTERN.fullmatch(collation):
            command += f" COLLATE {collation}"
        commands.append(command)

    strict = config.get("strict")
    if strict is not None:
        mode = _MYSQL_STRICT_MODE if _yes_no(strict) == "yes" else _MYSQL_RELAXED_MODE
        commands.append(f"SET SESSION sql_mode='{mode}'")

    return tuple(commands)


def _sqlite_url(config: dict[str, Any], dialect: str) -> URL:
    """
    Build the engine URL for a SQLite connection.

    The engine URL is always derived from the ``database`` path; the
    informational ``url`` key (sync-style DSN) is intentionally ignored.

    Parameters
    ----------
    config : dict
        SQLite connection configuration.
    dialect : str
        SQLAlchemy dialect name to build the URL for.

    Returns
    -------
    ``sqlalchemy.URL``
        SQLite engine URL.
    """
    database = str(config.get("database", "") or "")
    if database in _SQLITE_MEMORY_MARKERS:
        database = ":memory:"
    return URL.create(dialect, database=database)


def _config_text(config: dict[str, Any], key: str) -> str | None:
    """
    Extract a trimmed text value from a configuration mapping.

    Parameters
    ----------
    config : dict
        Connection configuration.
    key : str
        Configuration key to read.

    Returns
    -------
    str or None
        Trimmed value, or ``None`` when empty or absent.
    """
    value = str(config.get(key, "") or "").strip()
    return value or None


def _server_url(driver: str, config: dict[str, Any], dialect: str) -> URL:
    """
    Build the engine URL for host-based drivers.

    Covers MySQL, PostgreSQL, and SQL Server connections addressed by
    host, port, and database name.

    Parameters
    ----------
    driver : str
        Normalized driver name.
    config : dict
        Connection configuration.
    dialect : str
        SQLAlchemy dialect name to build the URL for.

    Returns
    -------
    ``sqlalchemy.URL``
        Engine URL with credentials, host, port, and database.
    """
    return URL.create(
        dialect,
        username=_config_text(config, "username"),
        password=config.get("password"),
        host=_config_text(config, "host"),
        port=int(config["port"]) if config.get("port") else None,
        database=_config_text(config, "database"),
        query=_server_query(driver, config),
    )


def _server_query(driver: str, config: dict[str, Any]) -> dict[str, str]:
    """
    Build the URL query parameters for host-based drivers.

    Parameters
    ----------
    driver : str
        Normalized driver name.
    config : dict
        Connection configuration.

    Returns
    -------
    dict of str ``to`` str
        Query parameters for the engine URL.
    """
    query: dict[str, str] = {}

    if driver == "mysql":
        charset = _config_text(config, "charset")
        if charset:
            query["charset"] = charset
        unix_socket = _config_text(config, "unix_socket")
        if unix_socket:
            query["unix_socket"] = unix_socket

    if driver == "sqlserver":
        query["driver"] = _config_text(config, "odbc_driver") or _DEFAULT_ODBC_DRIVER
        if config.get("encrypt") is not None:
            query["Encrypt"] = _yes_no(config["encrypt"])
        if config.get("trust_server_certificate") is not None:
            query["TrustServerCertificate"] = _yes_no(
                config["trust_server_certificate"],
            )

    return query


def _oracle_url(config: dict[str, Any], dialect: str) -> URL:
    """
    Build the engine URL for an Oracle connection.

    Parameters
    ----------
    config : dict
        Oracle connection configuration.
    dialect : str
        SQLAlchemy dialect name to build the URL for.

    Returns
    -------
    ``sqlalchemy.URL``
        Oracle engine URL using service name or SID addressing.
    """
    # When a DSN or TNS alias is present, addressing happens via
    # connect_args and the URL only carries the credentials.
    if config.get("dsn") or config.get("tns_name"):
        return URL.create(
            dialect,
            username=_config_text(config, "username"),
            password=config.get("password"),
        )

    sid = _config_text(config, "sid")
    return URL.create(
        dialect,
        username=_config_text(config, "username"),
        password=config.get("password"),
        host=_config_text(config, "host"),
        port=int(config["port"]) if config.get("port") else None,
        database=sid,
        query=_oracle_query(config, sid),
    )


def _oracle_query(config: dict[str, Any], sid: str | None) -> dict[str, str]:
    """
    Build the URL query parameters for an Oracle connection.

    Parameters
    ----------
    config : dict
        Oracle connection configuration.
    sid : str or None
        Resolved SID; service-name addressing applies only without it.

    Returns
    -------
    dict of str ``to`` str
        Query parameters for the engine URL.
    """
    service_name = _config_text(config, "service_name")
    if service_name and not sid:
        return {"service_name": service_name}
    return {}


def _is_sqlite_memory(config: dict[str, Any]) -> bool:
    """
    Report whether a SQLite configuration targets an in-memory database.

    Parameters
    ----------
    config : dict
        SQLite connection configuration.

    Returns
    -------
    bool
        ``True`` for in-memory databases.
    """
    database = str(config.get("database", "") or "")
    return database in _SQLITE_MEMORY_MARKERS


def _sqlite_pragmas(config: dict[str, Any]) -> tuple[str, ...]:
    """
    Build the PRAGMA statements for a SQLite configuration.

    Parameters
    ----------
    config : dict
        SQLite connection configuration.

    Returns
    -------
    tuple of str
        PRAGMA statements to run on each new connection.
    """
    pragmas: list[str] = []

    foreign_keys = config.get("foreign_key_constraints")
    if foreign_keys is not None:
        state = _normalize_switch(foreign_keys)
        pragmas.append(f"PRAGMA foreign_keys={state}")

    busy_timeout = config.get("busy_timeout")
    if isinstance(busy_timeout, int) and busy_timeout > 0:
        pragmas.append(f"PRAGMA busy_timeout={busy_timeout}")

    journal_mode = _enum_value(config.get("journal_mode"))
    if journal_mode:
        pragmas.append(f"PRAGMA journal_mode={journal_mode}")

    synchronous = _enum_value(config.get("synchronous"))
    if synchronous:
        pragmas.append(f"PRAGMA synchronous={synchronous}")

    return tuple(pragmas)


def _normalize_switch(value: object) -> str:
    """
    Normalize a boolean-like configuration value to ``ON`` or ``OFF``.

    Parameters
    ----------
    value : object
        Boolean, string, or enum member describing the switch state.

    Returns
    -------
    str
        ``"ON"`` or ``"OFF"``.
    """
    raw = _enum_value(value)
    if isinstance(value, bool):
        return "ON" if value else "OFF"
    return "ON" if str(raw).strip().upper() in {"ON", "TRUE", "1"} else "OFF"


def _yes_no(value: object) -> str:
    """
    Normalize a boolean-like configuration value to ``yes`` or ``no``.

    Parameters
    ----------
    value : object
        Boolean, string, or enum member describing the switch state.

    Returns
    -------
    str
        ``"yes"`` or ``"no"``.
    """
    if isinstance(value, bool):
        return "yes" if value else "no"
    raw = str(_enum_value(value)).strip().upper()
    return "yes" if raw in {"YES", "ON", "TRUE", "1"} else "no"


def _enum_value(value: object) -> str:
    """
    Extract the primitive value from a possible enum member.

    Parameters
    ----------
    value : object
        Enum member, string, or ``None``.

    Returns
    -------
    str
        String form of the value; empty when the input is ``None``.
    """
    if value is None:
        return ""
    inner = getattr(value, "value", value)
    return str(inner)
