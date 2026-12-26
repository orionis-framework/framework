# ruff: noqa: ANN401, ARG002, PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Preserve dynamic application configuration and hasher override signatures.
"""Exercise identity and session."""

import inspect
import threading
from types import SimpleNamespace
from typing import Any
from orionis.auth.concerns.authenticatable import Authenticatable
from orionis.auth.concerns.authorizable import Authorizable
from orionis.auth.contracts.identity_provider import IIdentityProvider
from orionis.auth.exceptions import AuthException, IdentityProviderException
from orionis.auth.guards.session_guard import SessionGuard
from orionis.auth.identity.provider import ModelIdentityProvider
from orionis.database.connection_manager import ConnectionManager
from orionis.hashing.hash_manager import HashManager
from orionis.hashing.hashers.argon2_hasher import Argon2Hasher
from orionis.orm import BigInteger, Boolean, Model, String
from orionis.orm.resolver import ConnectionResolver
from orionis.orm.schema.table import TableDefinition
from orionis.session.session import Session
from orionis.test import TestCase

# Cheap Argon2 parameters: these tests verify behaviour, not cost.
_HASH_OPTIONS: dict[str, int] = {"memory": 32, "threads": 1, "time": 1}


class Account(Model, Authenticatable, Authorizable):
    """Provide an identity model used by the tests in this module."""

    table = "accounts"
    timestamps = False

    id = BigInteger().primary().autoIncrement()
    email = String(255)
    password = String(255)
    active = Boolean().nullable()


class _StubApp:
    """Provide an application stub exposing the database and auth configuration."""

    def __init__(self, config: dict[str, Any]) -> None:
        """Store the configuration tree the stub answers from.

        Parameters
        ----------
        config : dict[str, Any]
            Nested settings exposed by the application double.

        Returns
        -------
        None
            No return value.
        """
        self._config = config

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
        if key is None:
            return self._config
        node: Any = self._config
        for part in key.split("."):
            if not isinstance(node, dict):
                return None
            node = node.get(part)
            if node is None:
                return None
        return node


def build_app(**auth: object) -> _StubApp:
    """Build an application stub wired to an in-memory SQLite database.

    Parameters
    ----------
    **auth : object
        Arguments forwarded to the wrapped callable.

    Returns
    -------
    _StubApp
        An application configured for account authentication against SQLite.
    """
    identity = {
        "model": f"{__name__}.Account",
        "username": "email",
        "password": "password",
    }
    identity.update(auth.pop("identity", {}))
    return _StubApp(
        {
            "database": {
                "default": "sqlite",
                "connections": {
                    "sqlite": {
                        "driver": "sqlite",
                        "database": ":memory:",
                        "prefix": "",
                    },
                },
            },
            "hashing": {"driver": "argon2", "argon2": _HASH_OPTIONS},
            "auth": {
                "default": "session",
                "identity": identity,
                "session": {"key": "_auth_identifier", "redirect_to": None},
                "tokens": {},
                **auth,
            },
        },
    )


def accounts_table() -> TableDefinition:
    """Build the physical ``accounts`` table.

    Returns
    -------
    TableDefinition
        The accounts schema with an auto-incrementing primary key.
    """
    columns = {
        "id": BigInteger().primary().autoIncrement(),
        "email": String(255),
        "password": String(255),
        "active": Boolean().nullable(),
    }
    for name, column in columns.items():
        column.name = name
    return TableDefinition(name="accounts", columns=columns, primary_key="id")


def fake_request(session: Session | None) -> SimpleNamespace:
    """Build a request double exposing only ``state.session``.

    Parameters
    ----------
    session : Session | None
        Session attached to the request state.

    Returns
    -------
    SimpleNamespace
        A request whose state carries the session when one was supplied.
    """
    state = SimpleNamespace()
    if session is not None:
        state.session = session
    return SimpleNamespace(state=state)


