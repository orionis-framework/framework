# ruff: noqa: PT009, PT027, SLF001
# Follow the native TestCase assertions and share the isolated JWT fixture.
"""Exercise JWT grant isolation, transaction ownership and identity contracts."""

import asyncio
from dataclasses import replace
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, patch
from orionis.auth.context.context import AuthenticationContext
from orionis.auth.context.functions import bind_auth_context
from orionis.auth.exceptions import (
    AuthConfigurationException,
    AuthenticationException,
    AuthorizationException,
    JwtRefreshException,
    JwtStorageException,
)
from orionis.auth.jwt.codec import JwtCodec, timestamp
from orionis.auth.jwt.service import JwtTokenService
from orionis.auth.jwt.storage import build_jwt_tables
from orionis.auth.passwords.broker import PasswordBroker
from orionis.auth.passwords.schema import build_password_reset_table
from orionis.console.commands.auth.migrate import AuthMigrateCommand
from orionis.container.context.manager import ScopeManager
from orionis.database.connection_manager import ConnectionManager
from orionis.database.exceptions import QueryException
from orionis.orm.query.raw_builder import RawQueryBuilder
from orionis.orm.resolver import ConnectionResolver
from tests.auth import test_jwt as jwt_fixtures
from tests.auth.test_manager import Account

if TYPE_CHECKING:
    from orionis.database.entities.result import InsertResult


