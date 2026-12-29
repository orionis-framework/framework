# ruff: noqa: ANN401, PLC0415, SLF001, TC001, TC002
# Preserve heterogeneous bound values and defer the optional Oracle type import.
# Keep compiler annotations resolvable for runtime dependency reflection.
# Checkout clones isolate the owning compiler's private metadata.
"""Translate Orionis query plans into engine-executable statements."""

from __future__ import annotations
import operator
from collections.abc import Callable, Iterable, Sequence
from copy import copy
from datetime import date, datetime, time
from typing import Any, ClassVar
from uuid import UUID
from weakref import WeakKeyDictionary
import sqlalchemy
from sqlalchemy import Column as SqlColumn
from sqlalchemy import ForeignKey, MetaData, Table, and_, func, or_
from sqlalchemy.dialects import mssql, mysql, postgresql, sqlite
from sqlalchemy.engine import Connection as SqlConnection
from sqlalchemy.engine import Dialect
from sqlalchemy.exc import NoSuchModuleError
from sqlalchemy.schema import CreateTable, DropTable
from sqlalchemy.sql import Delete, Insert, Select, Update, operators
from sqlalchemy.sql.elements import ClauseElement, ColumnElement
from sqlalchemy.sql.expression import Executable
from sqlalchemy.sql.selectable import Alias, Join, TableClause
from sqlalchemy.types import NullType, TypeDecorator, TypeEngine

from orionis.database.dialect import missing_dependency_error
from orionis.database.exceptions import QueryException
from orionis.database.mysql_timestamp import MySQLZonedTimestamp
from orionis.database.oracle_timestamp import OracleZonedTimestamp
from orionis.database.temporal_reflection import ReflectedColumns, reflect_columns
from orionis.orm.query.expressions import (
    COLUMNLESS_WHERE_TYPES,
    AggregateClause,
    AggregateFunction,
    DeletePlan,
    InsertPlan,
    JoinCondition,
    JoinExpression,
    JoinType,
    KeyValues,
    LockMode,
    RawExpression,
    SelectPlan,
    SortDirection,
    SubQueryColumn,
    UpdatePlan,
    WhereClause,
    WhereType,
)
from orionis.orm.schema.column import ColumnDefinition
from orionis.orm.schema.constraints import ForeignReference
from orionis.orm.schema.table import TableDefinition, TableProjection
from orionis.orm.schema.types import ColumnType
from orionis.orm.temporal import DateTimeStorage, cast_datetime

# A resolvable FROM/JOIN source: either the raw engine Table or an
# aliased projection of it (``Table.alias(name)``).
type SqlSource = Any
"""
A resolvable FROM/JOIN source: either the raw engine Table or an aliased
projection of it (``Table.alias(name)``).
"""
# Table sources reachable by qualified column references, keyed by
# alias when present or by logical table name otherwise.
type SourceMap = dict[str, SqlSource]
"""
Table sources reachable by qualified column references, keyed by alias when
present or by logical table name otherwise.
"""

# Comparison operators for basic where clauses.
_COMPARATORS: dict[str, Callable[[Any, Any], Any]] = {
    "=": operator.eq,
    "==": operator.eq,
    "!=": operator.ne,
    "<>": operator.ne,
    "<": operator.lt,
    "<=": operator.le,
    ">": operator.gt,
    ">=": operator.ge,
}
"""Comparison operators for basic where clauses."""

# Operators whose NULL comparison must compile to IS / IS NOT.
_EQUALITY_OPERATORS: frozenset[str] = frozenset({"=", "=="})
"""Operators whose NULL comparison must compile to IS / IS NOT."""
_INEQUALITY_OPERATORS: frozenset[str] = frozenset({"!=", "<>"})
"""Inequality operators used by ``compiler``."""

# Pattern-matching operators accepted by basic where clauses.
_PATTERN_OPERATORS: dict[str, Callable[[Any, Any], Any]] = {
    "like": lambda col, val: col.like(val),
    "not like": lambda col, val: col.not_like(val),
    "ilike": lambda col, val: col.ilike(val),
    "not ilike": lambda col, val: col.not_ilike(val),
}
"""Pattern-matching operators accepted by basic where clauses."""

# Number of boundaries required by a BETWEEN condition.
_BETWEEN_BOUNDS: int = 2
"""Number of boundaries required by a BETWEEN condition."""

# Handlers for where clause kinds with a single-expression translation.
_SIMPLE_CLAUSES: dict[WhereType, Callable[[Any, Any], Any]] = {
    WhereType.IN: lambda col, val: col.in_(() if val is None else val),
    WhereType.NOT_IN: lambda col, val: col.not_in(() if val is None else val),
    WhereType.NULL: lambda col, _val: col.is_(None),
    WhereType.NOT_NULL: lambda col, _val: col.is_not(None),
    WhereType.LIKE: lambda col, val: col.like(val),
    WhereType.NOT_LIKE: lambda col, val: col.not_like(val),
    WhereType.ILIKE: lambda col, val: col.ilike(val),
    WhereType.NOT_ILIKE: lambda col, val: col.not_ilike(val),
    WhereType.STARTS_WITH: lambda col, val: col.startswith(val),
    WhereType.ENDS_WITH: lambda col, val: col.endswith(val),
    WhereType.CONTAINS: lambda col, val: col.contains(val),
    WhereType.REGEXP: lambda col, val: col.regexp_match(val),
}
"""Handlers for where clause kinds with a single-expression translation."""


class _SQLiteUntypedColumn(NullType):
    """Bind Python temporal objects to columns whose SQL type is unknown."""

    def _bindValue(self, _dialect: Any) -> Callable[[Any], Any]:
        """
        Use the same wire format as SQLite's typed date and time bindings.

        Parameters
        ----------
        _dialect : Any
            SQLAlchemy dialect supplied by the driver.

        Returns
        -------
        collections.abc.Callable
            A parameter converter for the current SQLite dialect.
        """

        def bind(value: Any) -> Any:
            """
            Format temporal values for an SQLite parameter.

            Parameters
            ----------
            value : Any
                Date, time or other literal passed to SQLite.

            Returns
            -------
            Any
                An ISO string for a date or time, or the unmodified value.
            """
            if isinstance(value, datetime):
                local = cast_datetime(value).replace(tzinfo=None)
                return local.isoformat(sep=" ", timespec="microseconds")
            if isinstance(value, time):
                return value.replace(tzinfo=None).isoformat(timespec="microseconds")
            if isinstance(value, date):
                return value.isoformat()
            return value

        return bind

    def _comparisonType(self, op: Any, value: Any) -> TypeEngine:
        """
        Compare Python temporal parameters using their local representation.

        Parameters
        ----------
        op : Any
            SQLAlchemy operator for the comparison.
        value : Any
            Python operand on the other side of the comparison.

        Returns
        -------
        ``sqlalchemy.types.TypeEngine``
            Type that binds the compared value.
        """
        if isinstance(value, (date, time)):
            return self
        return super().coerce_compared_value(op, value)

    bind_processor = _bindValue
    coerce_compared_value = _comparisonType


class _ApplicationTemporal(TypeDecorator):
    """Apply application time to typed SQL bindings, defaults and result rows."""

    impl = TypeEngine
    """The native column type is installed when the decorator is constructed."""
    cache_ok = True
    """Include the decorated type and immutable storage rule in statement caching."""

    def __init__(self, impl: TypeEngine, storage: DateTimeStorage) -> None:
        """
        Retain the native SQL type with its precision and dialect variants.

        Parameters
        ----------
        impl : ``TypeEngine``
            Underlying SQLAlchemy type, including its precision.
        storage : DateTimeStorage
            Temporal conversion policy of the model column.

        Returns
        -------
        None
            Set the decorated type and column storage rule.
        """
        super().__init__()
        self.impl = impl
        """Native SQLAlchemy type of the temporal column."""
        self.storage = storage
        """Column policy governing timezone, cast and representation."""

    def _bindValue(self, value: Any, dialect: Any) -> Any:
        """
        Normalize literal, statement and executemany parameters at execution.

        Parameters
        ----------
        value : Any
            Python value to encode for the database driver.
        dialect : Any
            SQLAlchemy dialect of the active connection.

        Returns
        -------
        object
            A parameter accepted by the native column type.
        """
        local = self.storage.bind(value)
        if isinstance(local, datetime) and dialect.name in (
            "sqlite",
            "mysql",
            "mariadb",
            "oracle",
        ):
            # Zoned Oracle TIMESTAMP has its own variant. These remaining
            # native types accept application-local wall time.
            return local.replace(tzinfo=None)
        return local

    def _readValue(self, value: Any, _dialect: Any) -> Any:
        """
        Interpret temporal driver values in the application's configured zone.

        Parameters
        ----------
        value : Any
            Raw column value returned by the driver.
        _dialect : Any
            SQLAlchemy dialect supplied by the driver.

        Returns
        -------
        object
            A cast temporal value, or None for SQL NULL.
        """
        return self.storage.cast(value) if value is not None else None

    def _comparisonType(self, op: Any, value: Any) -> TypeEngine:
        """
        Apply the same storage policy to comparisons and preserve text patterns.

        Parameters
        ----------
        op : Any
            SQLAlchemy operator for the comparison.
        value : Any
            Python operand on the other side of the comparison.

        Returns
        -------
        ``sqlalchemy.types.TypeEngine``
            Parameter type used by the comparison operator.
        """
        if op in (
            operators.eq,
            operators.ne,
            operators.lt,
            operators.le,
            operators.gt,
            operators.ge,
            operators.in_op,
            operators.not_in_op,
            operators.between_op,
            # SQLAlchemy uses AND to coerce the two literal bounds of BETWEEN.
            operators.not_between_op,
            operators.and_,
        ):
            return self
        return self.impl.coerce_compared_value(op, value)

    process_bind_param = _bindValue
    process_result_value = _readValue
    coerce_compared_value = _comparisonType


