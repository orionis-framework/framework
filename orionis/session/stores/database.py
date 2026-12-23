# ruff: noqa: PLC0415, SLF001, TC001
# Keep connection hints available and defer failure-runtime imports.

"""Persist each session as a row in a database table."""

import asyncio
import time
from datetime import UTC, datetime
from typing import Any
import msgspec
import msgspec.json as _msgjson
from orionis.database.exceptions import QueryException
from orionis.orm.query.expressions import (
    DeletePlan,
    InsertPlan,
    SelectPlan,
    UpdatePlan,
    WhereClause,
)
from orionis.orm.schema.table import TableDefinition
from orionis.orm.schema.types import BigInteger, String, Text
from orionis.session.contracts.store import _GuardedStore
from orionis.session.entities.record import SessionRecord
from orionis.database.contracts.connection import IConnection

# Default table name used when the session config does not override it.
_DEFAULT_TABLE = "sessions"
"""Default table name used when the session config does not override it."""

# Codecs built once: msgspec resolves its internal state at construction time
# instead of on every encode/decode call.
_ENCODER = _msgjson.Encoder()
"""
Codecs built once: msgspec resolves its internal state at construction time instead
of on every encode/decode call.
"""
_DECODER = _msgjson.Decoder()
"""Decoder used by ``database``."""


def _build_sessions_table(table: str) -> TableDefinition:
    """
    Build the table definition for the sessions table.

    Parameters
    ----------
    table : str
        Logical table name for session records.

    Returns
    -------
    orionis.orm.schema.TableDefinition
        Definition with ``id`` (primary key), ``payload`` (JSON data)
        and ``expires_at`` (epoch seconds) columns.
    """
    id_column = String(255).primary()
    id_column.name = "id"

    payload_column = Text()
    payload_column.name = "payload"

    expires_column = BigInteger()
    expires_column.name = "expires_at"

    return TableDefinition(
        name=table,
        columns={
            "id": id_column,
            "payload": payload_column,
            "expires_at": expires_column,
        },
        primary_key="id",
    )


