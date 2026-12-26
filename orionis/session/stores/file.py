# ruff: noqa: PLC0415, SLF001
# Load failure capture only when an I/O or decoding failure occurs.

"""Persist each session as a JSON file."""

import asyncio
import os
import re
import secrets
import threading
import time
import msgspec
import msgspec.json as _msgspec_json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from zlib import crc32
from filelock import BaseFileLock, FileLock
from orionis.session.contracts.store import _GuardedStore
from orionis.session.entities.record import SessionRecord
from orionis.session.exceptions import SessionStorageException
from orionis.support.concurrency import complete_on_cancel


class _SessionPayload(msgspec.Struct, frozen=True, gc=False):
    """
    Represent the serialized payload stored for a session.

    Attributes
    ----------
    id : str
        Unique session identifier.
    expires_at : datetime.datetime
        Expiration timestamp in UTC.
    data : dict[str, typing.Any]
        Session key-value data.
    """

    id: str
    expires_at: datetime
    data: dict[str, Any]


# Codecs built once: msgspec resolves the struct layout at construction time
# instead of on every encode/decode call.
_ENCODER = _msgspec_json.Encoder()
"""
Codecs built once: msgspec resolves the struct layout at construction time instead
of on every encode/decode call.
"""
_DECODER = _msgspec_json.Decoder(_SessionPayload)
"""Decoder used by ``file``."""

# A staging file younger than this may still belong to an in-flight write.
_STALE_TEMP_SECONDS: float = 3600.0
"""A staging file younger than this may still belong to an in-flight write."""

# Windows refuses a rename while another process swaps the same destination.
_REPLACE_ATTEMPTS: int = 3
"""Windows refuses a rename while another process swaps the same destination."""
_REPLACE_BACKOFF_SECONDS: float = 0.005
"""Replace backoff seconds value used by ``file``."""
_LOCK_STRIPES: int = 64
"""Lock stripes value used by ``file``."""
_VALID_ID = re.compile(r"[A-Za-z0-9_-]{1,255}\Z")
"""Compiled pattern used to recognize valid id."""
_VALID_FILE = re.compile(r"[A-Za-z0-9_-]{1,255}\.json\Z")
"""Recognize filenames that can be produced from valid session identifiers."""
_VALID_TEMP = re.compile(r"[A-Za-z0-9_-]{1,255}\.json\.[0-9a-f]{16}\.tmp\Z")
"""Recognize staging files created by the session writer."""


