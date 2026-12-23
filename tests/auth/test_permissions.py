# ruff: noqa: ARG002, PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Preserve the application configuration method signature in the fixture.

"""Verify authentication permissions contracts and behavior."""

import asyncio
import tempfile
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
from orionis.auth.authorization.registrar import PermissionRegistrar
from orionis.auth.authorization.repository import DatabasePermissionRepository
from orionis.auth.context.context import AuthenticationContext
from orionis.auth.exceptions import AuthException
from orionis.auth.tokens.repository import AccessTokenRepository
from orionis.console.commands.auth.migrate import AuthMigrateCommand
from orionis.database.compiler import SQLCompiler
from orionis.database.connection import Connection
from orionis.database.connection_manager import ConnectionManager
from orionis.database.exceptions import QueryException
from orionis.orm.query_builder import QueryBuilder
from orionis.orm.resolver import ConnectionResolver
from orionis.orm.schema.constraints import UniqueConstraint
from orionis.orm.schema.table import TableDefinition
from orionis.orm.schema.types import BigInteger, DateTime, String
from orionis.support.facades import DateTime as Clock
from orionis.test import TestCase
from tests.auth import test_manager as auth_fixtures


class _StubApp:
    """Provide an application stub exposing a file backed SQLite database."""

    __slots__ = ("_database",)

    def __init__(self, database: str) -> None:
        """Store the SQLite database the connection points at.

        Parameters
        ----------
        database : str
            Path to the temporary SQLite database.

        Returns
        -------
        None
            No return value.
        """
        self._database = database

    def config(self, key: str | None = None) -> dict[str, object]:
        """Return the database configuration tree.

        Parameters
        ----------
        key : str | None
            Dotted setting path or None for the complete configuration.

        Returns
        -------
        dict[str, object]
            Database configuration for the owned temporary SQLite file.
        """
        return {
            "default": "sqlite",
            "connections": {
                "sqlite": {
                    "driver": "sqlite",
                    "database": self._database,
                    "prefix": "",
                },
            },
        }


class _Identity:
    """Provide an authorizable double addressed by a polymorphic pair."""

    __slots__ = ("identifier", "kind")

    def __init__(self, identifier: object, kind: str = "tests.Account") -> None:
        """Store the polymorphic type and the identifier.

        Parameters
        ----------
        identifier : object
            Identifier stored on the polymorphic identity.
        kind : str
            Model discriminator used for polymorphic lookup.

        Returns
        -------
        None
            No return value.
        """
        self.identifier = identifier
        self.kind = kind

    def getAuthorizableType(self) -> str:
        """Return the polymorphic type of this identity.

        Returns
        -------
        str
            The model type used for polymorphic permission lookups.
        """
        return self.kind

    def getAuthorizableId(self) -> object:
        """Return the identifier of this identity.

        Returns
        -------
        object
            The model identifier used for permission and role assignments.
        """
        return self.identifier


class _CountingConnection(Connection):
    """Count actual SELECT statements reaching the SQL connection."""

    __slots__ = ("selects",)

    def __init__(self, config: dict) -> None:
        """Start an isolated SQL connection with an empty read counter.

        Parameters
        ----------
        config : dict
            Connection options for the isolated SQL database.

        Returns
        -------
        None
            No return value.
        """
        super().__init__("sqlite", config)
        self.selects = 0

    async def select(
        self,
        query: object,
        bindings: dict | None = None,
    ) -> list[dict]:
        """Count a statement before delegating to SQLAlchemy Core.

        Parameters
        ----------
        query : object
            Select expression passed to SQLAlchemy.
        bindings : dict | None
            Values bound to the query placeholders.

        Returns
        -------
        list[dict]
            Rows returned by the counted SQLAlchemy query.
        """
        self.selects += 1
        return await super().select(query, bindings)


def named_table(name: str) -> TableDefinition:
    """Build a ``permissions`` or ``roles`` shaped table.

    Parameters
    ----------
    name : str
        Name of the permission or role table.

    Returns
    -------
    TableDefinition
        A permission or role table with a unique name column.
    """
    columns = {
        "id": BigInteger().primary().autoIncrement(),
        "name": String(255),
        "created_at": DateTime().nullable(),
        "updated_at": DateTime().nullable(),
    }
    for column_name, column in columns.items():
        column.name = column_name
    return TableDefinition(
        name=name,
        columns=columns,
        primary_key="id",
        unique_constraints=(UniqueConstraint(columns=("name",)),),
    )