class DatabaseSessionStore(_GuardedStore):
    """
    Persist each session as a row in a database table.

    Mirrors :class:`orionis.cache.stores.database.DatabaseCacheBackend`:
    records live in a dedicated table (``id`` / ``payload`` /
    ``expires_at``) resolved through the ``session.connection``
    configuration, using upsert-by-retry semantics so no dialect-specific
    ``ON CONFLICT`` syntax is required.

    Unlike the cache backend, a plain SQL table has no native TTL, so
    expired rows are evicted lazily on
    :meth:`orionis.session.stores.database.DatabaseSessionStore.read` and can be swept
    in
    bulk via :meth:`orionis.session.stores.database.DatabaseSessionStore.gc`.

    Parameters
    ----------
    connection : orionis.database.contracts.IConnection
        Database connection used to persist session records.
    table : str, optional
        Table name used to store session records.  Defaults to
        ``'sessions'``.
    """

    __slots__ = (
        "_connection",
        "_definition",
        "_ready",
        "_ready_lock",
        "_table",
    )
    """Declare the instance attribute slots reserved by this class."""

    def __init__(self, connection: IConnection, table: str = _DEFAULT_TABLE) -> None:
        """
        Bind the store to *connection* and the target *table*.

        Parameters
        ----------
        connection : orionis.database.contracts.IConnection
            Database connection used to persist session records.
        table : str, optional
            Table name used to store session records.

        Returns
        -------
        None
            No return value.
        """
        if not connection.supportsUniqueConstraints():
            message = (
                "Database sessions require enforced unique constraints "
                "to guarantee one row per session."
            )
            raise QueryException(message)
        self._connection = connection
        """Database connection used to persist session records."""
        self._table = table
        """Table name used to store session records."""
        self._ready = False
        """Ready flag used by ``DatabaseSessionStore``."""
        self._ready_lock = asyncio.Lock()
        """Synchronization primitive controlling access to ready lock."""
        self._definition = _build_sessions_table(table)
        """Original declaration from which runtime metadata was compiled."""

    # ── Schema bootstrap ─────────────────────────────────────────────────────

    async def migrate(self) -> None:
        """
        Create the framework session table without removing existing data.

        Returns
        -------
        None
            No return value.

        Raises
        ------
        orionis.database.QueryException
            If the connection cannot create the table.
        """
        await self._ensureSchema()

    async def _ensureSchema(self) -> None:
        """
        Create the sessions table on first use, if missing.

        Returns
        -------
        None
            No return value.
        """
        if self._ready:
            return
        async with self._ready_lock:
            if self._ready:
                return
            await self._connection.createTable(self._definition)
            self._ready = True

    # ── ISessionStore ────────────────────────────────────────────────────────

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
            The stored record, or ``None`` when absent, expired or
            corrupted.
        """
        await self._ensureSchema()
        rows = await self._connection.select(
            SelectPlan(
                table=self._definition,
                columns=("payload", "expires_at"),
                wheres=[WhereClause("id", value=session_id)],
            ),
        )
        if not rows:
            return None

        row = rows[0]
        expiration = row.get("expires_at")
        if expiration is not None and not isinstance(expiration, (int, float)):
            return None
        if expiration is None or expiration <= time.time():
            await self._connection.delete(
                DeletePlan(
                    table=self._definition,
                    wheres=[
                        WhereClause("id", value=session_id),
                        WhereClause("expires_at", value=expiration),
                    ],
                ),
            )
            return None

        data = self.__decode(row.get("payload"))
        if data is None:
            return None

        try:
            expires_at = datetime.fromtimestamp(expiration, tz=UTC)
            return SessionRecord(id=session_id, data=data, expires_at=expires_at)
        except (OverflowError, OSError, ValueError) as error:
            from orionis.failure.runtime import capture_nowait

            capture_nowait(
                error,
                flow="session",
                phase="decode",
                operation="database.read",
            )
            return None

    async def write(self, record: SessionRecord) -> None:
        """
        Insert or replace the record keyed by its identifier.

        A record that has already expired is deleted instead of written.

        Parameters
        ----------
        record : orionis.session.entities.record.SessionRecord
            The record to persist.

        Returns
        -------
        None
            No return value.
        """
        expiration = int(record.expires_at.timestamp())

        if expiration <= time.time():
            await self.delete(record.id)
            return

        await self._ensureSchema()
        payload = self.__encode(record.data)

        updated = await self._connection.update(
            UpdatePlan(
                table=self._definition,
                values={"payload": payload, "expires_at": expiration},
                wheres=[WhereClause("id", value=record.id)],
            ),
        )
        if not updated:
            await self.__insertOrRetryUpdate(record.id, payload, expiration)

    async def __insertOrRetryUpdate(
        self,
        session_id: str,
        payload: str,
        expiration: int,
    ) -> None:
        """
        Insert a new session row, falling back to an update on conflict.

        Observe a failed retry separately and preserve the original insertion
        error when recovery cannot be confirmed.

        Parameters
        ----------
        session_id : str
            Unique session identifier.
        payload : str
            JSON-encoded session data already serialized by
            :meth:`orionis.session.stores.database.DatabaseSessionStore.write`.
        expiration : int
            Absolute expiration timestamp (whole epoch seconds).

        Returns
        -------
        None
            No return value.
        """
        try:
            async with self._connection.transaction():
                await self._connection.insert(
                    InsertPlan(
                        table=self._definition,
                        values=[
                            {
                                "id": session_id,
                                "payload": payload,
                                "expires_at": int(expiration),
                            },
                        ],
                    ),
                )
        except QueryException as error:
            from orionis.failure.runtime import capture

            try:
                updated = await self._connection.update(
                    UpdatePlan(
                        table=self._definition,
                        values={"payload": payload, "expires_at": int(expiration)},
                        wheres=[WhereClause("id", value=session_id)],
                    ),
                )
            except QueryException as recovery_error:
                await capture(
                    recovery_error,
                    flow="session",
                    phase="recovery",
                    operation="database.write",
                )
                updated = 0
            if not updated:
                raise
            await capture(
                error,
                flow="session",
                phase="recovery",
                operation="database.write",
                expected=True,
            )

    async def update(self, record: SessionRecord) -> bool:
        """
        Update only a live session row with a single SQL statement.

        Parameters
        ----------
        record : orionis.session.entities.record.SessionRecord
            Replacement payload and expiration.

        Returns
        -------
        bool
            False when the session was deleted or expired.
        """
        await self._ensureSchema()
        now = time.time()
        expiration = int(record.expires_at.timestamp())
        if expiration <= now:
            return False
        affected = await self._connection.update(
            UpdatePlan(
                table=self._definition,
                values={
                    "payload": self.__encode(record.data),
                    "expires_at": expiration,
                },
                wheres=[
                    WhereClause("id", value=record.id),
                    WhereClause("expires_at", operator=">", value=int(now)),
                ],
            ),
        )
        return affected > 0

    async def _insertOnce(self, record: SessionRecord) -> bool:
        """Insert a session without the ordinary store's upsert recovery.

        Parameters
        ----------
        record : SessionRecord
            New unique session or one-use delivery.

        Returns
        -------
        bool
            False if a live record already exists under the same ID.
        """
        try:
            async with self._connection.transaction():
                await self._connection.insert(
                    InsertPlan(
                        table=self._definition,
                        values=[
                            {
                                "id": record.id,
                                "payload": self.__encode(record.data),
                                "expires_at": int(record.expires_at.timestamp()),
                            },
                        ],
                    ),
                )
        except QueryException:
            if await self.read(record.id) is None:
                raise
            return False
        return True

    def _deliveryStore(self) -> DatabaseSessionStore:
        """Select the isolated page delivery store at HTTP startup.

        Returns
        -------
        DatabaseSessionStore
            Dedicated storage or a store supporting a disjoint key prefix.
        """
        return DatabaseSessionStore(self._connection, f"{self._table}_deliveries")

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
        await self._ensureSchema()
        if int(record.expires_at.timestamp()) <= time.time():
            return False
        if previous is None:
            return not remove and await self._insertOnce(record)

        # A matched no-op UPDATE obtains write ownership even on SQLite where
        # SELECT FOR UPDATE cannot protect a subsequent write. Do not depend
        # on changed-row counts or database text collations for equality.
        expiry = int(previous.expires_at.timestamp())
        async with self._connection.transaction():
            await self._connection.update(
                UpdatePlan(
                    table=self._definition,
                    values={"expires_at": expiry},
                    wheres=[
                        WhereClause("id", value=record.id),
                        WhereClause("expires_at", value=expiry),
                    ],
                ),
            )
            current = await self.read(record.id)
            if not previous._matches(current):
                return False
            if remove:
                return await self.delete(record.id)
            return await self.update(record)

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
            True only when a row was deleted.
        """
        await self._ensureSchema()
        affected = await self._connection.delete(
            DeletePlan(
                table=self._definition,
                wheres=[WhereClause("id", value=session_id)],
            ),
        )
        return affected > 0

    async def gc(self) -> None:
        """
        Remove all rows whose ``expires_at`` is in the past.

        Unlike a native TTL-backed cache, a SQL table never evicts stale
        rows on its own, so this performs a single bulk ``DELETE``.

        Returns
        -------
        None
            No return value.
        """
        await self._ensureSchema()
        await self._connection.delete(
            DeletePlan(
                table=self._definition,
                wheres=[
                    WhereClause("expires_at", operator="<=", value=int(time.time())),
                ],
            ),
        )

    # ── Serialization helpers ────────────────────────────────────────────────

    def __encode(self, data: dict[str, Any]) -> str:
        """
        Serialize *data* to a JSON string suitable for storage.

        Parameters
        ----------
        data : dict[str, typing.Any]
            Session data payload to encode.

        Returns
        -------
        str
            UTF-8 decoded JSON payload.
        """
        return _ENCODER.encode(data).decode()

    def __decode(self, raw: str | bytes | None) -> dict[str, Any] | None:
        """
        Deserialize a stored JSON payload back into a Python dict.

        Parameters
        ----------
        raw : str | bytes | None
            Raw payload read from the ``payload`` column.

        Returns
        -------
        dict[str, typing.Any] | None
            Decoded data, or ``None`` when *raw* is missing or invalid.
        """
        if raw is None:
            return None
        data = raw.encode() if isinstance(raw, str) else raw
        try:
            payload = _DECODER.decode(data)
        except (msgspec.DecodeError, UnicodeDecodeError) as error:
            from orionis.failure.runtime import capture_nowait

            capture_nowait(
                error,
                flow="session",
                phase="decode",
                operation="database.read",
            )
            return None
        return payload if isinstance(payload, dict) else None
