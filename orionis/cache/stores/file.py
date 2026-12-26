# ruff: noqa: ANN401, PLC0415, TC003
# Preserve arbitrary cache payload types and defer failure-runtime imports.
# Expose pathlib annotations to runtime dependency reflection.
"""Implement asynchronous cache operations over filesystem entries.

Wait for active worker operations before propagating caller cancellation.
Persist expiration deadlines as epoch seconds so they survive system restarts.
"""

import asyncio
import hashlib
import secrets
import threading
import time
from pathlib import Path
from typing import Any, Self
from zlib import crc32
import msgspec
import msgspec.json as _msgjson
from filelock import BaseFileLock, FileLock
from orionis.support.concurrency import complete_on_cancel

# Sentinel object to distinguish "key not found" from a stored None value.
_MISSING = object()
"""Sentinel object to distinguish "key not found" from a stored None value."""

# Retry budget for a rename refused because another process holds the target.
_REPLACE_ATTEMPTS: int = 3
"""Retry budget for a rename refused because another process holds the target."""
_REPLACE_BACKOFF_SECONDS: float = 0.005
"""Replace backoff seconds value used by ``file``."""
_LOCK_STRIPES: int = 64
"""Lock stripes value used by ``file``."""


class FileCacheBackend:
    """Implement asynchronous cache operations over filesystem entries."""

    __slots__ = ("_counter_lock", "_locks", "_path", "_rename_lock")
    """Declare the instance attribute slots reserved by this class."""

    def __init__(self: Self, path: Path) -> None:
        """
        Initialize the backend and create the cache directory if needed.

        Parameters
        ----------
        path : pathlib.Path
            Directory where cache files will be stored.

        Returns
        -------
        None
            No return value.
        """
        path = path.resolve()
        self._path: Path = path
        """Directory where cache files will be stored."""
        # Queue counter updates made through this backend instance.
        self._counter_lock = asyncio.Lock()
        """Queue counter updates made through this backend instance."""
        # Writes run in worker threads, so the rename needs a thread lock.
        self._rename_lock = threading.Lock()
        """Writes run in worker threads, so the rename needs a thread lock."""
        path.mkdir(parents=True, exist_ok=True)
        self._locks = tuple(
            FileLock(path / f".cache-lock-{index}", timeout=10)
            for index in range(_LOCK_STRIPES)
        )
        """Locks produced by ``tuple``."""

    @property
    def lockNamespace(self: Self) -> Path:
        """
        Return the canonical directory used to identify cache locks.

        Returns
        -------
        pathlib.Path
            Absolute directory shared by backends storing the same files.
        """
        return self._path

    # ── Internal helpers ────────────────────────────────────────────────────

    def __lock(self: Self, file: Path) -> BaseFileLock:
        """
        Select the stable cross-process lock stripe for a cache file.

        Parameters
        ----------
        file : pathlib.Path
            Cache file protected by the lock.

        Returns
        -------
        ``filelock.BaseFileLock``
            Platform lock shared by writes, replacement and deletion.
        """
        return self._locks[crc32(file.name.encode()) % _LOCK_STRIPES]

    def __file(self: Self, key: str) -> Path:
        """
        Return the filesystem path for *key*.

        Parameters
        ----------
        key : str
            Cache key.

        Returns
        -------
        pathlib.Path
            Path to the corresponding ``.json`` file.
        """
        digest = hashlib.sha256(key.encode()).hexdigest()
        return self._path / f"{digest}.json"

    @staticmethod
    def __tempPath(file: Path) -> Path:
        """
        Return a unique staging path for *file*.

        Parameters
        ----------
        file : pathlib.Path
            Target cache file.

        Returns
        -------
        pathlib.Path
            Sibling path ending in ``.tmp`` that no concurrent writer of
            the same key can collide with.
        """
        return file.with_name(f"{file.name}.{secrets.token_hex(8)}.tmp")

    def __readSync(self: Self, file: Path) -> dict | None:
        """
        Read and decode a cache file synchronously.

        Parameters
        ----------
        file : pathlib.Path
            Path to the cache file.

        Returns
        -------
        dict | None
            Live entry, or None when absent, expired, unreadable or malformed.
        """
        with self.__lock(file):
            return self.__readEntryUnlocked(file)

    @staticmethod
    def __readEntryUnlocked(file: Path, *, strict_io: bool = False) -> dict | None:
        """
        Read a cache entry while its file lock is held.

        Parameters
        ----------
        file : pathlib.Path
            Path to the cache entry.
        strict_io : bool
            Propagate I/O errors before deciding whether to overwrite a file.

        Returns
        -------
        dict | None
            Live decoded entry, or None when missing, expired, or invalid.

        Raises
        ------
        OSError
            If a strict read fails for a reason other than a missing file.
        """
        try:
            entry = _msgjson.decode(file.read_bytes())
        except FileNotFoundError:
            return None
        except (OSError, msgspec.DecodeError) as error:
            if strict_io and isinstance(error, OSError):
                raise
            from orionis.failure.runtime import capture_nowait

            capture_nowait(error, flow="cache", phase="read", operation="file_cache")
            return None
        if not isinstance(entry, dict) or "v" not in entry:
            return None
        expiration = entry.get("e")
        if expiration is not None and not isinstance(expiration, int | float):
            return None
        if expiration is not None and time.time() >= expiration:
            file.unlink(missing_ok=True)
            return None
        return entry

    def __writeSync(self: Self, file: Path, entry: dict) -> None:
        """
        Atomically write *entry* to *file* via tmp-then-rename.

        Parameters
        ----------
        file : pathlib.Path
            Target cache file.
        entry : dict
            Serializable cache entry.

        Returns
        -------
        None
            No return value.

        Raises
        ------
        OSError
            If the entry cannot be staged or renamed into place.
        """
        with self.__lock(file):
            self.__writeEntryUnlocked(file, entry)

    def __writeEntryUnlocked(self: Self, file: Path, entry: dict) -> None:
        """
        Publish a cache entry while its file lock is held.

        Parameters
        ----------
        file : pathlib.Path
            Destination cache file.
        entry : dict
            Encodable cache entry.

        Returns
        -------
        None
            No return value.

        Raises
        ------
        OSError
            If staging or publishing the entry fails.
        """
        data = _msgjson.encode(entry)
        tmp = self.__tempPath(file)
        try:
            tmp.write_bytes(data)
            self.__replaceSync(tmp, file)
        except OSError:
            try:
                tmp.unlink(missing_ok=True)
            except OSError as cleanup_error:
                from orionis.failure.runtime import capture_nowait

                capture_nowait(
                    cleanup_error,
                    flow="cache",
                    phase="cleanup",
                    operation="file_cache",
                )
            raise

    def __replaceSync(self: Self, tmp: Path, file: Path) -> None:
        """
        Publish *tmp* as *file*, retrying a transient sharing violation.

        Parameters
        ----------
        tmp : pathlib.Path
            Staging file holding the encoded entry.
        file : pathlib.Path
            Destination cache file.

        Returns
        -------
        None
            No return value.

        Raises
        ------
        OSError
            If the rename keeps failing after the last attempt.
        """
        last = _REPLACE_ATTEMPTS - 1
        for attempt in range(_REPLACE_ATTEMPTS):
            try:
                with self._rename_lock:
                    tmp.replace(file)
            except PermissionError as error:
                # Windows refuses the rename while another process swaps it.
                if attempt == last:
                    raise
                from orionis.failure.runtime import capture_nowait

                capture_nowait(
                    error,
                    flow="cache",
                    phase="retry",
                    expected=True,
                    operation="file_cache",
                    metadata={"attempt": attempt + 1},
                )
                time.sleep(_REPLACE_BACKOFF_SECONDS)
            else:
                return

    def __createSync(self: Self, file: Path, entry: dict) -> bool:
        """
        Publish *entry* atomically when the locked file has no live value.

        Parameters
        ----------
        file : pathlib.Path
            Target cache file.
        entry : dict
            Serializable cache entry.

        Returns
        -------
        bool
            ``True`` when the file was created by this call, ``False``
            when another writer got there first.
        """
        with self.__lock(file):
            try:
                file.stat()
            except FileNotFoundError:
                pass
            else:
                if self.__readEntryUnlocked(file, strict_io=True) is not None:
                    return False
            self.__writeEntryUnlocked(file, entry)
            return True

    def __unlinkSync(self: Self, file: Path) -> int:
        """
        Remove *file*, ignoring missing-file errors.

        Parameters
        ----------
        file : pathlib.Path
            File to remove.

        Returns
        -------
        int
            One when a file was removed, otherwise zero.
        """
        with self.__lock(file):
            try:
                file.unlink()
            except FileNotFoundError:
                return 0
            return 1

    def __replaceIfPresent(
        self: Self,
        file: Path,
        entry: dict | None,
        expected: bytes | None = None,
    ) -> bool:
        """
        Replace a live entry while holding its cross-process lock.

        Parameters
        ----------
        file : pathlib.Path
            Target cache file.
        entry : dict | None
            Encoded replacement entry, or None for a removal.
        expected : bytes | None
            Compare the stored value to this JSON image when provided.

        Returns
        -------
        bool
            False when the previous entry has disappeared or expired.
        """
        with self.__lock(file):
            current = self.__readEntryUnlocked(file)
            if current is None:
                return False
            if expected is not None and _msgjson.encode(current["v"]) != expected:
                return False
            if entry is None:
                file.unlink()
                return True
            self.__writeEntryUnlocked(file, entry)
            return True

    # ── Public async API (mirrors aiocache BaseCache interface) ─────────────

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
        entry = (
            {"v": replacement, "e": time.time() + ttl}
            if replacement is not None
            else None
        )
        return await complete_on_cancel(
            asyncio.to_thread(
                self.__replaceIfPresent,
                self.__file(key),
                entry,
                _msgjson.encode(expected),
            ),
        )

    async def get(self: Self, key: str, default: Any | None = None) -> Any:
        """
        Return the cached value for *key*, or *default* when absent/expired.

        Expired entries are deleted on first read (lazy eviction).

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
        file = self.__file(key)
        entry = await complete_on_cancel(asyncio.to_thread(self.__readSync, file))
        if entry is None:
            return default

        return entry.get("v")

    async def replace(
        self: Self,
        key: str,
        value: Any,
        ttl: float | None = None,
    ) -> bool:
        """
        Replace an existing live key without recreating a deleted entry.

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
            Whether the entry was replaced atomically.
        """
        entry = {
            "v": value,
            "e": time.time() + ttl if ttl is not None else None,
        }
        return await complete_on_cancel(
            asyncio.to_thread(self.__replaceIfPresent, self.__file(key), entry),
        )

    async def set(self: Self, key: str, value: Any, ttl: float | None = None) -> bool:
        """
        Store *value* under *key* with an optional TTL in seconds.

        Parameters
        ----------
        key : str
            Cache key.
        value : typing.Any
            JSON-serializable value to cache.
        ttl : float | None
            Time-to-live in seconds. None means no expiry.

        Returns
        -------
        bool
            Always True.
        """
        entry: dict[str, Any] = {
            "v": value,
            "e": time.time() + ttl if ttl is not None else None,
        }
        file = self.__file(key)
        await complete_on_cancel(asyncio.to_thread(self.__writeSync, file, entry))
        return True

    async def exists(self: Self, key: str) -> bool:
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

    async def delete(self: Self, key: str) -> int:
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
        file = self.__file(key)
        return await complete_on_cancel(asyncio.to_thread(self.__unlinkSync, file))

    async def clear(self: Self) -> bool:
        """
        Remove all cache entries from the store directory.

        Returns
        -------
        bool
            Always True.
        """

        def _clear_all() -> None:
            """
            Remove cache entries and abandoned staging files.

            Returns
            -------
            None
                No return value.
            """
            for f in self._path.glob("*.json"):
                self.__unlinkSync(f)
            for f in self._path.glob("*.tmp"):
                stem, marker, _token = f.name.rpartition(".json.")
                if marker:
                    target = f.with_name(f"{stem}.json")
                    with self.__lock(target):
                        f.unlink(missing_ok=True)
                else:
                    f.unlink(missing_ok=True)

        await complete_on_cancel(asyncio.to_thread(_clear_all))
        return True

    async def multiGet(
        self: Self,
        keys: list[str],
        default: Any | None = None,
    ) -> list[Any]:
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
        stopped = threading.Event()

        def read_many() -> list[Any]:
            """
            Read the batch under the existing per-file lock stripes.

            Returns
            -------
            list[typing.Any]
                Values in request order, including duplicates and missing defaults.
            """
            result = []
            for key in keys:
                if stopped.is_set():
                    break
                entry = self.__readSync(self.__file(key))
                result.append(default if entry is None else entry.get("v"))
            return result

        return await complete_on_cancel(
            asyncio.to_thread(read_many),
            on_cancel=stopped.set,
        )

    async def multiSet(
        self: Self,
        pairs: list[tuple[str, Any]],
        ttl: float | None = None,
    ) -> bool:
        """
        Store multiple key/value pairs with an optional TTL.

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
        stopped = threading.Event()

        def write_many() -> None:
            """
            Write in order, retaining per-key TTL and partial-error semantics.

            Returns
            -------
            None
                No return value.
            """
            for key, value in pairs:
                if stopped.is_set():
                    break
                entry = {
                    "v": value,
                    "e": time.time() + ttl if ttl is not None else None,
                }
                self.__writeSync(self.__file(key), entry)

        await complete_on_cancel(
            asyncio.to_thread(write_many),
            on_cancel=stopped.set,
        )
        return True

    # Expose bulk operations through aiocache's method names.
    multi_get = multiGet
    multi_set = multiSet

    async def add(self: Self, key: str, value: Any, ttl: float | None = None) -> bool:
        """
        Store *value* under *key* only if the key does not already exist.

        Hold the cross-process file lock while checking absence and atomically
        publishing a staged entry. Concurrent callers cannot both succeed.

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
        """
        entry: dict[str, Any] = {
            "v": value,
            "e": time.time() + ttl if ttl is not None else None,
        }
        file = self.__file(key)
        created = await complete_on_cancel(
            asyncio.to_thread(self.__createSync, file, entry),
        )

        if not created:
            error_msg = f"Key {key!r} already exists in the cache."
            raise ValueError(error_msg)

        return created

    async def increment(self: Self, key: str, delta: int = 1) -> int:
        """
        Increment the integer stored at *key* by *delta*.

        Creates the key with value *delta* if it does not exist, and keeps
        the expiry of an existing entry untouched.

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
        """
        async with self._counter_lock:
            return await complete_on_cancel(
                asyncio.to_thread(self.__incrementSync, self.__file(key), delta),
            )

    def __incrementSync(self: Self, file: Path, delta: int) -> int:
        """
        Update a counter while holding its file lock.

        Parameters
        ----------
        file : pathlib.Path
            Counter file to update.
        delta : int
            Amount to add to the current value.

        Returns
        -------
        int
            Updated counter value.
        """
        with self.__lock(file):
            entry = self.__readEntryUnlocked(file)
            current: Any = 0
            expiration: float | None = None

            if entry is not None:
                stored_expiry: float | None = entry.get("e")
                if stored_expiry is None or time.time() <= stored_expiry:
                    current = entry.get("v") or 0
                    expiration = stored_expiry

            new_value = int(current) + delta
            self.__writeEntryUnlocked(file, {"v": new_value, "e": expiration})
            return new_value
