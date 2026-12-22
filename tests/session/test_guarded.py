# ruff: noqa: PT009, PT027, SLF001
# Use the project TestCase and inspect the backing stores for lifecycle assertions.
"""Exercise opt-in protection for shared web and page sessions."""

from __future__ import annotations

import asyncio
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from typing import TYPE_CHECKING

from orionis.background import BackgroundTask
from orionis.cache.repository import CacheRepository
from orionis.cache.stores.memory import build
from orionis.cache.stores.file import FileCacheBackend
from orionis.cache.stores.database import DatabaseCacheBackend
from orionis.database import Connection
from orionis.http.layer.web.start_session import StartSessionMiddleware
from orionis.http.responses import Response
from orionis.session.contracts import ISession, ISessionStore
from orionis.session.exceptions import SessionStorageException
from orionis.session.entities.record import SessionRecord
from orionis.session.manager import SessionManager
from orionis.session.stores.cache import CacheSessionStore
from orionis.session.stores.database import DatabaseSessionStore
from orionis.session.stores.file import FileSessionStore
from orionis.session.stores.memory import MemorySessionStore
from orionis.test import TestCase

if TYPE_CHECKING:
    from orionis.session.guarded import GuardedSessions
    from orionis.session.session import Session


def _request(identifier: str | None = None) -> SimpleNamespace:
    """Build a fresh request with independent state.

    Parameters
    ----------
    identifier : str | None
        Existing browser session ID.

    Returns
    -------
    SimpleNamespace
        Session middleware input.
    """
    return SimpleNamespace(
        state=SimpleNamespace(),
        cookies={"web": identifier} if identifier else {},
        method="POST",
    )


def _stack(
    store: ISessionStore,
) -> tuple[StartSessionMiddleware, GuardedSessions, Mock]:
    """Prepare a per-worker stack using an isolated driver.

    Parameters
    ----------
    store : ISessionStore
        Temporary storage backend.

    Returns
    -------
    tuple
        Web middleware, page coordinator and scoped binding recorder.
    """
    app = Mock(basePath=Path.cwd())
    app.config.return_value = {
        "driver": "memory",
        "cookie": "web",
        "lifetime": 30,
        "track_previous_url": False,
    }
    manager = SessionManager(app, Mock())
    manager._store = store
    middleware = StartSessionMiddleware(manager, Mock())
    return middleware, middleware.protectSessions(), app


async def _seed(manager: GuardedSessions) -> Session:
    """Start a page session containing a nested value and pending web flash.

    Parameters
    ----------
    manager : GuardedSessions
        Coordinator of the active test stack.

    Returns
    -------
    Session
        Saved state.
    """
    seed = await manager.startPage(_request())
    seed.put("profile", {"tags": []})
    seed.flash("notice", "classic")
    result = await manager.commit(Response(), seed)
    if result != "saved":
        raise AssertionError(result)
    return seed