class FileSessionStore(_GuardedStore):
    """
    Persist each session as a JSON file.

    One JSON file per session, named ``{session_id}.json``, stored
    inside *directory*. Resolve relative directories when constructing the
    store and create the directory when it does not exist. Active worker
    operations finish before caller cancellation propagates; cancellation does
    not roll back a write or deletion that has already completed.

    Expired sessions are evicted lazily during
    :meth:`orionis.session.stores.file.FileSessionStore.read`, keeping
    hot-path operations at *O(1)* complexity.  Bulk removal of stale
    files can be triggered explicitly via
    :meth:`orionis.session.stores.file.FileSessionStore.gc`.

    Parameters
    ----------
    directory : pathlib.Path
        Path to the directory where session files are stored.

    Notes
    -----
    The JSON envelope stores ``id``, ``expires_at`` and ``data``. Payloads
    must be JSON-compatible, and expiration is represented as a UTC timestamp.
    """

    __slots__ = ("_directory", "_locks", "_rename_lock")
    """Declare the instance attribute slots reserved by this class."""

    def __init__(self, directory: Path) -> None:
        """
        Resolve the storage directory and create it when missing.

        Parameters
        ----------
        directory : pathlib.Path
            Filesystem path to the session storage directory.

        Returns
        -------
        None
            No return value.
        """
        directory = directory.resolve()
        self._directory = directory
        """Canonical absolute directory containing the session files."""
        self._directory.mkdir(mode=0o700, parents=True, exist_ok=True)

        # Writes run on worker threads, so publishing two payloads for the
        # same session must not overlap inside this process.
        self._rename_lock = threading.Lock()
        """
        Writes run on worker threads, so publishing two payloads for the same
        session must not overlap inside this process.
        """
        self._locks = tuple(
            FileLock(directory / f".session-lock-{index}", timeout=10)
            for index in range(_LOCK_STRIPES)
        )
        """Locks produced by ``tuple``."""

    def _lock(self, path: Path) -> BaseFileLock:
        """
        Select a bounded, stable cross-process lock for a session file.

        Parameters
        ----------
        path : pathlib.Path
            Session file protected by the lock.

        Returns
        -------
        ``filelock.BaseFileLock``
            Platform lock serializing validation, replacement and deletion.
        """
        return self._locks[crc32(path.name.encode()) % _LOCK_STRIPES]

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _path(self, session_id: str) -> Path:
        """
        Return the absolute path to the JSON file for *session_id*.

        Parameters
        ----------
        session_id : str
            Unique session identifier.

        Returns
        -------
        pathlib.Path
            Full path to ``{session_id}.json`` inside the store directory.

        Raises
        ------
        orionis.session.exceptions.SessionStorageException
            If an identifier contains path syntax or exceeds its limit.
        """
        if not isinstance(session_id, str) or _VALID_ID.fullmatch(session_id) is None:
            error_msg = "Invalid session identifier."
            raise SessionStorageException(error_msg)
        return self._directory / f"{session_id}.json"

    def _serialize(self, record: SessionRecord) -> bytes:
        """
        Encode *record* to compact JSON bytes via ``msgspec``.

        Parameters
        ----------
        record : orionis.session.entities.record.SessionRecord
            Record to serialise.

        Returns
        -------
        bytes
            UTF-8 encoded JSON payload.
        """
        payload = _SessionPayload(
            id=record.id,
            expires_at=record.expires_at.astimezone(UTC),
            data=record.data,
        )
        return _ENCODER.encode(payload)

    def _deserialize(self, raw: bytes) -> SessionRecord | None:
        """
        Decode JSON bytes into a session record.

        Return a :class:`orionis.session.entities.record.SessionRecord` instance.
        Type validation is delegated entirely to ``msgspec``; any structural
        mismatch or missing field is treated as corruption.

        Parameters
        ----------
        raw : bytes
            Raw JSON bytes previously written by
            :meth:`orionis.session.stores.file.FileSessionStore._serialize`.

        Returns
        -------
        orionis.session.entities.record.SessionRecord | None
            Deserialised record, or ``None`` on any decode error.
        """
        try:
            payload = _DECODER.decode(raw)
            return SessionRecord(
                id=payload.id,
                data=payload.data,
                expires_at=payload.expires_at,
            )
        except (OverflowError, ValueError, msgspec.DecodeError) as error:
            from orionis.failure.runtime import capture_nowait

            capture_nowait(
                error,
                flow="session",
                phase="decode",
                operation="file.read",
            )
            return None

    def _readFile(self, path: Path) -> bytes | None:
        """
        Read *path* as raw bytes, returning ``None`` if absent.

        Parameters
        ----------
        path : pathlib.Path
            File to read.

        Returns
        -------
        bytes | None
            File contents, or ``None`` when the file does not exist.
        """
        try:
            return path.read_bytes()
        except FileNotFoundError:
            return None

    @staticmethod
    def _tempPath(path: Path) -> Path:
        """
        Build a unique staging path for an atomic write.

        Parameters
        ----------
        path : pathlib.Path
            Final destination file.

        Returns
        -------
        pathlib.Path
            Sibling path carrying a random infix, so concurrent writers of the
            same session never share a staging file, and still ending in
            ``.tmp`` so the sweep keeps telling both apart.
        """
        return path.with_name(f"{path.name}.{secrets.token_hex(8)}.tmp")

    def _writeFile(self, path: Path, content: bytes) -> None:
        """
        Atomically write *content* to *path*.

        Create a private staging file exclusively, then rename it over the
        destination to prevent partial reads. A failed write removes only
        the staging file created by this call.

        Parameters
        ----------
        path : pathlib.Path
            Destination file path.
        content : bytes
            Serialised session payload.

        Returns
        -------
        None
            No return value.

        Raises
        ------
        OSError
            If the payload cannot be staged or renamed into place.
        """
        tmp = self._tempPath(path)
        # Acquire ownership before cleanup so collisions leave other files intact.
        descriptor = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            try:
                with os.fdopen(descriptor, "wb", closefd=False) as stream:
                    stream.write(content)
            finally:
                os.close(descriptor)
            self._replace(tmp, path)
        except OSError:
            try:
                tmp.unlink(missing_ok=True)
            except OSError as cleanup_error:
                from orionis.failure.runtime import capture_nowait

                capture_nowait(
                    cleanup_error,
                    flow="session",
                    phase="cleanup",
                    operation="file.write",
                )
            raise

    def _replace(self, tmp: Path, path: Path) -> None:
        """
        Publish *tmp* as *path*, retrying a transient sharing violation.

        The rename is serialised per store instance, and retried when the
        operating system refuses it because another process is swapping the
        same destination.  POSIX never reaches the retry branch.

        Parameters
        ----------
        tmp : pathlib.Path
            Staging file holding the serialised payload.
        path : pathlib.Path
            Destination session file.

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
                    tmp.replace(path)
            except PermissionError as error:
                if attempt == last:
                    raise
                from orionis.failure.runtime import capture_nowait

                capture_nowait(
                    error,
                    flow="session",
                    phase="retry",
                    operation="file.replace",
                    expected=True,
                    metadata={"attempt": attempt + 1},
                )
                time.sleep(_REPLACE_BACKOFF_SECONDS)
            else:
                return

    def _deleteFile(self, path: Path) -> bool:
        """
        Unlink *path*, silently ignoring a missing-file error.

        Parameters
        ----------
        path : pathlib.Path
            Session file to remove.

        Returns
        -------
        bool
            True when this call removed the session file.
        """
        with self._lock(path):
            try:
                path.unlink()
            except FileNotFoundError:
                return False
            return True

    def _readRecord(self, path: Path) -> SessionRecord | None:
        """
        Load, decode and validate the record stored at *path*.

        Runs entirely on a worker thread: file I/O, JSON decoding and the
        eviction of an expired or corrupt file happen in a single hop.

        Parameters
        ----------
        path : pathlib.Path
            Session file to load.

        Returns
        -------
        orionis.session.entities.record.SessionRecord | None
            The live record, or ``None`` when absent, expired or corrupt.
        """
        with self._lock(path):
            raw = self._readFile(path)
            if raw is None:
                return None

            record = self._deserialize(raw)
            if (
                record is None
                or record.id != path.stem
                or record.expires_at <= datetime.now(UTC)
            ):
                self._deleteFile(path)
                return None
            return record

    def _writeRecord(self, path: Path, record: SessionRecord) -> None:
        """
        Serialise *record* and store it atomically at *path*.

        Parameters
        ----------
        path : pathlib.Path
            Destination session file.
        record : orionis.session.entities.record.SessionRecord
            The record to persist.

        Returns
        -------
        None
            No return value.
        """
        with self._lock(path):
            self._writeFile(path, self._serialize(record))

    def _updateRecord(self, path: Path, record: SessionRecord) -> bool:
        """
        Replace an existing live session under its cross-process lock.

        Parameters
        ----------
        path : pathlib.Path
            Existing session file.
        record : orionis.session.entities.record.SessionRecord
            Replacement record.

        Returns
        -------
        bool
            False when another worker deleted or expired the record.
        """
        with self._lock(path):
            if self._readRecord(path) is None:
                return False
            self._writeRecord(path, record)
            return True

    def _deleteStaleTemp(self, path: Path, stale_before: float) -> None:
        """Remove stale staging data after its session writer releases ownership.

        Parameters
        ----------
        path : pathlib.Path
            Staging file whose name matches the writer's format.
        stale_before : float
            Latest modification time eligible for cleanup, in epoch seconds.

        Returns
        -------
        None
            No return value.
        """
        target = path.with_name(path.name.rsplit(".", 2)[0])
        with self._lock(target):
            if path.stat().st_mtime <= stale_before:
                path.unlink()

    def _gcSweep(self) -> None:
        """
        Scan the store directory and remove stale or corrupt files.

        Scan with ``os.scandir`` and remove expired or corrupt session files.
        Observe I/O failures without deleting unreadable files. Consider only
        staging names produced by the writer, acquiring the corresponding
        session lock before checking their age and removing them.

        Returns
        -------
        None
            No return value.
        """
        stale_before = time.time() - _STALE_TEMP_SECONDS
        with os.scandir(self._directory) as it:
            for entry in it:
                if not entry.is_file():
                    continue

                try:
                    if _VALID_TEMP.fullmatch(entry.name):
                        if entry.stat().st_mtime <= stale_before:
                            self._deleteStaleTemp(Path(entry.path), stale_before)
                    elif _VALID_FILE.fullmatch(entry.name):
                        self._readRecord(self._directory / entry.name)
                except FileNotFoundError:
                    pass
                except OSError as error:
                    from orionis.failure.runtime import capture_nowait

                    capture_nowait(
                        error,
                        flow="session",
                        phase="cleanup",
                        operation="file.gc",
                    )

    # ------------------------------------------------------------------
    # ISessionStore interface
    # ------------------------------------------------------------------

    async def read(self, session_id: str) -> SessionRecord | None:
        """
        Load and return the live record for *session_id*, or ``None``.

        Expired or corrupt records are evicted lazily: the file is
        deleted and ``None`` is returned without triggering a GC cycle.

        Parameters
        ----------
        session_id : str
            Unique session identifier to look up.

        Returns
        -------
        orionis.session.entities.record.SessionRecord | None
            The live record, or ``None`` when absent, expired, or corrupt.
        """
        return await complete_on_cancel(
            asyncio.to_thread(self._readRecord, self._path(session_id)),
        )

    async def write(self, record: SessionRecord) -> None:
        """
        Serialise and persist *record* to disk atomically.

        Parameters
        ----------
        record : orionis.session.entities.record.SessionRecord
            The record to store.

        Returns
        -------
        None
            No return value.
        """
        await complete_on_cancel(
            asyncio.to_thread(self._writeRecord, self._path(record.id), record),
        )

    async def update(self, record: SessionRecord) -> bool:
        """
        Update only a live session without recreating a deleted file.

        Parameters
        ----------
        record : orionis.session.entities.record.SessionRecord
            Replacement record.

        Returns
        -------
        bool
            Whether the session still existed and was updated.
        """
        return await complete_on_cancel(
            asyncio.to_thread(self._updateRecord, self._path(record.id), record),
        )

    def _compareLocked(
        self,
        record: SessionRecord,
        previous: SessionRecord | None,
        *,
        remove: bool,
    ) -> bool:
        """Perform comparison and publication under one cross-process stripe.

        Parameters
        ----------
        record : SessionRecord
            Target record to write or remove.
        previous : SessionRecord | None
            Expected record, None for conditional creation.
        remove : bool
            Delete the matching record instead of updating it.

        Returns
        -------
        bool
            Whether the change was applied.
        """
        path = self._path(record.id)
        with self._lock(path):
            current = self._readRecord(path)
            if record.expires_at <= datetime.now(UTC):
                return False
            if previous is None:
                if current is not None or remove:
                    return False
            elif not previous._matches(current):
                return False
            if remove:
                return self._deleteFile(path)
            self._writeRecord(path, record)
            return True

    def _deliveryStore(self) -> FileSessionStore:
        """Select the isolated page delivery store at HTTP startup.

        Returns
        -------
        FileSessionStore
            Dedicated storage or a store supporting a disjoint key prefix.
        """
        return FileSessionStore(self._directory / ".deliveries")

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
        return await complete_on_cancel(
            asyncio.to_thread(self._compareLocked, record, previous, remove=remove),
        )

    async def delete(self, session_id: str) -> bool:
        """
        Remove the session file for *session_id* (no-op when absent).

        Parameters
        ----------
        session_id : str
            Unique session identifier to remove.

        Returns
        -------
        bool
            True only when a session file was deleted.
        """
        path = self._path(session_id)
        return await complete_on_cancel(asyncio.to_thread(self._deleteFile, path))

    async def gc(self) -> None:
        """
        Remove all expired, corrupt, or incomplete session files.

        The directory scan runs on a thread-pool worker so it never
        blocks the event loop.  This method must be called explicitly;
        it is never triggered automatically by
        :meth:`orionis.session.stores.file.FileSessionStore.read`,
        :meth:`orionis.session.stores.file.FileSessionStore.write`, or
        :meth:`orionis.session.stores.file.FileSessionStore.delete`.

        Returns
        -------
        None
            No return value.
        """
        await complete_on_cancel(asyncio.to_thread(self._gcSweep))