def morph_table(name: str, owner: str) -> TableDefinition:
    """Build a polymorphic pivot table keyed by owner and model.

    Parameters
    ----------
    name : str
        Name of the association table.
    owner : str
        Column linking each row to its role or permission.

    Returns
    -------
    TableDefinition
        A pivot table keyed by the owner, model ID, and model type.
    """
    columns = {
        owner: BigInteger(),
        "model_type": String(255),
        "model_id": String(255),
    }
    for column_name, column in columns.items():
        column.name = column_name
    return TableDefinition(
        name=name,
        columns=columns,
        composite_primary_key=(owner, "model_id", "model_type"),
    )


def role_permissions_table() -> TableDefinition:
    """Build the pivot table linking roles with permissions.

    Returns
    -------
    TableDefinition
        A pivot table keyed by permission ID and role ID.
    """
    columns = {
        "permission_id": BigInteger(),
        "role_id": BigInteger(),
    }
    for column_name, column in columns.items():
        column.name = column_name
    return TableDefinition(
        name="role_has_permissions",
        columns=columns,
        composite_primary_key=("permission_id", "role_id"),
    )


class _AuthorizationCase(TestCase):
    """Provide a base case creating the authorization schema on SQLite."""

    async def asyncSetUp(self) -> None:
        """Create every authorization table on a temporary database.

        Returns
        -------
        None
            No return value.
        """
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        database = str(Path(self._tmp.name) / "auth.sqlite")

        self.app = _StubApp(database)
        self.manager = ConnectionManager(self.app)
        self.addAsyncCleanup(self.manager.disconnect)
        self._previous_manager = ConnectionResolver._manager
        self.addCleanup(ConnectionResolver.setManager, self._previous_manager)
        ConnectionResolver.setManager(self.manager)
        self.connection = self.manager.connection("sqlite")

        await self.connection.createTable(named_table("permissions"))
        await self.connection.createTable(named_table("roles"))
        await self.connection.createTable(
            morph_table("model_has_permissions", "permission_id"),
        )
        await self.connection.createTable(
            morph_table("model_has_roles", "role_id"),
        )
        await self.connection.createTable(role_permissions_table())

        self.db = QueryBuilder(self.manager)
        self.registrar = PermissionRegistrar(self.db)
        self.repository = DatabasePermissionRepository(self.db)


