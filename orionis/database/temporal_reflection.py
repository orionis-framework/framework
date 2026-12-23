"""Recover the temporal semantics of physically declared SQL columns."""

from __future__ import annotations
import csv
import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.mssql.base import _schema_elements
from sqlalchemy.exc import NoSuchTableError
from orionis.orm.schema.types import Date, DateTime, StrictTimestamp, Time

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from sqlalchemy.engine import Connection
    from sqlalchemy.types import TypeEngine
    from orionis.orm.schema.column import ColumnDefinition

_MYSQL_NO_SUCH_TABLE = 1146
"""Native MySQL error number for a missing table or view."""


@dataclass(frozen=True, slots=True)
class ReflectedColumns:
    """Preserve individually addressable columns and wildcard expansion order."""

    columns: list[tuple[str, ColumnDefinition | None]]
    """Physical columns with optional temporal adapters for named operations."""
    visible: tuple[str, ...]
    """Names selected by the database's wildcard, in result order."""
    physical_types: dict[str, str] = field(default_factory=dict)
    """Native SQL type reported by the catalog for each named column."""


def _catalog_type(kind: str, driver: str) -> ColumnDefinition | None:
    """
    Classify native temporal type names without interpreting column values.

    Parameters
    ----------
    kind : str
        Native column type spelling from the system catalog.
    driver : str
        Database driver that reported the catalog entries.

    Returns
    -------
    ColumnDefinition or None
        Temporal adapter where the physical name designates a temporal type.
    """
    kind = re.sub(r"\(\s*\d+\s*\)", "", kind.casefold()).strip()
    if driver == "sqlite" and kind not in {"date", "datetime", "time", "timestamp"}:
        return None
    if kind == "date":
        return DateTime() if driver == "oracle" else Date()
    if kind in {"time", "timetz", "time with time zone", "time without time zone"}:
        return _time(aware=kind in {"timetz", "time with time zone"})
    if kind == "datetime" or (
        driver == "sqlserver"
        and kind in {"smalldatetime", "datetime2", "datetimeoffset"}
    ):
        return DateTime(timezone=kind == "datetimeoffset")
    if driver != "sqlserver" and kind in {
        "timestamp",
        "timestamp without time zone",
        "timestamp with time zone",
        "timestamp with local time zone",
        "timestamptz",
    }:
        return StrictTimestamp(
            timezone=driver == "mysql"
            or kind
            in {
                "timestamptz",
                "timestamp with time zone",
                "timestamp with local time zone",
            },
        )
    return None


def _time(*, aware: bool) -> Time:
    """
    Retain the offset flag of a reflected SQL time.

    Parameters
    ----------
    aware : bool
        Whether the SQL time type includes a UTC offset.

    Returns
    -------
    Time
        Column definition for a native civil or offset-bearing time.
    """
    column = Time()
    column.timezone = aware
    return column


def _temporal_column(physical: TypeEngine) -> ColumnDefinition | None:
    """
    Choose a temporal adapter by physical SQL type.

    Parameters
    ----------
    physical : ``TypeEngine``
        Reflected SQL type to match to a temporal adapter.

    Returns
    -------
    ColumnDefinition or None
        Temporal column definition or None to preserve the native value.
    """
    while isinstance(physical, postgresql.DOMAIN):
        physical = physical.data_type
    if isinstance(physical, sa.TIMESTAMP):
        return StrictTimestamp(timezone=physical.timezone)
    if isinstance(physical, sa.DateTime):
        return DateTime(timezone=physical.timezone)
    if isinstance(physical, sa.Date):
        return Date()
    if isinstance(physical, sa.Time):
        return _time(aware=physical.timezone)
    return None