class SQLCompiler:
    """
    Translate Orionis query plans into engine-executable statements.

    Cache table metadata for each definition and compile query plans using
    SQLAlchemy types and expressions for the selected database dialect.

    Attributes
    ----------
    _TYPE_BUILDERS : dict
        Factories translating logical column definitions into SQLAlchemy types.
    """

    __slots__ = (
        "_checkouts",
        "_definitions",
        "_driver",
        "_metadata",
        "_prefix",
        "_reflected",
        "_tables",
    )
    """Declare the instance attribute slots reserved by this class."""

    # Builders translating logical column types into engine types.
    _TYPE_BUILDERS: ClassVar[
        dict[ColumnType, Callable[[ColumnDefinition], TypeEngine[Any]]]
    ] = {
        # Generic "CamelCase" types.
        ColumnType.INTEGER: lambda _c: sqlalchemy.Integer(),
        ColumnType.BIG_INTEGER: lambda _c: sqlalchemy.BigInteger(),
        ColumnType.SMALL_INTEGER: lambda _c: sqlalchemy.SmallInteger(),
        ColumnType.STRING: lambda c: sqlalchemy.String(c.length, c.collation),
        ColumnType.TEXT: lambda c: sqlalchemy.Text(c.length, c.collation),
        ColumnType.UNICODE: lambda c: sqlalchemy.Unicode(c.length, c.collation),
        ColumnType.UNICODE_TEXT: lambda c: sqlalchemy.UnicodeText(
            c.length,
            c.collation,
        ),
        ColumnType.BOOLEAN: lambda c: sqlalchemy.Boolean(
            create_constraint=c.create_constraint,
            name=c.constraint_name,
        ),
        ColumnType.FLOAT: lambda c: sqlalchemy.Float(
            c.precision,
            asdecimal=c.as_decimal,
            decimal_return_scale=c.decimal_return_scale,
        ),
        ColumnType.DOUBLE: lambda c: sqlalchemy.Double(
            c.precision,
            asdecimal=c.as_decimal,
            decimal_return_scale=c.decimal_return_scale,
        ),
        ColumnType.NUMERIC: lambda c: sqlalchemy.Numeric(
            c.precision,
            c.scale,
            c.decimal_return_scale,
            asdecimal=c.as_decimal,
        ),
        ColumnType.DATE: lambda _c: sqlalchemy.Date(),
        ColumnType.TIME: lambda c: sqlalchemy.Time(timezone=c.timezone).with_variant(
            mysql.TIME(fsp=6),
            "mysql",
            "mariadb",
        ),
        ColumnType.DATETIME: lambda c: sqlalchemy.DateTime(
            timezone=c.timezone,
        ).with_variant(mysql.DATETIME(fsp=6), "mysql", "mariadb"),
        ColumnType.INTERVAL: lambda c: sqlalchemy.Interval(
            native=c.native,
            second_precision=c.second_precision,
            day_precision=c.day_precision,
        ),
        ColumnType.LARGE_BINARY: lambda c: sqlalchemy.LargeBinary(c.length),
        ColumnType.UUID: lambda c: sqlalchemy.Uuid(
            as_uuid=c.as_uuid,
            native_uuid=c.native_uuid,
        ),
        ColumnType.PICKLE_TYPE: lambda c: sqlalchemy.PickleType(
            protocol=c.protocol,
        ),
        ColumnType.ENUM: lambda c: sqlalchemy.Enum(
            *c.enum_values,
            name=c.enum_name,
            native_enum=c.native_enum,
            create_constraint=c.create_constraint,
            length=(
                c.length
                if c.length is not None
                else max(len(value) for value in c.enum_values)
            ),
            validate_strings=c.validate_strings,
        ),
        # SQL standard and multiple vendor "UPPERCASE" types.
        ColumnType.BIGINT: lambda _c: sqlalchemy.BIGINT(),
        ColumnType.SMALLINT: lambda _c: sqlalchemy.SMALLINT(),
        ColumnType.INT: lambda _c: sqlalchemy.INTEGER(),
        ColumnType.CHAR: lambda c: sqlalchemy.CHAR(c.length, c.collation),
        ColumnType.VARCHAR: lambda c: sqlalchemy.VARCHAR(c.length, c.collation),
        ColumnType.NCHAR: lambda c: sqlalchemy.NCHAR(c.length, c.collation),
        ColumnType.NVARCHAR: lambda c: sqlalchemy.NVARCHAR(c.length, c.collation),
        ColumnType.CLOB: lambda c: sqlalchemy.CLOB(c.length, c.collation),
        ColumnType.REAL: lambda c: sqlalchemy.REAL(
            c.precision,
            asdecimal=c.as_decimal,
            decimal_return_scale=c.decimal_return_scale,
        ),
        ColumnType.DOUBLE_PRECISION: lambda c: sqlalchemy.DOUBLE_PRECISION(
            c.precision,
            asdecimal=c.as_decimal,
            decimal_return_scale=c.decimal_return_scale,
        ),
        ColumnType.DECIMAL: lambda c: sqlalchemy.DECIMAL(
            c.precision,
            c.scale,
            c.decimal_return_scale,
            asdecimal=c.as_decimal,
        ),
        ColumnType.TIMESTAMP: lambda c: sqlalchemy.TIMESTAMP(
            timezone=c.timezone,
        ).with_variant(mysql.TIMESTAMP(fsp=6), "mysql", "mariadb"),
        ColumnType.BINARY: lambda c: sqlalchemy.BINARY(c.length),
        ColumnType.VARBINARY: lambda c: sqlalchemy.VARBINARY(c.length),
        ColumnType.BLOB: lambda c: sqlalchemy.BLOB(c.length),
        ColumnType.JSON: lambda c: sqlalchemy.JSON(none_as_null=c.none_as_null),
    }

    def __init__(self, prefix: str = "", *, driver: str | None = None) -> None:
        """
        Initialize backend settings and compiler-owned table metadata.

        Parameters
        ----------
        prefix : str, optional
            Text prepended to logical table names; empty by default.
        driver : str or None, optional
            Orionis backend name for native type, identity, and locking options.

        Returns
        -------
        None
            No return value.
        """
        self._prefix = prefix or ""
        """Text prepended to logical table names; empty by default."""
        self._driver = driver
        """Orionis backend name for native type, identity, and locking options."""
        self._metadata = MetaData()
        """Compiled metadata used to describe and invoke the registered operation."""
        self._tables: dict[str, Table] = {}
        """Table metadata indexed for query compilation or route lookup."""
        self._definitions: dict[str, TableDefinition] = {}
        """Schema definitions cached for statement compilation."""
        self._checkouts: WeakKeyDictionary[SqlConnection, SQLCompiler] = (
            WeakKeyDictionary()
        )
        """Execution compilers scoped to the live SQLAlchemy checkout."""
        self._reflected: dict[tuple[str, str | None], Table] = {}
        """Catalog tables and name-only placeholders separate from model definitions."""

    def invalidateReflection(self) -> None:
        """Discard catalogs after a change to schema or name resolution.

        Returns
        -------
        None
            The next name-only query reflects against its current connection.
        """
        self._checkouts = WeakKeyDictionary()

    def reflectionSources(
        self,
        plan: SelectPlan | InsertPlan | UpdatePlan | DeletePlan,
    ) -> tuple[tuple[str, str | None], ...]:
        """
        Find name-only sources referenced by a query and its nested plans.

        Parameters
        ----------
        plan : SelectPlan, InsertPlan, UpdatePlan or DeletePlan
            Query plan whose table references are being collected.

        Returns
        -------
        tuple
            Unique logical names with their optional schema, in discovery order.
        """
        if self._driver is None:
            return ()
        names: dict[tuple[str, str | None], None] = {}
        pending: list[Any] = [plan]
        while pending:
            node = pending.pop()
            if isinstance(node, TableDefinition):
                if not node.columns:
                    names[node.name, node.schema] = None
            elif isinstance(node, WhereClause):
                if node.where_type is WhereType.NESTED:
                    pending.extend(node.value or ())
                elif isinstance(node.value, SelectPlan):
                    pending.append(node.value)
            else:
                self._appendPlanSources(node, pending)
        return tuple(names)

    @staticmethod
    def _appendPlanSources(
        plan: SelectPlan | InsertPlan | UpdatePlan | DeletePlan,
        pending: list[Any],
    ) -> None:
        """
        Add the plan's table and nested query expressions to the traversal.

        Parameters
        ----------
        plan : SelectPlan, InsertPlan, UpdatePlan or DeletePlan
            Query plan whose table references are being collected.
        pending : list[``Any``]
            Traversal stack to extend with nested query expressions.

        Returns
        -------
        None
            Extend the caller's stack without recursing into nested plans.
        """
        pending.append(plan.table)
        if not isinstance(plan, InsertPlan):
            pending.extend(plan.wheres)
        if isinstance(plan, SelectPlan):
            pending.extend(plan.havings)
            pending.extend(
                join.table
                for join in plan.joins
                if not isinstance(join.table, KeyValues)
            )
            pending.extend(union.plan for union in plan.unions)
            pending.extend(
                entry.plan
                for entry in plan.columns
                if isinstance(entry, SubQueryColumn)
            )

    def forConnection(
        self,
        connection: SqlConnection,
        sources: tuple[tuple[str, str | None], ...],
    ) -> SQLCompiler:
        """
        Reflect name-only query sources on the connection executing the plan.

        The live checkout identifies the visible namespace, including temporary
        tables. Missing catalog entries are retried on the next query.

        Parameters
        ----------
        connection : ``SqlConnection``
            Connection used for the current statement.
        sources : tuple of tuple
            Table and optional schema names to reflect.

        Returns
        -------
        SQLCompiler
            Compiler with physical temporal adapters for this checkout.
        """
        compiler: SQLCompiler | None = self._checkouts.get(connection)
        if compiler is None:
            # Preserve compiler extensions and constructor state while isolating
            # SQLAlchemy tables and catalog entries for this physical checkout.
            compiler = copy(self)
            compiler._metadata = MetaData()
            compiler._tables = {}
            compiler._definitions = {}
            compiler._reflected = {}
            compiler._checkouts = WeakKeyDictionary()
            self._checkouts[connection] = compiler
        for name, schema in sources:
            physical = self._physicalName(name)
            key = (physical, schema)
            existing = compiler._reflected.get(key)
            if existing is not None and "orionis_visible_columns" in existing.info:
                continue
            catalog = reflect_columns(connection, self._driver, physical, schema)
            if catalog.columns:
                declared = self._definitions.get(self._cacheKey(physical, schema))
                compiler._reflected[key] = Table(
                    physical,
                    MetaData(),
                    *self._catalogColumns(catalog, declared, connection.dialect),
                    schema=schema,
                    info={"orionis_visible_columns": catalog.visible},
                )
        return compiler

    def _catalogColumns(
        self,
        catalog: ReflectedColumns,
        declared: TableDefinition | None,
        dialect: Dialect,
    ) -> list[SqlColumn]:
        """
        Build physical temporal columns and retain compatible declared adapters.

        Parameters
        ----------
        catalog : ReflectedColumns
            Columns and physical types reported by the database.
        declared : TableDefinition or None
            Declared table metadata, if the source has a model.
        dialect : ``Dialect``
            SQLAlchemy dialect of the active connection.

        Returns
        -------
        list
            Isolated SQLAlchemy columns for a name-only query on this checkout.
        """
        fallback = _SQLiteUntypedColumn() if dialect.name == "sqlite" else None
        definitions = declared.columns if declared else {}
        columns = []
        for field, temporal in catalog.columns:
            column_type = self._sqlType(temporal) if temporal else None
            definition = definitions.get(field)
            if (
                definition is not None
                and definition.column_type is not ColumnType.PICKLE_TYPE
            ):
                candidate = self._sqlType(definition)
                physical = catalog.physical_types.get(field, "")
                if self._matchesPhysicalType(candidate, physical, dialect):
                    columns.append(
                        self._declaredCatalogColumn(
                            field,
                            definition,
                            column_type or candidate,
                            dialect,
                        ),
                    )
                    continue
            columns.append(SqlColumn(field, column_type or fallback))
        return columns

    def _declaredCatalogColumn(
        self,
        name: str,
        declared: ColumnDefinition,
        column_type: TypeEngine,
        dialect: Dialect,
    ) -> SqlColumn:
        """
        Restore model options when the physical type accepts its declared adapter.

        Parameters
        ----------
        name : str
            Physical column name from the catalog.
        declared : ColumnDefinition
            Model column whose type and options may be retained.
        column_type : ``TypeEngine``
            SQLAlchemy type obtained through reflection.
        dialect : ``Dialect``
            SQLAlchemy dialect of the active connection.

        Returns
        -------
        ``sqlalchemy.Column``
            Physical temporal rules take precedence over model casting.
        """
        options = self._columnOptions(declared, column_type)
        if dialect.name == "oracle" and declared.is_auto_increment:
            return SqlColumn(name, column_type, sqlalchemy.Identity(), **options)
        return SqlColumn(name, column_type, **options)

    @staticmethod
    def _matchesPhysicalType(
        candidate: TypeEngine,
        physical: str,
        dialect: Dialect,
    ) -> bool:
        """
        Compare a declared SQL type with the engine's native catalog spelling.

        Parameters
        ----------
        candidate : ``TypeEngine``
            SQL type declared by the model.
        physical : str
            Native type name returned by the catalog.
        dialect : ``Dialect``
            SQLAlchemy dialect of the active connection.

        Returns
        -------
        bool
            Whether the declared adapter can be applied to the physical column.
        """
        physical = physical.upper()
        # Collation qualifies a column without changing the underlying type.
        expected = candidate.compile(dialect=dialect).upper().split(" COLLATE ", 1)[0]
        if dialect.name in {"mysql", "mariadb"}:
            expected = {"INTEGER": "INT", "BOOL": "TINYINT(1)"}.get(expected, expected)
        if dialect.name == "oracle":
            if expected in {"INTEGER", "INT", "SMALLINT"}:
                expected = "NUMBER(38)"
            if physical.startswith("NUMBER(") and physical.endswith(",0)"):
                physical = physical.removesuffix(",0)") + ")"
        return physical == expected

    # ── Statement compilation ───────────────────────────────────────────────

    def compileSelect(self, plan: SelectPlan) -> Select[Any]:
        """
        Compile a SELECT plan, including aggregates and union branches.

        Aggregate the projected rows of unions, distinct and grouped queries
        through a derived table.

        Parameters
        ----------
        plan : orionis.orm.query.SelectPlan
            Projection, sources, conditions, grouping, unions, paging, and locks.

        Returns
        -------
        ``sqlalchemy.sql.Select``
            Executable SELECT with branch-local ordering and pagination.

        Raises
        ------
        orionis.database.QueryException
            If sources or columns are unknown, clauses are invalid, or a Redshift
            row lock is requested.
        """
        return self._compileSelect(plan, {})

    def _compileSelect(
        self,
        plan: SelectPlan,
        outer_sources: SourceMap,
    ) -> Select[Any]:
        """
        Compile every branch while retaining enclosing correlation sources.

        Parameters
        ----------
        plan : orionis.orm.query.SelectPlan
            Query description, including aggregation and union branches.
        outer_sources : orionis.database.compiler.SourceMap
            Enclosing sources available to every nested branch.

        Returns
        -------
        ``sqlalchemy.sql.Select``
            Complete query with its requested branches and global bounds.
        """
        self._validateSelectLock(plan)
        if plan.aggregate is not None and (
            plan.unions or plan.distinct or plan.groups or plan.havings
        ):
            return self._aggregateDerived(plan, outer_sources)
        if not plan.unions:
            return self._buildSelect(plan, outer_sources)
        base = plan.clone()
        base.unions = []
        base.orders = []
        base.limit_value = None
        base.offset_value = None
        statement = self._buildSelect(base, outer_sources)
        return self._applyUnions(statement, plan, outer_sources)

    def _aggregateDerived(
        self,
        plan: SelectPlan,
        outer_sources: SourceMap,
    ) -> Select[Any]:
        """
        Aggregate projected rows from a union, grouped or distinct query.

        Parameters
        ----------
        plan : orionis.orm.query.SelectPlan
            Query whose aggregate must consume its complete projected row set.
        outer_sources : orionis.database.compiler.SourceMap
            Enclosing sources retained while compiling correlated branches.

        Returns
        -------
        ``sqlalchemy.sql.Select``
            Aggregate over the original rows without read ordering or pagination.
        """
        probe = plan.clone()
        probe.aggregate = None
        probe.orders = []
        probe.limit_value = None
        probe.offset_value = None
        probe.lock = None
        if probe.groups and not probe.columns:
            probe.columns = tuple(probe.groups)
        derived = self._compileSelect(probe, outer_sources).subquery()
        sources = {plan.alias or plan.table.name: derived}
        expression = self._aggregateExpression(sources, derived, plan.aggregate)
        return sqlalchemy.select(expression).select_from(derived)

    def _applyUnions(
        self,
        statement: Select[Any],
        plan: SelectPlan,
        outer_sources: SourceMap,
    ) -> Select[Any]:
        """
        Combine union branches and apply global ordering and pagination.

        Flatten consecutive operators of the same kind; preserve left-to-right
        grouping when switching between ``UNION`` and ``UNION ALL``.

        Parameters
        ----------
        statement : ``sqlalchemy.sql.Select``
            Base SELECT without the owning plan's unions, ordering, or paging.
        plan : orionis.orm.query.SelectPlan
            SELECT plan containing at least one union branch.
        outer_sources : orionis.database.compiler.SourceMap
            Enclosing sources retained by each branch.

        Returns
        -------
        ``sqlalchemy.sql.Select``
            SELECT over combined rows with the owning plan's order and bounds.
        """
        branches = [statement]
        all_rows = plan.unions[0].all_rows
        for union in plan.unions:
            if union.all_rows != all_rows:
                combine = sqlalchemy.union_all if all_rows else sqlalchemy.union
                branches = [sqlalchemy.select(combine(*branches).subquery())]
                all_rows = union.all_rows
            arm = union.plan
            branch = self._compileSelect(arm, outer_sources)
            # SQLite requires a simple SELECT here. Retain local bounds inside
            # a derived table instead of moving them to the whole union.
            if (
                arm.orders
                or arm.limit_value is not None
                or arm.offset_value is not None
            ):
                branch = sqlalchemy.select(branch.subquery())
            branches.append(branch)
        combine = sqlalchemy.union_all if all_rows else sqlalchemy.union
        derived = combine(*branches).subquery()
        sources = {plan.alias or plan.table.name: derived}
        return self._applyOrderingAndPaging(
            sources,
            derived,
            sqlalchemy.select(derived),
            plan,
        )

    def _buildSelect(
        self,
        plan: SelectPlan,
        outer_sources: SourceMap,
    ) -> Select[Any]:
        """
        Build a SELECT and resolve references to enclosing query sources.

        Parameters
        ----------
        plan : orionis.orm.query.SelectPlan
            SELECT description whose sources and clauses are compiled.
        outer_sources : orionis.database.compiler.SourceMap
            Source lookup from the enclosing query, or an empty mapping.

        Returns
        -------
        ``sqlalchemy.sql.Select``
            SELECT with projection, filters, grouping, paging, and requested locks.

        Raises
        ------
        orionis.database.QueryException
            If references or clauses are invalid, or a Redshift lock is requested.
        """
        self._validateSelectLock(plan)
        self._ensureSelectRawColumns(plan)
        default, own_sources, from_clause = self._resolveSources(plan)
        sources: SourceMap = (
            {**outer_sources, **own_sources} if outer_sources else own_sources
        )
        statement = self._selectProjection(default, sources, plan, from_clause)
        if plan.joins:
            statement = statement.select_from(from_clause)
        if plan.distinct and plan.aggregate is None:
            statement = statement.distinct()

        # Apply filtering conditions.
        condition = self._whereExpression(sources, default, plan.wheres)
        if condition is not None:
            statement = statement.where(condition)

        # Apply grouping and post-grouping conditions.
        if plan.groups:
            groups = [
                self._resolveColumn(sources, default, name) for name in plan.groups
            ]
            statement = statement.group_by(*groups)
        having = self._whereExpression(sources, default, plan.havings)
        if having is not None:
            statement = statement.having(having)

        # Ordering and pagination are meaningless for aggregates.
        if plan.aggregate is None:
            statement = self._applyOrderingAndPaging(
                sources,
                default,
                statement,
                plan,
            )

        statement = self._applySelectLock(statement, default, plan)

        if outer_sources:
            statement = statement.correlate(
                *(
                    source
                    for name, source in outer_sources.items()
                    if name not in own_sources
                ),
            )
        return statement

    def _applySelectLock(
        self,
        statement: Select[Any],
        default: SqlSource,
        plan: SelectPlan,
    ) -> Select[Any]:
        """Apply the backend's supported row-lock syntax to a SELECT.

        Parameters
        ----------
        statement : ``sqlalchemy.sql.Select``
            Query whose projection and conditions are already compiled.
        default : orionis.database.compiler.SqlSource
            Main source receiving SQL Server table hints.
        plan : orionis.orm.query.SelectPlan
            Validated plan containing the optional lock mode.

        Returns
        -------
        ``sqlalchemy.sql.Select``
            Original statement or its backend-specific locked variant.
        """
        if plan.lock is not None:
            if self._driver == "sqlserver":
                # SQL Server ignores Core's FOR UPDATE clause. Retain physical
                # row locks until transaction end with native table hints.
                hints = (
                    "WITH (HOLDLOCK, ROWLOCK)"
                    if plan.lock is LockMode.SHARE
                    else "WITH (UPDLOCK, ROWLOCK)"
                )
                statement = statement.with_hint(default, hints, dialect_name="mssql")
            else:
                statement = statement.with_for_update(
                    read=plan.lock is LockMode.SHARE,
                )

        return statement

    def _validateSelectLock(self, plan: SelectPlan) -> None:
        """
        Reject a SELECT row lock when the backend is Redshift.

        Parameters
        ----------
        plan : orionis.orm.query.SelectPlan
            Current SELECT plan whose lock setting is checked.

        Returns
        -------
        None
            No return value.

        Raises
        ------
        orionis.database.QueryException
            If ``plan.lock`` is set for the Redshift backend.
        """
        if self._driver == "redshift" and plan.lock is not None:
            error_msg = "Amazon Redshift does not support row-level SELECT locks."
            raise QueryException(error_msg)

    # ── Schemaless (raw) table support ──────────────────────────────────────

    def _bareNameForIdentifier(self, name: str, identifier: str) -> str | None:
        """
        Extract a bare column name for a matching source identifier.

        Parameters
        ----------
        name : str
            Unqualified or dot-qualified column reference.
        identifier : str
            Alias or logical table name accepted as the qualifier.

        Returns
        -------
        str or None
            Bare name for unqualified or matching references; otherwise ``None``.
        """
        qualifier, column = self._splitQualifiedColumn(name)
        if qualifier is None or qualifier == identifier:
            return column
        return None

    def _collectClauseColumnNames(
        self,
        clauses: Sequence[WhereClause],
        names: set[str],
    ) -> None:
        """
        Collect explicit column references from conditions and nested groups.

        Parameters
        ----------
        clauses : collections.abc.Sequence of orionis.orm.query.WhereClause
            WHERE or HAVING conditions to inspect recursively.
        names : set of str
            Mutable accumulator for left-hand and column-comparison references.

        Returns
        -------
        None
            No return value.
        """
        for clause in clauses:
            if clause.where_type is WhereType.NESTED:
                self._collectClauseColumnNames(clause.value or (), names)
                continue
            if clause.where_type in COLUMNLESS_WHERE_TYPES:
                continue
            names.add(clause.column)
            if clause.where_type is WhereType.COLUMN:
                names.add(str(clause.value))

    def _collectPlanColumnNames(self, plan: SelectPlan) -> set[str]:
        """
        Collect explicit column references from the current SELECT plan.

        Inspect projection names, conditions, ordering, grouping, aggregates,
        and joins without parsing raw SQL or traversing subquery plans.

        Parameters
        ----------
        plan : orionis.orm.query.SelectPlan
            SELECT plan whose direct references will be collected.

        Returns
        -------
        set of str
            Qualified and unqualified names used by the current plan's clauses.
        """
        names: set[str] = {column for column in plan.columns if isinstance(column, str)}
        self._collectClauseColumnNames(plan.wheres, names)
        self._collectClauseColumnNames(plan.havings, names)
        names.update(order.column for order in plan.orders)
        names.update(plan.groups)
        if plan.aggregate is not None and plan.aggregate.column != "*":
            names.add(plan.aggregate.column)
        for join in plan.joins:
            for condition in join.conditions:
                names.add(condition.first)
                names.add(condition.second)
        return names

    def _ensureRawColumns(
        self,
        table: TableDefinition,
        alias: str | None,
        names: set[str],
    ) -> None:
        """
        Declare missing referenced columns on a schemaless table.

        Declare columns before creating aliases, whose column collections are
        cached.

        Parameters
        ----------
        table : orionis.orm.schema.TableDefinition
            Table definition; declared schemas are left unchanged.
        alias : str or None
            Query alias used to match qualified references, or ``None``.
        names : set of str
            Collected qualified or unqualified references from the owning plan.

        Returns
        -------
        None
            No return value.
        """
        if table.columns:
            return

        identifier = alias or table.name
        bare_names = {
            column
            for name in names
            if (column := self._bareNameForIdentifier(name, identifier)) is not None
        }
        if not bare_names:
            return

        engine_table = self._sqlTable(table)
        column_type = _SQLiteUntypedColumn() if self._driver == "sqlite" else None
        for column in bare_names:
            if column not in engine_table.c:
                engine_table.append_column(SqlColumn(column, column_type))

    def _ensureSelectRawColumns(self, plan: SelectPlan) -> None:
        """
        Declare referenced columns for schemaless SELECT and JOIN sources.

        Parameters
        ----------
        plan : orionis.orm.query.SelectPlan
            SELECT plan supplying source definitions and column references.

        Returns
        -------
        None
            No return value.
        """
        # Collect references only when a source has no declared columns.
        if plan.table.columns and all(
            not isinstance(join.table, TableDefinition) or join.table.columns
            for join in plan.joins
        ):
            return
        names = self._collectPlanColumnNames(plan)
        self._ensureRawColumns(plan.table, plan.alias, names)
        for join in plan.joins:
            if isinstance(join.table, TableDefinition):
                self._ensureRawColumns(join.table, join.alias, names)

    def _resolveSources(
        self,
        plan: SelectPlan,
    ) -> tuple[SqlSource, SourceMap, SqlSource]:
        """
        Build SELECT sources and assemble the FROM clause.

        Index each source by its alias, or by its logical table name when no
        alias is supplied.

        Parameters
        ----------
        plan : orionis.orm.query.SelectPlan
            Main table, optional alias, and ordered join descriptions.

        Returns
        -------
        tuple of (typing.Any, orionis.database.compiler.SourceMap, typing.Any)
            Main source, source lookup map, and complete FROM/JOIN expression.

        Raises
        ------
        orionis.database.QueryException
            If a joined source or its ON conditions cannot be compiled.
        """
        default = self._readSource(plan.table, plan.alias)
        sources: SourceMap = {plan.alias or plan.table.name: default}

        from_clause = default
        for join in plan.joins:
            from_clause, joined_name, joined_source = self._applyJoin(
                from_clause,
                sources,
                join,
            )
            sources[joined_name] = joined_source

        return default, sources, from_clause

    def _joinSource(self, join: JoinExpression) -> tuple[str, SqlSource]:
        """
        Build a joined table, aliased subquery or bound key relation.

        Parameters
        ----------
        join : orionis.orm.query.expressions.JoinExpression
            Table, SELECT plan or key values with their source alias.

        Returns
        -------
        tuple of (str, typing.Any)
            Source identifier and table, table alias, or compiled derived query.

        Raises
        ------
        orionis.database.QueryException
            If a derived source lacks an alias, keys are empty or compilation fails.
        """
        if isinstance(join.table, KeyValues):
            if not join.alias or not join.table.keys:
                error_msg = "A key join requires an alias and at least one value."
                raise QueryException(error_msg)
            return join.alias, self._keySource(join.table.keys, join.alias)
        if isinstance(join.table, SelectPlan):
            if not join.alias:
                error_msg = "A subquery join requires an alias."
                raise QueryException(error_msg)
            return join.alias, self.compileSelect(join.table).subquery(join.alias)

        return join.alias or join.table.name, self._readSource(join.table, join.alias)

    def _keySource(self, keys: tuple[str, ...], alias: str) -> SqlSource:
        """
        Build a bound relation that retains the requested spelling of each key.

        Parameters
        ----------
        keys : tuple of str
            Key spellings to bind, one parameter per row.
        alias : str
            Name available to the join and projection.

        Returns
        -------
        orionis.database.compiler.SqlSource
            Key rows using the dialect's supported table constructor.
        """
        if self._driver in {"sqlite", "pgsql", "sqlserver"}:
            values = sqlalchemy.values(
                sqlalchemy.column("requested_key", sqlalchemy.String()),
                name=alias,
            ).data([(key,) for key in keys])
            if self._driver == "sqlserver":
                return values
            # Scope the CTE to the lookup so it cannot hide the physical
            # cache table, even if a table prefix produces the same name.
            local = values.cte(alias, nesting=True)
            return sqlalchemy.select(local).subquery(alias)
        # A union of parameterized selects also works on Oracle and MySQL
        # versions without support for a VALUES clause in FROM.
        return sqlalchemy.union_all(
            *(
                sqlalchemy.select(sqlalchemy.literal(key).label("requested_key"))
                for key in keys
            ),
        ).subquery(alias)

    def _readSource(self, definition: TableDefinition, alias: str | None) -> SqlSource:
        """
        Resolve a table or typed partial projection for a SELECT source.

        Parameters
        ----------
        definition : TableDefinition
            Table definition used to resolve the projection.
        alias : str or None
            Optional name of the table within this query.

        Returns
        -------
        ``sqlalchemy.sql.selectable.FromClause``
            Source with its requested alias. Partial projections have structural
            SQLAlchemy cache keys based on schema, physical name, columns and types.
        """
        if isinstance(definition, TableProjection):
            source = sqlalchemy.table(
                self._physicalName(definition.name),
                *(
                    sqlalchemy.column(name, self._sqlType(kind))
                    for name, kind in definition.columns.items()
                ),
                schema=definition.schema,
            )
        else:
            source = self._sqlTable(definition)
        return source.alias(alias) if alias else source

    def _applyJoin(
        self,
        from_clause: SqlSource,
        sources: SourceMap,
        join: JoinExpression,
    ) -> tuple[SqlSource, str, SqlSource]:
        """
        Extend a FROM clause with the requested join type.

        Emulate RIGHT JOIN by swapping sources in a LEFT JOIN.

        Parameters
        ----------
        from_clause : typing.Any
            FROM/JOIN expression built before this join.
        sources : orionis.database.compiler.SourceMap
            Existing sources used to resolve ON-clause column references.
        join : orionis.orm.query.expressions.JoinExpression
            Joined source, join type, and optional ON conditions.

        Returns
        -------
        tuple of (typing.Any, str, typing.Any)
            Extended FROM clause, joined identifier, and joined source.

        Raises
        ------
        orionis.database.QueryException
            If a subquery alias is missing or ON conditions are absent or invalid.
        """
        joined_name, joined_source = self._joinSource(join)

        if join.join_type is JoinType.CROSS:
            return (
                from_clause.join(joined_source, sqlalchemy.true()),
                joined_name,
                joined_source,
            )

        condition = self._joinCondition(sources, joined_name, joined_source, join)
        if join.join_type is JoinType.INNER:
            joined = from_clause.join(joined_source, condition)
        elif join.join_type is JoinType.LEFT:
            joined = from_clause.join(joined_source, condition, isouter=True)
        elif join.join_type is JoinType.FULL:
            joined = from_clause.join(joined_source, condition, full=True)
        else:
            # The SQL toolkit has no native RIGHT JOIN construct; a LEFT
            # JOIN with both sides swapped is its exact equivalent.
            joined = joined_source.join(from_clause, condition, isouter=True)
        return joined, joined_name, joined_source

    def _joinCondition(
        self,
        sources: SourceMap,
        joined_name: str,
        joined_source: SqlSource,
        join: JoinExpression,
    ) -> ColumnElement[bool]:
        """
        Combine a join's ON conditions into one boolean expression.

        Parameters
        ----------
        sources : orionis.database.compiler.SourceMap
            Sources available before adding the joined source.
        joined_name : str
            Identifier used to qualify columns from the new source.
        joined_source : typing.Any
            Table or derived query introduced by this join.
        join : orionis.orm.query.expressions.JoinExpression
            Join description containing one or more ON conditions.

        Returns
        -------
        ``sqlalchemy.sql.elements.ColumnElement``
            ON expression, using the joined source for unqualified column names.

        Raises
        ------
        orionis.database.QueryException
            If ON conditions are absent, references are unknown, or operators are
            unsupported.
        """
        if not join.conditions:
            error_msg = f"Join on '{joined_name}' requires at least one ON condition."
            raise QueryException(error_msg)

        local_sources: SourceMap = {**sources, joined_name: joined_source}
        return self._combineExpressions(
            self._joinConditionExpression,
            local_sources,
            joined_source,
            join.conditions,
        )

    def _joinConditionExpression(
        self,
        sources: SourceMap,
        default: SqlSource,
        condition: JoinCondition,
    ) -> ColumnElement[bool]:
        """
        Compile an ON condition as a comparison between two columns.

        Parameters
        ----------
        sources : orionis.database.compiler.SourceMap
            Sources indexed by alias or logical table name.
        default : typing.Any
            Source used to resolve unqualified column names.
        condition : orionis.orm.query.expressions.JoinCondition
            Left reference, comparison operator, and right reference.

        Returns
        -------
        ``sqlalchemy.sql.elements.ColumnElement``
            Boolean comparison between the resolved column expressions.

        Raises
        ------
        orionis.database.QueryException
            If either reference is unknown or the comparison operator is unsupported.
        """
        left = self._resolveColumn(sources, default, condition.first, native=True)
        right = self._resolveColumn(sources, default, condition.second, native=True)
        comparator = _COMPARATORS.get(condition.operator.strip().lower())
        if comparator is None:
            error_msg = f"Unsupported join operator '{condition.operator}'."
            raise QueryException(error_msg)
        return self._compareColumns(comparator, left, right)

    def _selectProjection(
        self,
        default: SqlSource,
        sources: SourceMap,
        plan: SelectPlan,
        from_clause: SqlSource,
    ) -> Select[Any]:
        """
        Build a SELECT projection from an aggregate or projected entries.

        Parameters
        ----------
        default : typing.Any
            Main query source and fallback for unqualified references.
        sources : orionis.database.compiler.SourceMap
            Sources indexed by alias or logical table name.
        plan : orionis.orm.query.SelectPlan
            Aggregate, explicit projections, or default table selection.
        from_clause : ``sqlalchemy.sql.FromClause``
            Complete table or join in physical projection order.

        Returns
        -------
        ``sqlalchemy.sql.Select``
            SELECT of the requested expressions or all visible columns.
        """
        # An explicit FROM is only added when the plan has no joins: with
        # joins the caller sets the composed FROM clause instead, and
        # declaring the main table twice would duplicate it.
        if plan.aggregate is not None:
            statement = sqlalchemy.select(
                self._aggregateExpression(sources, default, plan.aggregate),
            )
            return statement if plan.joins else statement.select_from(default)
        if plan.columns:
            projected = [
                self._projectionElement(sources, default, entry)
                for entry in plan.columns
            ]
            statement = sqlalchemy.select(*projected)
            return statement if plan.joins else statement.select_from(default)
        if not plan.table.columns:
            projected = self._wildcardColumns(from_clause)
            if projected is not None:
                statement = sqlalchemy.select(*projected)
                keys = tuple(column.key for column in projected)
                if len(set(keys)) != len(keys):
                    statement = statement.execution_options(
                        orionis_projection_keys=keys,
                    )
                return statement
            return sqlalchemy.select(
                sqlalchemy.literal_column("*"),
            ).select_from(default)
        return sqlalchemy.select(default)

    def _wildcardColumns(self, source: SqlSource) -> list[SqlColumn] | None:
        """
        Expand SQL star in physical order when every source exposes its fields.

        Parameters
        ----------
        source : SqlSource
            Source whose columns the wildcard selects.

        Returns
        -------
        list or None
            Projectable columns, or None for a source whose shape is unknown.
        """
        if isinstance(source, Join):
            left = self._wildcardColumns(source.left)
            right = self._wildcardColumns(source.right)
            return None if left is None or right is None else [*left, *right]
        table = source.element if isinstance(source, Alias) else source
        if isinstance(table, Table):
            names = table.info.get("orionis_visible_columns")
            return [source.c[name] for name in names] if names else None
        if isinstance(table, TableClause):
            # A typed pivot projection describes its keys, not its physical wildcard.
            return None
        columns = list(source.c)
        return columns if columns and all(col.key != "*" for col in columns) else None

    @staticmethod
    def _rawElement(raw: RawExpression) -> ColumnElement[Any]:
        """
        Compile trusted SQL text with named bindings and an optional alias.

        Treat SQL text as trusted input; only values in ``bindings`` are
        parameterized. Aliased expressions remain addressable in derived queries.

        Parameters
        ----------
        raw : orionis.orm.query.expressions.RawExpression
            SQL fragment, named parameter values, and optional projection alias.

        Returns
        -------
        ``sqlalchemy.sql.elements.ColumnElement`` or ``TextClause``
            Text clause or labeled expression; supplied bindings use unique
            parameters.
        """
        if raw.alias and not raw.bindings:
            return sqlalchemy.literal_column(raw.sql).label(raw.alias)
        element = sqlalchemy.text(raw.sql)
        if raw.bindings:
            element = element.bindparams(
                *(
                    sqlalchemy.bindparam(name, value, unique=True)
                    for name, value in raw.bindings.items()
                ),
            )
        if raw.alias:
            # Group the bound fragment and expose its projection name.
            return (
                element.columns(sqlalchemy.column(raw.alias))
                .scalar_subquery()
                .label(raw.alias)
            )
        return element

    def _projectionElement(
        self,
        sources: SourceMap,
        default: SqlSource,
        entry: str | SubQueryColumn | RawExpression,
    ) -> ColumnElement[Any]:
        """
        Compile one projection entry into a SQL expression.

        Parameters
        ----------
        sources : orionis.database.compiler.SourceMap
            Sources indexed by alias or logical table name.
        default : typing.Any
            Fallback source for unqualified column names.
        entry : str | SubQueryColumn | RawExpression
            Column reference, correlated scalar subquery, or trusted SQL fragment.

        Returns
        -------
        ``sqlalchemy.sql.elements.ColumnElement`` or ``TextClause``
            Resolved column, labeled scalar subquery, or compiled raw expression.
        """
        if isinstance(entry, SubQueryColumn):
            subquery = self._compileSelect(entry.plan, sources)
            return subquery.scalar_subquery().label(entry.alias)
        if isinstance(entry, RawExpression):
            return self._rawElement(entry)
        return self._resolveColumn(sources, default, entry, native=True)

    def _applyOrderingAndPaging(
        self,
        sources: SourceMap,
        default: SqlSource,
        statement: Select[Any],
        plan: SelectPlan,
    ) -> Select[Any]:
        """
        Apply a plan's ordering, limit, and offset to a SELECT.

        Parameters
        ----------
        sources : orionis.database.compiler.SourceMap
            Sources indexed by alias or logical table name.
        default : typing.Any
            Fallback source for unqualified ordering columns.
        statement : ``sqlalchemy.sql.Select``
            SELECT statement to extend without mutating it.
        plan : orionis.orm.query.SelectPlan
            Ordering clauses and optional limit and offset values.

        Returns
        -------
        ``sqlalchemy.sql.Select``
            SELECT with all requested sorting and pagination clauses applied.

        Raises
        ------
        orionis.database.QueryException
            If an ordering column or its source cannot be resolved.
        """
        if len(plan.orders) == 1:
            order = plan.orders[0]
            column = self._resolveColumn(sources, default, order.column)
            statement = statement.order_by(
                column.desc()
                if order.direction is SortDirection.DESC
                else column.asc(),
            )
        elif plan.orders:
            orders = []
            for order in plan.orders:
                column = self._resolveColumn(sources, default, order.column)
                orders.append(
                    column.desc()
                    if order.direction is SortDirection.DESC
                    else column.asc(),
                )
            statement = statement.order_by(*orders)
        if plan.limit_value is not None:
            statement = statement.limit(plan.limit_value)
        if plan.offset_value is not None:
            statement = statement.offset(plan.offset_value)
        return statement

    @staticmethod
    def hasMixedInsertColumns(plan: InsertPlan) -> bool:
        """Determine whether rows omit different columns.

        Parameters
        ----------
        plan : InsertPlan
            Rows for the requested insert operation.

        Returns
        -------
        bool
            True when at least two rows supply different sets of keys.
        """
        rows = iter(plan.values)
        first = next(rows, None)
        return first is not None and any(row.keys() != first.keys() for row in rows)

    @staticmethod
    def supportsBatchInsert(plan: InsertPlan) -> bool:
        """
        Check whether multiple rows share a parameter-only batch shape.

        Check row shapes and values without compiling the INSERT statement.

        Parameters
        ----------
        plan : orionis.orm.query.InsertPlan
            Insert plan with row mappings and optional declared table columns.

        Returns
        -------
        bool
            ``True`` when the batch precheck accepts multiple rows with matching
            keys and no SQLAlchemy expressions; ``False`` otherwise.
        """
        rows = plan.values
        if len(rows) <= 1:
            return False
        keys = rows[0].keys()
        if plan.table.columns and any(key not in plan.table.columns for key in keys):
            return False
        for row in rows:
            if row.keys() != keys or any(
                isinstance(value, ClauseElement) for value in row.values()
            ):
                return False
        return True

    def compileInsert(
        self,
        plan: InsertPlan,
        *,
        parameterized: bool = False,
    ) -> Insert:
        """
        Compile row mappings into an executable INSERT statement.

        Parameters
        ----------
        plan : orionis.orm.query.InsertPlan
            Target table and one or more row mappings.
        parameterized : bool, optional
            Leave values to execution-time bindings. Defaults to ``False``.

        Returns
        -------
        ``sqlalchemy.sql.Insert``
            INSERT with attached row values, or a parameterized template.
            Parameterized PostgreSQL statements include ``RETURNING 1``.

        Raises
        ------
        orionis.database.QueryException
            If the plan has no rows or a column type has no SQL type builder.
        """
        if not plan.values:
            error_msg = "Cannot compile an INSERT statement without values."
            raise QueryException(error_msg)

        table = self._sqlTable(plan.table)
        mixed = self._driver == "redshift" and self.hasMixedInsertColumns(plan)
        if not plan.table.columns or mixed:
            names: set[str] = set()
            for row in plan.values:
                names.update(row)
            self._ensureRawColumns(plan.table, None, names)
            if mixed:
                table = self._mixedInsertTable(table, names, plan.table.name)
        if parameterized:
            statement = sqlalchemy.insert(table)
            if self._driver == "pgsql":
                statement = statement.returning(
                    sqlalchemy.literal_column("1"),
                )
            return statement
        rows = plan.values if len(plan.values) > 1 else plan.values[0]
        return sqlalchemy.insert(table).values(rows)

    def compileBatchUpsert(self, plan: InsertPlan) -> Insert:
        """
        Build a multi-row insert that updates supplied fields on key conflicts.

        Parameters
        ----------
        plan : orionis.orm.query.InsertPlan
            Uniform rows whose primary key identifies the conflict target.

        Returns
        -------
        ``sqlalchemy.sql.Insert``
            Statement preserving the original primary-key spelling.

        Raises
        ------
        orionis.database.QueryException
            If the dialect or row shape cannot support this operation.
        """
        key = plan.table.primary_key
        if (
            self._driver not in {"sqlite", "pgsql"}
            or plan.table.composite_primary_key
            or not plan.values
            or self.hasMixedInsertColumns(plan)
            or key not in plan.values[0]
            or len(plan.values[0]) == 1
            or any(name not in plan.table.columns for name in plan.values[0])
        ):
            error_msg = (
                "Batch upsert requires uniform rows with a declared primary key."
            )
            raise QueryException(error_msg)
        dialect = sqlite if self._driver == "sqlite" else postgresql
        table = self._sqlTable(plan.table)
        statement = dialect.insert(table).values(plan.values)
        return statement.on_conflict_do_update(
            index_elements=[table.c[key]],
            set_={
                name: statement.excluded[name] for name in plan.values[0] if name != key
            },
        )

    @staticmethod
    def _mixedInsertTable(table: Table, names: set[str], logical_name: str) -> Table:
        """
        Supply SQL DEFAULT for absent Redshift cells in one atomic INSERT.

        Parameters
        ----------
        table : ``Table``
            Insert target with its original column definitions.
        names : set[str]
            Column names participating in the batch.
        logical_name : str
            Table name used to resolve the insert target.

        Returns
        -------
        ``sqlalchemy.Table``
            Independent metadata retaining the table's existing client defaults.
        """
        mixed = table.to_metadata(MetaData())
        for name in names:
            if name not in mixed.c:
                msg = f"Unknown column '{name}' on table '{logical_name}'."
                raise QueryException(msg)
            column = mixed.c[name]
            if column.default is None:
                column.default = sqlalchemy.ColumnDefault(
                    sqlalchemy.literal_column("DEFAULT"),
                )
        return mixed

    def compileUpdate(self, plan: UpdatePlan) -> Update:
        """
        Compile replacement values and filters into an UPDATE statement.

        Parameters
        ----------
        plan : orionis.orm.query.UpdatePlan
            Target table, nonempty assignment mapping, and WHERE conditions.

        Returns
        -------
        ``sqlalchemy.sql.Update``
            UPDATE filtered by the plan's conditions, or unrestricted without them.

        Raises
        ------
        orionis.database.QueryException
            If assignments are empty or columns, types, or conditions are invalid.
        """
        if not plan.values:
            error_msg = "Cannot compile an UPDATE statement without values."
            raise QueryException(error_msg)

        if not plan.table.columns:
            names = set(plan.values)
            self._collectClauseColumnNames(plan.wheres, names)
            self._ensureRawColumns(plan.table, None, names)

        table = self._sqlTable(plan.table)
        sources: SourceMap = {plan.table.name: table}
        statement = sqlalchemy.update(table).values(plan.values)
        condition = self._whereExpression(sources, table, plan.wheres)
        if condition is not None:
            statement = statement.where(condition)
        return statement

    def compileDelete(self, plan: DeletePlan) -> Delete:
        """
        Compile filtering conditions into a DELETE statement.

        Parameters
        ----------
        plan : orionis.orm.query.DeletePlan
            Target table and WHERE conditions selecting rows to delete.

        Returns
        -------
        ``sqlalchemy.sql.Delete``
            DELETE filtered by the plan's conditions, or unrestricted without them.

        Raises
        ------
        orionis.database.QueryException
            If column references, types, or filtering conditions cannot be compiled.
        """
        if not plan.table.columns:
            names: set[str] = set()
            self._collectClauseColumnNames(plan.wheres, names)
            self._ensureRawColumns(plan.table, None, names)

        table = self._sqlTable(plan.table)
        sources: SourceMap = {plan.table.name: table}
        statement = sqlalchemy.delete(table)
        condition = self._whereExpression(sources, table, plan.wheres)
        if condition is not None:
            statement = statement.where(condition)
        return statement

    def compileCreateTable(
        self,
        definition: TableDefinition,
        *,
        if_not_exists: bool = True,
    ) -> Executable:
        """
        Compile table metadata into a CREATE TABLE DDL object.

        Parameters
        ----------
        definition : orionis.orm.schema.TableDefinition
            Logical table name, columns, constraints, schema, and comment.
        if_not_exists : bool, optional
            Request ``IF NOT EXISTS`` in the generated DDL. Defaults to ``True``.

        Returns
        -------
        ``sqlalchemy.sql.expression.Executable``
            CREATE TABLE object using the compiler's prefix and cached metadata.

        Raises
        ------
        orionis.database.QueryException
            If a declared column type has no SQL type builder.
        """
        table = self._sqlTable(definition)
        return CreateTable(table, if_not_exists=if_not_exists)

    def compileDropTable(
        self,
        name: str,
        schema: str | None = None,
        *,
        if_exists: bool = True,
    ) -> Executable:
        """
        Compile a DROP TABLE DDL object for a logical table name.

        Parameters
        ----------
        name : str
            Logical name to prefix before resolving table metadata.
        schema : str or None, optional
            Owning schema, or ``None`` to use the default schema.
        if_exists : bool, optional
            Request ``IF EXISTS`` in the generated DDL. Defaults to ``True``.

        Returns
        -------
        ``sqlalchemy.sql.expression.Executable``
            DROP TABLE object using cached metadata or a lightweight table stub.
        """
        physical = self._physicalName(name)
        table = self._tables.get(self._cacheKey(physical, schema))
        if table is None:
            # Build a lightweight standalone table object for the DDL.
            table = Table(physical, MetaData(), schema=schema)
        return DropTable(table, if_exists=if_exists)

    # ── Table and column resolution ─────────────────────────────────────────

    def _physicalName(self, name: str) -> str:
        """
        Build a physical table name by prepending the configured prefix.

        Parameters
        ----------
        name : str
            Logical table name, without the connection prefix.

        Returns
        -------
        str
            Configured prefix concatenated with ``name`` without normalization.
        """
        return f"{self._prefix}{name}"

    def _cacheKey(self, physical: str, schema: str | None) -> str:
        """
        Build a table cache key from its physical name and optional schema.

        Parameters
        ----------
        physical : str
            Table name including the configured prefix.
        schema : str or None
            Schema qualifier, or ``None`` for an unqualified cache key.

        Returns
        -------
        str
            Schema-qualified physical name, or the physical name without a schema.
        """
        return f"{schema}.{physical}" if schema else physical

    def _sqlTable(self, definition: TableDefinition) -> Table:
        """
        Resolve cached table metadata or rebuild it for a new definition.

        Reuse metadata for raw definitions or the same declared definition
        instance; rebuild it for a different definition with declared columns.
        Treat a declared definition and its columns as stable after compilation.
        In-place edits are not tracked; use a new definition for a schema version.

        Parameters
        ----------
        definition : orionis.orm.schema.TableDefinition
            Logical table description, including columns, constraints, and schema.

        Returns
        -------
        ``sqlalchemy.Table``
            Prefixed table registered in this compiler's metadata and table cache.

        Raises
        ------
        orionis.database.QueryException
            If a column type has no registered SQL type builder.
        """
        physical = self._physicalName(definition.name)
        if isinstance(definition, TableProjection):
            # A relation may know the types of its two keys without describing
            # every pivot column, index, or constraint.
            return Table(
                physical,
                MetaData(),
                *(
                    SqlColumn(name, self._sqlType(kind))
                    for name, kind in definition.columns.items()
                ),
                schema=definition.schema,
            )
        if not definition.columns:
            key = (physical, definition.schema)
            named = self._reflected.get(key)
            if named is None:
                named = Table(physical, MetaData(), schema=definition.schema)
                self._reflected[key] = named
            return named
        cache_key = self._cacheKey(physical, definition.schema)
        cached = self._tables.get(cache_key)
        if cached is not None and self._definitions.get(cache_key) is definition:
            return cached

        # Replace metadata when a different declared schema version is supplied.
        if cached is not None:
            self._metadata.remove(cached)

        # Pre-register referenced tables so foreign key DDL can resolve
        # them even when their models are compiled later.
        for column in definition.columns.values():
            if column.foreign_ref is not None:
                self._ensureReferencedTable(column.foreign_ref)
        for foreign_key in definition.foreign_keys:
            self._ensureReferencedColumns(
                foreign_key.ref_table,
                foreign_key.ref_columns,
            )

        columns = [
            self._sqlColumn(column, name) for name, column in definition.columns.items()
        ]
        table = Table(
            physical,
            self._metadata,
            *columns,
            *self._tableConstraints(definition),
            schema=definition.schema,
            comment=definition.comment,
            extend_existing=True,
            info={"orionis_visible_columns": tuple(definition.columns)},
        )
        self._tables[cache_key] = table
        self._definitions[cache_key] = definition
        self.invalidateReflection()
        return table

    def _tableConstraints(self, definition: TableDefinition) -> list[Any]:
        """
        Build table-level keys, foreign keys, and indexes.

        Parameters
        ----------
        definition : orionis.orm.schema.TableDefinition
            Composite primary key, unique constraints, foreign keys, and indexes.

        Returns
        -------
        list of typing.Any
            SQLAlchemy schema items with prefixed foreign-key targets and generated
            names for unnamed indexes.
        """
        constraints: list[Any] = []
        if definition.composite_primary_key:
            constraints.append(
                sqlalchemy.PrimaryKeyConstraint(*definition.composite_primary_key),
            )
        constraints.extend(
            sqlalchemy.UniqueConstraint(*unique.columns, name=unique.name)
            for unique in definition.unique_constraints
        )
        for foreign_key in definition.foreign_keys:
            schema, separator, table_name = foreign_key.ref_table.rpartition(".")
            if not separator:
                table_name = foreign_key.ref_table
            ref_table = self._cacheKey(self._physicalName(table_name), schema or None)
            ref_columns = [
                f"{ref_table}.{column}" for column in foreign_key.ref_columns
            ]
            constraints.append(
                sqlalchemy.ForeignKeyConstraint(
                    foreign_key.columns,
                    ref_columns,
                    name=foreign_key.name,
                ),
            )
        for index in definition.indexes:
            name = index.name or f"ix_{definition.name}_{'_'.join(index.columns)}"
            constraints.append(
                sqlalchemy.Index(name, *index.columns, unique=index.unique),
            )
        return constraints

    def _ensureReferencedTable(self, reference: ForeignReference) -> None:
        """
        Register missing metadata for a single-column foreign-key target.

        Parameters
        ----------
        reference : orionis.orm.schema.constraints.ForeignReference
            Logical target table, optional schema qualifier, and referenced column.

        Returns
        -------
        None
            No return value.
        """
        self._ensureReferencedColumns(reference.table, (reference.column,))

    def _ensureReferencedColumns(
        self,
        table_name: str,
        columns: Sequence[str],
    ) -> None:
        """
        Extend undeclared target metadata with missing foreign-key columns.

        Keep declared schemas authoritative while extending temporary targets.

        Parameters
        ----------
        table_name : str
            Logical table name, optionally qualified as ``schema.table``.
        columns : collections.abc.Sequence of str
            Target columns to declare with temporary integer types.

        Returns
        -------
        None
            No return value.
        """
        schema, separator, logical = table_name.rpartition(".")
        if not separator:
            logical = table_name
        physical = self._physicalName(logical)
        cache_key = self._cacheKey(physical, schema or None)
        existing = self._metadata.tables.get(cache_key)
        if existing is not None:
            if cache_key not in self._definitions:
                for column in columns:
                    if column not in existing.c:
                        existing.append_column(SqlColumn(column, sqlalchemy.Integer()))
            return
        Table(
            physical,
            self._metadata,
            *(SqlColumn(column, sqlalchemy.Integer()) for column in columns),
            schema=schema or None,
        )

    def _sqlColumn(
        self,
        definition: ColumnDefinition,
        name: str | None = None,
    ) -> SqlColumn[Any]:
        """
        Translate a column definition into SQLAlchemy column metadata.

        Apply backend identity options and emit non-null static defaults both as
        client defaults and SQL server defaults.

        Parameters
        ----------
        definition : orionis.orm.schema.column.ColumnDefinition
            Type options, constraints, foreign key, defaults, and identity settings.
        name : str or None, optional
            Override the definition's name; use ``definition.name`` when ``None``.

        Returns
        -------
        ``sqlalchemy.Column``
            Column with resolved type, constraints, defaults, and backend options.

        Raises
        ------
        orionis.database.QueryException
            If the logical column type has no registered SQL type builder.
        orionis.database.MissingDatabaseDependencyException
            If Redshift column options require a missing dialect package.
        """
        args: list[Any] = [
            definition.name if name is None else name,
            self._sqlType(definition),
        ]
        if self._driver == "oracle" and definition.is_auto_increment:
            args.append(sqlalchemy.Identity())
        if definition.foreign_ref is not None:
            reference = definition.foreign_ref
            schema, separator, table_name = reference.table.rpartition(".")
            if not separator:
                table_name = reference.table
            target = self._cacheKey(self._physicalName(table_name), schema or None)
            args.append(
                ForeignKey(f"{target}.{reference.column}"),
            )

        options = self._columnOptions(definition, args[1])

        try:
            return SqlColumn(*args, **options)
        except (ImportError, NoSuchModuleError) as error:
            if self._driver == "redshift":
                raise missing_dependency_error(self._driver, error) from error
            raise

    def _columnOptions(  # NOSONAR
        self,
        definition: ColumnDefinition,
        column_type: TypeEngine[Any],
    ) -> dict[str, Any]:
        """
        Build column constraints, identity options and column defaults.

        Parameters
        ----------
        definition : orionis.orm.schema.column.ColumnDefinition
            Logical column flags and default declaration.
        column_type : ``sqlalchemy.types.TypeEngine``
            Resolved type used to render a static server default.

        Returns
        -------
        dict[str, typing.Any]
            Keyword arguments passed to the SQLAlchemy column constructor.
        """
        options: dict[str, Any] = {
            "primary_key": definition.is_primary,
            "nullable": definition.is_nullable and not definition.is_primary,
            "unique": definition.is_unique or None,
            "index": definition.has_index or None,
            "autoincrement": True if definition.is_auto_increment else "auto",
            "comment": definition.comment_text,
        }
        if self._driver == "sqlserver" and not definition.is_auto_increment:
            # mssql's implicit "auto" turns an ordinary integer primary key
            # into IDENTITY, preventing updates of client-managed keys.
            options["autoincrement"] = False
        if self._driver == "redshift" and definition.is_auto_increment:
            options["redshift_identity"] = (1, 1)
        if definition.default_sql is not None:
            # Preserve native SQL, including colon-prefixed text in quoted literals.
            options["server_default"] = sqlalchemy.literal_column(
                definition.default_sql,
            )
        elif definition.hasDefault():
            value = definition.default_value
            options["default"] = value
            # Static defaults are also emitted in the DDL, so rows written
            # without the column still receive the declared value.
            if value is not None and not callable(value):
                options["server_default"] = (
                    value
                    if isinstance(value, ClauseElement)
                    else sqlalchemy.literal(value, column_type)
                )

        return options

    def _sqlType(self, definition: ColumnDefinition) -> TypeEngine[Any]:
        """
        Build a SQLAlchemy type with any required backend variants.

        Parameters
        ----------
        definition : orionis.orm.schema.column.ColumnDefinition
            Logical column type and its conversion or precision options.

        Returns
        -------
        ``sqlalchemy.types.TypeEngine``
            Configured type, with Oracle FLOAT precision or SQLite auto-increment
            variants when applicable.

        Raises
        ------
        orionis.database.QueryException
            If no builder is registered for the declared column type.
        """
        builder = self._TYPE_BUILDERS.get(definition.column_type)
        if builder is None:
            error_msg = (
                f"No SQL type registered for column type '{definition.column_type}'."
            )
            raise QueryException(error_msg)

        column_type = builder(definition)

        if (storage := DateTimeStorage.forColumn(definition)) is not None:
            column_type = _ApplicationTemporal(column_type, storage)

        if definition.column_type is ColumnType.TIMESTAMP:
            column_type = column_type.with_variant(mssql.TIMESTAMP(), "mssql")

        if definition.column_type is ColumnType.TIMESTAMP and definition.timezone:
            if self._driver == "mysql":
                return MySQLZonedTimestamp()
            column_type = column_type.with_variant(OracleZonedTimestamp(), "oracle")

        if (
            self._driver == "oracle"
            and definition.column_type is ColumnType.FLOAT
            and definition.precision is not None
        ):
            from sqlalchemy.dialects.oracle import FLOAT

            # Follow SQLAlchemy's decimal-to-binary precision estimate for
            # Oracle FLOAT, retaining the result conversion options.
            return column_type.with_variant(
                FLOAT(
                    binary_precision=int(definition.precision / 0.30103),
                    asdecimal=definition.as_decimal,
                    decimal_return_scale=definition.decimal_return_scale,
                ),
                "oracle",
            )

        # SQLite only treats a single-column primary key as an alias of
        # ROWID when its declared type is literally INTEGER, so a BIGINT
        # key would never auto-increment there. The variant keeps BIGINT
        # on every other backend.
        if (
            definition.is_primary
            and definition.is_auto_increment
            and isinstance(column_type, sqlalchemy.BigInteger)
        ):
            return column_type.with_variant(sqlalchemy.Integer(), "sqlite")

        return column_type

    def _splitQualifiedColumn(self, name: str) -> tuple[str | None, str]:
        """
        Split a column reference at its last qualifier separator.

        Parameters
        ----------
        name : str
            Bare column name or dot-qualified source and column reference.

        Returns
        -------
        tuple of (str or None, str)
            Qualifier and final column segment, with ``None`` for a bare name.
        """
        if "." in name:
            qualifier, _, column = name.rpartition(".")
            return qualifier, column
        return None, name

    def _resolveColumn(
        self,
        sources: SourceMap,
        default: SqlSource,
        name: str,
        *,
        native: bool = False,
    ) -> ColumnElement[Any]:
        """
        Resolve a column by source qualifier or default table.

        Look up qualified references in ``sources`` and unqualified names in
        ``default``.

        Parameters
        ----------
        sources : orionis.database.compiler.SourceMap
            Available tables or derived sources indexed by query identifier.
        default : typing.Any
            Source used for unqualified column names.
        name : str
            Bare column name or dot-qualified source reference.
        native : bool
            Keep the physical representation for projections or SQL expressions.

        Returns
        -------
        ``sqlalchemy.sql.elements.ColumnElement``
            Column exposed by the selected source's column collection.

        Raises
        ------
        orionis.database.QueryException
            If the source identifier or column name is unknown.
        """
        qualifier, column = self._splitQualifiedColumn(name)
        if qualifier is None:
            source = default
        else:
            source = sources.get(qualifier)
            if source is None:
                error_msg = f"Unknown table reference '{qualifier}' in '{name}'."
                raise QueryException(error_msg)
        try:
            field = source.c[column]
        except KeyError as exc:
            origin = qualifier or getattr(default, "name", "?")
            error_msg = f"Unknown column '{column}' on table '{origin}'."
            raise QueryException(error_msg) from exc
        if isinstance(field.type, MySQLZonedTimestamp) and not native:
            return field.type.asInstant(field).label(field.key)
        return field

    # ── Clause compilation ──────────────────────────────────────────────────

    def _whereExpression(
        self,
        sources: SourceMap,
        default: SqlSource,
        clauses: Sequence[WhereClause],
    ) -> ColumnElement[bool] | None:
        """
        Compile ordered WHERE or HAVING clauses into one predicate.

        Use each clause after the first to select its ``AND`` or ``OR`` connector.

        Parameters
        ----------
        sources : orionis.database.compiler.SourceMap
            Sources indexed by alias or logical table name.
        default : typing.Any
            Fallback source for unqualified column names.
        clauses : collections.abc.Sequence of orionis.orm.query.WhereClause
            Ordered conditions and their boolean connectors.

        Returns
        -------
        ``sqlalchemy.sql.elements.ColumnElement`` or ``TextClause`` or None
            Compiled predicate, or ``None`` when no clauses are supplied.

        Raises
        ------
        orionis.database.QueryException
            If a condition has unknown references or unsupported clause semantics.
        """
        if not clauses:
            return None
        if len(clauses) == 1:
            return self._clauseExpression(sources, default, clauses[0])
        return self._combineExpressions(
            self._clauseExpression,
            sources,
            default,
            clauses,
        )

    @staticmethod
    def _combineExpressions(
        compile_clause: Callable[..., ColumnElement[bool]],
        sources: SourceMap,
        default: SqlSource,
        clauses: Sequence[WhereClause] | Sequence[JoinCondition],
    ) -> ColumnElement[bool] | None:
        """
        Combine compiled clauses while preserving left-to-right grouping.

        Ignore the first clause's connector; later connectors join successive
        clauses.

        Parameters
        ----------
        compile_clause : collections.abc.Callable
            Callable receiving ``sources``, ``default``, and one condition.
        sources : orionis.database.compiler.SourceMap
            Source lookup supplied unchanged to each clause compiler.
        default : typing.Any
            Fallback source supplied to the clause compiler.
        clauses : Sequence[WhereClause] | Sequence[JoinCondition]
            Conditions to compile and combine in their declared order.

        Returns
        -------
        ``sqlalchemy.sql.elements.ColumnElement`` or ``TextClause`` or None
            Combined predicate, or ``None`` for an empty sequence.
        """
        iterator = iter(clauses)
        first = next(iterator, None)
        if first is None:
            return None
        expression = compile_clause(sources, default, first)
        if len(clauses) == 1:
            return expression

        pieces = [expression]
        previous_boolean = None
        for clause in iterator:
            boolean = clause.boolean
            if previous_boolean is not None and boolean != previous_boolean:
                combine = or_ if previous_boolean == "or" else and_
                pieces = [combine(*pieces)]
            pieces.append(compile_clause(sources, default, clause))
            previous_boolean = boolean
        combine = or_ if previous_boolean == "or" else and_
        return combine(*pieces)

    def _columnlessExpression(
        self,
        sources: SourceMap,
        default: SqlSource,
        clause: WhereClause,
    ) -> ColumnElement[bool] | None:
        """
        Compile nested groups, raw predicates, and EXISTS subqueries.

        Represent an empty nested group as a true predicate.

        Parameters
        ----------
        sources : orionis.database.compiler.SourceMap
            Sources available for column resolution and subquery correlation.
        default : typing.Any
            Fallback source for unqualified names inside nested conditions.
        clause : orionis.orm.query.WhereClause
            Condition whose type determines whether this helper can handle it.

        Returns
        -------
        ``sqlalchemy.sql.elements.ColumnElement`` or ``TextClause`` or None
            Predicate for a supported kind, or ``None`` for a column-based kind.
        """
        kind = clause.where_type
        if kind is WhereType.NESTED:
            nested = self._whereExpression(sources, default, clause.value or ())
            # An empty group must not change the truth of the query.
            return sqlalchemy.true() if nested is None else nested.self_group()
        if kind is WhereType.RAW:
            return self._rawElement(clause.value)
        if kind in (WhereType.EXISTS, WhereType.NOT_EXISTS):
            subquery = self._compileSelect(clause.value, sources).exists()
            return ~subquery if kind is WhereType.NOT_EXISTS else subquery
        return None

    def _clauseExpression(
        self,
        sources: SourceMap,
        default: SqlSource,
        clause: WhereClause,
    ) -> ColumnElement[bool]:
        """
        Dispatch a WHERE condition to its matching SQL predicate builder.

        Parameters
        ----------
        sources : orionis.database.compiler.SourceMap
            Sources indexed by alias or logical table name.
        default : typing.Any
            Fallback source for unqualified column names.
        clause : orionis.orm.query.WhereClause
            Condition type, column reference, operator, and comparison value.

        Returns
        -------
        ``sqlalchemy.sql.elements.ColumnElement`` or ``TextClause``
            Compiled condition, including nested, raw, and subquery predicates.

        Raises
        ------
        orionis.database.QueryException
            If the clause type, references, comparison operator, or range shape
            is invalid.
        """
        kind = clause.where_type
        if kind in COLUMNLESS_WHERE_TYPES:
            return self._columnlessExpression(sources, default, clause)

        # SQL expressions and subqueries supply their own temporal semantics.
        native = (
            kind
            not in (
                WhereType.BASIC,
                WhereType.IN,
                WhereType.NOT_IN,
                WhereType.BETWEEN,
                WhereType.NOT_BETWEEN,
            )
            or isinstance(clause.value, (SelectPlan, ClauseElement, RawExpression))
            or clause.operator.lower() in _PATTERN_OPERATORS
        )
        column = self._resolveColumn(sources, default, clause.column, native=native)

        if kind is WhereType.BASIC:
            return self._basicExpression(column, clause)
        if kind is WhereType.COLUMN:
            return self._columnComparison(sources, default, column, clause)
        if kind in (WhereType.BETWEEN, WhereType.NOT_BETWEEN):
            return self._betweenExpression(column, clause)

        handler = _SIMPLE_CLAUSES.get(kind)
        if handler is None:
            error_msg = f"Unsupported where clause type '{kind}'."
            raise QueryException(error_msg)
        value = self._clauseValue(sources, clause.value)
        if (
            kind in (WhereType.IN, WhereType.NOT_IN)
            and isinstance(column.type, sqlalchemy.String)
            and isinstance(value, Iterable)
            and not isinstance(value, (str, bytes, ClauseElement))
        ):
            value = [self._predicateValue(column, item) for item in value]
        return handler(column, value)

    @staticmethod
    def _predicateValue(column: ColumnElement[Any], value: Any) -> Any:
        """
        Match UUID predicates to textual storage without changing UUID columns.

        Parameters
        ----------
        column : ``sqlalchemy.sql.elements.ColumnElement``
            Resolved column, including its declared SQL type and any alias.
        value : typing.Any
            Predicate value to bind.

        Returns
        -------
        typing.Any
            Canonical UUID text for textual columns; the original value otherwise.
        """
        if isinstance(value, UUID) and isinstance(column.type, sqlalchemy.String):
            return str(value)
        return value

    def _clauseValue(self, sources: SourceMap, value: Any) -> Any:
        """
        Compile a SELECT value or return a non-query value unchanged.

        Parameters
        ----------
        sources : orionis.database.compiler.SourceMap
            Enclosing query sources available for subquery correlation.
        value : typing.Any
            Condition value, which may itself be a SELECT plan.

        Returns
        -------
        typing.Any
            Compiled SELECT for a plan value; the original object otherwise.

        Raises
        ------
        orionis.database.QueryException
            If a nested SELECT contains invalid clauses or unresolved references.
        """
        if isinstance(value, SelectPlan):
            return self._compileSelect(value, sources)
        return value

    def _betweenExpression(
        self,
        column: ColumnElement[Any],
        clause: WhereClause,
    ) -> ColumnElement[bool]:
        """
        Compile BETWEEN or NOT BETWEEN with exactly two bounds.

        Parameters
        ----------
        column : ``sqlalchemy.sql.elements.ColumnElement``
            Left-hand column expression tested against the range.
        clause : orionis.orm.query.WhereClause
            Range condition with lower and upper boundary values.

        Returns
        -------
        ``sqlalchemy.sql.elements.ColumnElement``
            Inclusive range predicate, negated for ``NOT BETWEEN``.

        Raises
        ------
        orionis.database.QueryException
            If the supplied value does not contain exactly two boundaries.
        """
        bounds = tuple(clause.value or ())
        if len(bounds) != _BETWEEN_BOUNDS:
            error_msg = "BETWEEN conditions require exactly two boundary values."
            raise QueryException(error_msg)
        expression = column.between(
            self._predicateValue(column, bounds[0]),
            self._predicateValue(column, bounds[1]),
        )
        if clause.where_type is WhereType.NOT_BETWEEN:
            return ~expression
        return expression

    def _columnComparison(
        self,
        sources: SourceMap,
        default: SqlSource,
        column: ColumnElement[Any],
        clause: WhereClause,
    ) -> ColumnElement[bool]:
        """
        Compare two resolved columns using the clause's operator.

        Parameters
        ----------
        sources : orionis.database.compiler.SourceMap
            Sources indexed by alias or logical table name.
        default : typing.Any
            Fallback source for the right-hand column reference.
        column : ``sqlalchemy.sql.elements.ColumnElement``
            Already-resolved left-hand column expression.
        clause : orionis.orm.query.WhereClause
            Comparison operator and right-hand column reference.

        Returns
        -------
        ``sqlalchemy.sql.elements.ColumnElement``
            Boolean comparison between the two column expressions.

        Raises
        ------
        orionis.database.QueryException
            If the right-hand column cannot be resolved or the operator is
            unsupported.
        """
        other = self._resolveColumn(sources, default, str(clause.value), native=True)
        comparator = _COMPARATORS.get(clause.operator.strip().lower())
        if comparator is None:
            error_msg = f"Unsupported comparison operator '{clause.operator}'."
            raise QueryException(error_msg)
        return self._compareColumns(comparator, column, other)

    @staticmethod
    def _compareColumns(
        comparator: Callable,
        left: ColumnElement,
        right: ColumnElement,
    ) -> ColumnElement:
        """
        Compare two zoned instants, or let SQL compare their native types.

        Parameters
        ----------
        comparator : ``Callable``
            SQL operator used to compare the two columns.
        left : ``ColumnElement``
            Column on the left side of the expression.
        right : ``ColumnElement``
            Column on the right side of the expression.

        Returns
        -------
        ``sqlalchemy.sql.elements.ColumnElement``
            Predicate suitable for a column comparison or a join.
        """
        if isinstance(left.type, MySQLZonedTimestamp) and isinstance(
            right.type,
            MySQLZonedTimestamp,
        ):
            return comparator(left.type.asInstant(left), right.type.asInstant(right))
        return comparator(left, right)

    def _basicExpression(
        self,
        column: ColumnElement[Any],
        clause: WhereClause,
    ) -> ColumnElement[bool]:
        """
        Compile a column-to-value comparison with backend-specific handling.

        Translate ``None`` equality into ``IS NULL`` or ``IS NOT NULL``.
        Use ``DBMS_LOB.COMPARE`` for Oracle text equality.

        Parameters
        ----------
        column : ``sqlalchemy.sql.elements.ColumnElement``
            Column expression, including its SQL type for backend handling.
        clause : orionis.orm.query.WhereClause
            Comparison operator and bound value, including ``None``.

        Returns
        -------
        ``sqlalchemy.sql.elements.ColumnElement``
            NULL check, text comparison, pattern predicate, or ordinary comparison.

        Raises
        ------
        orionis.database.QueryException
            If the comparison operator has no supported handler.
        """
        op = clause.operator.strip().lower()
        value = self._predicateValue(column, clause.value)

        # Promote NULL equality checks to IS NULL / IS NOT NULL semantics.
        if value is None and op in _EQUALITY_OPERATORS:
            return column.is_(None)
        if value is None and op in _INEQUALITY_OPERATORS:
            return column.is_not(None)

        if (
            self._driver == "oracle"
            and isinstance(column.type, sqlalchemy.Text)
            and op in _EQUALITY_OPERATORS | _INEQUALITY_OPERATORS
        ):
            # Oracle CLOB values cannot use ordinary SQL equality. Typed text
            # predicates also back the cache store's compare-and-swap update.
            comparison = func.dbms_lob.compare(
                column,
                sqlalchemy.literal(value, type_=column.type),
            )
            return comparison == 0 if op in _EQUALITY_OPERATORS else comparison != 0

        pattern_handler = _PATTERN_OPERATORS.get(op)
        if pattern_handler is not None:
            return pattern_handler(column, value)

        comparator = _COMPARATORS.get(op)
        if comparator is None:
            error_msg = f"Unsupported comparison operator '{clause.operator}'."
            raise QueryException(error_msg)
        return comparator(column, value)

    def _aggregateExpression(
        self,
        sources: SourceMap,
        default: SqlSource,
        aggregate: AggregateClause,
    ) -> ColumnElement[Any]:
        """
        Compile an aggregate function over a column or all rows.

        Parameters
        ----------
        sources : orionis.database.compiler.SourceMap
            Sources indexed by alias or logical table name.
        default : typing.Any
            Fallback source for an unqualified aggregate column.
        aggregate : orionis.orm.query.AggregateClause
            Aggregate function and column reference, or ``*`` for COUNT.

        Returns
        -------
        ``sqlalchemy.sql.elements.ColumnElement``
            COUNT expression or the requested function applied to a resolved column.

        Raises
        ------
        orionis.database.QueryException
            If a non-COUNT aggregate targets ``*`` or a column cannot be resolved.
        """
        if aggregate.function is AggregateFunction.COUNT:
            if aggregate.column == "*":
                return func.count()
            return func.count(
                self._resolveColumn(sources, default, aggregate.column),
            )

        if aggregate.column == "*":
            error_msg = f"Aggregate '{aggregate.function}' requires a column name."
            raise QueryException(error_msg)

        column = self._resolveColumn(sources, default, aggregate.column)
        builder = getattr(func, aggregate.function.value)
        return builder(column)