class TestPermissionRegistrar(_AuthorizationCase):
    """Validate how permissions and roles are created and attached."""

    async def testCreatesAPermissionOnce(self) -> None:
        """Validate that creation is idempotent.

        Seeders run repeatedly, so a second call must reuse the row.

        Returns
        -------
        None
            No return value.
        """
        first = await self.registrar.createPermission("users.view")
        second = await self.registrar.createPermission("users.view")

        self.assertEqual(first, second)
        rows = await self.db.table("permissions").get()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["name"], "users.view")

    async def testCreatesARoleOnce(self) -> None:
        """Validate that role creation is idempotent too.

        Roles are stored in a table with the same unique constraint.

        Returns
        -------
        None
            No return value.
        """
        first = await self.registrar.createRole("admin")
        second = await self.registrar.createRole("admin")

        self.assertEqual(first, second)
        self.assertEqual(len(await self.db.table("roles").get()), 1)

    async def testAttachingAPermissionTwiceIsIdempotent(self) -> None:
        """Validate that the composite key absorbs duplicates.

        Granting the same permission twice must not fail.

        Returns
        -------
        None
            No return value.
        """
        identity = _Identity(1)
        await self.registrar.givePermissionTo(identity, "users.view")
        await self.registrar.givePermissionTo(identity, "users.view")

        rows = await self.db.table("model_has_permissions").get()
        self.assertEqual(len(rows), 1)

    async def testRevokesADirectPermission(self) -> None:
        """Validate that a granted permission can be taken back.

        Only the pivot row is removed, never the permission itself.

        Returns
        -------
        None
            No return value.
        """
        identity = _Identity(1)
        await self.registrar.givePermissionTo(identity, "users.view")
        await self.registrar.revokePermissionFrom(identity, "users.view")

        self.assertEqual(len(await self.db.table("model_has_permissions").get()), 0)
        self.assertEqual(len(await self.db.table("permissions").get()), 1)

    async def testRevokingAnUnknownPermissionIsSafe(self) -> None:
        """Validate the no-op path of a revocation.

        Removing something that was never granted is not an error.

        Returns
        -------
        None
            No return value.
        """
        await self.registrar.revokePermissionFrom(_Identity(1), "ghost")

    async def testAssignsAndRemovesRoles(self) -> None:
        """Validate the role attachment lifecycle.

        Roles use the very same polymorphic pivot shape.

        Returns
        -------
        None
            No return value.
        """
        identity = _Identity(1)
        await self.registrar.assignRole(identity, "admin", "editor")
        self.assertEqual(len(await self.db.table("model_has_roles").get()), 2)

        await self.registrar.removeRole(identity, "editor")
        rows = await self.db.table("model_has_roles").get()
        self.assertEqual(len(rows), 1)

    async def testGrantsAndRevokesPermissionsOnARole(self) -> None:
        """Validate the role to permission pivot.

        This is what makes a role a grouping of permissions.

        Returns
        -------
        None
            No return value.
        """
        await self.registrar.grantToRole("admin", "users.view", "users.delete")
        self.assertEqual(
            len(await self.db.table("role_has_permissions").get()),
            2,
        )

        await self.registrar.revokeFromRole("admin", "users.delete")
        self.assertEqual(
            len(await self.db.table("role_has_permissions").get()),
            1,
        )

    async def testRevokingFromAnUnknownRoleIsSafe(self) -> None:
        """Validate the no-op path when the role does not exist.

        A missing role cannot hold any permission.

        Returns
        -------
        None
            No return value.
        """
        await self.registrar.revokeFromRole("ghost", "users.view")

    async def testConcurrentCreationsConvergeOnASingleRow(self) -> None:
        """Validate that creation is race free.

        The unique key decides the winner instead of a read-then-write.

        Returns
        -------
        None
            No return value.
        """
        results = await asyncio.gather(
            *(self.registrar.createPermission("users.view") for _ in range(6)),
        )

        self.assertEqual(len(set(results)), 1)
        self.assertEqual(len(await self.db.table("permissions").get()), 1)

    async def testUnexpectedInsertFailuresAreNeverReportedAsSuccess(self) -> None:
        """Propagate broken pivot storage instead of swallowing every SQL error.

        Returns
        -------
        None
            No return value.
        """
        await self.connection.dropTable("model_has_permissions")
        with self.assertRaises(QueryException):
            await self.registrar.givePermissionTo(_Identity(1), "users.view")

    async def testDuplicateAttachmentsPreserveTheOuterTransaction(self) -> None:
        """Keep duplicate recovery local to its own savepoint.

        Returns
        -------
        None
            No return value.

        Raises
        ------
        ValueError
            Raised when the helper reaches this failure path.
        """
        identity = _Identity(1)
        await self.registrar.givePermissionTo(identity, "users.view")
        with self.assertRaises(ValueError):
            async with self.db.transaction():
                await self.db.table("roles").insert({"name": "rolled-back"})
                await self.registrar.givePermissionTo(identity, "users.view")
                error_msg = "abort the outer transaction"
                raise ValueError(error_msg)
        self.assertEqual(await self.db.table("roles").count(), 0)
        self.assertEqual(await self.db.table("model_has_permissions").count(), 1)

    async def testRejectsInvalidAuthorizationNames(self) -> None:
        """Reject names that would be ambiguous or exceed the schema.

        Returns
        -------
        None
            No return value.
        """
        for name in ("", " users.view", "roles." * 50):
            with self.assertRaises(AuthException):
                await self.registrar.createPermission(name)

    async def testGrantsWorkWithAColdSchemaCache(self) -> None:
        """Resolve generated IDs when the process did not execute the migrations.

        Returns
        -------
        None
            No return value.
        """
        self.connection._compiler = SQLCompiler(driver="sqlite")
        identity = _Identity(1)
        await self.registrar.assignRole(identity, "editor")
        await self.registrar.grantToRole("editor", "posts.update")
        permissions, roles = await self.repository.loadFor(identity)
        self.assertEqual(permissions, frozenset({"posts.update"}))
        self.assertEqual(roles, frozenset({"editor"}))


