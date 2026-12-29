# ruff: noqa: FBT003, PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Keep established public and external protocol names and signatures.
"""Exercise ``orionis.orm.query.raw_builder``."""

from __future__ import annotations
from datetime import UTC, datetime
from unittest.mock import patch
from orionis.database.connection_manager import ConnectionManager
from orionis.database.exceptions import QueryException
from orionis.orm.exceptions import InvalidQueryException
from orionis.orm.query_builder import QueryBuilder
from orionis.orm.resolver import ConnectionResolver
from orionis.orm.schema.table import TableDefinition
from orionis.orm.schema.types import Boolean, Integer, String
from orionis.support.facades.db import DB
from orionis.support.facades.datetime import DateTime
from orionis.test import TestCase


class _StubApp:
    """Provide a minimal application stub exposing the database configuration."""

    __slots__ = ()

    def config(self, _key: str) -> dict:
        """Run the config helper.

        Parameters
        ----------
        _key : str
            Unused configuration section requested by the manager.

        Returns
        -------
        dict
            An in-memory SQLite configuration without a table prefix.
        """
        return {
            "default": "sqlite",
            "connections": {
                "sqlite": {
                    "driver": "sqlite",
                    "database": ":memory:",
                    "prefix": "",
                },
            },
        }


def _users_table() -> TableDefinition:
    """Build the physical "users" table used by every test.

    Returns
    -------
    TableDefinition
        The users table definition shared by the raw query tests.
    """
    columns = {
        "id": Integer().primary().autoIncrement(),
        "name": String(),
        "active": Boolean(),
    }
    for key, column in columns.items():
        column.name = key
    return TableDefinition(name="users", columns=columns, primary_key="id")


def _posts_table() -> TableDefinition:
    """Build the physical "posts" table used by the join test.

    Returns
    -------
    TableDefinition
        The posts table definition used to join posts to users.
    """
    columns = {
        "id": Integer().primary().autoIncrement(),
        "user_id": Integer(),
        "title": String(),
    }
    for key, column in columns.items():
        column.name = key
    return TableDefinition(name="posts", columns=columns, primary_key="id")


