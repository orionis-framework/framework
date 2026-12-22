# ruff: noqa: SLF001, TC001
# Keep public session record annotations available at runtime.

"""In-process session store backed by a plain dictionary."""

from copy import deepcopy
from dataclasses import replace
from datetime import UTC, datetime
from orionis.session.contracts.store import ISessionStore
from orionis.session.entities.record import SessionRecord


class MemorySessionStore(ISessionStore):
    """
    In-process session store backed by a plain dictionary.

    Suitable for development and testing.  The internal dictionary is
    instance-scoped: separate instances never share state.

    Notes
    -----
    Thread safety is not guaranteed.  Use this store only in single-
    threaded event-loop environments (the standard asyncio model).
    """

    __slots__ = ("_storage",)
    """Declare the instance attribute slots reserved by this class."""

    def __init__(self) -> None:
        """
        Initialise an empty in-memory session store.

        Returns
        -------
        None
            No return value.
        """
        self._storage: dict[str, SessionRecord] = {}
        """Entries retained by the in-memory storage backend."""

    async def read(self, session_id: str) -> SessionRecord | None:
        """
        Return the stored record for *session_id*, or ``None``.

        Parameters
        ----------
        session_id : str
            Unique session identifier to look up.

        Returns
        -------
        orionis.session.entities.record.SessionRecord | None
            The stored record, or ``None`` when absent.
        """
        record = self._storage.get(session_id)

        if record is None:
            return None

        if record.expires_at <= datetime.now(UTC):
            del self._storage[session_id]
            return None

        return replace(record, data=deepcopy(record.data))

    async def write(self, record: SessionRecord) -> None:
        """
        Insert or replace the record keyed by its identifier.

        Parameters
        ----------
        record : orionis.session.entities.record.SessionRecord
            The record to persist.

        Returns
        -------
        None
            No return value.
        """
        self._storage[record.id] = deepcopy(record)

    async def update(self, record: SessionRecord) -> bool:
        """
        Replace a live record without yielding between checking and writing.

        Parameters
        ----------
        record : orionis.session.entities.record.SessionRecord
            Replacement record.

        Returns
        -------
        bool
            Whether a live session still existed at the time of the update.
        """
        previous = self._storage.get(record.id)
        if previous is None or previous.expires_at <= datetime.now(UTC):
            return False
        self._storage[record.id] = deepcopy(record)
        return True

    def _deliveryStore(self) -> MemorySessionStore:
        """Select the isolated page delivery store at HTTP startup.

        Returns
        -------
        MemorySessionStore
            Dedicated storage or a store supporting a disjoint key prefix.
        """
        return self

    async def _compareAndSet(
        self,
        record: SessionRecord,
        previous: SessionRecord | None,
        *,
        remove: bool = False,
    ) -> bool:
        """Create a missing record or change a matching live record atomically.

        Parameters
        ----------
        record : SessionRecord
            Proposed record, or existing record on removal.
        previous : SessionRecord | None
            Independent snapshot read at request start, None to require absence.
        remove : bool
            Remove the matched record instead of storing the replacement.

        Returns
        -------
        bool
            Whether the operation acquired the requested state.
        """
        # One event loop owns this store. Keep this section free of awaits.
        current = self._storage.get(record.id)
        now = datetime.now(UTC)
        if record.expires_at <= now:
            return False
        if current is not None and current.expires_at <= now:
            self._storage.pop(record.id)
            current = None
        if previous is None:
            if current is not None or remove:
                return False
        elif not previous._matches(current):
            return False
        if remove:
            del self._storage[record.id]
        else:
            # The identifier and aware deadline are immutable. Detach the mutable
            # payload just as read() does, without walking the entire record.
            self._storage[record.id] = replace(record, data=deepcopy(record.data))
        return True

    async def delete(self, session_id: str) -> bool:
        """
        Remove the record for *session_id* (no-op when absent).

        Parameters
        ----------
        session_id : str
            Unique session identifier to remove.

        Returns
        -------
        bool
            True only when a stored record was removed.
        """
        return self._storage.pop(session_id, None) is not None

    async def gc(self) -> None:
        """
        Evict all records whose ``expires_at`` is in the past.

        Collects expired keys before mutating the dictionary to avoid
        modifying a collection during iteration.

        Returns
        -------
        None
            No return value.
        """
        now = datetime.now(UTC)
        expired = [sid for sid, rec in self._storage.items() if rec.expires_at <= now]
        for sid in expired:
            del self._storage[sid]
