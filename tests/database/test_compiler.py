# ruff: noqa: PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.database.compiler``."""

from __future__ import annotations
from datetime import date, datetime, time, timedelta
from unittest.mock import patch
from uuid import UUID
from sqlalchemy import create_engine, text
from sqlalchemy.dialects import registry as sqlalchemy_registry
from sqlalchemy.pool import NullPool
from orionis.database.compiler import SQLCompiler
from orionis.database.exceptions import QueryException
from orionis.orm.query.expressions import (
    AggregateClause,
    AggregateFunction,
    DeletePlan,
    InsertPlan,
    JoinCondition,
    JoinExpression,
    JoinType,
    KeyValues,
    OrderClause,
    SelectPlan,
    SortDirection,
    UnionClause,
    UpdatePlan,
    WhereClause,
    WhereType,
)
from orionis.orm.schema.constraints import (
    CompositeForeignKey,
    TableIndex,
    UniqueConstraint,
)
from orionis.orm.schema.table import TableDefinition, TableProjection
from orionis.orm.schema.types import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Enum,
    Float,
    Integer,
    NumericCommon,
    PickleType,
    SmallInteger,
    StrictBinary,
    StrictDecimal,
    StrictJson,
    StrictTimestamp,
    String,
    Text,
    Time,
    Uuid,
)
from orionis.test import TestCase
from orionis.support.facades.datetime import DateTime as ApplicationDateTime

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sqlalchemy.sql.elements import ClauseElement


def _make_table() -> TableDefinition:
    """Build a small table definition used across the compiler tests.

    Returns
    -------
    TableDefinition
        A users table with an auto-incrementing ID and a name column.
    """
    columns = {
        "id": Integer().primary().autoIncrement(),
        "name": String(),
        "active": Boolean(),
    }
    for key, column in columns.items():
        column.name = key
    return TableDefinition(name="users", columns=columns, primary_key="id")