def _redshift_columns(
    connection: Connection,
    table: str,
    schema: str | None,
) -> ReflectedColumns:
    """
    Read the first visible table in search-path order using bound catalog values.

    Parameters
    ----------
    connection : Connection
        Connection used for the current statement.
    table : str
        Table name to look up in the database catalog.
    schema : str or None
        Schema name, or None to use the connection's search policy.

    Returns
    -------
    ReflectedColumns
        Ordered column names and temporal definitions from the selected table.
    """
    if schema is None:
        # CURRENT_SCHEMAS runs only on the leader node, separately from SVV_COLUMNS.
        path = connection.scalar(sa.text("SELECT current_schemas(true)"))
        if isinstance(path, str):
            schemas = next(csv.reader([path[1:-1]], escapechar="\\", doublequote=False))
        else:
            schemas = list(path)
    else:
        schemas = [schema]
    if not schemas:
        return ReflectedColumns([], ())
    lookup = sa.text(
        "SELECT table_schema, column_name, data_type FROM svv_columns "
        "WHERE table_catalog = current_database() AND table_name = :table "
        "AND table_schema IN :schemas ORDER BY ordinal_position",
    ).bindparams(sa.bindparam("schemas", expanding=True))
    rows = connection.execute(lookup, {"table": table, "schemas": schemas})
    matches: dict[str, list[tuple[str, str]]] = {}
    for namespace, name, physical in rows:
        matches.setdefault(namespace, []).append((name, physical))
    selected = next((matches[name] for name in schemas if name in matches), [])
    return _catalog_columns(((name, kind, True) for name, kind in selected), "redshift")


def _sqlite_columns(
    connection: Connection,
    table: str,
    schema: str | None,
) -> Iterator[tuple[str, str, bool]]:
    """
    Read SQLite's declared types and wildcard visibility from its table pragma.

    Parameters
    ----------
    connection : Connection
        Connection used for the current statement.
    table : str
        Table name to look up in the database catalog.
    schema : str or None
        Schema name, or None to use the connection's search policy.

    Yields
    ------
    tuple of str, str, bool
        Column name, declared type and wildcard visibility in catalog order.
    """
    result = connection.execute(
        sa.text(
            "SELECT name, type, hidden FROM pragma_table_xinfo(:table, :schema) "
            "ORDER BY cid",
        ),
        {"table": table, "schema": schema},
    )
    for name, kind, hidden in result:
        yield name, kind, hidden != 1


def _oracle_columns(
    connection: Connection,
    table: str,
    schema: str | None,
) -> Iterator[tuple[str, str, bool]]:
    """
    Read user-generated Oracle columns, retaining NUMBER precision and scale.

    Parameters
    ----------
    connection : Connection
        Connection used for the current statement.
    table : str
        Table name to look up in the database catalog.
    schema : str or None
        Schema name, or None to use the connection's search policy.

    Yields
    ------
    tuple of str, str, bool
        Column name, declared type and wildcard visibility in catalog order.
    """
    dialect = connection.dialect
    result = connection.execute(
        sa.text(
            "SELECT column_name, data_type, hidden_column, data_precision, data_scale "
            "FROM all_tab_cols "
            "WHERE owner = COALESCE(:owner, SYS_CONTEXT('USERENV','CURRENT_SCHEMA')) "
            "AND table_name = :table AND user_generated = 'YES' "
            "ORDER BY column_id NULLS LAST, internal_column_id",
        ),
        {
            "owner": dialect.denormalize_name(schema),
            "table": dialect.denormalize_name(table),
        },
    )
    for name, kind, hidden, precision, scale in result:
        declared = kind
        if kind == "NUMBER" and (precision is not None or scale is not None):
            digits = str(precision) if precision is not None else "*"
            fraction = f",{scale}" if scale is not None else ""
            declared = f"NUMBER({digits}{fraction})"
        yield dialect.normalize_name(name), declared, hidden == "NO"


def _sqlserver_columns(
    connection: Connection,
    table: str,
    schema: str | None,
) -> Iterator[tuple[str, str, bool]]:
    """
    Read SQL Server catalog columns, including hidden and temporary columns.

    Parameters
    ----------
    connection : Connection
        Connection used for the current statement.
    table : str
        Table name to look up in the database catalog.
    schema : str or None
        Schema name, or None to use the connection's search policy.

    Yields
    ------
    tuple of str, str, bool
        Column name, declared type and wildcard visibility in catalog order.
    """
    qualifier = connection.dialect.identifier_preparer
    qualified = qualifier.format_table(
        sa.Table(table, sa.MetaData(), schema=schema),
    )
    database, _ = _schema_elements(schema) if schema else (None, None)
    if table.startswith("#"):
        database = "tempdb"
        qualified = "tempdb.." + qualifier.quote_identifier(table)
    catalog = qualifier.quote_identifier(database) + ".sys." if database else "sys."
    # is_hidden entered sys.columns with SQL Server 2016's temporal tables.
    version = connection.dialect.server_version_info
    hidden = "c.is_hidden" if version and version >= (13,) else "0"
    # Only the quoted catalog name and the server-version expression vary.
    result = connection.execute(
        sa.text(
            "SELECT c.name, t.name, " + hidden + " FROM " + catalog + "columns c "  # noqa: S608
            "LEFT JOIN " + catalog + "types t ON t.user_type_id=c.system_type_id "
            "WHERE c.object_id=OBJECT_ID(:qualified) ORDER BY c.column_id",
        ),
        {"qualified": qualified},
    )
    for name, kind, hidden_flag in result:
        yield name, kind or "", not hidden_flag


