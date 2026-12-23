# ruff: noqa: ANN401, ARG002, PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Preserve dynamic application configuration and provider override signatures.
"""Exercise tokens."""

import asyncio
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, ClassVar
from unittest.mock import patch
from orionis.auth.exceptions import TokenException
from orionis.auth.guards.token_guard import TokenGuard
from orionis.auth.tokens import repository as token_module
from orionis.auth.tokens.functions import generate_token_secret, hash_token_secret
from orionis.auth.tokens.repository import AccessTokenRepository
from orionis.auth.tokens.schema import build_tokens_table
from orionis.database.compiler import SQLCompiler
from orionis.database.connection_manager import ConnectionManager
from orionis.orm.query_builder import QueryBuilder
from orionis.orm.resolver import ConnectionResolver
from orionis.test import TestCase
from orionis.support.facades import DateTime as Clock

if TYPE_CHECKING:
    from orionis.orm.schema.table import TableDefinition


class _StubApp:
    """Provide an application stub exposing the database and token configuration."""

    __slots__ = ("_database", "_tokens")

    def __init__(self, database: str, tokens: dict[str, Any] | None = None) -> None:
        """Store the database path and the token options.

        Parameters
        ----------
        database : str
            Path to the temporary SQLite database.
        tokens : dict[str, Any] | None
            Token guard settings used by the application.

        Returns
        -------
        None
            No return value.
        """
        self._database = database
        self._tokens = tokens or {}

    def config(self, key: str | None = None) -> Any:
        """Resolve a dot-notated configuration key.

        Parameters
        ----------
        key : str | None
            Dotted setting path or None for the complete configuration.

        Returns
        -------
        Any
            The configuration tree, the requested value, or None for a missing key.
        """
        tree: dict[str, Any] = {
            "database": {
                "default": "sqlite",
                "connections": {
                    "sqlite": {
                        "driver": "sqlite",
                        "database": self._database,
                        "prefix": "",
                    },
                },
            },
            "auth": {"tokens": self._tokens},
        }
        if key is None:
            return tree
        node: Any = tree
        for part in key.split("."):
            if not isinstance(node, dict):
                return None
            node = node.get(part)
            if node is None:
                return None
        return node


