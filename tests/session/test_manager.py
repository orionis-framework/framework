# ruff: noqa: ARG002, PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Keep collaborator method signatures while ignoring unused stub inputs.
"""Exercise ``orionis.session.manager``."""

import asyncio
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from aiocache import SimpleMemoryCache
from orionis.cache.repository import CacheRepository
from orionis.cache.serializers.json import MsgspecSerializer
from orionis.cache.stores.file import FileCacheBackend
from orionis.database.connection_manager import ConnectionManager
from orionis.http.layer.web.start_session import StartSessionMiddleware
from orionis.http.responses import JSONResponse
from orionis.orm.resolver import ConnectionResolver
from orionis.session.contracts.session import ISession
from orionis.session.entities.record import SessionRecord
from orionis.session.manager import SessionManager
from orionis.session.session import Session
from orionis.session.stores.cache import CacheSessionStore
from orionis.session.stores.database import DatabaseSessionStore
from orionis.session.stores.file import FileSessionStore
from orionis.session.stores.memory import MemorySessionStore
from orionis.test import TestCase


class _FakeCacheRepository:
    """Provide a minimal in-memory stand-in for ICacheRepository."""

    def __init__(self) -> None:
        """Initialize the test double with its configured state.

        Returns
        -------
        None
            No return value.
        """
        self.data: dict[str, object] = {}

    async def get(self, key: str) -> object:
        """Return a cached value by key.

        Parameters
        ----------
        key : str
            Cache key identifying the stored session.

        Returns
        -------
        object
            The cached session value or None for an unknown key.
        """
        return self.data.get(key)

    async def set(self, key: str, value: object, ttl: float | None = None) -> bool:
        """Store a cache value under its key.

        Parameters
        ----------
        key : str
            Cache key under which to store the session.
        value : object
            Session payload supplied to the cache.
        ttl : float | None
            Lifetime in seconds or None for no expiration.

        Returns
        -------
        bool
            True after storing the session value in memory.
        """
        self.data[key] = value
        return True

    async def delete(self, key: str) -> bool:
        """Remove a cached value and report whether it existed.

        Parameters
        ----------
        key : str
            Cache key identifying the session to remove.

        Returns
        -------
        bool
            True when removal retrieves a value other than None.
        """
        return self.data.pop(key, None) is not None


class _FakeCacheManager:
    """Fake ICacheManager exposing only the store() factory method."""

    def __init__(self) -> None:
        """Initialize the test double with its configured state.

        Returns
        -------
        None
            No return value.
        """
        self.repository = _FakeCacheRepository()

    def store(self, name: str | None = None) -> _FakeCacheRepository:
        """Record the requested cache store.

        Parameters
        ----------
        name : str | None
            Cache store name or None to select the default.

        Returns
        -------
        _FakeCacheRepository
            The fake repository associated with the recorded store selection.
        """
        self.requested_store = name
        return self.repository