class _RecordingHasher:
    """Provide a hashing double recording every call made by the provider."""

    __slots__ = ("checked", "hashed")

    def __init__(self) -> None:
        """Start with empty call journals.

        Returns
        -------
        None
            No return value.
        """
        self.hashed: list[str] = []
        self.checked: list[tuple[str, str]] = []

    async def make(self, value: str, **_: object) -> str:
        """Record the hashing of a value and return a marker.

        Parameters
        ----------
        value : str
            Plain text passed to the hashing service.
        **_ : object
            Arguments forwarded to the wrapped callable.

        Returns
        -------
        str
            The input prefixed with ``hashed:`` to simulate a password digest.
        """
        self.hashed.append(value)
        return f"hashed:{value}"

    async def check(self, value: str, hashed: str) -> bool:
        """Record a verification and answer against the marker.

        Parameters
        ----------
        value : str
            Plain text supplied for verification.
        hashed : str
            Stored marker used for the comparison.

        Returns
        -------
        bool
            True when the hash matches the marker for the supplied value.
        """
        self.checked.append((value, hashed))
        return hashed == f"hashed:{value}"


class _ThreadRecordingArgon2(Argon2Hasher):
    """Record which thread performs Argon2 hashing."""

    __slots__ = ("thread_ids",)

    def __init__(self) -> None:
        """Start with an empty journal of worker threads.

        Returns
        -------
        None
            No return value.
        """
        super().__init__(**_HASH_OPTIONS)
        self.thread_ids: list[int] = []

    def _check(self, value: str, hashed: str) -> bool:
        """Record the executing thread before verifying.

        Parameters
        ----------
        value : str
            Plain text supplied for verification.
        hashed : str
            Stored marker used for the comparison.

        Returns
        -------
        bool
            The verification result from the parent hasher on the recorded thread.
        """
        self.thread_ids.append(threading.get_ident())
        return super()._check(value, hashed)


class _InputRejectingHasher(_RecordingHasher):
    """Model a native password backend rejecting an invalid input value."""

    __slots__ = ()

    async def check(self, value: str, hashed: str) -> bool:
        """Raise a backend input error that must not escape authentication.

        Parameters
        ----------
        value : str
            Submitted password.
        hashed : str
            Stored hash for the simulated comparison.

        Returns
        -------
        bool
            Verification result, unavailable when the backend rejects its input.

        Raises
        ------
        ValueError
            Raised when the helper reaches this failure path.
        """
        error_msg = "invalid password input"
        raise ValueError(error_msg)