class _Identity:
    """Provide an authorizable double owning personal access tokens."""

    __slots__ = ("identifier", "kind")

    def __init__(self, identifier: int, kind: str = "tests.Account") -> None:
        """Store the polymorphic type and the identifier.

        Parameters
        ----------
        identifier : int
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

    def getAuthIdentifierName(self) -> str:
        """Return the attribute holding the identifier.

        Returns
        -------
        str
            The field name ``identifier`` used for authentication.
        """
        return "identifier"

    def getAuthIdentifier(self) -> object:
        """Return the identifier of this identity.

        Returns
        -------
        object
            The identifier assigned to the test identity.
        """
        return self.identifier

    def getAuthPassword(self) -> str:
        """Return an empty hash; tokens never use passwords.

        Returns
        -------
        str
            An empty string because bearer authentication needs no password.
        """
        return ""

    def getAuthorizableType(self) -> str:
        """Return the polymorphic type of this identity.

        Returns
        -------
        str
            The model type used to resolve the token owner.
        """
        return self.kind

    def getAuthorizableId(self) -> object:
        """Return the identifier stored in the token row.

        Returns
        -------
        object
            The owner identifier stored in the token record.
        """
        return self.identifier


class _DirectoryProvider:
    """Provide an identity provider double backed by an in-memory mapping."""

    __slots__ = ("entered", "identities", "released")

    def __init__(self, identities: dict[int, _Identity]) -> None:
        """Store the identities this provider can resolve.

        Parameters
        ----------
        identities : dict[int, _Identity]
            Accounts indexed by their provider identifiers.

        Returns
        -------
        None
            No return value.
        """
        self.identities = identities
        self.entered: asyncio.Event | None = None
        self.released: asyncio.Event | None = None

    async def retrieveById(self, identifier: object) -> _Identity | None:
        """Return the identity registered under the identifier.

        Parameters
        ----------
        identifier : object
            Account identifier to look up.

        Returns
        -------
        _Identity | None
            The registered identity or None if the identifier is unknown.
        """
        if self.entered is not None and self.released is not None:
            self.entered.set()
            await self.released.wait()
        return self.identities.get(int(identifier))

    async def retrieveByCredentials(self, credentials: object) -> _Identity | None:
        """Verify that credential lookup is never used by the token guard.

        Parameters
        ----------
        credentials : object
            Credentials that the token guard must never submit.

        Returns
        -------
        _Identity | None
            None because this provider only looks up token owners by ID.
        """
        return None

    async def validateCredentials(self, identity: object, credentials: object) -> bool:
        """Verify that credential verification is never used by the token guard.

        Parameters
        ----------
        identity : object
            Identity passed to the unexpected verification call.
        credentials : object
            Credentials presented for verification.

        Returns
        -------
        bool
            False because the token provider never accepts password credentials.
        """
        return False


def tokens_table() -> TableDefinition:
    """Build the ``personal_access_tokens`` table used by the tests.

    Returns
    -------
    TableDefinition
        The personal access token schema used by the token repository.
    """
    return build_tokens_table("personal_access_tokens")


def bearer_request(token: str | None) -> SimpleNamespace:
    """Build a request double exposing only the bearer token.

    Parameters
    ----------
    token : str | None
        Bearer token to expose, or None for an anonymous request.

    Returns
    -------
    SimpleNamespace
        A request exposing the supplied bearer token.
    """
    return SimpleNamespace(bearerToken=token)


class TestTokenFunctions(TestCase):
    """Validate the primitives backing personal access tokens."""

    def testSecretsAreUniqueAndUrlSafe(self) -> None:
        """Validate that generated secrets never repeat.

        Reusing a secret would let one client impersonate another.

        Returns
        -------
        None
            No return value.
        """
        secrets_seen = {generate_token_secret(40) for _ in range(200)}
        self.assertEqual(len(secrets_seen), 200)
        for secret in secrets_seen:
            self.assertRegex(secret, r"\A[A-Za-z0-9_-]+\Z")

    def testSecretLengthFollowsTheRequestedEntropy(self) -> None:
        """Validate that the configured entropy reaches the generator.

        More random bytes must produce a longer token.

        Returns
        -------
        None
            No return value.
        """
        short = generate_token_secret(32)
        long = generate_token_secret(64)
        self.assertLess(len(short), len(long))

    def testDigestIsStableAndFixedWidth(self) -> None:
        """Validate the value persisted in the database.

        The digest must be deterministic so lookups are a single index
        hit, and always 64 hexadecimal characters wide.

        Returns
        -------
        None
            No return value.
        """
        digest = hash_token_secret("a-secret")
        self.assertEqual(digest, hash_token_secret("a-secret"))
        self.assertRegex(digest, r"\A[0-9a-f]{64}\Z")
        self.assertNotEqual(digest, hash_token_secret("another-secret"))


class _TokenCase(TestCase):
    """Provide a base case creating the token table on a temporary SQLite file."""

    tokens_config: ClassVar[dict[str, Any]] = {}

    async def asyncSetUp(self) -> None:
        """Create the schema and build the repository.

        Returns
        -------
        None
            No return value.
        """
        self._tmp = tempfile.TemporaryDirectory()
        self.enterContext(self._tmp)
        database = str(Path(self._tmp.name) / "tokens.sqlite")

        self.app = _StubApp(database, self.tokens_config)
        self.manager = ConnectionManager(self.app)
        self._previous_manager = ConnectionResolver._manager
        self.addCleanup(ConnectionResolver.setManager, self._previous_manager)
        ConnectionResolver.setManager(self.manager)
        self.connection = self.manager.connection("sqlite")
        self.addAsyncCleanup(self.manager.disconnect)
        await self.connection.createTable(tokens_table())

        self.db = QueryBuilder(self.manager)
        self.repository = AccessTokenRepository(self.app, self.db)
        self.identity = _Identity(1)


class TestAccessTokenRepository(_TokenCase):
    """
    Verify personal token persistence and validation.

    Use SQLite to exercise token lookup, expiration and revocation.
    """

    async def testTokenDatesUseTheApplicationTimezone(self) -> None:
        """
        Store and present token dates in the application timezone.

        Returns
        -------
        None
            Verify the wall clock stored for both issuance and expiration.
        """
        with patch.object(Clock, "getTimezone", return_value="America/Bogota"):
            local_deadline = Clock.now().add(days=3).naive()
            issued = await self.repository.create(
                self.identity,
                "clock",
                expires_at=local_deadline,
            )
            expected = Clock.fromDatetime(local_deadline)
            self.assertEqual(
                issued.access_token.expires_at.isoformat(),
                expected.isoformat(),
            )
            self.assertEqual(
                issued.access_token.created_at.timezone_name,
                "America/Bogota",
            )
            (row,) = await self.connection.select(
                "SELECT id, created_at, expires_at FROM personal_access_tokens",
            )
            self.assertEqual(datetime.fromisoformat(row["expires_at"]), local_deadline)
            self.assertEqual(
                datetime.fromisoformat(row["created_at"]),
                issued.access_token.created_at.naive(),
            )
            retrieved = await self.repository.findByPlainText(issued.plain_text)
            self.assertEqual(retrieved.created_at, issued.access_token.created_at)
            self.assertEqual(retrieved.expires_at.isoformat(), expected.isoformat())
            self.assertTrue(await self.repository.touch(row["id"]))

    async def testIssuesATokenAndStoresOnlyItsDigest(self) -> None:
        """Validate the core security property of opaque tokens.

        A leaked database row must never expose a usable credential.

        Returns
        -------
        None
            No return value.
        """
        issued = await self.repository.create(self.identity, "ci")

        row = await self.db.table("personal_access_tokens").first()
        self.assertNotEqual(row["token"], issued.plain_text)
        self.assertEqual(row["token"], hash_token_secret(issued.plain_text))
        self.assertEqual(row["tokenable_type"], "tests.Account")
        self.assertEqual(row["tokenable_id"], "1")
        self.assertEqual(issued.access_token.name, "ci")

    async def testTheseSecretNeverAppearsInTheRepresentation(self) -> None:
        """Validate that the plain text stays out of debugging output.

        A token printed in a log would be a credential leak.

        Returns
        -------
        None
            No return value.
        """
        issued = await self.repository.create(self.identity, "ci")
        self.assertNotIn(issued.plain_text, repr(issued))
        self.assertNotIn(issued.plain_text, str(issued.toDict()))
        self.assertNotIn("plain_text", issued.toDict())
        self.assertFalse(hasattr(issued, "__dict__"))
        self.assertFalse(hasattr(issued.access_token, "__dict__"))

    async def testRejectsAnEmptyName(self) -> None:
        """Reject a name that cannot identify an issued credential.

        A nameless token cannot be audited nor revoked with confidence.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(TokenException):
            await self.repository.create(self.identity, "   ")

    async def testResolvesAValidToken(self) -> None:
        """Validate the lookup performed on every API request.

        The presented value is hashed and matched against the index.

        Returns
        -------
        None
            No return value.
        """
        issued = await self.repository.create(self.identity, "ci")

        found = await self.repository.findByPlainText(issued.plain_text)

        self.assertIsNotNone(found)
        self.assertEqual(found.id, issued.access_token.id)
        self.assertEqual(found.tokenable_id, "1")
        self.assertIsNone(found.abilities)

    async def testRejectsAnUnknownToken(self) -> None:
        """Validate that a forged value resolves to nothing.

        Every failure mode answers exactly the same way.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsNone(await self.repository.findByPlainText("forged"))
        self.assertIsNone(await self.repository.findByPlainText(""))

    async def testStoresAndRestoresTheAbilities(self) -> None:
        """Validate the round trip of the token restrictions.

        Abilities must survive the JSON encoding used for storage.

        Returns
        -------
        None
            No return value.
        """
        issued = await self.repository.create(
            self.identity,
            "reader",
            abilities=["users.view", "users.list"],
        )

        found = await self.repository.findByPlainText(issued.plain_text)

        self.assertEqual(
            found.abilities,
            frozenset({"users.view", "users.list"}),
        )

    async def testAnEmptyAbilitySetIsPreserved(self) -> None:
        """Validate that "no ability" differs from "unrestricted".

        Collapsing both would silently widen the token.

        Returns
        -------
        None
            No return value.
        """
        issued = await self.repository.create(
            self.identity,
            "powerless",
            abilities=[],
        )

        found = await self.repository.findByPlainText(issued.plain_text)

        self.assertEqual(found.abilities, frozenset())

    async def testRejectsAnExpiredToken(self) -> None:
        """
        Verify that looking up an expired token yields no token record.

        Returns
        -------
        None
            No return value.
        """
        issued = await self.repository.create(
            self.identity,
            "stale",
            expires_at=datetime.now(UTC) - timedelta(minutes=1),
        )

        self.assertIsNone(
            await self.repository.findByPlainText(issued.plain_text),
        )

    async def testAcceptsATokenThatHasNotExpiredYet(self) -> None:
        """
        Verify that a token remains usable until its expiration.

        Returns
        -------
        None
            No return value.
        """
        issued = await self.repository.create(
            self.identity,
            "fresh",
            expires_at=datetime.now(UTC) + timedelta(hours=1),
        )

        self.assertIsNotNone(
            await self.repository.findByPlainText(issued.plain_text),
        )

    async def testRevokedTokensStopBeingAccepted(self) -> None:
        """Validate immediate revocation.

        Opaque tokens are chosen precisely so revocation is instant.

        Returns
        -------
        None
            No return value.
        """
        issued = await self.repository.create(self.identity, "ci")

        revoked = await self.repository.revoke(issued.access_token.id)

        self.assertTrue(revoked)
        self.assertIsNone(
            await self.repository.findByPlainText(issued.plain_text),
        )

    async def testRevokingTwiceReportsNoFurtherChange(self) -> None:
        """Validate that revocation is idempotent.

        Only the call that actually revoked reports success.

        Returns
        -------
        None
            No return value.
        """
        issued = await self.repository.create(self.identity, "ci")

        self.assertTrue(await self.repository.revoke(issued.access_token.id))
        self.assertFalse(await self.repository.revoke(issued.access_token.id))
        self.assertFalse(await self.repository.revoke(None))

    async def testRevokesEveryTokenOfAnIdentity(self) -> None:
        """Validate the bulk revocation used on password changes.

        Only the tokens of that identity may be affected.

        Returns
        -------
        None
            No return value.
        """
        other = _Identity(2)
        await self.repository.create(self.identity, "one")
        await self.repository.create(self.identity, "two")
        kept = await self.repository.create(other, "kept")

        revoked = await self.repository.revokeAll(self.identity)

        self.assertEqual(revoked, 2)
        self.assertIsNotNone(
            await self.repository.findByPlainText(kept.plain_text),
        )

    async def testSupportsSeveralTokensPerIdentity(self) -> None:
        """Validate that an identity may hold many credentials.

        Each device or integration gets its own revocable token.

        Returns
        -------
        None
            No return value.
        """
        first = await self.repository.create(self.identity, "laptop")
        second = await self.repository.create(self.identity, "phone")

        self.assertNotEqual(first.plain_text, second.plain_text)
        self.assertIsNotNone(
            await self.repository.findByPlainText(first.plain_text),
        )
        self.assertIsNotNone(
            await self.repository.findByPlainText(second.plain_text),
        )

    async def testRecordsTheLastUsage(self) -> None:
        """Validate the audit trail of a token.

        The column starts empty and is filled by a single statement.

        Returns
        -------
        None
            No return value.
        """
        issued = await self.repository.create(self.identity, "ci")
        self.assertIsNone(issued.access_token.last_used_at)

        self.assertTrue(await self.repository.touch(issued.access_token.id))

        row = await self.db.table("personal_access_tokens").first()
        self.assertIsNotNone(row["last_used_at"])

    async def testTouchingAnUnknownTokenIsSafe(self) -> None:
        """Validate the no-op path of the usage update.

        A missing identifier must not raise.

        Returns
        -------
        None
            No return value.
        """
        self.assertFalse(await self.repository.touch(None))

    async def testPurgesExpiredAndRevokedTokens(self) -> None:
        """
        Verify that cleanup removes expired and revoked tokens.

        Returns
        -------
        None
            No return value.
        """
        alive = await self.repository.create(self.identity, "alive")
        expired = await self.repository.create(
            self.identity,
            "expired",
            expires_at=datetime.now(UTC) - timedelta(minutes=1),
        )
        revoked = await self.repository.create(self.identity, "revoked")
        await self.repository.revoke(revoked.access_token.id)

        removed = await self.repository.purgeExpired()

        self.assertEqual(removed, 2)
        rows = await self.db.table("personal_access_tokens").get()
        self.assertEqual(len(rows), 1)
        self.assertIsNotNone(
            await self.repository.findByPlainText(alive.plain_text),
        )
        self.assertIsNone(
            await self.repository.findByPlainText(expired.plain_text),
        )

    async def testCorruptRestrictionsNeverBecomeUnrestricted(self) -> None:
        """Reject corrupt abilities and timestamps instead of widening access.

        Returns
        -------
        None
            No return value.
        """
        for field, value in (
            ("abilities", "invalid-json"),
            ("abilities", "null"),
            ("abilities", '{"users.delete": true}'),
            ("abilities", '[1, "users.view"]'),
        ):
            issued = await self.repository.create(self.identity, "corrupt")
            await (
                self.db.table("personal_access_tokens")
                .where("id", issued.access_token.id)
                .update({field: value})
            )
            self.assertIsNone(
                await self.repository.findByPlainText(issued.plain_text),
            )

    def testMalformedStoredTimestampIsRejected(self) -> None:
        """Reject malformed dates from schemaless drivers at the parser boundary.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(TokenException):
            token_module._as_datetime("not-a-date")

    async def testRejectsMalformedAbilityInputs(self) -> None:
        """Reject strings and non-string abilities at the issuance boundary.

        Returns
        -------
        None
            No return value.
        """
        for abilities in ("users.view", [1], [""], [{}]):
            with self.assertRaises(TokenException):
                await self.repository.create(
                    self.identity,
                    "invalid",
                    abilities=abilities,
                )

    async def testConcurrentCreationKeepsEveryCredentialIndependent(self) -> None:
        """Persist all concurrent tokens with unique secrets and row IDs.

        Returns
        -------
        None
            No return value.
        """
        issued = await asyncio.gather(
            *(
                self.repository.create(self.identity, f"client-{index}")
                for index in range(12)
            ),
        )
        self.assertEqual(len({item.plain_text for item in issued}), 12)
        self.assertEqual(len({item.access_token.id for item in issued}), 12)
        self.assertEqual(await self.db.table("personal_access_tokens").count(), 12)

    async def testConcurrentRevocationHasOneWinner(self) -> None:
        """Allow only one revoker to change an active token.

        Returns
        -------
        None
            No return value.
        """
        issued = await self.repository.create(self.identity, "shared")
        results = await asyncio.gather(
            *(self.repository.revoke(issued.access_token.id) for _ in range(8)),
        )
        self.assertEqual(results.count(True), 1)
        self.assertFalse(await self.repository.touch(issued.access_token.id))

    async def testIssuanceWorksWithoutCachedSchemaMetadata(self) -> None:
        """Recover the token ID after a process restart with a schemaless builder.

        Returns
        -------
        None
            No return value.
        """
        self.connection._compiler = SQLCompiler()
        issued = await self.repository.create(self.identity, "cold")
        self.assertIsNotNone(issued.access_token.id)
        self.assertTrue(await self.repository.revoke(issued.access_token.id))

    async def testRepeatedLocalDeadlineWithColdCompiler(self) -> None:
        """
        Distinguish repeated local expiration times after dropping schema metadata.

        Returns
        -------
        None
            Verify lookup, usage and cleanup at the stored expiration boundary.
        """
        first = datetime(2026, 11, 1, 5, 30, tzinfo=UTC)
        second = first + timedelta(hours=1)
        self.connection._compiler = SQLCompiler()
        with patch.object(Clock, "getTimezone", return_value="America/New_York"):
            boundary = Clock.fromDatetime(first)
            expired = await self.repository.create(
                self.identity,
                "expired",
                expires_at=first,
            )
            valid = await self.repository.create(
                self.identity,
                "valid",
                expires_at=second,
            )
            rows = await self.connection.select(
                "SELECT expires_at, expires_at_us FROM personal_access_tokens "
                "ORDER BY id",
            )
            self.assertNotEqual(rows[0]["expires_at_us"], rows[1]["expires_at_us"])
            self.assertEqual(
                datetime.fromisoformat(rows[0]["expires_at"]).hour,
                datetime.fromisoformat(rows[1]["expires_at"]).hour,
            )
        with (
            patch.object(Clock, "getTimezone", return_value="America/New_York"),
            patch.object(Clock, "now", return_value=boundary),
        ):
            self.assertIsNone(await self.repository.findByPlainText(expired.plain_text))
            self.assertFalse(await self.repository.touch(expired.access_token.id))
            self.assertIsNotNone(
                await self.repository.findByPlainText(valid.plain_text),
            )
            self.assertTrue(await self.repository.touch(valid.access_token.id))
            self.assertEqual(await self.repository.purgeExpired(), 1)