class TestRawQueryBuilder(TestCase):
    """Test ``DB.table()`` against a real sqlite connection.

    ``RawQueryBuilder`` never sees the schema created here: it only knows
    the table name, exercising the compiler's schemaless column support.
    """

    async def asyncSetUp(self) -> None:
        """Wire an isolated in-memory manager and create both tables.

        Returns
        -------
        None
            No return value.
        """
        previous_manager = ConnectionResolver._manager
        self.addCleanup(ConnectionResolver.setManager, previous_manager)
        self.addCleanup(setattr, DB, "_pinned_instance", DB._pinned_instance)
        self._manager = ConnectionManager(_StubApp())
        self.addAsyncCleanup(self._manager.disconnect)
        ConnectionResolver.setManager(self._manager)
        DB._pinned_instance = QueryBuilder(self._manager)
        connection = self._manager.connection()
        await connection.createTable(_users_table())
        await connection.createTable(_posts_table())

    async def testBoundedUnionBranchesKeepLocalOrderingAndBounds(self) -> None:
        """
        Execute both union operators with a separately bounded right branch.

        Returns
        -------
        None
            Verify page counts and row identities across all read terminals.
        """
        await DB.table("users").insert([{"name": n, "active": True} for n in "AAAAB"])
        for operator in ("union", "unionAll"):
            with self.subTest(operator=operator):
                left = DB.table("users").select("id").where("id", 1)
                right = DB.table("users").select("id").orderBy("id", "desc").limit(1)
                query = getattr(left, operator)(right).orderBy("id")
                self.assertEqual(list(await query.get()), [{"id": 1}, {"id": 5}])
                self.assertEqual(await query.first(), {"id": 1})
                self.assertTrue(await query.exists())
                self.assertEqual(await query.count(), 2)
                page = await query.paginate(page=2, per_page=1)
                self.assertEqual(page.total, 2)
                self.assertEqual(list(page.items), [{"id": 5}])

    async def testOrderedLimitedOffsetAndNestedBranches(self) -> None:
        """
        Preserve independent branch scopes and mixed union semantics.

        Returns
        -------
        None
            Verify individual clauses, aliases, duplicates and nested bounds.
        """
        await DB.table("users").insert([{"name": n, "active": True} for n in "ABC"])
        ids = DB.table("users").select("id")
        for branch, expected in (
            (ids.clone().orderBy("id", "desc"), [1, 1, 2, 3]),
            (ids.clone().limit(0), [1]),
            (ids.clone().where("id", 3).limit(1), [1, 3]),
            (ids.clone().orderBy("id").offset(1), [1, 2, 3]),
            (ids.clone().where("id", 2).offset(1), [1]),
        ):
            with self.subTest(expected=expected):
                query = ids.clone().where("id", 1).unionAll(branch).orderBy("id")
                self.assertEqual([r["id"] for r in await query.get()], expected)
        projected = DB.table("users").selectRaw("id", alias="item_id")
        first = projected.clone().where("id", 1)
        nested = (
            projected.clone()
            .where("id", 2)
            .unionAll(projected.clone().orderBy("id", "desc").limit(1))
            .orderBy("item_id")
            .offset(1)
        )
        mixed = first.clone().union(first).unionAll(first).unionAll(nested)
        rows = await mixed.orderBy("item_id").get()
        self.assertEqual([row["item_id"] for row in rows], [1, 1, 3])

    async def testFirstPreservesExplicitBounds(self) -> None:
        """
        Keep zero limits and offsets on reusable table builders.

        Returns
        -------
        None
            Check that probes leave the original query unchanged.
        """
        await DB.table("users").insert([{"name": n, "active": True} for n in "ABC"])
        query = DB.table("users").orderBy("id").offset(1).limit(0)
        self.assertIsNone(await query.first())
        self.assertEqual(list(await query.get()), [])
        self.assertTrue(await query.exists())
        self.assertEqual(await query.count(), 3)
        self.assertEqual((await query.limit(1).first())["name"], "B")
        self.assertEqual((await query.limit(2).first())["name"], "B")
        self.assertEqual(len(await query.get()), 2)

    async def testAggregateProjectedRowsInsteadOfAnArbitraryGroup(self) -> None:
        """
        Aggregate the projected rows of grouped and distinct queries.

        Returns
        -------
        None
            Cover aliases, absent projection columns, HAVING and empty inputs.
        """
        await DB.table("users").insert([{"name": n, "active": True} for n in "AAAAB"])
        distinct = DB.table("users").select("name").distinct()
        self.assertEqual(await distinct.count("name"), 2)
        grouped = DB.table("users").groupBy("name")
        self.assertEqual(await grouped.count("name"), 2)
        with self.assertRaisesRegex(QueryException, "Unknown column 'id'"):
            await grouped.sum("id")
        totals = grouped.selectRaw("SUM(id)", alias="amount")
        self.assertEqual(await totals.sum("amount"), 15)
        self.assertEqual(await totals.avg("amount"), 7.5)
        self.assertEqual(await totals.min("amount"), 5)
        self.assertEqual(await totals.max("amount"), 10)
        totals.havingRaw("COUNT(*) > :n", {"n": 1})
        self.assertEqual(await totals.sum("amount"), 10)
        totals.where("id", 100)
        self.assertEqual(await totals.count("amount"), 0)
        self.assertEqual(await totals.sum("amount"), 0)
        self.assertIsNone(await totals.avg("amount"))
        self.assertIsNone(await totals.min("amount"))

    async def testProjectedCountsSkipNullValuesButCountRows(self) -> None:
        """
        Distinguish nullable projected values from complete rows.

        Returns
        -------
        None
            Preserve SQL null handling for grouped and distinct projections.
        """
        await self._manager.connection().statement("CREATE TABLE scores (score INT)")
        await DB.table("scores").insert([{"score": v} for v in (2, 2, 4, None, None)])
        scores = DB.table("scores").select("score")
        for query in (scores.clone().distinct(), scores.clone().groupBy("score")):
            self.assertEqual(await query.count(), 3)
            self.assertEqual(await query.count("score"), 2)
            self.assertEqual(await query.sum("score"), 6)

    async def testDatetimeBindsWithoutCachedTableMetadata(self) -> None:
        """Use local wall time for SQLite writes and filters on a bare table.

        Returns
        -------
        None
            Check stored values and matching rows without schema metadata.
        """
        connection = self._manager.connection()
        await connection.statement("CREATE TABLE moments (recorded DATETIME)")
        with patch.object(DateTime, "getTimezone", return_value="America/Bogota"):
            utc = datetime(2026, 12, 3, 15, tzinfo=UTC)
            local = DateTime.fromDatetime(utc)
            await DB.table("moments").insert([{"recorded": utc}, {"recorded": local}])
            matches = await DB.table("moments").where("recorded", utc).count()
            self.assertEqual(matches, 2)
            self.assertEqual(
                await connection.select("SELECT DISTINCT recorded FROM moments"),
                [{"recorded": "2026-12-03 10:00:00.000000"}],
            )

    async def testInsertAndGetReturnPlainDictionaries(self) -> None:
        """Insert a row and read it back as a plain dictionary.

        Validates the model-less insert/get round trip.

        Returns
        -------
        None
            No return value.
        """
        await DB.table("users").insert({"name": "John", "active": True})
        rows = await DB.table("users").get()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["name"], "John")

    async def testReservedIdentifiersAndTemporalParametersRemainDistinct(self) -> None:
        """Quote reserved identifiers and bind text alongside a temporal predicate.

        Returns
        -------
        None
            Verify a synthetic value with punctuation survives the round trip.
        """
        await self._manager.connection().statement(
            'CREATE TABLE "order" ("group" TEXT, recorded DATETIME)',
        )
        book = "L'heure: édition 1"
        instant = datetime(2024, 11, 3, 5, 30, tzinfo=UTC)
        with patch.object(DateTime, "getTimezone", return_value="America/Bogota"):
            await DB.table("order").insert({"group": book, "recorded": instant})
            query = DB.table("order").where("group", book).where("recorded", instant)
            sql = query.toSql()
            self.assertIn('"order"', sql)
            self.assertIn('"group"', sql)
            self.assertNotIn(book, sql)
            self.assertNotIn("2024-11-03", sql)
            self.assertEqual(await query.value("group"), book)

    async def testWhereFiltersRows(self) -> None:
        """Filter rows by an equality condition.

        Validates that ``where()`` narrows the result set.

        Returns
        -------
        None
            No return value.
        """
        await DB.table("users").insert(
            [
                {"name": "John", "active": True},
                {"name": "Jane", "active": False},
            ],
        )
        rows = await DB.table("users").where("active", True).get()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["name"], "John")

    async def testFirstReturnsNoneWithoutMatches(self) -> None:
        """Return ``None`` from ``first()`` when nothing matches.

        Validates the empty-result path.

        Returns
        -------
        None
            No return value.
        """
        row = await DB.table("users").where("name", "Ghost").first()
        self.assertIsNone(row)

    async def testCountReturnsMatchingRows(self) -> None:
        """Count rows matching a condition without fetching them.

        Validates the aggregate terminal.

        Returns
        -------
        None
            No return value.
        """
        await DB.table("users").insert(
            [
                {"name": "a", "active": True},
                {"name": "b", "active": True},
                {"name": "c", "active": False},
            ],
        )
        count = await DB.table("users").where("active", True).count()
        self.assertEqual(count, 2)

    async def testUpdateAndDeleteAffectMatchingRows(self) -> None:
        """Update then delete a row through the raw builder.

        Validates both mutation terminals end to end.

        Returns
        -------
        None
            No return value.
        """
        await DB.table("users").insert({"name": "John", "active": True})
        affected = (
            await DB.table("users").where("name", "John").update({"active": False})
        )
        self.assertEqual(affected, 1)
        deleted = await DB.table("users").where("name", "John").delete()
        self.assertEqual(deleted, 1)

    async def testJoinAcrossTwoRawTables(self) -> None:
        """Join two model-less tables using qualified projected columns.

        Validates that ``join()`` reuses the JoinExpression compiler
        support without either side declaring a schema upfront.

        Returns
        -------
        None
            No return value.
        """
        await DB.table("users").insert({"name": "John", "active": True})
        await DB.table("posts").insert({"user_id": 1, "title": "Hello"})

        rows = await (
            DB.table("users")
            .join("posts", "users.id", "=", "posts.user_id")
            .select("users.name", "posts.title")
            .get()
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["title"], "Hello")

    async def testAliasAndOrderByWork(self) -> None:
        """Order rows through an aliased table reference.

        Validates that ``alias=`` on ``DB.table()`` reaches the compiler.

        Returns
        -------
        None
            No return value.
        """
        await DB.table("users").insert(
            [
                {"name": "B", "active": True},
                {"name": "A", "active": True},
            ],
        )
        rows = await DB.table("users", alias="u").orderBy("name").get()
        self.assertEqual([row["name"] for row in rows], ["A", "B"])

    async def testInsertWithoutValuesRaises(self) -> None:
        """Reject an insert call carrying no rows.

        Validates the same guard used by ``ModelQueryBuilder``.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(InvalidQueryException):
            await DB.table("users").insert([])