def _mysql_columns(
    connection: Connection,
    table: str,
    schema: str | None,
) -> Iterator[tuple[str, str, bool]]:
    """
    Read MySQL column types and their visibility in wildcard projections.

    Parameters
    ----------
    connection : Connection
        Connection used for the current statement.
    table : str
        Table name to look up in the database catalog.
    schema : str or None
        Schema name, or None to use the connection's search policy.

    Yields
    ------
    tuple of str, str, bool
        Column name, declared type and wildcard visibility in catalog order.
    """
    preparer = connection.dialect.identifier_preparer
    qualified = preparer.format_table(sa.Table(table, sa.MetaData(), schema=schema))
    try:
        result = connection.exec_driver_sql("SHOW FULL COLUMNS FROM " + qualified)
    except sa.exc.DBAPIError as exc:
        if exc.orig.args and exc.orig.args[0] == _MYSQL_NO_SUCH_TABLE:
            return
        raise
    for row in result.mappings():
        yield row["Field"], row["Type"], "INVISIBLE" not in row["Extra"].upper().split()


_NATIVE_READERS = {
    "sqlite": _sqlite_columns,
    "oracle": _oracle_columns,
    "sqlserver": _sqlserver_columns,
    "mysql": _mysql_columns,
}
"""Catalog readers for dialects with engine-specific column visibility."""


def _catalog_columns(
    rows: Iterable[tuple[str, str, bool]],
    driver: str,
) -> ReflectedColumns:
    """
    Collect column definitions and wildcard order in a single catalog pass.

    Parameters
    ----------
    rows : Iterable[tuple[str, str, bool]]
        Catalog rows containing a column name, native type and visibility flag.
    driver : str
        Database driver that reported the catalog entries.

    Returns
    -------
    ReflectedColumns
        Named physical columns and the subset included in wildcard results.
    """
    columns = []
    visible = []
    physical_types = {}
    for name, kind, is_visible in rows:
        columns.append((name, _catalog_type(kind, driver)))
        physical_types[name] = kind
        if is_visible:
            visible.append(name)
    return ReflectedColumns(columns, tuple(visible), physical_types)


def reflect_columns(
    connection: Connection,
    driver: str,
    table: str,
    schema: str | None,
) -> ReflectedColumns:
    """
    Reflect all physical columns on the connection executing the application query.

    Parameters
    ----------
    connection : ``sqlalchemy.engine.Connection``
        Checked-out connection whose schema and search path apply.
    driver : str
        Orionis database driver name.
    table : str
        Physical table name, including the configured prefix when applicable.
    schema : str or None
        Explicit namespace, or None to resolve the unqualified table.

    Returns
    -------
    ReflectedColumns
        Individually addressable columns and their wildcard projection order.
        Both collections are empty when the table cannot be found.
    """
    physical = connection.dialect.name
    aliases = {"mssql": "sqlserver", "mariadb": "mysql"}
    driver = aliases.get(physical, physical or driver)
    if driver == "redshift":
        return _redshift_columns(connection, table, schema)
    reader = _NATIVE_READERS.get(driver)
    if reader is not None:
        return _catalog_columns(reader(connection, table, schema), driver)
    try:
        columns = sa.inspect(connection).get_columns(table, schema=schema)
    except NoSuchTableError:
        return ReflectedColumns([], ())
    kinds = [(column["name"], _temporal_column(column["type"])) for column in columns]
    return ReflectedColumns(
        kinds,
        tuple(name for name, _ in kinds),
        {
            col["name"]: col["type"].compile(dialect=connection.dialect)
            for col in columns
        },
    )