class TestConfiguredTokenExpiration(_TokenCase):
    """
    Verify configured and explicit token lifetimes.

    Use a fixed default lifetime and compare the issued metadata with storage.
    """

    tokens_config: ClassVar[dict[str, Any]] = {"expiration": 60}

    async def testAppliesTheConfiguredLifetime(self) -> None:
        """Validate that tokens expire without an explicit deadline.

        The configuration is the single source of truth for the default.

        Returns
        -------
        None
            No return value.
        """
        issued = await self.repository.create(self.identity, "ci")

        expected = issued.access_token.created_at + timedelta(minutes=60)
        self.assertEqual(issued.access_token.expires_at, expected)
        row = await self.db.table("personal_access_tokens").first()
        self.assertEqual(token_module._as_datetime(row["expires_at"]), expected)

    async def testAnExplicitDeadlineWinsOverTheConfiguration(self) -> None:
        """
        Verify that an explicit deadline overrides the configured lifetime.

        Returns
        -------
        None
            No return value.
        """
        deadline = datetime.now(UTC) + timedelta(days=7)

        issued = await self.repository.create(
            self.identity,
            "long",
            expires_at=deadline,
        )

        self.assertEqual(issued.access_token.expires_at, deadline)


class TestTokenGuard(_TokenCase):
    """
    Verify bearer-token request authentication.

    Exercise token lookup and identity resolution against persisted records.
    """

    async def asyncSetUp(self) -> None:
        """Build the guard on top of the token repository.

        Returns
        -------
        None
            No return value.
        """
        await super().asyncSetUp()
        self.provider = _DirectoryProvider({1: self.identity})
        self.guard = TokenGuard(self.repository, self.provider)

    def testExposesItsConfigurationName(self) -> None:
        """Validate the name used to select the guard.

        The manager resolves guards by this exact string.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(self.guard.name, "token")

    async def testResolvesTheIdentityOwningTheToken(self) -> None:
        """Validate the happy path of API authentication.

        The abilities of the token travel with the result.

        Returns
        -------
        None
            No return value.
        """
        issued = await self.repository.create(
            self.identity,
            "ci",
            abilities=["users.view"],
        )

        result = await self.guard.resolve(bearer_request(issued.plain_text))

        self.assertIsNotNone(result)
        self.assertEqual(result.guard, "token")
        self.assertIs(result.identity, self.identity)
        self.assertEqual(result.abilities, frozenset({"users.view"}))
        self.assertEqual(result.credential_id, issued.access_token.id)

    async def testMarksTheTokenAsUsed(self) -> None:
        """Validate that a successful request updates the audit column.

        This is the only write a read-only API request performs.

        Returns
        -------
        None
            No return value.
        """
        issued = await self.repository.create(self.identity, "ci")

        await self.guard.resolve(bearer_request(issued.plain_text))

        row = await self.db.table("personal_access_tokens").first()
        self.assertIsNotNone(row["last_used_at"])

    async def testRequestsWithoutATokenStayAnonymous(self) -> None:
        """Validate that a missing header is not an error.

        Public API routes must keep working.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsNone(await self.guard.resolve(bearer_request(None)))
        self.assertIsNone(await self.guard.resolve(bearer_request("")))

    async def testUnknownRevokedAndExpiredTokensAreRefused(self) -> None:
        """
        Verify identical authentication results for unusable tokens.

        Returns
        -------
        None
            No return value.
        """
        revoked = await self.repository.create(self.identity, "revoked")
        await self.repository.revoke(revoked.access_token.id)
        expired = await self.repository.create(
            self.identity,
            "expired",
            expires_at=datetime.now(UTC) - timedelta(minutes=1),
        )

        self.assertIsNone(await self.guard.resolve(bearer_request("forged")))
        self.assertIsNone(
            await self.guard.resolve(bearer_request(revoked.plain_text)),
        )
        self.assertIsNone(
            await self.guard.resolve(bearer_request(expired.plain_text)),
        )

    async def testRefusesATokenWhoseOwnerDisappeared(self) -> None:
        """Validate that deleting an account invalidates its tokens.

        The identity provider is the source of truth.

        Returns
        -------
        None
            No return value.
        """
        ghost = _Identity(99)
        issued = await self.repository.create(ghost, "ghost")

        self.assertIsNone(
            await self.guard.resolve(bearer_request(issued.plain_text)),
        )

    async def testRevocationDuringIdentityLookupPreventsAuthentication(self) -> None:
        """Recheck token validity after the identity provider has suspended.

        Returns
        -------
        None
            No return value.
        """
        issued = await self.repository.create(self.identity, "racing")
        self.provider.entered = asyncio.Event()
        self.provider.released = asyncio.Event()
        pending = asyncio.create_task(
            self.guard.resolve(bearer_request(issued.plain_text)),
        )
        try:
            await asyncio.wait_for(self.provider.entered.wait(), 5)
            await self.repository.revoke(issued.access_token.id)
        finally:
            self.provider.released.set()
            await asyncio.wait_for(asyncio.gather(pending, return_exceptions=True), 5)
        self.assertIsNone(pending.result())

    async def testMismatchedIdentityIdentifierIsRefused(self) -> None:
        """Refuse a provider response that belongs to a different owner.

        Returns
        -------
        None
            No return value.
        """
        issued = await self.repository.create(self.identity, "account")
        self.provider.identities[1] = _Identity(2)
        self.assertIsNone(
            await self.guard.resolve(bearer_request(issued.plain_text)),
        )

    async def testRefusesATokenIssuedForAnotherKindOfOwner(self) -> None:
        """Validate the polymorphic guard on the token row.

        A token minted for a team must not authenticate an account.

        Returns
        -------
        None
            No return value.
        """
        issued = await self.repository.create(
            _Identity(1, "tests.Team"),
            "team",
        )

        self.assertIsNone(
            await self.guard.resolve(bearer_request(issued.plain_text)),
        )