class TestSQLCompiler(TestCase):
    """
    Verify SQL compilation for Orionis query plans.

    Inspect compiled statements and DDL across supported dialects.
    """

    def setUp(self) -> None:
        """Create a fresh compiler and table definition per test.

        Guarantees isolation of the internal table cache.

        Returns
        -------
        None
            No return value.
        """
        self._compiler = SQLCompiler()
        self._table = _make_table()

    def _sql(self, statement: ClauseElement) -> str:
        """Render a statement to normalized lowercase SQL.

        Parameters
        ----------
        statement : object
            Statement to compile for the SQL comparison.

        Returns
        -------
        str
            The compiled SQL statement in lowercase.
        """
        return str(statement.compile()).lower()

    # ── SELECT ────────────────────────────────────────────────────────────────

    def testBoundedUnionBranchesCompileAsDerivedTables(self) -> None:
        """
        Compile ordered and paginated union branches across SQL dialects.

        Returns
        -------
        None
            Verify the branch stays independent of the outer SELECT.
        """
        right = SelectPlan(
            table=self._table,
            columns=("id",),
            orders=[OrderClause("id", SortDirection.DESC)],
            limit_value=1,
            offset_value=1,
        )
        plan = SelectPlan(
            table=self._table,
            columns=("id",),
            unions=[UnionClause(right, all_rows=True)],
        )
        for driver, dialect in (
            ("sqlite", "sqlite"),
            ("mysql", "mysql"),
            ("pgsql", "postgresql"),
            ("sqlserver", "mssql"),
            ("oracle", "oracle"),
        ):
            with self.subTest(driver=driver):
                query = SQLCompiler(driver=driver).compileSelect(plan)
                sql = str(query.compile(dialect=sqlalchemy_registry.load(dialect)()))
                self.assertIn("UNION ALL SELECT", sql)
                self.assertIn("DESC", sql)

    def testKeyJoinsBindOneParameterPerSpelling(self) -> None:
        """
        Keep key values as parameters across the supported cache dialects.

        Returns
        -------
        None
            Check the column comparison, parameter count and reflection sources.
        """
        keys = ("a'quoted", "A'QUOTED")
        plan = SelectPlan(
            table=self._table,
            columns=("lookup.requested_key",),
            joins=[
                JoinExpression(
                    JoinType.INNER,
                    KeyValues(keys),
                    alias="lookup",
                    conditions=[
                        JoinCondition("users.name", second="lookup.requested_key"),
                    ],
                ),
            ],
        )
        for driver, dialect in (
            ("sqlite", "sqlite"),
            ("mysql", "mysql"),
            ("pgsql", "postgresql"),
            ("sqlserver", "mssql"),
            ("oracle", "oracle"),
        ):
            with self.subTest(driver=driver):
                compiler = SQLCompiler(driver=driver)
                self.assertEqual(compiler.reflectionSources(plan), ())
                query = compiler.compileSelect(plan)
                compiled = query.compile(dialect=sqlalchemy_registry.load(dialect)())
                self.assertIn("users.name = lookup.requested_key", str(compiled))
                self.assertNotIn(keys[0], str(compiled))
                self.assertCountEqual(compiled.params.values(), keys)

    def testBatchUpsertPreservesThePrimaryKey(self) -> None:
        """
        Update only supplied non-key fields when the primary key already exists.

        Returns
        -------
        None
            Check dialect-specific conflict targets and invalid shapes.
        """
        rows = [{"id": 1, "name": "first"}, {"id": 2, "name": "second"}]
        plan = InsertPlan(self._table, rows)
        for driver, dialect in (("sqlite", "sqlite"), ("pgsql", "postgresql")):
            with self.subTest(driver=driver):
                query = SQLCompiler(driver=driver).compileBatchUpsert(plan)
                compiled = query.compile(dialect=sqlalchemy_registry.load(dialect)())
                self.assertIn(
                    "ON CONFLICT (id) DO UPDATE SET name = excluded.name",
                    str(compiled),
                )
                self.assertNotIn("id = excluded.id", str(compiled))
                self.assertNotIn("active = excluded.active", str(compiled))
        with self.assertRaises(QueryException):
            SQLCompiler(driver="mysql").compileBatchUpsert(plan)
        compiler = SQLCompiler(driver="sqlite")
        for invalid in (
            [],
            [{"id": 1}],
            [{"name": "alone"}],
            [{"id": 1, "unknown": 2}],
            [*rows, {"id": 3}],
        ):
            with self.subTest(rows=invalid), self.assertRaises(QueryException):
                compiler.compileBatchUpsert(InsertPlan(self._table, invalid))

    def testCompileSelectAllColumns(self) -> None:
        """Compile a bare select into SELECT ... FROM table.

        Validates the default full projection.

        Returns
        -------
        None
            No return value.
        """
        sql = self._sql(self._compiler.compileSelect(SelectPlan(table=self._table)))
        self.assertIn("select", sql)
        self.assertIn("from users", sql)

    def testCompileSelectProjectsColumns(self) -> None:
        """Compile an explicit projection into a column list.

        Validates that only the requested columns are projected.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(table=self._table, columns=("name",))
        sql = self._sql(self._compiler.compileSelect(plan))
        self.assertIn("users.name", sql)
        self.assertNotIn("users.active", sql)

    def testCompileSelectWithWhereAndOrConnector(self) -> None:
        """Fold consecutive clauses honoring their boolean connectors.

        Validates AND/OR folding order in the where expression.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(table=self._table)
        plan.wheres.append(WhereClause(column="active", value=True))
        plan.wheres.append(
            WhereClause(column="name", value="john", boolean="or"),
        )
        sql = self._sql(self._compiler.compileSelect(plan))
        self.assertIn("where", sql)
        self.assertIn("or", sql)

    def testCompileSelectNullPromotion(self) -> None:
        """Promote equality with None to IS NULL.

        Validates the NULL comparison promotion rule.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(table=self._table)
        plan.wheres.append(WhereClause(column="name", value=None))
        sql = self._sql(self._compiler.compileSelect(plan))
        self.assertIn("is null", sql)

    def testCompileSelectInClause(self) -> None:
        """Compile IN conditions with bound value lists.

        Validates the IN clause expansion.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(table=self._table)
        plan.wheres.append(
            WhereClause(column="id", where_type=WhereType.IN, value=(1, 2)),
        )
        sql = self._sql(self._compiler.compileSelect(plan))
        self.assertIn("in", sql)

    def testCompileSelectBetweenRequiresTwoBounds(self) -> None:
        """Raise QueryException for malformed BETWEEN boundaries.

        Validates the boundary arity check.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(table=self._table)
        plan.wheres.append(
            WhereClause(column="id", where_type=WhereType.BETWEEN, value=(1,)),
        )
        with self.assertRaises(QueryException):
            self._compiler.compileSelect(plan)

    def testCompileSelectOrderLimitOffset(self) -> None:
        """Compile ordering and pagination into the statement.

        Validates ORDER BY, LIMIT, and OFFSET emission.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(table=self._table)
        plan.orders.append(
            OrderClause(column="name", direction=SortDirection.DESC),
        )
        plan.limit_value = 10
        plan.offset_value = 5
        sql = self._sql(self._compiler.compileSelect(plan))
        self.assertIn("order by", sql)
        self.assertIn("desc", sql)
        self.assertIn("limit", sql)
        self.assertIn("offset", sql)

    def testCompileSelectUnknownColumnRaises(self) -> None:
        """Raise QueryException for references to unknown columns.

        Validates the descriptive column resolution error.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(table=self._table)
        plan.wheres.append(WhereClause(column="ghost", value=1))
        with self.assertRaises(QueryException):
            self._compiler.compileSelect(plan)

    def testCompileSelectCountAggregate(self) -> None:
        """Compile COUNT(*) aggregates into the projection.

        Validates the aggregate projection replacement.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(
            table=self._table,
            aggregate=AggregateClause(function=AggregateFunction.COUNT),
        )
        sql = self._sql(self._compiler.compileSelect(plan))
        self.assertIn("count", sql)

    def testCompileSelectAggregateStarRequiresCount(self) -> None:
        """Reject non-count aggregates targeting the star column.

        Validates the aggregate column requirement.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(
            table=self._table,
            aggregate=AggregateClause(function=AggregateFunction.MAX),
        )
        with self.assertRaises(QueryException):
            self._compiler.compileSelect(plan)

    # ── INSERT / UPDATE / DELETE ─────────────────────────────────────────────

    def testCompileInsertSingleRow(self) -> None:
        """Compile a single-row insert statement.

        Validates the INSERT statement shape.

        Returns
        -------
        None
            No return value.
        """
        plan = InsertPlan(table=self._table, values=[{"name": "john"}])
        sql = self._sql(self._compiler.compileInsert(plan))
        self.assertIn("insert into users", sql)

    def testCompileInsertWithoutValuesRaises(self) -> None:
        """Raise QueryException for inserts without any row.

        Validates the empty insert guard.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(QueryException):
            self._compiler.compileInsert(InsertPlan(table=self._table))

    def testCompileUpdateWithWhere(self) -> None:
        """Compile an update restricted by conditions.

        Validates SET and WHERE emission.

        Returns
        -------
        None
            No return value.
        """
        plan = UpdatePlan(
            table=self._table,
            values={"name": "peter"},
            wheres=[WhereClause(column="id", value=1)],
        )
        sql = self._sql(self._compiler.compileUpdate(plan))
        self.assertIn("update users", sql)
        self.assertIn("where", sql)

    def testCompileUpdateWithoutValuesRaises(self) -> None:
        """Raise QueryException for updates without values.

        Validates the empty update guard.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(QueryException):
            self._compiler.compileUpdate(UpdatePlan(table=self._table))

    def testCompileDeleteWithWhere(self) -> None:
        """Compile a delete restricted by conditions.

        Validates DELETE and WHERE emission.

        Returns
        -------
        None
            No return value.
        """
        plan = DeletePlan(
            table=self._table,
            wheres=[WhereClause(column="id", value=1)],
        )
        sql = self._sql(self._compiler.compileDelete(plan))
        self.assertIn("delete from users", sql)
        self.assertIn("where", sql)

    # ── Prefix and DDL ────────────────────────────────────────────────────────

    def testPrefixIsAppliedToPhysicalTables(self) -> None:
        """Prepend the configured prefix to physical table names.

        Validates prefix application at compile time.

        Returns
        -------
        None
            No return value.
        """
        compiler = SQLCompiler(prefix="app_")
        sql = str(
            compiler.compileSelect(SelectPlan(table=self._table)).compile(),
        ).lower()
        self.assertIn("app_users", sql)

    def testNotLikeOperatorCompiles(self) -> None:
        """Compile the "not like" comparison operator.

        Validates the negated pattern comparison.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(table=self._table)
        plan.wheres.append(
            WhereClause(column="name", operator="not like", value="a%"),
        )
        sql = self._sql(self._compiler.compileSelect(plan))
        self.assertIn("not like", sql)

    def testIlikeOperatorCompiles(self) -> None:
        """Compile the "ilike" comparison operator.

        Validates the case-insensitive pattern comparison.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(table=self._table)
        plan.wheres.append(
            WhereClause(column="name", operator="ilike", value="a%"),
        )
        sql = self._sql(self._compiler.compileSelect(plan))
        self.assertIn("lower", sql)

    def testNotIlikeOperatorCompiles(self) -> None:
        """Compile the "not ilike" comparison operator.

        Validates the negated case-insensitive pattern comparison.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(table=self._table)
        plan.wheres.append(
            WhereClause(column="name", operator="not ilike", value="a%"),
        )
        sql = self._sql(self._compiler.compileSelect(plan))
        self.assertIn("not", sql)
        self.assertIn("lower", sql)

    def testTextMatcherWhereTypesCompileToLike(self) -> None:
        """Compile STARTS_WITH/ENDS_WITH/CONTAINS clauses into LIKE.

        Validates the literal pattern where-clause kinds. The bound
        pattern is concatenated with wildcards rather than inlined, so
        assertions check for the ``||`` concatenation markers.

        Returns
        -------
        None
            No return value.
        """
        cases = (
            (WhereType.STARTS_WITH, ("like", "|| '%'")),
            (WhereType.ENDS_WITH, ("like", "'%' ||")),
            (WhereType.CONTAINS, ("like", "'%' ||", "|| '%'")),
        )
        for where_type, expected_fragments in cases:
            plan = SelectPlan(table=self._table)
            plan.wheres.append(
                WhereClause(column="name", where_type=where_type, value="abc"),
            )
            sql = self._sql(self._compiler.compileSelect(plan))
            for fragment in expected_fragments:
                self.assertIn(fragment, sql)

    def testRegexpWhereTypeCompiles(self) -> None:
        """Compile REGEXP where clauses into an engine regexp match.

        Validates the regular-expression where-clause kind.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(table=self._table)
        plan.wheres.append(
            WhereClause(column="name", where_type=WhereType.REGEXP, value="^a"),
        )
        sql = self._sql(self._compiler.compileSelect(plan))
        self.assertIn("regexp", sql)

    def testDistinctAddsSelectDistinct(self) -> None:
        """Apply SELECT DISTINCT when the plan requests it.

        Validates the distinct flag compilation.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(table=self._table, distinct=True)
        sql = self._sql(self._compiler.compileSelect(plan))
        self.assertIn("distinct", sql)

    def testNotInClauseCompiles(self) -> None:
        """Compile NOT IN conditions with bound value lists.

        Validates the NOT IN clause expansion.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(table=self._table)
        plan.wheres.append(
            WhereClause(column="id", where_type=WhereType.NOT_IN, value=(1,)),
        )
        sql = self._sql(self._compiler.compileSelect(plan))
        self.assertIn("not in", sql)

    def testNullChecksCompileToIsExpressions(self) -> None:
        """Compile NULL and NOT NULL checks into IS expressions.

        Validates both nullability clause kinds.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(table=self._table)
        plan.wheres.append(
            WhereClause(column="name", where_type=WhereType.NULL),
        )
        sql = self._sql(self._compiler.compileSelect(plan))
        self.assertIn("is null", sql)

        plan_not = SelectPlan(table=self._table)
        plan_not.wheres.append(
            WhereClause(column="name", where_type=WhereType.NOT_NULL),
        )
        sql_not = self._sql(self._compiler.compileSelect(plan_not))
        self.assertIn("is not null", sql_not)

    def testInequalityWithNonePromotesToIsNotNull(self) -> None:
        """Promote inequality with None to IS NOT NULL.

        Validates the negative NULL promotion rule.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(table=self._table)
        plan.wheres.append(
            WhereClause(column="name", operator="!=", value=None),
        )
        sql = self._sql(self._compiler.compileSelect(plan))
        self.assertIn("is not null", sql)

    def testUnsupportedOperatorRaises(self) -> None:
        """Raise QueryException for unsupported comparison operators.

        Validates the operator guard at compile time.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(table=self._table)
        plan.wheres.append(
            WhereClause(column="name", operator="~", value="x"),
        )
        with self.assertRaises(QueryException):
            self._compiler.compileSelect(plan)

    def testGroupByAndHavingCompile(self) -> None:
        """Compile grouping columns and post-grouping conditions.

        Validates GROUP BY and HAVING emission.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(table=self._table)
        plan.groups.append("active")
        plan.havings.append(WhereClause(column="active", value=True))
        sql = self._sql(self._compiler.compileSelect(plan))
        self.assertIn("group by", sql)
        self.assertIn("having", sql)

    def testAggregateAppliesWhereConditions(self) -> None:
        """Apply filtering conditions to aggregate projections.

        Validates the aggregate + where combination.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(
            table=self._table,
            aggregate=AggregateClause(
                function=AggregateFunction.SUM,
                column="id",
            ),
        )
        plan.wheres.append(WhereClause(column="active", value=True))
        sql = self._sql(self._compiler.compileSelect(plan))
        self.assertIn("sum", sql)
        self.assertIn("where", sql)

    def testTemporalDefaultsBatchesAndPredicatesUseApplicationTime(self) -> None:
        """Apply one local clock policy to typed SQL and physical SQLite defaults.

        Returns
        -------
        None
            No return value.
        """
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        instant = datetime.fromisoformat("2026-11-24T02:30:00+00:00")
        columns = {
            "at": DateTime().default(instant),
            "day": Date().default(instant),
            "clock": Time().default(instant),
            "calculated": DateTime().nullable().default(lambda: instant),
            "database_default": DateTime().default(text("'2026-01-01 00:00:00'")),
        }
        table = TableDefinition(name="moments", columns=columns)
        with (
            patch.object(
                ApplicationDateTime,
                "getTimezone",
                return_value="America/Bogota",
            ),
            engine.begin() as connection,
        ):
            connection.execute(self._compiler.compileCreateTable(table))
            connection.exec_driver_sql("INSERT INTO moments DEFAULT VALUES")
            rows = [{"at": instant}, {"at": "2026-11-23T21:30:00"}]
            connection.execute(
                self._compiler.compileInsert(
                    InsertPlan(table=table, values=rows),
                    parameterized=True,
                ),
                rows,
            )
            physical = connection.exec_driver_sql(
                "SELECT at, day, clock, calculated FROM moments ORDER BY rowid",
            ).all()
            for at, day, clock, _ in physical:
                self.assertEqual(at, "2026-11-23 21:30:00.000000")
                self.assertEqual(day, "2026-11-23")
                self.assertEqual(clock, "21:30:00.000000")
            self.assertIsNone(physical[0].calculated)
            self.assertEqual(physical[1].calculated, physical[1].at)
            select = self._compiler.compileSelect(
                SelectPlan(
                    table=table,
                    wheres=[WhereClause(column="at", value=instant)],
                ),
            )
            matched = connection.execute(select).mappings().all()
            self.assertEqual(len(matched), 3)
            self.assertEqual(matched[0]["at"].isoformat(), "2026-11-23T21:30:00-05:00")
            self.assertEqual(matched[0]["day"], date(2026, 11, 23))
            self.assertEqual(matched[0]["clock"], time(21, 30))
            self.assertEqual(
                matched[0]["database_default"].isoformat(),
                "2026-01-01T00:00:00-05:00",
            )

    def testSqlServerRowversionAndMysqlTimeKeepTheirNativeMeaning(self) -> None:
        """Retain binary SQL Server rowversions and MySQL driver time conversion.

        Returns
        -------
        None
            No return value.
        """
        sqlserver = sqlalchemy_registry.load("mssql")()
        timestamp = self._compiler._sqlType(StrictTimestamp()).dialect_impl(sqlserver)
        rowversion = bytes.fromhex("0000000000000001")
        read = timestamp.result_processor(sqlserver, None)
        self.assertEqual(read(rowversion) if read else rowversion, rowversion)
        mysql = sqlalchemy_registry.load("mysql")()
        clock = self._compiler._sqlType(Time()).dialect_impl(mysql)
        self.assertEqual(
            clock.result_processor(mysql, None)(timedelta(hours=22, minutes=3)),
            time(22, 3),
        )

    def testPivotCompilationReusesOnlyEquivalentTypedProjections(self) -> None:
        """Reuse pivot SQL while distinguishing the concrete type, schema and prefix.

        Returns
        -------
        None
            Execute fresh projections against independent in-memory SQLite schemas.
        """
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        cache = {}
        prefixed = SQLCompiler(prefix="alt_", driver="sqlite")
        with engine.begin() as connection:
            connection.exec_driver_sql("ATTACH ':memory:' AS archive")
            connection.exec_driver_sql("CREATE TABLE pivot AS SELECT 2 AS member")
            connection.exec_driver_sql(
                "CREATE TABLE archive.pivot AS SELECT 3 AS member",
            )
            connection.exec_driver_sql("CREATE TABLE alt_pivot AS SELECT 4 AS member")
            connection.execution_options(compiled_cache=cache)
            cases = (
                (self._compiler, None, Integer(), 2, 1),
                (self._compiler, None, Integer(), 2, 1),
                (self._compiler, None, Boolean(), True, 2),
                (self._compiler, "archive", Integer(), 3, 3),
                (prefixed, None, Integer(), 4, 4),
            )
            for compiler, schema, kind, expected, entries in cases:
                plan = SelectPlan(
                    table=TableProjection("pivot", {"member": kind}, schema=schema),
                    alias="p",
                    columns=["p.member"],
                )
                value = connection.scalar(compiler.compileSelect(plan))
                self.assertEqual(value, expected)
                self.assertEqual(len(cache), entries)

    def testNameOnlyMetadataUsesTheExecutingCheckout(self) -> None:
        """Isolate temporary tables and retry previously absent catalog entries.

        Returns
        -------
        None
            Check reflection, reuse and invalidation on two physical connections.
        """
        compiler = SQLCompiler(driver="sqlite")
        engine = create_engine("sqlite://", poolclass=NullPool)
        self.addCleanup(engine.dispose)
        plan = SelectPlan(table=TableDefinition("events"), alias="e")
        sources = compiler.reflectionSources(plan)
        with engine.begin() as first, engine.begin() as second:
            before = compiler.forConnection(first, sources)
            self.assertIn("SELECT *", str(before.compileSelect(plan)))
            first.exec_driver_sql("CREATE TEMP TABLE events (moment DATETIME)")
            second.exec_driver_sql("CREATE TEMP TABLE events (moment TEXT)")
            first.exec_driver_sql("INSERT INTO events VALUES ('2026-01-02 12:00:00')")
            second.exec_driver_sql("INSERT INTO events VALUES ('calendar note')")
            current = compiler.forConnection(first, sources)
            self.assertIs(before, current)
            self.assertIsInstance(first.scalar(current.compileSelect(plan)), datetime)
            other = compiler.forConnection(second, sources)
            self.assertEqual(second.scalar(other.compileSelect(plan)), "calendar note")
            first.exec_driver_sql("ALTER TABLE events ADD COLUMN note TEXT")
            compiler.invalidateReflection()
            revised = compiler.forConnection(first, sources)
            self.assertEqual(
                list(first.execute(revised.compileSelect(plan)).keys()),
                ["moment", "note"],
            )

    def testKnownAdaptersAreRestrictedToCompatiblePhysicalColumns(self) -> None:
        """Reuse declared JSON and UUID adapters and leave native binary data intact.

        Returns
        -------
        None
            Verify named writes, declared writes, and type changes after raw DDL.
        """
        compiler = SQLCompiler(driver="sqlite")
        definition = TableDefinition(
            "types",
            {
                "data": StrictJson(),
                "key": Uuid(),
                "blob": PickleType().nullable(),
            },
        )
        plan = SelectPlan(table=TableDefinition("types"))
        sources = compiler.reflectionSources(plan)
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        key = UUID("aaaaaaaa-2222-4333-8444-123456789000")
        with engine.begin() as connection:
            connection.execute(compiler.compileCreateTable(definition))
            named = compiler.forConnection(connection, sources)
            connection.execute(
                named.compileInsert(
                    InsertPlan(
                        table=plan.table,
                        values=[{"data": {"n": 1}, "key": key, "blob": b"plain bytes"}],
                    ),
                ),
            )
            self.assertEqual(
                dict(connection.execute(named.compileSelect(plan)).mappings().one()),
                {"data": {"n": 1}, "key": key, "blob": b"plain bytes"},
            )
            connection.exec_driver_sql("DROP TABLE types")
            connection.exec_driver_sql("CREATE TABLE types (data TEXT, key TEXT)")
            connection.exec_driver_sql("INSERT INTO types VALUES ('plain', 'text')")
            compiler.invalidateReflection()
            fresh = compiler.forConnection(connection, sources)
            self.assertEqual(
                dict(connection.execute(fresh.compileSelect(plan)).mappings().one()),
                {"data": "plain", "key": "text"},
            )

    def testEveryColumnTypeCompilesInDdl(self) -> None:
        """Compile a table using every supported column type.

        Validates the complete logical-to-engine type registry.

        Returns
        -------
        None
            No return value.
        """
        columns = {
            "id": Integer().primary().autoIncrement(),
            "big": BigInteger(),
            "small": SmallInteger(),
            "name": String(50),
            "body": Text(),
            "flag": Boolean(),
            "ratio": Float(),
            "price": StrictDecimal(10, 2),
            "born": Date(),
            "at": Time(),
            "seen": DateTime(),
            "stamped": StrictTimestamp(),
            "payload": StrictJson(),
            "token": Uuid(),
            "blob": StrictBinary(),
            "state": Enum("draft", "published"),
        }
        for key, column in columns.items():
            column.name = key
        table = TableDefinition(name="samples", columns=columns, primary_key="id")

        ddl = str(SQLCompiler().compileCreateTable(table)).lower()
        for key in columns:
            self.assertIn(key, ddl)
        self.assertIn("varchar(50)", ddl)
        self.assertIn("decimal(10, 2)", ddl)

    def testMysqlTimestampsRetainMicroseconds(self) -> None:
        """
        Compile temporal MySQL columns with Python's full datetime precision.

        Returns
        -------
        None
            Verify six fractional digits in generated MySQL temporal columns.
        """
        columns = {
            "created": DateTime(),
            "updated": StrictTimestamp(timezone=True),
            "opened": Time(),
        }
        table = TableDefinition(name="temporal", columns=columns)
        ddl = self._compiler.compileCreateTable(table).compile(
            dialect=sqlalchemy_registry.load("mysql")(),
        )
        self.assertIn("DATETIME(6)", str(ddl))
        self.assertIn("TIMESTAMP(6)", str(ddl))
        self.assertIn("opened TIME(6)", str(ddl))

    def testMysqlZonedTimestampsDistinguishRepeatedLocalTimes(self) -> None:
        """Keep local offsets on writes and compare known instants by epoch.

        Returns
        -------
        None
            No return value.
        """
        compiler = SQLCompiler(driver="mysql")
        mysql = sqlalchemy_registry.load("mysql")()
        mysql.server_version_info = (8, 0, 30)
        columns = {
            "start_at": StrictTimestamp(timezone=True),
            "end_at": StrictTimestamp(timezone=True),
            "wall": DateTime(),
        }
        table = TableDefinition(name="moments", columns=columns)
        plan = SelectPlan(table=table, columns=("start_at",))
        plan.wheres.extend(
            [
                WhereClause(column="start_at", value="2024-11-03T01:30:00-05:00"),
                WhereClause(
                    column="start_at",
                    where_type=WhereType.COLUMN,
                    value="end_at",
                ),
                WhereClause(column="wall", where_type=WhereType.COLUMN, value="end_at"),
            ],
        )
        with patch.object(
            ApplicationDateTime,
            "getTimezone",
            return_value="America/New_York",
        ):
            stem = compiler._sqlType(columns["start_at"]).dialect_impl(mysql)
            bind = stem.bind_processor(mysql)
            for offset in ("-04:00", "-05:00"):
                value = "2024-11-03 01:30:00.123456" + offset
                self.assertEqual(bind(value), value)
            sql = str(
                compiler.compileSelect(plan).compile(
                    dialect=mysql,
                    compile_kwargs={"literal_binds": True},
                ),
            ).lower()
            self.assertIn("unix_timestamp(moments.start_at) = 1730615400", sql)
            self.assertIn(
                "unix_timestamp(moments.start_at) = unix_timestamp(moments.end_at)",
                sql,
            )
            self.assertIn("moments.wall = moments.end_at", sql)
            mysql.server_version_info = (5, 7, 0)
            self.assertEqual(bind(value), "2024-11-03 01:30:00.123456")

    def testOracleZonedTimestampReadsInTheApplicationTimezone(self) -> None:
        """Preserve offset instants, application-local input and SQL NULL.

        Check both SQLAlchemy processors without requiring an Oracle connection.

        Returns
        -------
        None
            No return value.
        """
        dialect = sqlalchemy_registry.load("oracle")()
        timestamp = self._compiler._sqlType(StrictTimestamp(timezone=True))
        oracle_type = timestamp.dialect_impl(dialect)
        bind = oracle_type.bind_processor(dialect)
        read = oracle_type.result_processor(dialect, None)
        offset_value = datetime.fromisoformat("2025-02-02T07:04:05.123456-03:30")
        utc = datetime.fromisoformat("2025-02-02T10:34:05.123456+00:00")
        native = utc.replace(tzinfo=None)
        self.assertEqual(bind(offset_value), native)
        with patch.object(
            ApplicationDateTime,
            "getTimezone",
            return_value="Asia/Tokyo",
        ):
            tokyo_wall = utc.replace(hour=19, tzinfo=None)
            self.assertEqual(bind(tokyo_wall), native)
            self.assertEqual(
                read(native).isoformat(),
                "2025-02-02T19:34:05.123456+09:00",
            )
        with patch.object(
            ApplicationDateTime,
            "getTimezone",
            return_value="America/New_York",
        ):
            for source in ("2024-11-03T01:30:00-04:00", "2024-11-03T01:30:00-05:00"):
                self.assertEqual(read(bind(source)).isoformat(), source)
        self.assertIsNone(bind(None))
        self.assertIsNone(read(None))

    def testOracleZonedTimestampCompilesWritesFiltersAndProjections(self) -> None:
        """Compile UTC conversion for timestamps in writes, filters and projections.

        Check expanded IN literals and extraction around nested unions.

        Returns
        -------
        None
            No return value.
        """
        dialect = sqlalchemy_registry.load("oracle")()
        table = TableDefinition(
            name="moments",
            columns={"seen": StrictTimestamp(timezone=True)},
        )
        value = datetime.fromisoformat("2025-02-02T07:04:05.123456-03:30")
        insert = self._compiler.compileInsert(
            InsertPlan(table=table, values=[{"seen": value}]),
        )
        sql = str(insert.compile(dialect=dialect)).lower()
        self.assertIn("from_tz(cast(:seen as timestamp), '+00:00')", sql)
        self.assertIn("at time zone sessiontimezone", sql)
        self.assertIn("to_timestamp_tz(to_char(", sql)
        plan = SelectPlan(table=table, columns=("seen",))
        plan.wheres.append(
            WhereClause(column="seen", where_type=WhereType.IN, value=(value, value)),
        )
        statement = self._compiler.compileSelect(plan)
        literal = str(
            statement.compile(
                dialect=dialect,
                compile_kwargs={"literal_binds": True},
            ),
        ).lower()
        self.assertEqual(literal.count("2025-02-02 10:34:05.123456"), 2)
        self.assertEqual(literal.count("'+00:00'"), 2)
        compound = statement.union_all(statement).subquery()
        sql = str(compound.select().compile(dialect=dialect)).lower()
        self.assertEqual(sql.count("sys_extract_utc("), 1)
        self.assertIn("union all", sql)

    def testOracleTimestampRangeBindsBothFoldInstants(self) -> None:
        """Compare both bounds as absolute instants across a repeated local hour.

        Returns
        -------
        None
            No return value.
        """
        dialect = sqlalchemy_registry.load("oracle.oracledb")()
        table = TableDefinition(
            name="moments",
            columns={"seen": StrictTimestamp(timezone=True)},
        )
        first = datetime.fromisoformat("2024-11-03T01:30:00.123456-04:00")
        second = datetime.fromisoformat("2024-11-03T01:30:00.123456-05:00")
        for kind in (WhereType.BETWEEN, WhereType.NOT_BETWEEN):
            with self.subTest(kind=kind):
                plan = SelectPlan(table=table, columns=("seen",))
                plan.wheres.append(
                    WhereClause(column="seen", where_type=kind, value=(first, second)),
                )
                sql = str(
                    self._compiler.compileSelect(plan).compile(
                        dialect=dialect,
                        compile_kwargs={"literal_binds": True},
                    ),
                ).lower()
                self.assertEqual(sql.count("at time zone sessiontimezone"), 2)
                self.assertIn("2024-11-03 05:30:00.123456", sql)
                self.assertIn("2024-11-03 06:30:00.123456", sql)

    def testOracleZonedTimestampPreservesTemporalColumnTypes(self) -> None:
        """Keep Oracle DATE, plain TIMESTAMP and other dialects' DDL compatible.

        Check the physical storage types emitted for the same column definitions.

        Returns
        -------
        None
            No return value.
        """
        columns = {
            "seen": StrictTimestamp(timezone=True),
            "wall": StrictTimestamp(),
            "legacy": DateTime(timezone=True),
        }
        ddl = self._compiler.compileCreateTable(
            TableDefinition(name="moments", columns=columns),
        )
        for dialect_name, fragments in (
            (
                "oracle",
                (
                    "seen TIMESTAMP WITH TIME ZONE",
                    "wall TIMESTAMP NOT NULL",
                    "legacy DATE",
                ),
            ),
            (
                "postgresql",
                (
                    "seen TIMESTAMP WITH TIME ZONE",
                    "wall TIMESTAMP WITHOUT TIME ZONE",
                ),
            ),
            ("mysql", ("seen TIMESTAMP(6)", "wall TIMESTAMP(6)", "legacy DATETIME(6)")),
            ("sqlite", ("seen TIMESTAMP", "wall TIMESTAMP", "legacy DATETIME")),
        ):
            with self.subTest(dialect=dialect_name):
                sql = str(ddl.compile(dialect=sqlalchemy_registry.load(dialect_name)()))
                for fragment in fragments:
                    self.assertIn(fragment, sql)

    def testForeignKeyAppearsInDdlWithPrefix(self) -> None:
        """Emit prefixed foreign key references in the DDL.

        Validates foreign key propagation and prefixing.

        Returns
        -------
        None
            No return value.
        """
        columns = {
            "id": Integer().primary(),
            "company_id": Integer().foreign("companies.id"),
        }
        for key, column in columns.items():
            column.name = key
        table = TableDefinition(name="staff", columns=columns, primary_key="id")

        ddl = str(SQLCompiler(prefix="app_").compileCreateTable(table)).lower()
        self.assertIn("foreign key", ddl)
        self.assertIn("app_companies", ddl)

    def testDefaultValueIsAppliedOnInsertCompilation(self) -> None:
        """Keep column defaults available in the engine metadata.

        Validates that declared defaults reach the engine column so
        the execution context applies them on insert.

        Returns
        -------
        None
            No return value.
        """
        columns = {
            "id": Integer().primary().autoIncrement(),
            "status": String().default("draft"),
        }
        for key, column in columns.items():
            column.name = key
        table = TableDefinition(name="drafts", columns=columns, primary_key="id")

        compiler = SQLCompiler()
        engine_table = compiler._sqlTable(table)
        self.assertEqual(engine_table.c["status"].default.arg, "draft")

    def testRawDefaultIsOnlyEvaluatedByTheDatabase(self) -> None:
        """Render native SQL in CREATE TABLE without injecting it into INSERT.

        Returns
        -------
        None
            Check the native timestamp and both default replacement orders.
        """
        for driver, dialect_name, expression in (
            ("sqlite", "sqlite", "CURRENT_TIMESTAMP"),
            ("pgsql", "postgresql", "CURRENT_TIMESTAMP"),
            ("mysql", "mysql", "CURRENT_TIMESTAMP(6)"),
            ("sqlserver", "mssql", "GETDATE()"),
            ("oracle", "oracle", "SYSDATE"),
        ):
            with self.subTest(driver=driver):
                timestamp = DateTime().default(ApplicationDateTime.now)
                table = TableDefinition(
                    name="events",
                    columns={
                        "created_at": timestamp.defaultRaw(expression),
                        "status": String().defaultRaw(expression).default("draft"),
                    },
                )
                compiler = SQLCompiler(driver=driver)
                dialect = sqlalchemy_registry.load(dialect_name)()
                ddl = str(compiler.compileCreateTable(table).compile(dialect=dialect))
                self.assertEqual(ddl.count(f"DEFAULT {expression}"), 1)
                self.assertIn("DEFAULT 'draft'", ddl)
                insert = compiler.compileInsert(InsertPlan(table=table, values=[{}]))
                sql = str(insert.compile(dialect=dialect))
                self.assertNotIn("created_at", sql)
                self.assertIn("status", sql)

    def testCompileCreateTableEmitsColumns(self) -> None:
        """Compile the table definition into a CREATE TABLE statement.

        Validates the DDL generation used by the schema helpers.

        Returns
        -------
        None
            No return value.
        """
        ddl = str(self._compiler.compileCreateTable(self._table)).lower()
        self.assertIn("create table", ddl)
        self.assertIn("id", ddl)
        self.assertIn("name", ddl)

    def testCompileDropTableTargetsName(self) -> None:
        """Compile a DROP TABLE statement for a logical name.

        Validates the drop DDL generation.

        Returns
        -------
        None
            No return value.
        """
        ddl = str(self._compiler.compileDropTable("users")).lower()
        self.assertIn("drop table", ddl)
        self.assertIn("users", ddl)

    # ── Error scenarios and less common table metadata ───────────────────────

    def testNoSqlTypeRegisteredRaises(self) -> None:
        """Raise QueryException for column types without a registered builder.

        Validates the guard for mixin-only types such as NumericCommon,
        which exist only to be inherited from and have no SQL type of
        their own.

        Returns
        -------
        None
            No return value.
        """
        column = NumericCommon()
        column.name = "value"
        table = TableDefinition(
            name="mixins",
            columns={"value": column},
            primary_key="value",
        )
        with self.assertRaises(QueryException):
            SQLCompiler().compileCreateTable(table)

    def testDistinctCountPreservesProjectedRows(self) -> None:
        """Count the rows of the distinct projection.

        Validates that COUNT wraps the distinct query rather than discarding
        its projection and counting duplicate input rows.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(
            table=self._table,
            distinct=True,
            aggregate=AggregateClause(function=AggregateFunction.COUNT),
        )
        sql = self._sql(self._compiler.compileSelect(plan))
        self.assertIn("select count(*)", sql)
        self.assertIn("select distinct users.id", sql)

    def testCompositePrimaryKeyRendersInDdl(self) -> None:
        """Render a multi-column primary key constraint.

        Validates that composite_primary_key takes precedence over the
        single-column primary_key field for DDL purposes.

        Returns
        -------
        None
            No return value.
        """
        columns = {"tenant_id": Integer(), "user_id": Integer()}
        for key, column in columns.items():
            column.name = key
        table = TableDefinition(
            name="memberships",
            columns=columns,
            composite_primary_key=("tenant_id", "user_id"),
        )
        ddl = str(SQLCompiler().compileCreateTable(table)).lower()
        self.assertIn("primary key", ddl)
        self.assertIn("tenant_id", ddl)
        self.assertIn("user_id", ddl)

    def testUniqueConstraintRendersInDdl(self) -> None:
        """Render a composite UNIQUE constraint spanning multiple columns.

        Validates unique_constraints propagation to the table DDL.

        Returns
        -------
        None
            No return value.
        """
        columns = {
            "id": Integer().primary().autoIncrement(),
            "tenant_id": Integer(),
            "slug": String(),
        }
        for key, column in columns.items():
            column.name = key
        table = TableDefinition(
            name="pages",
            columns=columns,
            primary_key="id",
            unique_constraints=(
                UniqueConstraint(
                    columns=("tenant_id", "slug"),
                    name="uq_pages_slug",
                ),
            ),
        )
        ddl = str(SQLCompiler().compileCreateTable(table)).lower()
        self.assertIn("unique", ddl)
        self.assertIn("uq_pages_slug", ddl)

    def testCompositeForeignKeyRendersInDdl(self) -> None:
        """Render a multi-column foreign key constraint.

        Validates foreign_keys propagation to the table DDL, including
        prefix application on the referenced table.

        Returns
        -------
        None
            No return value.
        """
        columns = {"order_id": Integer(), "product_id": Integer()}
        for key, column in columns.items():
            column.name = key
        table = TableDefinition(
            name="order_items",
            columns=columns,
            foreign_keys=(
                CompositeForeignKey(
                    columns=("order_id", "product_id"),
                    ref_table="order_products",
                    ref_columns=("order_id", "product_id"),
                    name="fk_order_items",
                ),
            ),
        )
        ddl = str(SQLCompiler(prefix="app_").compileCreateTable(table)).lower()
        self.assertIn("foreign key", ddl)
        self.assertIn("app_order_products", ddl)

    def testAutoIncrementBigIntegerKeyBecomesIntegerOnSqlite(self) -> None:
        """Render a BIGINT identity column as INTEGER on SQLite.

        Validates the dialect variant applied to auto-incrementing
        primary keys: SQLite only aliases a single-column primary key to
        ROWID when the declared type is literally INTEGER, so a BIGINT
        key would never auto-increment there.

        Returns
        -------
        None
            No return value.
        """
        columns = {"id": BigInteger().primary().autoIncrement()}
        columns["id"].name = "id"
        table = TableDefinition(
            name="probes",
            columns=columns,
            primary_key="id",
        )

        engine_table = SQLCompiler()._sqlTable(table)
        rendered = engine_table.c.id.type.compile(
            dialect=sqlalchemy_registry.load("sqlite")(),
        )

        self.assertEqual(rendered.upper(), "INTEGER")

    def testAutoIncrementBigIntegerKeyStaysBigIntElsewhere(self) -> None:
        """Keep a BIGINT identity column wide on every other backend.

        Validates that the SQLite variant never narrows the key on the
        server engines, where a 64-bit identity is the whole point.

        Returns
        -------
        None
            No return value.
        """
        columns = {"id": BigInteger().primary().autoIncrement()}
        columns["id"].name = "id"
        table = TableDefinition(
            name="probes",
            columns=columns,
            primary_key="id",
        )

        engine_table = SQLCompiler()._sqlTable(table)
        for dialect_name in ("postgresql", "mysql"):
            rendered = engine_table.c.id.type.compile(
                dialect=sqlalchemy_registry.load(dialect_name)(),
            )
            self.assertIn("BIGINT", rendered.upper(), dialect_name)

    def testPlainBigIntegerColumnsKeepTheirTypeOnSqlite(self) -> None:
        """Leave non identity BIGINT columns untouched.

        Validates that the variant only applies to auto-incrementing
        primary keys, so foreign keys pointing at them stay BIGINT.

        Returns
        -------
        None
            No return value.
        """
        columns = {"owner_id": BigInteger()}
        columns["owner_id"].name = "owner_id"
        table = TableDefinition(name="probes", columns=columns)

        engine_table = SQLCompiler()._sqlTable(table)
        rendered = engine_table.c.owner_id.type.compile(
            dialect=sqlalchemy_registry.load("sqlite")(),
        )

        self.assertEqual(rendered.upper(), "BIGINT")

    def testTableIndexIsRegisteredOnEngineTable(self) -> None:
        """Register a composite index on the engine table metadata.

        Validates that indexes reach the engine Table object, since
        CREATE TABLE DDL alone does not render index statements.

        Returns
        -------
        None
            No return value.
        """
        columns = {
            "id": Integer().primary().autoIncrement(),
            "first_name": String(),
            "last_name": String(),
        }
        for key, column in columns.items():
            column.name = key
        table = TableDefinition(
            name="people",
            columns=columns,
            primary_key="id",
            indexes=(TableIndex(columns=("first_name", "last_name"), name="ix_name"),),
        )
        engine_table = SQLCompiler()._sqlTable(table)
        index_names = {index.name for index in engine_table.indexes}
        self.assertIn("ix_name", index_names)

    def testTableSchemaAndCommentPropagateToEngineTable(self) -> None:
        """Propagate the schema and comment fields to the engine table.

        Validates metadata that does not affect column rendering but is
        still consumed from the table definition.

        Returns
        -------
        None
            No return value.
        """
        columns = {"id": Integer().primary().autoIncrement()}
        for key, column in columns.items():
            column.name = key
        table = TableDefinition(
            name="audit",
            columns=columns,
            primary_key="id",
            schema="reporting",
            comment="Audit trail table.",
        )
        engine_table = SQLCompiler()._sqlTable(table)
        self.assertEqual(engine_table.schema, "reporting")
        self.assertEqual(engine_table.comment, "Audit trail table.")


def _make_posts_table() -> TableDefinition:
    """Build a small "posts" table definition referencing "users".

    Returns
    -------
    TableDefinition
        A posts table with a foreign key referencing the users table.
    """
    columns = {
        "id": Integer().primary().autoIncrement(),
        "user_id": Integer(),
        "title": String(),
    }
    for key, column in columns.items():
        column.name = key
    return TableDefinition(name="posts", columns=columns, primary_key="id")


class TestSQLCompilerJoins(TestCase):
    """Compile SELECT plans spanning multiple table sources."""

    def setUp(self) -> None:
        """Create a fresh compiler and both table definitions per test.

        Returns
        -------
        None
            No return value.
        """
        self._compiler = SQLCompiler()
        self._users = _make_table()
        self._posts = _make_posts_table()

    def _sql(self, statement: ClauseElement) -> str:
        """Render a statement to normalized lowercase SQL.

        Parameters
        ----------
        statement : object
            Statement to compile for the SQL comparison.

        Returns
        -------
        str
            The compiled SQL statement in lowercase.
        """
        return str(statement.compile()).lower()

    def testInnerJoinCompilesWithQualifiedCondition(self) -> None:
        """Compile an INNER JOIN using a column-to-column ON condition.

        Validates that qualified references ("users.id"/"posts.user_id")
        resolve against their own table instead of the main one.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(
            table=self._users,
            joins=[
                JoinExpression(
                    join_type=JoinType.INNER,
                    table=self._posts,
                    conditions=[
                        JoinCondition(first="users.id", second="posts.user_id"),
                    ],
                ),
            ],
        )
        sql = self._sql(self._compiler.compileSelect(plan))
        self.assertIn("join posts", sql)
        self.assertIn("users.id = posts.user_id", sql)

    def testLeftJoinCompilesAsOuterJoin(self) -> None:
        """Compile a LEFT JOIN as a SQL LEFT OUTER JOIN.

        Validates the outer join flag reaches the rendered statement.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(
            table=self._users,
            joins=[
                JoinExpression(
                    join_type=JoinType.LEFT,
                    table=self._posts,
                    conditions=[
                        JoinCondition(first="users.id", second="posts.user_id"),
                    ],
                ),
            ],
        )
        sql = self._sql(self._compiler.compileSelect(plan))
        self.assertIn("left outer join posts", sql)

    def testCrossJoinCompilesWithoutConditions(self) -> None:
        """Compile a CROSS JOIN without requiring any ON condition.

        Validates the cross join escape hatch in the join compiler.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(
            table=self._users,
            joins=[JoinExpression(join_type=JoinType.CROSS, table=self._posts)],
        )
        sql = self._sql(self._compiler.compileSelect(plan))
        self.assertIn("join posts", sql)

    def testJoinRespectsAliasesOnBothSides(self) -> None:
        """Resolve qualified columns through table and join aliases.

        Validates that ``TableReference``-style aliasing threads through
        the source map used for column resolution.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(
            table=self._users,
            alias="u",
            joins=[
                JoinExpression(
                    join_type=JoinType.INNER,
                    table=self._posts,
                    alias="p",
                    conditions=[JoinCondition(first="u.id", second="p.user_id")],
                ),
            ],
        )
        sql = self._sql(self._compiler.compileSelect(plan))
        self.assertIn("as u", sql)
        self.assertIn("as p", sql)
        self.assertIn("u.id = p.user_id", sql)

    def testJoinWithoutConditionsRaises(self) -> None:
        """Raise QueryException when a non-cross join declares no ON clause.

        Validates the guard preventing an accidental Cartesian product.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(
            table=self._users,
            joins=[JoinExpression(join_type=JoinType.INNER, table=self._posts)],
        )
        with self.assertRaises(QueryException):
            self._compiler.compileSelect(plan)

    def testJoinWithUnknownTableReferenceRaises(self) -> None:
        """Raise QueryException when an ON condition references an unknown table.

        Validates that column resolution stays scoped to known sources.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(
            table=self._users,
            joins=[
                JoinExpression(
                    join_type=JoinType.INNER,
                    table=self._posts,
                    conditions=[
                        JoinCondition(first="users.id", second="comments.post_id"),
                    ],
                ),
            ],
        )
        with self.assertRaises(QueryException):
            self._compiler.compileSelect(plan)

    def testRightJoinCompilesAsSwappedOuterJoin(self) -> None:
        """Compile a RIGHT JOIN through an equivalent swapped LEFT JOIN.

        Validates that the toolkit's missing RIGHT JOIN construct is
        emulated without changing the produced result set.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(
            table=self._users,
            joins=[
                JoinExpression(
                    join_type=JoinType.RIGHT,
                    table=self._posts,
                    conditions=[
                        JoinCondition(first="users.id", second="posts.user_id"),
                    ],
                ),
            ],
        )
        sql = str(self._compiler.compileSelect(plan))
        self.assertIn("LEFT OUTER JOIN", sql)
        self.assertIn("posts", sql)
        self.assertIn("users", sql)

    def testFullJoinCompilesAsFullOuterJoin(self) -> None:
        """Compile a FULL JOIN into a full outer join statement.

        Validates the direct mapping onto the toolkit's ``full`` flag.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(
            table=self._users,
            joins=[
                JoinExpression(
                    join_type=JoinType.FULL,
                    table=self._posts,
                    conditions=[
                        JoinCondition(first="users.id", second="posts.user_id"),
                    ],
                ),
            ],
        )
        sql = str(self._compiler.compileSelect(plan))
        self.assertIn("FULL OUTER JOIN", sql)

    def testWhereClauseCanQualifyColumnAcrossJoinedTables(self) -> None:
        """Filter by a qualified column belonging to a joined table.

        Validates that ``WhereClause`` benefits from the same qualified
        resolution used by ON conditions, without any special-casing.

        Returns
        -------
        None
            No return value.
        """
        plan = SelectPlan(
            table=self._users,
            joins=[
                JoinExpression(
                    join_type=JoinType.INNER,
                    table=self._posts,
                    conditions=[
                        JoinCondition(first="users.id", second="posts.user_id"),
                    ],
                ),
            ],
        )
        plan.wheres.append(WhereClause(column="posts.title", value="Hello"))
        sql = self._sql(self._compiler.compileSelect(plan))
        self.assertIn("where posts.title", sql)