class TestJwtRefreshBoundaries(jwt_fixtures._JwtCase):
    """Verify the production service against isolated SQLite state."""

    async def testCredentialOperationsOwnTheirCommit(self) -> None:
        """Reject an outer transaction before issuing or consuming a credential.

        Returns
        -------
        None
            Check rejection leaves the original family usable.
        """
        pair = await self.issue()
        async with self.connection.transaction():
            with self.assertRaisesRegex(AuthConfigurationException, "root transaction"):
                await self.issue()
            with self.assertRaisesRegex(AuthConfigurationException, "root transaction"):
                await self.service.refresh(pair.refresh_token)
        self.assertEqual(await self.db.table("jwt_refresh_tokens").count(), 1)
        self.assertIsNotNone(await self.service.refresh(pair.refresh_token))

    async def testScopeReductionSurvivesCatalogExpansion(self) -> None:
        """Keep an empty renewable grant restricted after the catalog grows.

        Returns
        -------
        None
            Check that previously removed scopes stay absent after renewal.
        """
        pair = await self.issue()
        settings = replace(self.codec.settings, allowed_scopes=())
        reduced = JwtTokenService(
            JwtCodec(SimpleNamespace(config=lambda _: settings.toDict())),
            self.manager_db,
            self.identities,
            self.authorizer,
        )
        narrowed = await reduced.refresh(pair.refresh_token)
        self.assertEqual(narrowed.scope, "")
        restored = await self.service.refresh(narrowed.refresh_token)
        self.assertEqual(
            self.codec.decode(restored.access_token).abilities,
            frozenset(),
        )

    async def testIdleDeadlineIsEnforcedBeforeAbsoluteExpiry(self) -> None:
        """Reject an idle family at its deadline and retain its replay history.

        Returns
        -------
        None
            Check revocation at the idle deadline and retained token history.
        """
        pair = await self.issue()
        family = await self.db.table("jwt_refresh_families").first()
        self.assertGreater(family["expires_at"], family["idle_expires_at"])
        with (
            patch(
                "orionis.auth.jwt.service.timestamp",
                return_value=family["idle_expires_at"],
            ),
            self.assertRaises(JwtRefreshException),
        ):
            await self.service.refresh(pair.refresh_token)
        family = await self.db.table("jwt_refresh_families").first()
        self.assertIsNotNone(family["revoked_at"])
        self.assertEqual(await self.db.table("jwt_refresh_tokens").count(), 1)

    async def testNativeIdentityUsesRefreshGateway(self) -> None:
        """Resolve the native identity on the gateway even without a global resolver.

        Returns
        -------
        None
            Check renewal while the global ORM connection manager is detached.
        """
        pair = await self.issue()
        with patch.object(ConnectionResolver, "_manager", None):
            self.assertIsNotNone(await self.service.refresh(pair.refresh_token))

    async def testSubjectAndAuthorizationKeyAreIndependent(self) -> None:
        """Allow a model to own permissions by a key separate from its login ID.

        Returns
        -------
        None
            Check authentication, ownership and revocation using distinct keys.
        """
        with patch.object(Account, "getAuthorizableId", lambda account: account.email):
            await self.registrar.givePermissionTo(self.ada, "tokens.create")
            pair = await self.issue()
            self.assertEqual(
                self.codec.decode(pair.access_token).subject,
                str(self.ada.id),
            )
            renewed = await self.service.refresh(pair.refresh_token)
            guard = await self.guard.resolve(self.request(renewed.access_token))
            self.assertEqual(guard.identity.email, self.ada.email)
            async with ScopeManager():
                bind_auth_context(
                    AuthenticationContext(identity=self.ada, guard="session"),
                )
                self.assertEqual(await self.service.revokeAllFor(self.ada), 1)
            with self.assertRaises(JwtRefreshException):
                await self.service.refresh(renewed.refresh_token)

    async def testCaseInsensitiveStorageKeepsGrantsIsolated(self) -> None:
        """Preserve exact profile and owner boundaries under SQLite NOCASE.

        Returns
        -------
        None
            Check that case variants cannot revoke or renew another grant.
        """
        settings = replace(
            self.codec.settings,
            families_table="ci_families",
            refresh_table="ci_refresh",
        )
        for table in build_jwt_tables(settings):
            for name in ("issuer", "audience", "client_id", "owner_type", "owner_id"):
                if name in table.columns:
                    table.columns[name].collation = "NOCASE"
            await self.connection.createTable(table)
        self.codec = JwtCodec(SimpleNamespace(config=lambda _: settings.toDict()))
        self.service = JwtTokenService(
            self.codec,
            self.manager_db,
            self.identities,
            self.authorizer,
        )
        other_settings = replace(settings, client_id=settings.client_id.upper())
        other_profile = JwtTokenService(
            JwtCodec(SimpleNamespace(config=lambda _: other_settings.toDict())),
            self.manager_db,
            self.identities,
            self.authorizer,
        )
        with patch.object(Account, "getAuthorizableId", lambda account: account.email):
            await self.registrar.givePermissionTo(self.ada, "tokens.create")
            pair = await self.issue()
            with self.assertRaises(JwtRefreshException):
                await other_profile.refresh(pair.refresh_token)
            await other_profile.revokeFamily(pair.refresh_token)
            async with ScopeManager():
                bind_auth_context(
                    AuthenticationContext(identity=self.ada, guard="session"),
                )
                self.assertEqual(await other_profile.revokeAllFor(self.ada), 0)
                with patch.object(
                    Account,
                    "getAuthorizableId",
                    lambda account: account.email.upper(),
                ):
                    self.assertEqual(await self.service.revokeAllFor(self.ada), 0)
            self.assertIsNotNone(await self.service.refresh(pair.refresh_token))

    async def testRevokeAllRequiresOwnerOrManagementPermission(self) -> None:
        """Permit owner and administrator sessions to revoke grants explicitly.

        Returns
        -------
        None
            Check guest, unauthorized and authorized session outcomes.
        """
        pair = await self.issue()
        with self.assertRaises(AuthenticationException):
            await self.service.revokeAllFor(self.ada)
        async with ScopeManager():
            bind_auth_context(
                AuthenticationContext(
                    identity=self.bob,
                    guard="session",
                    repository=self.permissions,
                ),
            )
            with self.assertRaises(AuthorizationException):
                await self.service.revokeAllFor(self.ada)
        await self.registrar.givePermissionTo(self.bob, "tokens.manage")
        async with ScopeManager():
            bind_auth_context(
                AuthenticationContext(
                    identity=self.bob,
                    guard="session",
                    repository=self.permissions,
                ),
            )
            self.assertEqual(await self.service.revokeAllFor(self.ada), 1)
            self.assertEqual(await self.service.revokeAllFor(self.ada), 0)
        with self.assertRaises(JwtRefreshException):
            await self.service.refresh(pair.refresh_token)

    async def testMalformedStoredRecordRollsBackAndReportsStorageError(self) -> None:
        """Reject a malformed fingerprint without committing a partial rotation.

        Returns
        -------
        None
            Check the family pointer and token count after the failed renewal.
        """
        pair = await self.issue()
        before = await self.db.table("jwt_refresh_families").first()
        await self.db.table("jwt_refresh_families").update(
            {"password_fingerprint": "bad"},
        )
        with self.assertRaises(JwtStorageException):
            await self.service.refresh(pair.refresh_token)
        after = await self.db.table("jwt_refresh_families").first()
        self.assertEqual(before["current_token"], after["current_token"])
        self.assertEqual(await self.db.table("jwt_refresh_tokens").count(), 1)

    async def testFailedFamilyRevocationRollsBackPasswordReset(self) -> None:
        """Preserve the password, PAT and reset proof when grant storage fails.

        Returns
        -------
        None
            Check that reset proof, personal access token and refresh remain usable.
        """
        pair = await self.issue()
        pat = await self.tokens.create(self.ada, "existing")
        self.app._tree["auth"]["passwords"] = {
            "table": "jwt_reset",
            "expiration": 60,
            "throttle": 1,
        }
        await self.connection.createTable(build_password_reset_table("jwt_reset"))
        broker = PasswordBroker(self.app, self.db, self.hasher)
        _, reset = await broker.issue(self.ada.email)
        with (
            patch(
                "orionis.auth.passwords.broker.revoke_refresh_families",
                AsyncMock(side_effect=QueryException("test storage unavailable")),
            ),
            self.assertRaises(QueryException),
        ):
            await broker.reset(self.ada.email, reset, "new-password")
        self.assertTrue(await broker.valid(self.ada.email, reset))
        self.assertIsNotNone(await self.tokens.findByPlainText(pat.plain_text))
        self.assertIsNotNone(await self.service.refresh(pair.refresh_token))

    async def testMigrationPreflightsEveryNameBeforeWriting(self) -> None:
        """Reject a JWT table shadowing a core table before issuing any DDL.

        Returns
        -------
        None
            Check that the migration fails before the first table creation.
        """
        self.app._tree["auth"]["jwt"]["refresh_table"] = "main.PERSONAL_ACCESS_TOKENS"
        with patch.object(type(self.connection), "createTable", AsyncMock()) as create:
            self.assertEqual(
                await AuthMigrateCommand().handle(self.app, self.manager_db),
                1,
            )
            create.assert_not_awaited()

    async def testCleanupWaitsForAnInFlightRotation(self) -> None:
        """Clean up a successor committed as the absolute deadline passes.

        Returns
        -------
        None
            Check deletion order and removal of the newly committed successor.
        """
        pair = await self.issue()
        now = timestamp()
        await self.db.table("jwt_refresh_families").update({"expires_at": now + 1})
        second = ConnectionManager(self.app)
        self.addAsyncCleanup(second.disconnect)
        maintenance = JwtTokenService(
            self.codec,
            second,
            self.identities,
            self.authorizer,
        )
        rotating, purging, release = asyncio.Event(), asyncio.Event(), asyncio.Event()
        deletes = []
        insert, delete = RawQueryBuilder.insert, RawQueryBuilder.delete

        async def pause_successor(query: RawQueryBuilder, values: dict) -> InsertResult:
            """Pause the successor insert while rotation owns the family.

            Parameters
            ----------
            query : RawQueryBuilder
                Builder inserting the refresh token row.
            values : dict
                Column values supplied to the insert operation.

            Returns
            -------
            InsertResult
                The result of writing the token row after the test releases it.
            """
            if values.get("generation") == 1:
                rotating.set()
                await release.wait()
            return await insert(query, values)

        async def observe_lock_order(query: RawQueryBuilder) -> int:
            """Record which table maintenance locks first.

            Parameters
            ----------
            query : RawQueryBuilder
                Builder deleting expired refresh records.

            Returns
            -------
            int
                The number of rows deleted by the original builder.
            """
            deletes.append(query.toPlan().table.name)
            purging.set()
            return await delete(query)

        with (
            patch.object(RawQueryBuilder, "insert", pause_successor),
            patch.object(RawQueryBuilder, "delete", observe_lock_order),
            patch("orionis.auth.jwt.service.timestamp", side_effect=lambda: now),
        ):
            async with asyncio.TaskGroup() as tasks:
                rotation = tasks.create_task(self.service.refresh(pair.refresh_token))
                try:
                    await asyncio.wait_for(rotating.wait(), 10)
                    now += 1
                    cleanup = tasks.create_task(maintenance.purgeExpired())
                    await asyncio.wait_for(purging.wait(), 10)
                finally:
                    release.set()
            self.assertIsNotNone(rotation.result())
            self.assertEqual(cleanup.result(), 1)
        self.assertEqual(deletes, ["jwt_refresh_families", "jwt_refresh_tokens"])
        for name in deletes:
            self.assertEqual(await self.db.table(name).count(), 0)
