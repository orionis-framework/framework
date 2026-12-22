# ruff: noqa: SLF001
# Only the HTTP session coordinator uses the stores' private conditional primitives.
"""Protect mixed browser requests from stale session writes and duplicate delivery."""

from __future__ import annotations

import hmac
import time
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Literal, cast

from msgspec.json import encode

from orionis.session.entities.record import SessionRecord
from orionis.session.exceptions import SessionCommitFailure, SessionStorageException
from orionis.session.session import Session

if TYPE_CHECKING:
    from orionis.http.request import Request
    from orionis.http.responses import Response
    from orionis.session.manager import SessionManager
    from orionis.session.stores.cache import CacheSessionStore
    from orionis.session.stores.database import DatabaseSessionStore
    from orionis.session.stores.file import FileSessionStore
    from orionis.session.stores.memory import MemorySessionStore

    type _GuardedStore = (
        CacheSessionStore | DatabaseSessionStore | FileSessionStore | MemorySessionStore
    )
    """Native stores providing conditional session and delivery writes."""

type CommitResult = Literal["unchanged", "saved", "invalidated", "revoked", "conflict"]
"""Result of the final pre-send persistence check, never a navigation control."""

_DELIVERY_BYTES = 16 * 1024
"""Maximum encoded size in bytes of one browser transfer."""
_SWEEP_INTERVAL = 60
"""Minimum seconds between cleanup attempts in this process."""


class _TrackedSession(Session):
    """Retain the independently loaded record only in a protected request."""

    __slots__ = ("_original", "_page", "_rejected")

    def __init__(self, original: SessionRecord | None, *, page: bool) -> None:
        """Detach nested mutable values from the comparison snapshot.

        Parameters
        ----------
        original : SessionRecord | None
            Live record, or None for an unstarted request.
        page : bool
            Preserve classic web flash during page navigation.

        Returns
        -------
        None
            Initialize isolated request state and the original snapshot.
        """
        if original is None:
            super().__init__()
        else:
            super().__init__(
                id=original.id,
                data=deepcopy(original.data),
                started=True,
                is_new=False,
            )
        self._original = original
        """Independent state against which the next write is checked."""
        self._page = page
        """Whether this request preserves ordinary web flash."""
        self._rejected = False
        """Whether a failed comparison has permanently blocked this writer."""