class TestDatabasePermissionRepository(_AuthorizationCase):
    """Validate how the effective authorization is resolved."""

    async def testAnIdentityWithoutAnythingResolvesEmpty(self) -> None:
        """Validate the baseline for a brand new identity.

        Authorization defaults to deny.

        Returns
        -------
        None
            No return value.
        """
        permissions, roles = await self.repository.loadFor(_Identity(1))
        self.assertEqual(permissions, frozenset())
        self.assertEqual(roles, frozenset())

    async def testResolvesDirectPermissions(self) -> None:
        """Resolve one or several direct permissions without inventing roles.

        Returns
        -------
        None
            No return value.
        """
        for identifier, granted in enumerate(
            (("users.view",), ("users.view", "users.create")),
            start=1,
        ):
            with self.subTest(granted=granted):
                identity = _Identity(identifier)
                await self.registrar.givePermissionTo(identity, *granted)
                permissions, roles = await self.repository.loadFor(identity)
                self.assertEqual(permissions, frozenset(granted))
                self.assertEqual(roles, frozenset())

    async def testResolvesPermissionsInheritedFromARole(self) -> None:
        """Validate that a role hands its permissions to its holders.

        This is the whole point of grouping permissions in roles.

        Returns
        -------
        None
            No return value.
        """
        identity = _Identity(1)
        await self.registrar.grantToRole("admin", "users.view", "users.delete")
        await self.registrar.assignRole(identity, "admin")

        permissions, roles = await self.repository.loadFor(identity)

        self.assertEqual(permissions, frozenset({"users.view", "users.delete"}))
        self.assertEqual(roles, frozenset({"admin"}))

    async def testMergesSeveralRolesAndDirectPermissions(self) -> None:
        """Validate that both sources are combined.

        An identity may hold many roles plus its own permissions.

        Returns
        -------
        None
            No return value.
        """
        identity = _Identity(1)
        await self.registrar.grantToRole("admin", "users.view")
        await self.registrar.grantToRole("editor", "posts.update")
        await self.registrar.assignRole(identity, "admin", "editor")
        await self.registrar.givePermissionTo(identity, "billing.read")

        permissions, roles = await self.repository.loadFor(identity)

        self.assertEqual(
            permissions,
            frozenset({"users.view", "posts.update", "billing.read"}),
        )
        self.assertEqual(roles, frozenset({"admin", "editor"}))

    async def testDeduplicatesOverlappingSources(self) -> None:
        """Validate that a permission granted twice appears once.

        Direct and inherited grants must not multiply.

        Returns
        -------
        None
            No return value.
        """
        identity = _Identity(1)
        await self.registrar.grantToRole("admin", "users.view")
        await self.registrar.assignRole(identity, "admin")
        await self.registrar.givePermissionTo(identity, "users.view")

        permissions, _ = await self.repository.loadFor(identity)

        self.assertEqual(permissions, frozenset({"users.view"}))

    async def testNeverLeaksAuthorizationBetweenIdentities(self) -> None:
        """Validate the polymorphic filtering of the pivot tables.

        Two identities of the same type must stay independent.

        Returns
        -------
        None
            No return value.
        """
        first = _Identity(1)
        second = _Identity(2)
        await self.registrar.givePermissionTo(first, "users.view")

        permissions, _ = await self.repository.loadFor(second)

        self.assertEqual(permissions, frozenset())

    async def testNeverLeaksAuthorizationBetweenTypes(self) -> None:
        """Validate that the ``model_type`` column is honoured.

        Two different models may share an identifier value.

        Returns
        -------
        None
            No return value.
        """
        account = _Identity(1, "tests.Account")
        team = _Identity(1, "tests.Team")
        await self.registrar.givePermissionTo(account, "users.view")

        permissions, _ = await self.repository.loadFor(team)

        self.assertEqual(permissions, frozenset())

    async def testUuidIdentitiesOwnRolesAndDirectPermissions(self) -> None:
        """Store UUID owner keys without coupling RBAC to integer models.

        Returns
        -------
        None
            No return value.
        """
        identity = _Identity(uuid4())
        await self.registrar.assignRole(identity, "editor")
        await self.registrar.grantToRole("editor", "posts.update")
        await self.registrar.givePermissionTo(identity, "posts.view")
        permissions, roles = await self.repository.loadFor(identity)
        self.assertEqual(permissions, frozenset({"posts.update", "posts.view"}))
        self.assertEqual(roles, frozenset({"editor"}))

    async def testAnIdentityWithoutRbacSupportHasNoPermissions(self) -> None:
        """Keep authentication-only identities usable with resource policies.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(
            await self.repository.loadFor(object()),
            (frozenset(), frozenset()),
        )


class TestAuthMigrations(TestCase):
    """Test framework-owned authorization and credential storage together."""

    async def asyncSetUp(self) -> None:
        """Bind migration schema access to a temporary database, never the app DB.

        Returns
        -------
        None
            No return value.
        """
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.app = auth_fixtures._StubApp(str(Path(self._tmp.name) / "schema.sqlite"))
        self.app._tree["database"]["connections"]["sqlite"][
            "foreign_key_constraints"
        ] = True
        self.manager = ConnectionManager(self.app)
        self.addAsyncCleanup(self.manager.disconnect)
        self._previous_manager = ConnectionResolver._manager
        self.addCleanup(ConnectionResolver.setManager, self._previous_manager)
        ConnectionResolver.setManager(self.manager)
        self.connection = self.manager.connection()
        self.db = QueryBuilder(self.manager)
        self.registrar = PermissionRegistrar(self.db)
        self.repository = DatabasePermissionRepository(self.db)
        self.tokens = AccessTokenRepository(self.app, self.db)
        self.command = AuthMigrateCommand()

    async def testNamedRowsReceiveApplicationTimestampsOnce(self) -> None:
        """Persist matching local timestamps without changing existing rows.

        Returns
        -------
        None
            Verify direct creation with migrated and cold schema metadata.
        """
        self.assertEqual(await self.command.handle(self.app, self.manager), 0)
        moment = Clock.parse(
            "2026-01-15T09:30:12.123456",
            tz="America/Bogota",
        )
        with (
            patch.object(Clock, "getTimezone", return_value="America/Bogota"),
            patch.object(Clock, "now", return_value=moment) as now,
        ):
            for cold_cache in (False, True):
                if cold_cache:
                    self.connection._compiler = SQLCompiler(driver="sqlite")
                for table, create in (
                    ("permissions", self.registrar.createPermission),
                    ("roles", self.registrar.createRole),
                ):
                    with self.subTest(table=table, cold_cache=cold_cache):
                        name = f"clock-{cold_cache}"
                        now.return_value = moment
                        identifier = await create(name)
                        (row,) = (
                            await self.db.table(table).where("id", identifier).get()
                        )
                        self.assertEqual(row["created_at"], moment)
                        self.assertEqual(row["updated_at"], moment)
                        self.assertEqual(
                            row["created_at"].isoformat(),
                            moment.isoformat(),
                        )

                        now.return_value = moment.add(days=1)
                        self.assertEqual(await create(name), identifier)
                        self.assertEqual(
                            await self.db.table(table).where("id", identifier).first(),
                            row,
                        )

    async def testGrantsTimestampMissingNamesWithoutTouchingExistingRows(self) -> None:
        """Timestamp implicit creation while keeping repeated grants idempotent.

        Returns
        -------
        None
            Verify role grants, memberships and direct permission assignments.
        """
        self.assertEqual(await self.command.handle(self.app, self.manager), 0)
        moment = Clock.now()
        identity = _Identity(1)
        with patch.object(Clock, "now", return_value=moment) as now:
            await self.registrar.grantToRole("admin", "full_access")
            await self.registrar.assignRole(identity, "editor")
            await self.registrar.givePermissionTo(identity, "posts.read")

            original = {}
            for table in ("permissions", "roles"):
                rows = list(await self.db.table(table).orderBy("id").get())
                self.assertEqual(len(rows), 2)
                for row in rows:
                    self.assertEqual(row["created_at"], moment)
                    self.assertEqual(row["updated_at"], moment)
                original[table] = rows

            now.return_value = moment.add(days=1)
            await self.registrar.grantToRole("admin", "full_access")
            await self.registrar.assignRole(identity, "editor")
            await self.registrar.givePermissionTo(identity, "posts.read")
            for table, rows in original.items():
                self.assertEqual(
                    list(await self.db.table(table).orderBy("id").get()),
                    rows,
                )
            for table in (
                "role_has_permissions",
                "model_has_roles",
                "model_has_permissions",
            ):
                self.assertEqual(await self.db.table(table).count(), 1)

    async def testCoreMigrationsSupportUuidOwnersAndPreserveGrants(self) -> None:
        """Prepare authorization independently of application migrations.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(await self.command.handle(self.app, self.manager), 0)
        identity = _Identity(uuid4())
        await self.registrar.assignRole(identity, "editor")
        await self.registrar.grantToRole("editor", "posts.update")
        await self.registrar.givePermissionTo(identity, "posts.view")
        permissions, roles = await self.repository.loadFor(identity)
        self.assertEqual(permissions, frozenset({"posts.view", "posts.update"}))
        self.assertEqual(roles, frozenset({"editor"}))
        issued = await self.tokens.create(identity, "migration-check")
        self.assertIsNotNone(await self.tokens.findByPlainText(issued.plain_text))
        tables = await self.connection.select(
            "SELECT name FROM sqlite_master WHERE type = :kind",
            {"kind": "table"},
        )
        self.assertTrue(
            {"users", "migrations", "seeders"}.isdisjoint(
                {row["name"] for row in tables},
            ),
        )
        self.assertEqual(await self.command.handle(self.app, self.manager), 0)
        self.assertEqual(
            await self.repository.loadFor(identity),
            (permissions, roles),
        )
        self.assertIsNotNone(await self.tokens.findByPlainText(issued.plain_text))

    async def testForeignKeysDoNotPermitOrphanedRoleGrants(self) -> None:
        """Keep role and permission deletion explicit while references exist.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(await self.command.handle(self.app, self.manager), 0)
        role_id = await self.registrar.createRole("editor")
        await self.registrar.assignRole(_Identity(1), "editor")
        with self.assertRaises(QueryException):
            await self.db.table("roles").where("id", role_id).delete()
        await self.registrar.removeRole(_Identity(1), "editor")
        self.assertEqual(await self.db.table("roles").where("id", role_id).delete(), 1)


class TestAuthorizationQueryBudget(_AuthorizationCase):
    """Measure the query budget for repeated and concurrent permission checks."""

    async def asyncSetUp(self) -> None:
        """Replace the temporary connection with a counting implementation.

        Returns
        -------
        None
            No return value.
        """
        await super().asyncSetUp()
        await self.connection.disconnect()
        self.connection = _CountingConnection(self.manager.configFor("sqlite"))
        self.manager._cached_connections["sqlite"] = self.connection

    async def testConcurrentSnapshotsIssueExactlyOneSelect(self) -> None:
        """Load roles and effective permissions in one statement per context.

        Returns
        -------
        None
            No return value.
        """
        identity = _Identity(1)
        await self.registrar.assignRole(identity, "editor")
        await self.registrar.grantToRole("editor", "posts.update")
        await self.registrar.givePermissionTo(identity, "posts.view")
        context = AuthenticationContext(identity=identity, repository=self.repository)
        self.connection.selects = 0
        snapshots = await asyncio.gather(*(context.authorization() for _ in range(12)))
        self.assertEqual(self.connection.selects, 1)
        self.assertEqual(len({id(snapshot) for snapshot in snapshots}), 1)
        self.assertTrue(snapshots[0].can("posts.update"))
        self.assertTrue(snapshots[0].can("posts.view"))
        self.assertTrue(snapshots[0].hasRole("editor"))