class TestModelIdentityProvider(TestCase):
    """Validate identity lookup and password verification."""

    async def asyncSetUp(self) -> None:
        """Create the schema and seed a single account.

        Returns
        -------
        None
            No return value.
        """
        self.app = build_app()
        self.manager = ConnectionManager(self.app)
        self._previous_manager = ConnectionResolver._manager
        self.addCleanup(ConnectionResolver.setManager, self._previous_manager)
        ConnectionResolver.setManager(self.manager)
        self.connection = self.manager.connection("sqlite")
        self.addAsyncCleanup(self.manager.disconnect)
        await self.connection.createTable(accounts_table())

        self.hasher = HashManager(self.app)
        self.provider = ModelIdentityProvider(self.app, self.hasher)
        self.hashed = await self.hasher.make("secret")
        await Account.create(
            {
                "email": "ada@orionis.dev",
                "password": self.hashed,
                "active": True,
            },
        )

    def testResolvesTheConfiguredModel(self) -> None:
        """Validate that the dotted path in configuration is imported.

        The framework never imports the application identity directly, so
        the provider must resolve and memoise the class itself.

        Returns
        -------
        None
            No return value.
        """
        self.assertIs(self.provider.model(), Account)
        self.assertIs(self.provider.model(), Account)

    def testRejectsAModelThatIsNotAuthenticatable(self) -> None:
        """Validate that a model without the mixin is refused.

        Accepting it would fail much later, when the guard asks for the
        password hash of an object that cannot answer.

        Returns
        -------
        None
            No return value.
        """
        app = build_app(identity={"model": "orionis.orm.model.Model"})
        provider = ModelIdentityProvider(app, self.hasher)
        with self.assertRaises(IdentityProviderException):
            provider.model()

    def testRejectsAnUnimportableModel(self) -> None:
        """Validate that a broken dotted path raises a module error.

        The failure must be an authentication error, not a bare
        ``ImportError`` leaking from the framework internals.

        Returns
        -------
        None
            No return value.
        """
        app = build_app(identity={"model": "does.not.exist.Identity"})
        provider = ModelIdentityProvider(app, self.hasher)
        with self.assertRaises(IdentityProviderException):
            provider.model()

    async def testRetrievesAnIdentityByItsIdentifier(self) -> None:
        """Validate the lookup used to restore a session.

        The session only stores the primary key, so the provider must be
        able to rebuild the identity from it.

        Returns
        -------
        None
            No return value.
        """
        identity = await self.provider.retrieveById(1)
        self.assertIsNotNone(identity)
        self.assertEqual(identity.email, "ada@orionis.dev")

    async def testReturnsNoneForAnUnknownIdentifier(self) -> None:
        """Validate that a stale identifier resolves to nothing.

        A deleted account must not keep its session alive.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsNone(await self.provider.retrieveById(999))
        self.assertIsNone(await self.provider.retrieveById(None))

    async def testRetrievesAnIdentityByItsCredentials(self) -> None:
        """Validate that lookup uses the configured username field.

        Only the public credential participates in the lookup; the secret
        is verified separately.

        Returns
        -------
        None
            No return value.
        """
        identity = await self.provider.retrieveByCredentials(
            {
                "email": "ada@orionis.dev",
            },
        )
        self.assertIsNotNone(identity)
        self.assertEqual(identity.getAuthIdentifier(), 1)

    async def testReturnsNoneWhenTheUsernameIsMissing(self) -> None:
        """Validate that an incomplete payload never hits the database.

        A missing or non textual username cannot match anything.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsNone(await self.provider.retrieveByCredentials({}))
        self.assertIsNone(
            await self.provider.retrieveByCredentials({"email": 42}),
        )

    async def testValidatesTheCorrectPassword(self) -> None:
        """Validate that verification delegates to the hashing module.

        Authentication must never compare passwords by hand.

        Returns
        -------
        None
            No return value.
        """
        identity = await self.provider.retrieveById(1)
        granted = await self.provider.validateCredentials(
            identity,
            {"password": "secret"},
        )
        self.assertTrue(granted)

    def testCredentialVerificationIsASingleCoroutine(self) -> None:
        """Validate that verification is one awaitable entry point.

        A synchronous implementation would let a caller hand it to
        ``asyncio.to_thread`` and read the unawaited coroutine as a truthy
        answer, accepting every password.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(
            inspect.iscoroutinefunction(IIdentityProvider.validateCredentials),
        )
        self.assertTrue(
            inspect.iscoroutinefunction(
                ModelIdentityProvider.validateCredentials,
            ),
        )

    async def testRejectsAWrongPassword(self) -> None:
        """Validate that a mismatching secret is refused.

        The stored hash must remain the only source of truth.

        Returns
        -------
        None
            No return value.
        """
        identity = await self.provider.retrieveById(1)
        granted = await self.provider.validateCredentials(
            identity,
            {"password": "wrong"},
        )
        self.assertFalse(granted)

    async def testRejectsAnUnknownIdentityWithoutSkippingTheHashing(
        self,
    ) -> None:
        """Validate that a missing identity still burns hashing work.

        Returning early would let an attacker enumerate accounts by
        measuring the response time.

        Returns
        -------
        None
            No return value.
        """
        hasher = _RecordingHasher()
        provider = ModelIdentityProvider(self.app, hasher)

        granted = await provider.validateCredentials(None, {"password": "secret"})

        self.assertFalse(granted)
        self.assertEqual(hasher.hashed, ["secret"])
        self.assertEqual(hasher.checked, [])

    async def testRejectsAnEmptyPassword(self) -> None:
        """Validate that a blank secret never reaches the hasher.

        An empty password is a malformed request, not a candidate.

        Returns
        -------
        None
            No return value.
        """
        identity = await self.provider.retrieveById(1)
        self.assertFalse(await self.provider.validateCredentials(identity, {}))
        self.assertFalse(
            await self.provider.validateCredentials(identity, {"password": ""}),
        )

    async def testBackendInputErrorsAreInvalidCredentials(self) -> None:
        """Deny native backend input errors without exposing password material.

        Returns
        -------
        None
            No return value.
        """
        identity = await self.provider.retrieveById(1)
        provider = ModelIdentityProvider(self.app, _InputRejectingHasher())
        self.assertFalse(
            await provider.validateCredentials(identity, {"password": "invalid"}),
        )
        self.assertFalse(
            await provider.validateCredentials(None, {"password": "x" * 5000}),
        )


class TestSessionGuard(TestCase):
    """Validate the web authentication lifecycle."""

    async def asyncSetUp(self) -> None:
        """Create the schema, seed an account and build the guard.

        Returns
        -------
        None
            No return value.
        """
        self.app = build_app()
        self.manager = ConnectionManager(self.app)
        self._previous_manager = ConnectionResolver._manager
        self.addCleanup(ConnectionResolver.setManager, self._previous_manager)
        ConnectionResolver.setManager(self.manager)
        self.connection = self.manager.connection("sqlite")
        self.addAsyncCleanup(self.manager.disconnect)
        await self.connection.createTable(accounts_table())

        self.hasher = HashManager(self.app)
        self.provider = ModelIdentityProvider(self.app, self.hasher)
        self.guard = SessionGuard(self.app, self.provider)
        await Account.create(
            {
                "email": "ada@orionis.dev",
                "password": await self.hasher.make("secret"),
                "active": True,
            },
        )

    def testExposesItsConfigurationName(self) -> None:
        """Validate the name used to select the guard.

        The manager resolves guards by this exact string.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(self.guard.name, "session")

    async def testAttemptAuthenticatesValidCredentials(self) -> None:
        """Validate the happy path of a web login.

        The identity is returned and remembered in the session.

        Returns
        -------
        None
            No return value.
        """
        session = Session()
        request = fake_request(session)

        identity = await self.guard.attempt(
            request,
            {"email": "ada@orionis.dev", "password": "secret"},
        )

        self.assertIsNotNone(identity)
        self.assertEqual(session.get("_auth_identifier"), "1")

    async def testAttemptRotatesTheSessionIdentifier(self) -> None:
        """Validate the protection against session fixation.

        A value planted before the login must stop being valid.

        Returns
        -------
        None
            No return value.
        """
        session = Session()
        session.put("planted", "value")
        self.assertFalse(session.wantsRegenerate)

        await self.guard.attempt(
            fake_request(session),
            {"email": "ada@orionis.dev", "password": "secret"},
        )

        self.assertTrue(session.wantsRegenerate)

    async def testAttemptRejectsAWrongPassword(self) -> None:
        """Validate that a bad secret leaves the session anonymous.

        Nothing must be written when the credentials do not match.

        Returns
        -------
        None
            No return value.
        """
        session = Session()
        identity = await self.guard.attempt(
            fake_request(session),
            {"email": "ada@orionis.dev", "password": "wrong"},
        )

        self.assertIsNone(identity)
        self.assertIsNone(session.get("_auth_identifier"))

    async def testAttemptRejectsAnUnknownIdentity(self) -> None:
        """Validate that a missing account is refused like a bad secret.

        The caller cannot tell the two failures apart.

        Returns
        -------
        None
            No return value.
        """
        session = Session()
        identity = await self.guard.attempt(
            fake_request(session),
            {"email": "ghost@orionis.dev", "password": "secret"},
        )

        self.assertIsNone(identity)
        self.assertIsNone(session.get("_auth_identifier"))

    async def testResolveRestoresTheIdentityFromTheSession(self) -> None:
        """Validate the per request restoration of a logged in user.

        The identifier and password fingerprint travel in the session.

        Returns
        -------
        None
            No return value.
        """
        session = Session()
        self.guard.login(fake_request(session), await self.provider.retrieveById(1))

        result = await self.guard.resolve(fake_request(session))

        self.assertIsNotNone(result)
        self.assertEqual(result.guard, "session")
        self.assertEqual(result.identity.getAuthIdentifier(), 1)
        self.assertIsNone(result.abilities)

    async def testResolveReturnsNoneWithoutSession(self) -> None:
        """Validate that API routes without a session stay anonymous.

        The guard must not explode outside the web pipeline.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsNone(await self.guard.resolve(fake_request(None)))

    async def testResolveReturnsNoneForAnEmptySession(self) -> None:
        """Validate that a fresh visitor is a guest.

        No identifier means nothing to restore.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsNone(await self.guard.resolve(fake_request(Session())))

    async def testResolveCleansUpAStaleIdentifier(self) -> None:
        """Validate that a deleted account clears the session key.

        Leaving the key would retry the same failing lookup forever.

        Returns
        -------
        None
            No return value.
        """
        session = Session()
        session.put("_auth_identifier", 999)

        result = await self.guard.resolve(fake_request(session))

        self.assertIsNone(result)
        self.assertIsNone(session.get("_auth_identifier"))

    async def testLoginRequiresASession(self) -> None:
        """Validate that logging in without a session fails loudly.

        Silently doing nothing would look like a successful login.

        Returns
        -------
        None
            No return value.
        """
        identity = await self.provider.retrieveById(1)
        with self.assertRaises(AuthException):
            self.guard.login(fake_request(None), identity)

    async def testLogoutInvalidatesTheSession(self) -> None:
        """Validate that logging out destroys the session entirely.

        Only forgetting the key would leave the rest of the payload alive.

        Returns
        -------
        None
            No return value.
        """
        session = Session()
        session.put("_auth_identifier", 1)
        session.put("cart", ["book"])
        session.put("_csrf_token", "previous-csrf-value")
        request = fake_request(session)
        request.state.csrf_token = session.get("_csrf_token")

        await self.guard.logout(request)

        self.assertTrue(session.invalidated)
        self.assertEqual(session.all(), {})
        self.assertIsNone(request.state.csrf_token)

    async def testLogoutWithoutSessionIsANoOperation(self) -> None:
        """Validate that logging out is safe outside the web pipeline.

        A request without a session is already anonymous.

        Returns
        -------
        None
            No return value.
        """
        await self.guard.logout(fake_request(None))

    async def testPasswordVerificationRunsOutsideTheEventLoopThread(self) -> None:
        """Verify a password and record the thread that ran the hasher.

        Validates that the expensive comparison never blocks the event
        loop serving the HTTP request.

        Returns
        -------
        None
            No return value.
        """
        driver = _ThreadRecordingArgon2()
        hasher = HashManager(self.app)
        hasher._drivers["argon2"] = driver
        guard = SessionGuard(self.app, ModelIdentityProvider(self.app, hasher))

        await guard.attempt(
            fake_request(Session()),
            {"email": "ada@orionis.dev", "password": "secret"},
        )

        self.assertEqual(len(driver.thread_ids), 1)
        self.assertNotIn(threading.get_ident(), driver.thread_ids)

    async def testLoginRotatesCsrfAndPreservesUnrelatedSessionData(self) -> None:
        """Rotate security credentials without losing the visitor's payload.

        Returns
        -------
        None
            No return value.
        """
        identity = await self.provider.retrieveById(1)
        session = Session()
        previous = "previous-csrf-value"
        session.put("_csrf_token", previous)
        session.put("cart", ["book"])
        request = fake_request(session)
        self.guard.login(request, identity)
        self.assertNotEqual(session.get("_csrf_token"), previous)
        self.assertEqual(request.state.csrf_token, session.get("_csrf_token"))
        self.assertEqual(session.get("cart"), ["book"])

    def testLoginRejectsAnUnsavedIdentity(self) -> None:
        """Do not authenticate a model whose primary key has not been assigned.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(AuthException):
            self.guard.login(fake_request(Session()), Account())