class GuardedSessions:
    """Share one persistence authority between page and ordinary web requests."""

    __slots__ = ("_deliveries", "_manager", "_next_sweep", "_store")
    """Shared dependencies and the next cleanup deadline."""

    def __init__(self, manager: SessionManager) -> None:
        """Validate conditional storage once before accepting requests.

        Parameters
        ----------
        manager : SessionManager
            Existing owner of session policy, registration and cookies.

        Returns
        -------
        None
            Bind the session policy and the protected storage handles.

        Raises
        ------
        SessionStorageException
            If the selected backend has no atomic comparison primitive.
        """
        self._manager = manager
        """Owner of the existing cookie and session lifetime policy."""
        store = manager._store
        if not hasattr(store, "_compareAndSet") or not hasattr(store, "_deliveryStore"):
            message = "Page routes require a session store with atomic comparison."
            raise SessionStorageException(message)
        self._store = cast("_GuardedStore", store)
        """Application store responsible for atomic record changes."""
        self._deliveries = self._store._deliveryStore()
        """Isolated storage for expiring single-use browser transfers."""
        self._next_sweep = time.monotonic() + _SWEEP_INTERVAL
        """Earliest monotonic time for the next expired transfer sweep."""

    async def _open(self, request: Request, *, page: bool) -> _TrackedSession:
        """Restore state, preserving the original image before web flash ages.

        Parameters
        ----------
        request : Request
            Scoped request carrying the opaque session cookie.
        page : bool
            Whether to leave ordinary flash untouched.

        Returns
        -------
        _TrackedSession
            Current session registered under the public contract.
        """
        manager = self._manager
        identifier = request.cookies.get(manager._cookie_name)
        previous = await manager._readRecord(identifier) if identifier else None
        session = _TrackedSession(previous, page=page)
        if not page:
            session._ageFlashData()
        manager._register(session)
        return session

    async def start(self, request: Request) -> _TrackedSession:
        """Restore an ordinary web session with flash aging.

        Parameters
        ----------
        request : Request
            Web request.

        Returns
        -------
        _TrackedSession
            Session for the existing web middleware.
        """
        return await self._open(request, page=False)

    async def startPage(self, request: Request) -> _TrackedSession:
        """Restore a page session without consuming classic flash.

        Parameters
        ----------
        request : Request
            Page request in an active scope.

        Returns
        -------
        _TrackedSession
            Session attached to request state and bound to ISession.
        """
        session = await self._open(request, page=True)
        request.state.session = session
        return session

    async def save(self, response: Response, session: _TrackedSession) -> None:
        """Reject an obsolete classic web response in a mixed application.

        Parameters
        ----------
        response : Response
            Outgoing web response.
        session : _TrackedSession
            State opened by the current web request.

        Returns
        -------
        None
            Finalize the classic web request on a successful commit.

        Raises
        ------
        SessionCommitFailure
            If a concurrent writer changed or revoked the original state.
        """
        result = await self.commit(response, session)
        if result in {"conflict", "revoked"}:
            raise SessionCommitFailure(revoked=result == "revoked")

    async def _reject(self, session: _TrackedSession) -> CommitResult:
        """Distinguish revocation from a conflicting live update.

        Parameters
        ----------
        session : _TrackedSession
            Request whose comparison failed.

        Returns
        -------
        CommitResult
            Failure classification with no cookie or retry.
        """
        session._rejected = True
        if session.id and await self._store.read(session.id) is not None:
            return "conflict"
        return "revoked"

    async def commit(
        self,
        response: Response,
        session: _TrackedSession,
    ) -> CommitResult:
        """Persist only the original live state, never retrying the action.

        Parameters
        ----------
        response : Response
            Pending response. Discard it on conflict or revocation.
        session : _TrackedSession
            Current request state.

        Returns
        -------
        CommitResult
            Confirmation, conflict, revocation or explicit invalidation.
        """
        manager = self._manager
        if session._rejected:
            return await self._reject(session)
        if session.invalidated:
            await manager.save(response, session)
            return "invalidated"
        if not session.started or not session.id:
            return "unchanged"

        return await self._persist(response, session)

    async def _persist(
        self,
        response: Response,
        session: _TrackedSession,
    ) -> CommitResult:
        """Commit a started session, rotating only after an exclusive claim.

        Parameters
        ----------
        response : Response
            Outgoing response for a successful commit.
        session : _TrackedSession
            Active session with a server-issued ID.

        Returns
        -------
        CommitResult
            Result of comparing and replacing the original state.
        """
        manager = self._manager
        previous = session._original
        now = datetime.now(UTC)
        if session.wantsRegenerate:
            if previous is not None and not await self._store._compareAndSet(
                previous,
                previous,
                remove=True,
            ):
                return await self._reject(session)
            session._rotateId()
            previous = None
        elif previous is not None and self._unchanged(session, previous, now):
            # Do not refresh the cookie on a stale concurrent read.
            if await self._store.read(previous.id) is None:
                session._rejected = True
                return "revoked"
            return "unchanged"

        record = SessionRecord(
            id=session.id,
            data=session.all(),
            expires_at=now + manager._lifetime_delta,
        )
        if not await self._store._compareAndSet(record, previous):
            return await self._reject(session)
        session._markClean()
        manager._setCookie(response, record.id)
        return "saved"

    def _unchanged(
        self,
        session: _TrackedSession,
        previous: SessionRecord,
        now: datetime,
    ) -> bool:
        """Check payload equality and the renewal deadline for this request.

        Parameters
        ----------
        session : _TrackedSession
            Mutable request state.
        previous : SessionRecord
            Unmodified snapshot.
        now : datetime
            UTC commit time.

        Returns
        -------
        bool
            Whether to skip a write and Set-Cookie.
        """
        manager = self._manager
        window = manager._renewal_window
        if window is None:
            if not session._page:
                return False
            window = manager._lifetime_delta / 2
        if now >= previous.expires_at.astimezone(UTC) - window:
            return False
        return encode(session.all()) == encode(previous.data)

    async def abort(self, session: _TrackedSession) -> None:
        """Apply pending revocation without removing another writer's update.

        Parameters
        ----------
        session : _TrackedSession
            Failed or cancelled request.

        Returns
        -------
        None
            Finish pending revocation or leave the winning writer intact.
        """
        if session._rejected:
            return
        previous = session._original
        if previous is not None and session.wantsRegenerate:
            await self._store._compareAndSet(previous, previous, remove=True)
        else:
            await self._manager.abort(session)

    def _deliveryKey(self, session: Session, key: str) -> str:
        """Bind a nonce and canonical audience to a browser's session ID.

        Parameters
        ----------
        session : Session
            Session with a live, server-generated identifier.
        key : str
            Caller-defined canonical nonce, destination and audience.

        Returns
        -------
        str
            Opaque storage key outside the cookie namespace.
        """
        payload = b"orionis:page:v1\0" + key.encode()
        digest = hmac.digest(session.id.encode(), payload, "sha256").hex()
        # ':' cannot be present in the browser session cookie grammar. File
        # and SQL stores instead isolate deliveries in a directory or table.
        return f"delivery:{digest}" if self._deliveries is self._store else digest

    async def _live(self, session: _TrackedSession) -> SessionRecord | None:
        """Revalidate ownership before publishing or delivering ephemeral data.

        Parameters
        ----------
        session : _TrackedSession
            Request-local session.

        Returns
        -------
        SessionRecord | None
            Current record only for a valid committed identifier.
        """
        if (
            session._rejected
            or session.invalidated
            or session.wantsRegenerate
            or session.isNew
            or not session.id
        ):
            return None
        return await self._manager._readRecord(session.id)

    async def publish(
        self,
        session: _TrackedSession,
        key: str,
        data: dict,
        ttl: int,
    ) -> bool:
        """Conditionally publish a short-lived transfer after session commit.

        Parameters
        ----------
        session : _TrackedSession
            Owning browser session.
        key : str
            Unique nonce and canonical audience.
        data : dict
            Public, JSON-compatible delivery payload.
        ttl : int
            Maximum lifetime in seconds, bounded by the session's remaining life.

        Returns
        -------
        bool
            Whether a new live transfer was stored.
        """
        if not key or ttl <= 0 or len(encode(data)) > _DELIVERY_BYTES:
            return False
        owner = await self._live(session)
        if owner is None:
            return False
        now = time.monotonic()
        if now >= self._next_sweep:
            self._next_sweep = now + _SWEEP_INTERVAL
            await self._deliveries.gc()
        deadline = datetime.now(UTC) + timedelta(seconds=ttl)
        transfer = SessionRecord(
            id=self._deliveryKey(session, key),
            data=data,
            expires_at=min(deadline, owner.expires_at),
        )
        return await self._deliveries._compareAndSet(transfer, None)

    async def peek(self, session: _TrackedSession, key: str) -> dict | None:
        """Prepare provisional data without authorizing its delivery yet.

        Parameters
        ----------
        session : _TrackedSession
            Browser session.
        key : str
            Nonce and canonical audience used for publication.

        Returns
        -------
        dict | None
            Provisional payload or None for a missing, foreign or stale key.
        """
        if not key or await self._live(session) is None:
            return None
        record = await self._deliveries.read(self._deliveryKey(session, key))
        return record.data if record else None

    async def claim(self, session: _TrackedSession, key: str) -> bool:
        """Award at most one delivery before writing any provisional bytes.

        Parameters
        ----------
        session : _TrackedSession
            Browser session.
        key : str
            Nonce and canonical audience used for publication.

        Returns
        -------
        bool
            True only for a live owner that atomically consumed the transfer.
        """
        if not key or await self._live(session) is None:
            return False
        record = await self._deliveries.read(self._deliveryKey(session, key))
        if record is None:
            return False
        if not await self._deliveries._compareAndSet(record, record, remove=True):
            return False
        return (
            record.expires_at > datetime.now(UTC)
            and await self._live(session) is not None
        )
