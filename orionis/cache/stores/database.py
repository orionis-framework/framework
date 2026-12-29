# ruff: noqa: ANN401, PLC0415, TC001
# Preserve arbitrary cache payload types and defer failure-runtime imports.
# Expose connection annotations to runtime dependency reflection.
"""Store cache entries and atomic lock owners in relational tables."""

from __future__ import annotations
import asyncio
import time
from itertools import batched
from typing import Any
import msgspec
import msgspec.json as _msgjson
from orionis.database.exceptions import QueryException
from orionis.database.contracts.connection import IConnection
from orionis.orm.query.expressions import (
    DeletePlan,
    InsertPlan,
    JoinCondition,
    JoinExpression,
    JoinType,
    KeyValues,
    SelectPlan,
    UpdatePlan,
    WhereClause,
    WhereType,
)
from orionis.orm.schema.table import TableDefinition
from orionis.orm.schema.types import Double, String, Text

# Sentinel object to distinguish "key not found" from a stored None value.
_MISSING = object()
"""Sentinel object to distinguish "key not found" from a stored None value."""

# Default lock table used when the config does not declare one explicitly.
_DEFAULT_LOCK_TABLE = "cache_locks"
"""Default lock table used when the config does not declare one explicitly."""

# Compare-and-swap rounds allowed before an increment gives up on contention.
_INCREMENT_ATTEMPTS = 25
"""Compare-and-swap rounds allowed before an increment gives up on contention."""

_READ_BATCH_SIZE = 500
"""Bound IN lists and leave room for the expiration parameter on eviction."""

_WRITE_BATCH_SIZE = 300
"""Keep three parameters per row below SQLite's historical 999-variable limit."""


def _build_entries_table(table: str) -> TableDefinition:
    """
    Build the table definition for the cache entries table.

    Parameters
    ----------
    table : str
        Logical table name for cache entries.

    Returns
    -------
    orionis.orm.schema.TableDefinition
        Definition with ``cache_key`` (primary key), ``cache_value``
        (JSON payload) and ``expiration`` (epoch seconds, sub-second
        precision, nullable) columns.
    """
    key_column = String(255).primary()
    key_column.name = "cache_key"

    value_column = Text().nullable()
    value_column.name = "cache_value"

    # Floating point: the public API accepts fractional TTLs.
    expiration_column = Double().nullable()
    expiration_column.name = "expiration"

    return TableDefinition(
        name=table,
        columns={
            "cache_key": key_column,
            "cache_value": value_column,
            "expiration": expiration_column,
        },
        primary_key="cache_key",
    )


def _build_locks_table(table: str) -> TableDefinition:
    """
    Build the table definition for the atomic-locks table.

    Parameters
    ----------
    table : str
        Logical table name for cache locks.

    Returns
    -------
    orionis.orm.schema.TableDefinition
        Definition with ``cache_key`` (primary key), ``owner`` and
        ``expiration`` (epoch seconds, sub-second precision) columns.
    """
    key_column = String(255).primary()
    key_column.name = "cache_key"

    owner_column = String(255).nullable()
    owner_column.name = "owner"

    # Floating point: lease durations are expressed in fractional seconds.
    expiration_column = Double().nullable()
    expiration_column.name = "expiration"

    return TableDefinition(
        name=table,
        columns={
            "cache_key": key_column,
            "owner": owner_column,
            "expiration": expiration_column,
        },
        primary_key="cache_key",
    )