class _StubDatabaseApp:
    """Provide an application stub exposing an in-memory SQLite configuration."""

    def config(self, key: str) -> dict[str, object]:
        """Return session configuration for the requested key.

        Parameters
        ----------
        key : str
            Session setting requested by the manager.

        Returns
        -------
        dict[str, object]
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


def _make_config(overrides: dict[str, object] | None = None) -> dict[str, object]:
    """
    Build a complete session configuration payload.

    Parameters
    ----------
    overrides : dict[str, object] | None
        Entries replacing the defaults.

    Returns
    -------
    dict[str, object]
        Configuration mapping accepted by the session entity.
    """
    config: dict[str, object] = {
        "driver": "memory",
        "lifetime": 120,
        "expire_on_close": False,
        "files": "storage/framework/sessions",
        "connection": None,
        "table": "sessions",
        "cache": None,
        "cookie": "sessionid",
        "path": "/",
        "domain": None,
        "secure": False,
        "http_only": True,
        "same_site": "lax",
        "partitioned": False,
    }
    if overrides:
        config.update(overrides)
    return config


class _FakeRequest:
    """Request stub exposing only the cookie jar the manager reads."""

    def __init__(self, cookies: dict[str, str] | None = None) -> None:
        """Initialize the test double with its configured state.

        Parameters
        ----------
        cookies : dict[str, str] | None
            Cookie names and values received with the request.

        Returns
        -------
        None
            No return value.
        """
        self.cookies: dict[str, str] = cookies if cookies is not None else {}
        self.state = SimpleNamespace()
        self.method = "POST"


class _RecordingCatch:
    """Turn a controller failure into a normal framework response."""

    __slots__ = ()

    async def exception(self, error: Exception, request: object) -> JSONResponse:
        """Return an error response for the middleware lifecycle probe.

        Parameters
        ----------
        error : Exception
            Exception raised during request processing.
        request : object
            Request that failed in the middleware pipeline.

        Returns
        -------
        JSONResponse
            An HTTP 500 JSON response with the request failure message.
        """
        return JSONResponse(content={"message": "Request failed"}, status_code=500)


class _FakeResponse:
    """Provide a response stub recording cookie mutations issued by the manager."""

    def __init__(self) -> None:
        """Initialize the test double with its configured state.

        Returns
        -------
        None
            No return value.
        """
        self.set_calls: list[tuple[str, str, dict[str, object]]] = []
        self.delete_calls: list[tuple[str, dict[str, object]]] = []

    def setCookie(self, name: str, value: str, **options: object) -> None:
        """Record a cookie written by the response double.

        Parameters
        ----------
        name : str
            Name of the cookie set on the response.
        value : str
            Cookie value written by the session manager.
        **options : object
            Arguments passed to the wrapped callable.

        Returns
        -------
        None
            No return value.
        """
        self.set_calls.append((name, value, options))

    def deleteCookie(self, name: str, **options: object) -> None:
        """Record a cookie removed by the response double.

        Parameters
        ----------
        name : str
            Name of the cookie scheduled for removal.
        **options : object
            Arguments passed to the wrapped callable.

        Returns
        -------
        None
            No return value.
        """
        self.delete_calls.append((name, options))


class _FakeApplication:
    """Provide an application stub providing config, base path and instance binding."""

    def __init__(self, config: dict[str, object], base_path: Path) -> None:
        """Initialize the test double with its configured state.

        Parameters
        ----------
        config : dict[str, object]
            Session configuration exposed by the application.
        base_path : Path
            Application root used to resolve session storage.

        Returns
        -------
        None
            No return value.
        """
        self._config = config
        self.basePath = base_path
        self.bindings: list[tuple[object, object]] = []

    def config(self, key: str, default: object = None) -> object:
        """Return session configuration for the requested key.

        Parameters
        ----------
        key : str
            Session setting requested by the manager.
        default : object
            Fallback returned when the session setting is absent.

        Returns
        -------
        object
            The session settings or the supplied fallback for any other key.
        """
        return self._config if key == "session" else default

    def instance(self, abstract: object, instance: object, **_options: object) -> bool:
        """Record the object bound to the application.

        Parameters
        ----------
        abstract : object
            Contract under which the session is registered.
        instance : object
            Session object bound to the active request.
        **_options : object
            Arguments passed to the wrapped callable.

        Returns
        -------
        bool
            True after recording the service contract and its bound instance.
        """
        self.bindings.append((abstract, instance))
        return True


class _RecordingStore:
    """Record each call the session manager makes to the store."""

    def __init__(self, record: SessionRecord | None = None) -> None:
        """Initialize the test double with its configured state.

        Parameters
        ----------
        record : SessionRecord | None
            Initial session record exposed by the store.

        Returns
        -------
        None
            No return value.
        """
        self.record = record
        self.written: list[SessionRecord] = []
        self.deleted: list[str] = []
        self.read_ids: list[str] = []

    async def read(self, session_id: str) -> SessionRecord | None:
        """Return the stored session record.

        Parameters
        ----------
        session_id : str
            Session identifier requested by the manager.

        Returns
        -------
        SessionRecord | None
            The configured session record or None for a simulated miss.
        """
        self.read_ids.append(session_id)
        return self.record

    async def write(self, record: SessionRecord) -> None:
        """Record the session record written by the manager.

        Parameters
        ----------
        record : SessionRecord
            New session record submitted to the store.

        Returns
        -------
        None
            No return value.
        """
        self.written.append(record)

    async def update(self, record: SessionRecord) -> bool:
        """Record the updated session record.

        Parameters
        ----------
        record : SessionRecord
            Session state supplied by the update operation.

        Returns
        -------
        bool
            True after adding the session record to the write log.
        """
        self.written.append(record)
        return True

    async def delete(self, session_id: str) -> bool:
        """Remove a cached value and report whether it existed.

        Parameters
        ----------
        session_id : str
            Identifier of the session to remove.

        Returns
        -------
        bool
            True after recording the session ID requested for deletion.
        """
        self.deleted.append(session_id)
        return True

    async def gc(self) -> None:
        """Leave garbage collection unimplemented in this store double.

        Returns
        -------
        None
            No return value.
        """
        return


class TestSessionManager(TestCase):
    """Test the request-scoped SessionManager coordinator."""

    def setUp(self) -> None:
        """
        Create an isolated temporary base path before each test.

        Returns
        -------
        None
            No return value.
        """
        self._tmp = tempfile.TemporaryDirectory()
        self.enterContext(self._tmp)
        self._base_path = Path(self._tmp.name)

    def _makeManager(
        self,
        overrides: dict[str, object] | None = None,
        cache: _FakeCacheManager | None = None,
    ) -> tuple[SessionManager, _FakeApplication]:
        """
        Build a manager wired to stubbed collaborators.

        Parameters
        ----------
        overrides : dict[str, object] | None
            Session configuration entries overriding the defaults.
        cache : _FakeCacheManager | None
            Cache manager used by the cache driver.

        Returns
        -------
        tuple[SessionManager, _FakeApplication]
            The manager under test and the application stub it uses.
        """
        config: dict[str, object] = _make_config(overrides)
        app = _FakeApplication(config, self._base_path)
        manager = SessionManager(app, cache or _FakeCacheManager())
        return manager, app

    # ── Store resolution ─────────────────────────────────────────────────────

    def testMemoryDriverResolvesToMemoryStore(self) -> None:
        """Select the in-memory store for the memory driver.

        Validates the default driver never touches disk or the database.

        Returns
        -------
        None
            No return value.
        """
        manager, _ = self._makeManager()
        self.assertIsInstance(manager._store, MemorySessionStore)

    def testFileDriverResolvesToFileStore(self) -> None:
        """Select the filesystem store for the file driver.

        Validates that the configured directory is resolved relative to
        the application base path.

        Returns
        -------
        None
            No return value.
        """
        manager, _ = self._makeManager({"driver": "file", "files": "sessions"})
        self.assertIsInstance(manager._store, FileSessionStore)
        self.assertTrue((self._base_path / "sessions").is_dir())

    def testCacheDriverResolvesToCacheStore(self) -> None:
        """Select the cache-backed store for the cache driver.

        Validates that the configured store name is forwarded to the
        cache manager.

        Returns
        -------
        None
            No return value.
        """
        cache = _FakeCacheManager()
        manager, _ = self._makeManager({"driver": "cache", "cache": "redis"}, cache)
        self.assertIsInstance(manager._store, CacheSessionStore)
        self.assertEqual(cache.requested_store, "redis")

    # ── Cookie configuration ─────────────────────────────────────────────────

    def testCookieMaxAgeDerivesFromLifetime(self) -> None:
        """Convert the configured lifetime into cookie seconds.

        Validates that a 120-minute lifetime yields a 7200-second cookie.

        Returns
        -------
        None
            No return value.
        """
        manager, _ = self._makeManager({"lifetime": 120})
        self.assertEqual(manager._cookie_max_age, 7200)

    def testExpireOnCloseOmitsMaxAge(self) -> None:
        """Produce a browser-session cookie when expire_on_close is set.

        Validates that no Max-Age is emitted so the cookie dies with the
        browser session.

        Returns
        -------
        None
            No return value.
        """
        manager, _ = self._makeManager({"expire_on_close": True})
        self.assertIsNone(manager._cookie_max_age)

    def testSameSitePolicyIsStoredAsPlainValue(self) -> None:
        """Unwrap the SameSite enum into its header value.

        Validates that the cookie writer receives a plain string.

        Returns
        -------
        None
            No return value.
        """
        manager, _ = self._makeManager({"same_site": "strict"})
        self.assertEqual(manager._cookie_same_site, "strict")

    # ── start ────────────────────────────────────────────────────────────────

    async def testStartWithoutCookieReturnsLazySession(self) -> None:
        """Return a blank lazy session when no cookie is present.

        Validates that anonymous traffic never hits the backing store.

        Returns
        -------
        None
            No return value.
        """
        manager, _ = self._makeManager()
        store = _RecordingStore()
        manager._store = store

        session = await manager.start(_FakeRequest())

        self.assertFalse(session.started)
        self.assertIsNone(session.id)
        self.assertEqual(store.read_ids, [])

    async def testStartRestoresRecordFromStore(self) -> None:
        """Rebuild the session from the stored record.

        Validates that the identifier and payload survive a round trip.

        Returns
        -------
        None
            No return value.
        """
        manager, _ = self._makeManager()
        manager._store = _RecordingStore(
            SessionRecord(
                id="abc",
                data={"user_id": 7},
                expires_at=datetime.now(UTC) + timedelta(hours=1),
            ),
        )

        session = await manager.start(_FakeRequest({"sessionid": "abc"}))

        self.assertEqual(session.id, "abc")
        self.assertEqual(session.get("user_id"), 7)
        self.assertTrue(session.started)
        self.assertFalse(session.isNew)

    async def testStartWithUnknownCookieReturnsLazySession(self) -> None:
        """Fall back to a blank session when the record is gone.

        Validates that an expired or forged cookie cannot resurrect data.

        Returns
        -------
        None
            No return value.
        """
        manager, _ = self._makeManager()
        store = _RecordingStore()
        manager._store = store

        session = await manager.start(_FakeRequest({"sessionid": "ghost"}))

        self.assertEqual(store.read_ids, ["ghost"])
        self.assertIsNone(session.id)
        self.assertFalse(session.started)

    async def testStartAgesFlashData(self) -> None:
        """Advance the flash lifecycle on restore.

        Validates that values flashed in the previous request are still
        readable exactly once.

        Returns
        -------
        None
            No return value.
        """
        manager, _ = self._makeManager()
        manager._store = _RecordingStore(
            SessionRecord(
                id="abc",
                data={"_flash_new": {"success": "Saved"}},
                expires_at=datetime.now(UTC) + timedelta(hours=1),
            ),
        )

        session = await manager.start(_FakeRequest({"sessionid": "abc"}))

        self.assertEqual(session.getFlash("success"), "Saved")
        self.assertIn("_flash_old", session.all())

    async def testStartRegistersSessionUnderItsContract(self) -> None:
        """Bind the active session into the container.

        Validates that a single binding is issued, keyed by ISession, so
        globals and facades can resolve it.

        Returns
        -------
        None
            No return value.
        """
        manager, app = self._makeManager()
        manager._store = _RecordingStore()

        session = await manager.start(_FakeRequest())

        self.assertEqual(app.bindings, [(ISession, session)])

    # ── save ─────────────────────────────────────────────────────────────────

    async def testSaveIsNoOpForUnusedSession(self) -> None:
        """Skip persistence and cookies for untouched sessions.

        Validates that read-only traffic issues no Set-Cookie header.

        Returns
        -------
        None
            No return value.
        """
        manager, _ = self._makeManager()
        store = _RecordingStore()
        manager._store = store
        response = _FakeResponse()

        await manager.save(response, Session())

        self.assertEqual(store.written, [])
        self.assertEqual(response.set_calls, [])

    async def testSavePersistsDirtySessionAndSetsCookie(self) -> None:
        """Write the record and emit the cookie for a used session.

        Validates that the persisted payload matches the session data
        and the dirty flag is cleared afterwards.

        Returns
        -------
        None
            No return value.
        """
        manager, _ = self._makeManager()
        store = _RecordingStore()
        manager._store = store
        session = Session()
        session.put("user_id", 7)
        response = _FakeResponse()

        await manager.save(response, session)

        self.assertEqual(len(store.written), 1)
        self.assertEqual(store.written[0].data, {"user_id": 7})
        self.assertFalse(session.dirty)
        self.assertEqual(response.set_calls[0][0], "sessionid")
        self.assertEqual(response.set_calls[0][1], session.id)

    async def testCleanSessionsRenewServerAndCookieExpiryTogether(self) -> None:
        """Renew the server-side expiry before refreshing the cookie.

        Validate that a clean request cannot extend only the browser's deadline.

        Returns
        -------
        None
            No return value.
        """
        manager, _ = self._makeManager()
        store = _RecordingStore()
        manager._store = store
        session = Session(id="abc", data={}, started=True, is_new=False)
        response = _FakeResponse()

        await manager.save(response, session)

        self.assertEqual(len(store.written), 1)
        self.assertEqual(len(response.set_calls), 1)

    async def testSavePersistsExpiryFromConfiguredLifetime(self) -> None:
        """Stamp the record with the configured lifetime.

        Validates that expires_at lands within the expected window.

        Returns
        -------
        None
            No return value.
        """
        manager, _ = self._makeManager({"lifetime": 10})
        store = _RecordingStore()
        manager._store = store
        session = Session()
        session.put("a", 1)

        fixed_now = datetime(2030, 1, 1, tzinfo=UTC)
        with patch("orionis.session.manager.datetime") as clock:
            clock.now.return_value = fixed_now
            await manager.save(_FakeResponse(), session)

        self.assertEqual(store.written[0].expires_at, fixed_now + timedelta(minutes=10))

    async def testSaveRotatesIdentifierAndDropsOldRecord(self) -> None:
        """Swap the identifier when a regeneration was requested.

        Validates that the previous record is deleted and the cookie
        carries the new identifier.

        Returns
        -------
        None
            No return value.
        """
        manager, _ = self._makeManager()
        store = _RecordingStore()
        manager._store = store
        session = Session(id="old", data={}, started=True, is_new=False)
        session.regenerate()
        response = _FakeResponse()

        await manager.save(response, session)

        self.assertEqual(store.deleted, ["old"])
        self.assertNotEqual(session.id, "old")
        self.assertEqual(response.set_calls[0][1], session.id)

    async def testSaveInvalidatedSessionDeletesRecordAndCookie(self) -> None:
        """Purge the record and expire the cookie on invalidation.

        Validates that logout leaves no server-side or client-side trace.

        Returns
        -------
        None
            No return value.
        """
        manager, _ = self._makeManager()
        store = _RecordingStore()
        manager._store = store
        session = Session(id="abc", data={"a": 1}, started=True, is_new=False)
        session.invalidate()
        response = _FakeResponse()

        await manager.save(response, session)

        self.assertEqual(store.deleted, ["abc"])
        self.assertEqual(store.written, [])
        self.assertEqual(response.set_calls[0][0:2], ("sessionid", ""))
        self.assertEqual(response.set_calls[0][2]["max_age"], 0)

    async def testSaveInvalidatedSessionWithoutIdentifierSkipsStore(self) -> None:
        """Expire the cookie without touching the store when no ID exists.

        Validates that a session invalidated before it ever received an
        identifier issues no delete against the backing store.

        Returns
        -------
        None
            No return value.
        """
        manager, _ = self._makeManager()
        store = _RecordingStore()
        manager._store = store
        session = Session(started=True)
        session.invalidate()
        response = _FakeResponse()

        await manager.save(response, session)

        self.assertEqual(store.deleted, [])
        self.assertEqual(response.set_calls[0][0:2], ("sessionid", ""))
        self.assertEqual(response.set_calls[0][2]["max_age"], 0)

    async def testSaveRotationWithoutPreviousIdentifierSkipsDelete(self) -> None:
        """Rotate without deleting when no previous record existed.

        Validates that the manager only removes a stale record when the
        session actually had an identifier.

        Returns
        -------
        None
            No return value.
        """
        manager, _ = self._makeManager()
        store = _RecordingStore()
        manager._store = store
        session = Session(started=True)
        session.regenerate()
        response = _FakeResponse()

        await manager.save(response, session)

        self.assertEqual(store.deleted, [])
        self.assertIsNotNone(session.id)
        self.assertEqual(response.set_calls[0][1], session.id)

    async def testSaveForwardsCookieAttributes(self) -> None:
        """Propagate every configured cookie attribute.

        Validates that security flags reach the outgoing response.

        Returns
        -------
        None
            No return value.
        """
        manager, _ = self._makeManager(
            {
                "cookie": "orionis_session",
                "path": "/app",
                "domain": "example.com",
                "secure": True,
                "http_only": True,
                "same_site": "strict",
                "partitioned": True,
            },
        )
        manager._store = _RecordingStore()
        session = Session()
        session.put("a", 1)
        response = _FakeResponse()

        await manager.save(response, session)

        name, _, options = response.set_calls[0]
        self.assertEqual(name, "orionis_session")
        self.assertEqual(options["path"], "/app")
        self.assertEqual(options["domain"], "example.com")
        self.assertTrue(options["secure"])
        self.assertTrue(options["http_only"])
        self.assertEqual(options["same_site"], "strict")
        self.assertTrue(options["partitioned"])

    async def testFullCycleRoundTripsThroughMemoryStore(self) -> None:
        """Persist and restore a session through the real memory store.

        Validates that start() and save() interoperate end to end.

        Returns
        -------
        None
            No return value.
        """
        manager, _ = self._makeManager()
        session = await manager.start(_FakeRequest())
        session.put("user_id", 42)
        await manager.save(_FakeResponse(), session)

        restored = await manager.start(_FakeRequest({"sessionid": session.id}))

        self.assertEqual(restored.get("user_id"), 42)
        self.assertFalse(restored.isNew)

    async def testSlowRequestsCannotRestoreAnInvalidatedSession(self) -> None:
        """Let logout win over later writes and rotations from stale requests.

        Returns
        -------
        None
            No return value.
        """
        for driver in ("memory", "file"):
            manager, _ = self._makeManager({"driver": driver, "files": "sessions"})
            session = await manager.start(_FakeRequest())
            session.put("_auth_identifier", 42)
            await manager.save(_FakeResponse(), session)
            cookies = {"sessionid": session.id}
            slow = await manager.start(_FakeRequest(cookies))
            rotating = await manager.start(_FakeRequest(cookies))
            logout = await manager.start(_FakeRequest(cookies))
            logout.invalidate()
            await manager.save(_FakeResponse(), logout)

            slow.put("late", value=True)
            rotating.regenerate()
            slow_response = _FakeResponse()
            rotating_response = _FakeResponse()
            await manager.save(slow_response, slow)
            await manager.save(rotating_response, rotating)
            self.assertIsNone(await manager._store.read(session.id))
            self.assertEqual(slow_response.set_calls, [])
            self.assertEqual(rotating_response.set_calls, [])

    async def testMemoryRequestsNeverShareNestedPayloads(self) -> None:
        """Keep unsaved nested mutations private to the owning request.

        Returns
        -------
        None
            No return value.
        """
        manager, _ = self._makeManager()
        session = await manager.start(_FakeRequest())
        session.put("cart", ["book"])
        await manager.save(_FakeResponse(), session)
        cookies = {"sessionid": session.id}
        first = await manager.start(_FakeRequest(cookies))
        second = await manager.start(_FakeRequest(cookies))
        first.get("cart").append("pen")
        self.assertEqual(second.get("cart"), ["book"])

    async def testMalformedCookieNeverReachesTheStore(self) -> None:
        """Reject path traversal and invalid IDs before storage lookup.

        Returns
        -------
        None
            No return value.
        """
        manager, _ = self._makeManager()
        store = _RecordingStore()
        manager._store = store
        for identifier in ("../private", "..\\private", "C:alternate", "bad/entry"):
            session = await manager.start(_FakeRequest({"sessionid": identifier}))
            self.assertFalse(session.started)
        self.assertEqual(store.read_ids, [])

    async def testCacheSessionsRoundTripAndCannotResurrect(self) -> None:
        """Exercise actual cache serialization and conditional replacement.

        Returns
        -------
        None
            No return value.
        """
        for backend in (
            SimpleMemoryCache(serializer=MsgspecSerializer()),
            FileCacheBackend(self._base_path / "cache"),
        ):
            cache = _FakeCacheManager()
            cache.repository = CacheRepository(backend)
            store = CacheSessionStore(cache)
            record = SessionRecord(
                id="cache-session",
                data={"_auth_identifier": 42},
                expires_at=datetime.now(UTC) + timedelta(minutes=1),
            )
            await store.write(record)
            restored = await store.read(record.id)
            self.assertEqual(restored.data, record.data)
            self.assertTrue(await store.update(record))
            self.assertTrue(await store.delete(record.id))
            self.assertFalse(await store.update(record))
            self.assertIsNone(await store.read(record.id))

    async def testLogoutSurvivesAControllerException(self) -> None:
        """Persist logout before returning the framework's error response.

        Returns
        -------
        None
            No return value.
        """
        manager, _ = self._makeManager()
        session = await manager.start(_FakeRequest())
        session.put("_auth_identifier", 42)
        await manager.save(_FakeResponse(), session)
        request = _FakeRequest({"sessionid": session.id})
        middleware = StartSessionMiddleware(manager, _RecordingCatch())

        async def controller() -> None:
            """Invalidate the active session before returning.

            Returns
            -------
            None
                Raise ``ValueError`` instead of returning a value.

            Raises
            ------
            ValueError
                Raised by this helper to exercise the failure path.
            """
            request.state.session.invalidate()
            error_msg = "controller failed after logout"
            raise ValueError(error_msg)

        response = await middleware.handle(request, controller)
        self.assertEqual(response.getStatusCode(), 500)
        self.assertIsNone(await manager._store.read(session.id))

    async def testCancelledLogoutStillRevokesTheSession(self) -> None:
        """Remove an invalidated record even when the request task is cancelled.

        Returns
        -------
        None
            No return value.
        """
        manager, _ = self._makeManager()
        session = await manager.start(_FakeRequest())
        session.put("_auth_identifier", 42)
        await manager.save(_FakeResponse(), session)
        request = _FakeRequest({"sessionid": session.id})
        middleware = StartSessionMiddleware(manager, _RecordingCatch())
        entered = asyncio.Event()
        hold = asyncio.Event()

        async def controller() -> None:
            """Invalidate the active session before returning.

            Returns
            -------
            None
                No return value.
            """
            request.state.session.invalidate()
            entered.set()
            await hold.wait()

        pending = asyncio.create_task(middleware.handle(request, controller))
        try:
            await asyncio.wait_for(entered.wait(), 5)
            pending.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await pending
        finally:
            hold.set()
            pending.cancel()
            await asyncio.wait_for(asyncio.gather(pending, return_exceptions=True), 5)
        self.assertIsNone(await manager._store.read(session.id))


class TestSessionManagerDatabaseDriver(TestCase):
    """Test the database-backed store resolution."""

    async def asyncSetUp(self) -> None:
        """
        Install an isolated in-memory connection manager.

        Returns
        -------
        None
            No return value.
        """
        self._connections = ConnectionManager(_StubDatabaseApp())
        self._previous_manager = ConnectionResolver._manager
        self.addCleanup(ConnectionResolver.setManager, self._previous_manager)
        ConnectionResolver.setManager(self._connections)
        self._tmp = tempfile.TemporaryDirectory()
        self.enterContext(self._tmp)
        self._base_path = Path(self._tmp.name)
        self.addAsyncCleanup(self._connections.disconnect)

    def _makeManager(self, overrides: dict[str, object]) -> SessionManager:
        """
        Build a manager backed by the in-memory SQLite connection.

        Parameters
        ----------
        overrides : dict[str, object]
            Session configuration entries overriding the defaults.

        Returns
        -------
        SessionManager
            The manager under test.
        """
        app = _FakeApplication(_make_config(overrides), self._base_path)
        return SessionManager(app, _FakeCacheManager())

    def testDatabaseDriverResolvesToDatabaseStore(self) -> None:
        """Select the database store for the database driver.

        Validates that the connection is resolved through the ORM
        resolver and that the configured table name is honoured.

        Returns
        -------
        None
            No return value.
        """
        manager = self._makeManager(
            {
                "driver": "database",
                "connection": "sqlite",
                "table": "user_sessions",
            },
        )
        self.assertIsInstance(manager._store, DatabaseSessionStore)
        self.assertEqual(manager._store._table, "user_sessions")

    def testDatabaseDriverFallsBackToDefaultTable(self) -> None:
        """Use the built-in table name when the configuration omits one.

        Validates the ``sessions`` default applied by the manager.

        Returns
        -------
        None
            No return value.
        """
        manager = self._makeManager(
            {
                "driver": "database",
                "connection": "sqlite",
                "table": None,
            },
        )
        self.assertEqual(manager._store._table, "sessions")