class TestGuardedSessions(TestCase):
    """Check the same controlled interleaving across certified stores."""

    async def checkStore(self, store: ISessionStore, other: ISessionStore) -> None:
        """Preserve the winning update, revocation, flash and transfer isolation.

        Parameters
        ----------
        store : ISessionStore
            Backend of the first worker.
        other : ISessionStore
            Second handle to the same storage.

        Returns
        -------
        None
            Check conflicting writes, revocation and transfer delivery across workers.
        """
        web, left, app = _stack(store)
        _, right, _ = _stack(other)
        self.assertIs(web.protectSessions(), left)
        seed = await _seed(left)
        request = _request(seed.id)
        reader = await left.startPage(request)
        self.assertIs(request.state.session, reader)
        app.instance.assert_called_with(ISession, reader)
        before = await store.read(seed.id)
        response = Response()
        self.assertEqual(await left.commit(response, reader), "unchanged")
        self.assertIsNone(response.getHeader("Set-Cookie"))
        self.assertEqual(before, await store.read(seed.id))

        first = await left.startPage(_request(seed.id))
        second = await right.startPage(_request(seed.id))
        first.get("profile")["tags"].append("keep")
        second.put("loser", "value")
        self.assertEqual(await left.commit(Response(), first), "saved")
        self.assertEqual(await right.commit(Response(), second), "conflict")
        self.assertEqual((await store.read(seed.id)).data["profile"]["tags"], ["keep"])
        stale = await left.startPage(_request(seed.id))

        async def ordinary() -> Response:
            """Check that web flash survives concurrent page requests.

            Returns
            -------
            Response
                A response that commits the classic request's session update.
            """
            self.assertEqual(nav.state.session.getFlash("notice"), "classic")
            nav.state.session.put("web", 1)
            return Response()

        nav = _request(seed.id)
        self.assertEqual((await web.handle(nav, ordinary)).getStatusCode(), 200)
        stale.put("page", 1)
        self.assertEqual(await left.commit(Response(), stale), "conflict")

        await self.checkDelivery(left, right, other, seed.id)

    async def checkDelivery(
        self,
        left: GuardedSessions,
        right: GuardedSessions,
        other: ISessionStore,
        identifier: str,
    ) -> None:
        """Check one-use delivery and safe ID rotation.

        Parameters
        ----------
        left : GuardedSessions
            First coordinator.
        right : GuardedSessions
            Second coordinator.
        other : ISessionStore
            Store on the second coordinator.
        identifier : str
            Saved session shared by both handles.

        Returns
        -------
        None
            Verify a single claim and rejection of the previous session ID.
        """
        user = await left.startPage(_request(identifier))
        key = "nonce-1:/reports"
        data = {"errors": {"field": "missing"}}
        self.assertTrue(await left.publish(user, key, data, 120))
        self.assertFalse(await right.publish(user, key, {"replaced": 1}, 120))
        self.assertEqual(await right.peek(user, key), data)
        self.assertIsNone(await right.peek(user, "nonce-1:/elsewhere"))
        unrelated = await _seed(left)
        self.assertIsNone(await left.peek(unrelated, key))
        claims = await asyncio.gather(left.claim(user, key), right.claim(user, key))
        self.assertEqual(sorted(claims), [False, True])
        self.assertIsNone(await left.peek(user, key))

        stale = await left.startPage(_request(identifier))
        stale.put("stale", "value")
        self.assertTrue(await left.publish(user, "nonce-2", {}, 120))
        user.regenerate()
        self.assertEqual(await right.commit(Response(), user), "saved")
        self.assertNotEqual(user.id, identifier)
        self.assertEqual(await left.commit(Response(), stale), "revoked")
        self.assertIsNone(await left.peek(stale, "nonce-2"))
        self.assertIsNone(await right.peek(user, "nonce-2"))
        self.assertIsNone(await other.read(identifier))
        user.invalidate()
        self.assertEqual(await right.commit(Response(), user), "invalidated")
        self.assertIsNone(await other.read(user.id))

    async def testMemory(self) -> None:
        """Preserve state on a single event loop.

        Returns
        -------
        None
            Run the shared session checks against one in-memory store.
        """
        memory = MemorySessionStore()
        # Memory must be shared by the web and page middleware of one worker.
        await self.checkStore(memory, memory)

    async def testFile(self) -> None:
        """Share conditional state through independent file locks.

        Returns
        -------
        None
            Verify conditional writes from two handles to one file store.
        """
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            await self.checkStore(FileSessionStore(root), FileSessionStore(root))

    async def testDatabase(self) -> None:
        """Exercise two SQL handles on a real SQLite database.

        Returns
        -------
        None
            Check conditional writes across independent SQLite connections.
        """
        with tempfile.TemporaryDirectory() as directory:
            config = {"driver": "sqlite", "database": str(Path(directory) / "app.db")}
            a, b = Connection("a", config), Connection("b", config)
            try:
                await self.checkStore(DatabaseSessionStore(a), DatabaseSessionStore(b))
            finally:
                await a.disconnect()
                await b.disconnect()

    async def checkCached(self, backend: object, other: object) -> None:
        """Compare two namespaced cache stores sharing the same backend data.

        Parameters
        ----------
        backend : object
            First native backend.
        other : object
            Second native backend.

        Returns
        -------
        None
            Check the same guarded operations through both cache handles.
        """
        a, b = Mock(), Mock()
        a.store.return_value = CacheRepository(backend, "site")
        b.store.return_value = CacheRepository(other, "site")
        await self.checkStore(CacheSessionStore(a), CacheSessionStore(b))

    async def testFileCache(self) -> None:
        """Coordinate optimistic writes under file cache stripes.

        Returns
        -------
        None
            Verify write conflicts across independent file cache workers.
        """
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            await self.checkCached(FileCacheBackend(root), FileCacheBackend(root))

    async def testDatabaseCache(self) -> None:
        """Coordinate optimistic writes through two SQL cache workers.

        Returns
        -------
        None
            Check optimistic writes over a shared SQL cache.
        """
        with tempfile.TemporaryDirectory() as directory:
            config = {"driver": "sqlite", "database": str(Path(directory) / "app.db")}
            a, b = Connection("a", config), Connection("b", config)
            try:
                await self.checkCached(
                    DatabaseCacheBackend(a, "cache"),
                    DatabaseCacheBackend(b, "cache"),
                )
            finally:
                await a.disconnect()
                await b.disconnect()

    async def testCache(self) -> None:
        """Exercise native optimistic comparison and a namespaced cache.

        Returns
        -------
        None
            Verify conditional cache updates and namespace isolation.
        """
        backend = build()
        try:
            await self.checkCached(backend, backend)
            cache = Mock()
            cache.store.return_value = CacheRepository(backend, "short")
            _, manager, _ = _stack(CacheSessionStore(cache))
            seed = await _seed(manager)
            self.assertTrue(await manager.publish(seed, "short", {}, 1))
            self.assertTrue(await manager.claim(seed, "short"))
        finally:
            await backend.clear()
            await backend.close()

    async def testMixedWriterConflict(self) -> None:
        """Reject a stale classic response and discard its cookies.

        Returns
        -------
        None
            Check that the page update wins and the stale response loses its cookies.
        """
        memory = MemorySessionStore()
        middleware, manager, _ = _stack(memory)
        seed = await _seed(manager)
        request = _request(seed.id)

        cleanup = BackgroundTask(lambda: None)

        async def stale() -> Response:
            """Commit a page change before the older classic writer finishes.

            Returns
            -------
            Response
                A stale response carrying a cookie that the guard must remove.
            """
            current = await manager.startPage(_request(seed.id))
            current.put("winner", "page")
            self.assertEqual(await manager.commit(Response(), current), "saved")
            request.state.session.put("winner", "stale-web")
            return Response(background=cleanup).withCookie("invalid", "stale")

        result = await middleware.handle(request, stale)
        self.assertEqual(result.getStatusCode(), 409)
        self.assertIs(result.background, cleanup)
        self.assertIsNone(result.getHeader("Set-Cookie"))
        self.assertIsNone(result.getHeader("X-Inertia-Location"))
        self.assertEqual((await memory.read(seed.id)).data["winner"], "page")

    async def testRevocationAndCancelledRotation(self) -> None:
        """Invalidate pending IDs on abort without clobbering a winning writer.

        Returns
        -------
        None
            Verify that aborting rotation cannot restore a revoked identifier.
        """
        memory = MemorySessionStore()
        _, manager, _ = _stack(memory)
        seed = await _seed(manager)
        pending = await manager.startPage(_request(seed.id))
        pending.regenerate()
        winner = await manager.startPage(_request(seed.id))
        winner.put("name", "winner")
        self.assertEqual(await manager.commit(Response(), winner), "saved")
        await manager.abort(pending)
        self.assertIsNotNone(await memory.read(seed.id))

        cached = await manager.startPage(_request(seed.id))
        cancelled = await manager.startPage(_request(seed.id))
        cancelled.invalidate()
        await manager.abort(cancelled)
        response = Response()
        self.assertEqual(await manager.commit(response, cached), "revoked")
        self.assertIsNone(response.getHeader("Set-Cookie"))
        self.assertFalse(await manager.publish(cached, "obsolete", {}, 60))

    async def testAuxiliaryGetRenewsOnlyWhenDue(self) -> None:
        """Apply the page renewal deadline even with nested mutable data.

        Returns
        -------
        None
            Check the renewal deadline and persistence of nested state.
        """
        memory = MemorySessionStore()
        _, manager, _ = _stack(memory)
        await memory.write(
            SessionRecord(
                "temporary",
                {"type": 1},
                datetime.now(UTC) + timedelta(seconds=20),
            ),
        )
        session = await manager.startPage(_request("temporary"))
        response = Response()
        self.assertEqual(await manager.commit(response, session), "saved")
        self.assertIsNotNone(response.getHeader("Set-Cookie"))
        session = await manager.startPage(_request("temporary"))
        # A bool compares equal to 1 in Python. It must still change JSON type.
        session.put("type", value=False)
        session.put("type", value=True)
        self.assertEqual(await manager.commit(Response(), session), "saved")
        self.assertIsInstance((await memory.read("temporary")).data["type"], bool)

    async def testInvalidOwnersAndExpiry(self) -> None:
        """Reject invalid IDs, expired deliveries and oversize data.

        Returns
        -------
        None
            Verify owner and size checks along with expiration handling.
        """
        memory = MemorySessionStore()
        _, manager, _ = _stack(memory)
        missing = await manager.startPage(_request("delivery:untrusted"))
        self.assertFalse(missing.started)
        self.assertFalse(await manager.publish(missing, "missing", {}, 2))
        self.assertEqual(await manager.commit(Response(), missing), "unchanged")
        session = await _seed(manager)
        self.assertFalse(await manager.publish(session, "bad", {}, 0))
        self.assertFalse(await manager.publish(session, "bad", {"x": "a" * 17000}, 5))
        self.assertTrue(await manager.publish(session, "good", {}, 5))
        key = manager._deliveryKey(session, "good")
        self.assertNotIn(session.id, key)
        stored = await manager._deliveries.read(key)
        stored.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        await manager._deliveries.write(stored)
        self.assertIsNone(await manager.peek(session, "good"))
        self.assertFalse(await manager.claim(session, "good"))

    def testUnsupportedStoreFailsAtComposition(self) -> None:
        """Refuse to fall back to an unguarded custom cache repository.

        Returns
        -------
        None
            Check that an unsupported repository fails before handling a request.
        """
        with self.assertRaises(SessionStorageException):
            _stack(CacheSessionStore(Mock()))