class DatabaseCacheBackend:
    """
    Cache backend that stores entries in a relational database table.

    Mirrors ``database`` cache store: entries live in a
    dedicated table (``cache_key`` / ``cache_value`` / ``expiration``)
    resolved through the ``cache.stores.database`` configuration, and
    atomic locks used by ``Cache::lock()`` are kept in a separate
    ``cache_locks``-like table so the ``database`` driver does not
    require Redis or Memcached to support locking.
    """

    __slots__ = (
        "_connection",
        "_entry_definition",
        "_lock_definition",
        "_lock_table",
        "_ready",
        "_ready_lock",
        "_table",
    )
    """Declare the instance attribute slots reserved by this class."""

    def __init__(
        self,
        connection: IConnection,
        table: str,
        lock_table: str | None = None,
    ) -> None:
        """
        Initialize the backend bound to a connection and table names.

        Parameters
        ----------
        connection : orionis.database.contracts.IConnection
            Database connection used to store cache entries and locks.
        table : str
            Table name used to store cache entries.
        lock_table : str | None, optional
            Table name used to store atomic locks. Defaults to
            ``'cache_locks'`` when not provided.

        Returns
        -------
        None
            No return value.
        """
        if not connection.supportsUniqueConstraints():
            message = (
                "Database cache requires enforced unique constraints; "
                "Amazon Redshift cannot guarantee cache keys or atomic locks."
            )
            raise QueryException(message)
        self._connection = connection
        """Database connection used to store cache entries and locks."""
        self._table = table
        """Table name used to store cache entries."""
        self._lock_table = lock_table or _DEFAULT_LOCK_TABLE
        """
        Table name used to store atomic locks. Defaults to ``'cache_locks'`` when
        not provided.
        """
        self._entry_definition = _build_entries_table(self._table)
        """Entry definition produced by ``_build_entries_table``."""
        self._lock_definition = _build_locks_table(self._lock_table)
        """Lock definition produced by ``_build_locks_table``."""
        self._ready = False
        """Ready flag used by ``DatabaseCacheBackend``."""
        self._ready_lock = asyncio.Lock()
        """Synchronization primitive controlling access to ready lock."""

    # ── Schema bootstrap ─────────────────────────────────────────────────────

    async def migrate(self) -> None:
        """
        Create the framework cache and lock tables without removing existing data.

        Returns
        -------
        None
            No return value.

        Raises
        ------
        orionis.database.QueryException
            If the connection cannot create either table.
        """
        await self._ensureSchema()

    async def _ensureSchema(self) -> None:
        """
        Create the cache and lock tables on first use, if missing.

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
            await self._connection.createTable(self._entry_definition)
            await self._connection.createTable(self._lock_definition)
            self._ready = True

    # ── Serialization helpers ────────────────────────────────────────────────

    def __encode(self, value: Any) -> str:
        """
        Serialize *value* to a JSON string suitable for storage.

        Parameters
        ----------
        value : typing.Any
            JSON-serializable value to encode.

        Returns
        -------
        str
            UTF-8 decoded JSON payload.
        """
        return _msgjson.encode(value).decode()

    def __decode(self, raw: str | bytes | None) -> Any:
        """
        Deserialize a stored JSON payload back into a Python object.

        Parameters
        ----------
        raw : str | bytes | None
            Raw payload read from the ``cache_value`` column.

        Returns
        -------
        typing.Any
            Decoded value, or ``None`` when *raw* is missing or invalid.
        """
        if raw is None:
            return None
        data = raw.encode() if isinstance(raw, str) else raw
        try:
            return _msgjson.decode(data)
        except msgspec.DecodeError as error:
            from orionis.failure.runtime import capture_nowait

            capture_nowait(
                error,
                flow="cache",
                phase="decode",
                operation="database.read",
            )
            return None

    # ── Public async API (mirrors FileCacheBackend) ──────────────────────────

    async def get(self, key: str, default: Any = None) -> Any:
        """
        Return the cached value for *key*, or *default* when absent/expired.

        Expired entries are deleted on first read (lazy eviction),
        mirroring ``DatabaseStore::get()``.

        Parameters
        ----------
        key : str
            Cache key.
        default : typing.Any
            Value returned when the key is not found or has expired.

        Returns
        -------
        typing.Any
            Stored value or *default*.
        """
        await self._ensureSchema()
        rows = await self._connection.select(
            SelectPlan(
                table=self._entry_definition,
                columns=("cache_value", "expiration"),
                wheres=[WhereClause("cache_key", value=key)],
            ),
        )
        if not rows:
            return default

        row = rows[0]
        expiration = row.get("expiration")
        if expiration is not None and time.time() >= expiration:
            await self._connection.delete(
                DeletePlan(
                    table=self._entry_definition,
                    wheres=[
                        WhereClause("cache_key", value=key),
                        WhereClause("expiration", operator="<=", value=time.time()),
                    ],
                ),
            )
            return default

        return self.__decode(row.get("cache_value"))

    async def set(self, key: str, value: Any, ttl: float | None = None) -> bool:
        """
        Store *value* under *key* with an optional TTL in seconds.

        Updates the row when it already exists, otherwise inserts a new
        one, providing upsert semantics across every supported dialect
        without relying on driver-specific ``ON CONFLICT`` syntax.

        Parameters
        ----------
        key : str
            Cache key.
        value : typing.Any
            JSON-serializable value to cache.
        ttl : float | None
            Time-to-live in seconds. ``None`` means no expiry.

        Returns
        -------
        bool
            Always True.

        Raises
        ------
        orionis.database.exceptions.QueryException
            If the row cannot be inserted or updated.
        """
        await self._ensureSchema()
        await self.__storeEntry(key, self.__encode(value), ttl)
        return True

    async def __storeEntry(self, key: str, encoded: str, ttl: float | None) -> None:
        """
        Update or insert one encoded entry using portable statements.

        Parameters
        ----------
        key : str
            Cache key.
        encoded : str
            Serialized JSON value.
        ttl : float or None
            Time to live in seconds, or None for no expiration.

        Returns
        -------
        None
            Store the entry or propagate the write failure.
        """
        expiration = time.time() + ttl if ttl is not None else None

        updated = await self._connection.update(
            UpdatePlan(
                table=self._entry_definition,
                values={"cache_value": encoded, "expiration": expiration},
                wheres=[WhereClause("cache_key", value=key)],
            ),
        )
        if not updated:
            await self.__insertOrRetryUpdate(key, encoded, expiration)

    async def __insertOrRetryUpdate(
        self,
        key: str,
        encoded: str,
        expiration: float | None,
    ) -> None:
        """
        Insert a new cache row, falling back to an update on conflict.

        Parameters
        ----------
        key : str
            Cache key.
        encoded : str
            JSON-encoded value already serialized by :meth:`set`.
        expiration : float | None
            Absolute expiration timestamp, or ``None`` for no expiry.

        Returns
        -------
        None
            No return value.
        """
        try:
            await self._connection.insert(
                InsertPlan(
                    table=self._entry_definition,
                    values=[
                        {
                            "cache_key": key,
                            "cache_value": encoded,
                            "expiration": expiration,
                        },
                    ],
                ),
            )
        except QueryException as error:
            # Another writer inserted the row first; retry as an update.
            updated = await self._connection.update(
                UpdatePlan(
                    table=self._entry_definition,
                    values={"cache_value": encoded, "expiration": expiration},
                    wheres=[WhereClause("cache_key", value=key)],
                ),
            )
            if not updated:
                raise
            from orionis.failure.runtime import capture

            await capture(
                error,
                flow="cache",
                phase="recovery",
                operation="database.set",
                expected=True,
            )

    async def _compareAndSet(
        self,
        key: str,
        expected: dict,
        replacement: dict | None,
        ttl: int,
    ) -> bool:
        """Replace or remove a live entry matching the exact expected payload.

        Parameters
        ----------
        key : str
            Cache key, including the caller's repository prefix.
        expected : dict
            Previously observed JSON object.
        replacement : dict | None
            New value, or None for an atomic removal.
        ttl : int
            Remaining lifetime of the replacement in seconds.

        Returns
        -------
        bool
            Whether one matching live entry was changed.
        """
        await self._ensureSchema()
        async with self._connection.transaction():
            # Request a row write lock even on SQLite, then compare the full
            # value in Python to avoid case-insensitive SQL text comparison.
            await self._connection.update(
                UpdatePlan(
                    table=self._entry_definition,
                    values={"cache_key": key},
                    wheres=[WhereClause("cache_key", value=key)],
                ),
            )
            if self.__encode(await self.get(key)) != self.__encode(expected):
                return False
            if replacement is None:
                return bool(await self.delete(key))
            return await self.replace(key, replacement, ttl)

    async def replace(self, key: str, value: Any, ttl: float | None = None) -> bool:
        """
        Replace a live cache row with a single conditional update.

        Parameters
        ----------
        key : str
            Existing cache key.
        value : typing.Any
            Replacement value.
        ttl : float | None
            Replacement lifetime in seconds.

        Returns
        -------
        bool
            False when the entry is missing or has expired.
        """
        await self._ensureSchema()
        now = time.time()
        affected = await self._connection.update(
            UpdatePlan(
                table=self._entry_definition,
                values={
                    "cache_value": self.__encode(value),
                    "expiration": now + ttl if ttl is not None else None,
                },
                wheres=[
                    WhereClause("cache_key", value=key),
                    WhereClause(
                        "",
                        where_type=WhereType.NESTED,
                        value=[
                            WhereClause("expiration", where_type=WhereType.NULL),
                            WhereClause(
                                "expiration",
                                operator=">",
                                value=now,
                                boolean="or",
                            ),
                        ],
                    ),
                ],
            ),
        )
        return affected > 0

    async def exists(self, key: str) -> bool:
        """
        Return True if *key* exists and has not expired.

        Parameters
        ----------
        key : str
            Cache key.

        Returns
        -------
        bool
            True when the cache key exists and its entry has not expired.
        """
        return await self.get(key, default=_MISSING) is not _MISSING

    async def delete(self, key: str) -> int:
        """
        Remove *key* from the store.

        Parameters
        ----------
        key : str
            Cache key.

        Returns
        -------
        int
            1 if the key existed, 0 otherwise.
        """
        await self._ensureSchema()
        return await self._connection.delete(
            DeletePlan(
                table=self._entry_definition,
                wheres=[WhereClause("cache_key", value=key)],
            ),
        )

    async def clear(self) -> bool:
        """
        Remove all cache entries from the store table.

        Returns
        -------
        bool
            Always True.
        """
        await self._ensureSchema()
        await self._connection.delete(DeletePlan(table=self._entry_definition))
        return True

    async def multiGet(self, keys: list[str], default: Any = None) -> list[Any]:
        """
        Return a list of values for *keys* in the same order.

        Parameters
        ----------
        keys : list[str]
            Cache keys.
        default : typing.Any
            Returned for each missing/expired key.

        Returns
        -------
        list[typing.Any]
            Cached values in key order, using the supplied default for misses.
        """
        if not keys:
            return []
        await self._ensureSchema()
        values = []
        for batch in batched(keys, _READ_BATCH_SIZE, strict=False):
            values.extend(await self.__readBatch(batch, default))
        return values

    async def __readBatch(self, keys: tuple[str, ...], default: Any) -> list[Any]:
        """
        Fetch a bounded key group and evict only rows that remain expired.

        Parameters
        ----------
        keys : tuple of str
            Keys in caller order, including duplicates.
        default : typing.Any
            Value for missing or expired keys.

        Returns
        -------
        list
            Independently decoded values in the requested order.
        """
        unique = dict.fromkeys(keys)
        rows = await self._connection.select(
            SelectPlan(
                table=self._entry_definition,
                columns=("cache_key", "cache_value", "expiration"),
                wheres=[
                    WhereClause(
                        "cache_key",
                        where_type=WhereType.IN,
                        value=list(unique),
                    ),
                ],
            ),
        )
        if not rows:
            return [default] * len(keys)
        found = {row["cache_key"]: row for row in rows}
        missing = tuple(key for key in unique if key not in found)
        if missing:
            aliases = await self.__readAliases(missing)
            found.update((row["requested_key"], row) for row in aliases)
        now = time.time()
        expired = {
            key
            for key, row in found.items()
            if key in unique
            and row["expiration"] is not None
            and row["expiration"] <= now
        }
        if expired:
            await self._connection.delete(
                DeletePlan(
                    table=self._entry_definition,
                    wheres=[
                        WhereClause(
                            "cache_key",
                            where_type=WhereType.IN,
                            value=list(expired),
                        ),
                        WhereClause("expiration", operator="<=", value=now),
                    ],
                ),
            )

        return [
            self.__decode(found[key]["cache_value"])
            if key in found and key not in expired
            else default
            for key in keys
        ]

    async def __readAliases(self, keys: tuple[str, ...]) -> list[dict[str, Any]]:
        """
        Resolve non-exact matches with the database column's own collation.

        Parameters
        ----------
        keys : tuple of str
            Distinct keys missing from the exact-match index.

        Returns
        -------
        list of dict
            Matching rows indexed by the original requested spelling.
        """
        # Avoid building a key relation for ordinary cache misses.
        matches = await self._connection.select(
            SelectPlan(
                table=self._entry_definition,
                columns=("cache_key",),
                wheres=[
                    WhereClause("cache_key", where_type=WhereType.IN, value=list(keys)),
                ],
                limit_value=1,
            ),
        )
        if not matches:
            return []
        return await self._connection.select(
            SelectPlan(
                table=self._entry_definition,
                alias="entries",
                columns=("requested.requested_key", "cache_value", "expiration"),
                joins=[
                    JoinExpression(
                        JoinType.INNER,
                        KeyValues(keys),
                        alias="requested",
                        conditions=[
                            JoinCondition(
                                "entries.cache_key",
                                second="requested.requested_key",
                            ),
                        ],
                    ),
                ],
            ),
        )

    async def multiSet(
        self,
        pairs: list[tuple[str, Any]],
        ttl: float | None = None,
    ) -> bool:
        """
        Store multiple key/value pairs with an optional shared TTL.

        Parameters
        ----------
        pairs : list[tuple[str, typing.Any]]
            Sequence of (key, value) pairs.
        ttl : float | None
            Shared TTL applied to every pair.

        Returns
        -------
        bool
            Always True.
        """
        if pairs:
            await self._ensureSchema()
        for batch in batched(pairs, _WRITE_BATCH_SIZE, strict=False):
            rows = []
            try:
                for key, value in batch:
                    rows.append(
                        {
                            "cache_key": key,
                            "cache_value": self.__encode(value),
                            "expiration": time.time() + ttl
                            if ttl is not None
                            else None,
                        },
                    )
            finally:
                # If encoding fails, persist only the successfully encoded
                # prefix before propagating the error, as individual sets do.
                if rows:
                    await self.__storeBatch(rows, ttl)
        return True

    async def __storeBatch(self, rows: list[dict[str, Any]], ttl: float | None) -> None:
        """
        Upsert a bounded batch or fall back to individual writes in input order.

        Parameters
        ----------
        rows : list of dict
            Serialized entries in caller order, including repeated keys.
        ttl : float or None
            Entry lifetime to apply when writing individual rows.

        Returns
        -------
        None
            Keep successful earlier writes if a later entry fails.
        """
        plan = InsertPlan(table=self._entry_definition, values=rows)
        if await self._connection.tryBatchUpsert(plan):
            return
        for row in rows:
            await self.__storeEntry(row["cache_key"], row["cache_value"], ttl)

    # Expose bulk operations through aiocache's method names.
    multi_get = multiGet
    multi_set = multiSet

    async def add(self, key: str, value: Any, ttl: float | None = None) -> bool:
        """
        Store *value* under *key* only if the key does not already exist.

        The primary key decides the winner, so concurrent callers never
        both succeed and the operation is safe as a mutual-exclusion
        primitive.

        Parameters
        ----------
        key : str
            Cache key.
        value : typing.Any
            Value to store.
        ttl : float | None
            Optional TTL in seconds.

        Returns
        -------
        bool
            True on success.

        Raises
        ------
        ValueError
            If the key already exists and has not expired.
        orionis.database.QueryException
            If the insert fails for any reason other than the key being
            already taken.
        """
        await self._ensureSchema()

        # Release the slot when the previous entry is merely lingering.
        await self._connection.delete(
            DeletePlan(
                table=self._entry_definition,
                wheres=[
                    WhereClause("cache_key", value=key),
                    WhereClause("expiration", where_type=WhereType.NOT_NULL),
                    WhereClause("expiration", operator="<=", value=time.time()),
                ],
            ),
        )

        expiration = time.time() + ttl if ttl is not None else None
        try:
            await self._connection.insert(
                InsertPlan(
                    table=self._entry_definition,
                    values=[
                        {
                            "cache_key": key,
                            "cache_value": self.__encode(value),
                            "expiration": expiration,
                        },
                    ],
                ),
            )
        except QueryException as exc:
            if not await self.exists(key):
                raise
            msg = f"Key {key!r} already exists in the cache."
            raise ValueError(msg) from exc
        return True

    async def increment(self, key: str, delta: int = 1) -> int:
        """
        Increment the integer stored at *key* by *delta*.

        Creates the key with value *delta* if it does not exist.  The
        update is applied with a compare-and-swap so concurrent writers
        never lose an increment, without relying on row-locking syntax
        that not every dialect supports.

        Parameters
        ----------
        key : str
            Cache key.
        delta : int
            Amount to add (use negative values to decrement).

        Returns
        -------
        int
            New value after increment.

        Raises
        ------
        orionis.database.QueryException
            If contention prevents the update from landing after
            ``_INCREMENT_ATTEMPTS`` rounds.
        """
        await self._ensureSchema()

        for _ in range(_INCREMENT_ATTEMPTS):
            counter = await self.__currentCounter(key)

            if counter is None:
                try:
                    await self.add(key, delta)
                except ValueError:
                    continue
                return delta

            raw, current = counter
            new_value = current + delta
            updated = await self._connection.update(
                UpdatePlan(
                    table=self._entry_definition,
                    values={"cache_value": self.__encode(new_value)},
                    wheres=[
                        WhereClause("cache_key", value=key),
                        WhereClause("cache_value", value=raw),
                    ],
                ),
            )
            if updated:
                return new_value

        error_msg = (
            f"Could not increment {key!r} after {_INCREMENT_ATTEMPTS} "
            "attempts because of concurrent writers."
        )
        raise QueryException(error_msg)

    async def __currentCounter(self, key: str) -> tuple[str, int] | None:
        """
        Return the raw payload and integer value stored at *key*.

        Parameters
        ----------
        key : str
            Cache key.

        Returns
        -------
        tuple[str, int] | None
            The stored payload exactly as persisted, used later as the
            compare-and-swap witness, together with its integer value.
            ``None`` when the row is missing or already expired.
        """
        rows = await self._connection.select(
            SelectPlan(
                table=self._entry_definition,
                columns=("cache_value", "expiration"),
                wheres=[WhereClause("cache_key", value=key)],
            ),
        )
        if not rows:
            return None

        row = rows[0]
        expiration = row.get("expiration")
        if expiration is not None and expiration <= time.time():
            return None

        raw = row.get("cache_value")
        return raw, int(self.__decode(raw) or 0)

    # ── Atomic locks (backing orionis.cache.locks.lock.CacheLock) ───────────

    async def acquireLock(self, key: str, owner: str, lease: float) -> bool:
        """
        Attempt to acquire the row-based lock for *key* in a single try.

        Inserts a fresh row for the lock, or steals an expired or
        self-owned row when the insert conflicts, mirroring
        ``DatabaseLock::acquire()``.

        Parameters
        ----------
        key : str
            Resource key to lock.
        owner : str
            Unique token identifying the caller attempting to acquire.
        lease : float
            Number of seconds the lock remains valid once acquired.

        Returns
        -------
        bool
            True when the lock was acquired.

        Raises
        ------
        orionis.database.exceptions.QueryException
            If insertion fails without an existing competing lock row.
        """
        await self._ensureSchema()
        now = time.time()
        expiration = now + lease
        try:
            await self._connection.insert(
                InsertPlan(
                    table=self._lock_definition,
                    values=[
                        {
                            "cache_key": key,
                            "owner": owner,
                            "expiration": expiration,
                        },
                    ],
                ),
            )
        except QueryException as error:
            updated = await self._connection.update(
                UpdatePlan(
                    table=self._lock_definition,
                    values={"owner": owner, "expiration": expiration},
                    wheres=[
                        WhereClause("cache_key", value=key),
                        WhereClause(
                            "",
                            where_type=WhereType.NESTED,
                            value=[
                                WhereClause("owner", value=owner),
                                WhereClause(
                                    "expiration",
                                    operator="<=",
                                    value=now,
                                    boolean="or",
                                ),
                            ],
                        ),
                    ],
                ),
            )
            if not updated:
                rows = await self._connection.select(
                    SelectPlan(
                        table=self._lock_definition,
                        columns=("cache_key",),
                        wheres=[WhereClause("cache_key", value=key)],
                    ),
                )
                if not rows:
                    raise
            from orionis.failure.runtime import capture

            await capture(
                error,
                flow="cache",
                phase="recovery",
                operation="database.lock",
                expected=True,
            )
            return updated > 0
        return True

    async def releaseLock(self, key: str, owner: str) -> None:
        """
        Release the row-based lock for *key* when still owned by *owner*.

        Parameters
        ----------
        key : str
            Resource key to release.
        owner : str
            Token that must match the current row owner.

        Returns
        -------
        None
            No return value.
        """
        await self._connection.delete(
            DeletePlan(
                table=self._lock_definition,
                wheres=[
                    WhereClause("cache_key", value=key),
                    WhereClause("owner", value=owner),
                ],
            ),
        )


def build(
    connection: IConnection,
    table: str,
    lock_table: str | None = None,
) -> DatabaseCacheBackend:
    """
    Build and return a ``DatabaseCacheBackend``.

    Parameters
    ----------
    connection : orionis.database.contracts.IConnection
        Database connection used to store cache entries and locks.
    table : str
        Table name used to store cache entries.
    lock_table : str | None
        Table name used to store atomic locks.

    Returns
    -------
    orionis.cache.stores.database.DatabaseCacheBackend
        Configured database-backed cache backend.
    """
    return DatabaseCacheBackend(
        connection=connection,
        table=table,
        lock_table=lock_table,
    )
