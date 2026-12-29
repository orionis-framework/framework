# ruff: noqa: ARG002, PLC0415, TC003
# Keep runtime annotations, optional failure imports and the shared driver signature.
"""Store files on the local filesystem."""

from __future__ import annotations
import asyncio
import hashlib
import mimetypes
import os
import re
import secrets
import shutil
from collections.abc import AsyncIterable, AsyncIterator, Iterator
from contextlib import ExitStack
from errno import EXDEV
from datetime import datetime
from functools import partial
from pathlib import Path, PurePosixPath
from stat import S_ISDIR, S_ISREG
from typing import BinaryIO, NoReturn, Self
from urllib.parse import quote
from orionis.storage.buffering import _close_buffer, read_chunks
from orionis.storage.contracts.driver import IStorageDriver
from orionis.storage.entities.file_info import FileInfo
from orionis.storage.enums.visibility import Visibility
from orionis.storage.exceptions import (
    StorageFileNotFoundException,
    StoragePathException,
    UnsupportedStorageOperationException,
)
from orionis.storage.paths import normalizeFilePath, normalizePath
from orionis.storage.stream import AsyncStream
from orionis.support.concurrency import complete_on_cancel
from orionis.support.facades.datetime import DateTime

# Default chunk size for streaming operations (64 KiB).
_CHUNK_SIZE: int = 64 * 1024
"""Default chunk size for streaming operations (64 KiB)."""

# POSIX permission bits applied per visibility level.
_FILE_MODES: dict[str, int] = {
    Visibility.PUBLIC.value: 0o644,
    Visibility.PRIVATE.value: 0o600,
}
"""POSIX permission bits applied per visibility level."""

# Binary modes accepted by open().
_ALLOWED_MODES: frozenset[str] = frozenset(
    {"rb", "wb", "ab", "rb+", "wb+", "ab+"},
)
"""Binary modes accepted by open()."""

_STAGING_SUFFIX = re.compile(r"\.[0-9a-f]{16}\.tmp\Z")
"""Identify the reserved sibling suffix used for atomic publication."""


def _path_mode(path: Path) -> int | None:
    """Read path metadata while distinguishing absence from an I/O failure.

    Parameters
    ----------
    path : pathlib.Path
        Filesystem path whose object type is required.

    Returns
    -------
    int | None
        Native mode bits, or ``None`` when the path or a parent is absent.

    Raises
    ------
    OSError
        If metadata cannot be read for a reason other than absence.
    """
    try:
        return path.stat().st_mode
    except FileNotFoundError, NotADirectoryError:
        return None


def _raise_walk_error(error: OSError) -> NoReturn:
    """Propagate a directory scan error instead of returning a partial listing.

    Parameters
    ----------
    error : OSError
        Original error raised while traversing the selected directory.

    Returns
    -------
    typing.NoReturn
        Never return; propagate the original scan failure.

    Raises
    ------
    OSError
        Always propagate the supplied error.
    """
    raise error


class LocalStorageDriver(IStorageDriver):
    """
    Store files on the local filesystem.

    Every path is resolved inside the configured *root* directory. Content
    and metadata I/O runs on worker threads via :func:`asyncio.to_thread`,
    keeping the event loop responsive. Path accessors are synchronous and
    validate filesystem boundaries without requiring the file to exist.
    Visibility is mapped onto POSIX permission bits (``0o644``/``0o600``
    for files), which degrades gracefully on platforms without a full
    POSIX mode implementation.

    Preserve permission and device failures as their original I/O exceptions.
    Missing paths retain the normal missing-file or empty existence results.
    """

    __slots__ = ("_base_path", "_base_url", "_root")
    """Declare the instance attribute slots reserved by this class."""

    def __init__(
        self: Self,
        root: Path,
        base_url: str | None = None,
        *,
        base_path: Path | None = None,
    ) -> None:
        """
        Initialize the driver rooted at *root*.

        Parameters
        ----------
        root : pathlib.Path
            Directory acting as the disk root. It is created when
            missing.
        base_url : str | None
            Base URL used to build public file URLs, or ``None`` when
            the disk does not expose URLs.
        base_path : pathlib.Path | None
            Application base path used by ``relativePath()``, or ``None``
            when the driver is constructed without application context.

        Returns
        -------
        None
            No return value.

        """
        self._root: Path = root.resolve()
        """Directory acting as the disk root. It is created when missing."""
        self._base_path: Path | None = (
            base_path.resolve() if base_path is not None else None
        )
        """Application base path used for project-relative file paths."""
        self._base_url: str | None = base_url.rstrip("/") if base_url else None
        """
        Base URL used to build public file URLs, or ``None`` when the disk does not
        expose URLs.
        """

        # Guarantee the disk root exists before any operation runs.
        self._root.mkdir(parents=True, exist_ok=True)

    # ── Path accessors ───────────────────────────────────────────────────────

    def absolutePath(self: Self, path: str) -> str:
        """
        Return the absolute filesystem path of the file at *path*.

        The file does not need to exist. Apply the same disk boundary
        validation used by content operations, including symbolic links.

        Parameters
        ----------
        path : str
            Root-relative file path.

        Returns
        -------
        str
            Absolute path using the operating system's separators.

        Raises
        ------
        orionis.storage.exceptions.StoragePathException
            If *path* is invalid or escapes the disk root.
        """
        return str(self.__absolute(normalizeFilePath(path)))

    def relativePath(self: Self, path: str) -> str:
        """
        Return the filesystem path relative to the application base path.

        The file does not need to exist. Roots outside the project may
        require leading ``..`` segments in the returned path.

        Parameters
        ----------
        path : str
            Root-relative file path.

        Returns
        -------
        str
            Path from the application base path using ``/`` as separator.

        Raises
        ------
        orionis.storage.exceptions.UnsupportedStorageOperationException
            If no application base path was supplied to the driver.
        orionis.storage.exceptions.StoragePathException
            If *path* is invalid, escapes the disk root, or is on a different
            filesystem drive from the application base path.
        """
        if self._base_path is None:
            error_msg = "An application base path is required for relativePath()."
            raise UnsupportedStorageOperationException(error_msg)

        absolute = self.absolutePath(path)
        try:
            return Path(os.path.relpath(absolute, self._base_path)).as_posix()
        except ValueError as exc:
            base = f"application base path [{self._base_path}]."
            error_msg = f"Storage path [{path}] cannot be expressed relative to {base}"
            raise StoragePathException(error_msg) from exc

    # ── Internal helpers (synchronous, executed on worker threads) ──────────

    def __absolute(self: Self, normalized: str) -> Path:
        """
        Return the absolute path for an already normalized path.

        Parameters
        ----------
        normalized : str
            Canonical root-relative path.

        Returns
        -------
        pathlib.Path
            Absolute path inside the disk root.
        """
        absolute = self._root / normalized if normalized else self._root
        if not absolute.resolve().is_relative_to(self._root):
            error_msg = f"Storage path [{normalized}] escapes the disk root."
            raise StoragePathException(error_msg)
        return absolute

    def __relative(self: Self, absolute: Path) -> str:
        """
        Return the canonical relative path for *absolute*.

        Parameters
        ----------
        absolute : pathlib.Path
            Absolute path inside the disk root.

        Returns
        -------
        str
            Root-relative path using ``/`` as separator.
        """
        return absolute.relative_to(self._root).as_posix()

    def __fileMode(self: Self, visibility: str) -> int:
        """
        Return the POSIX file mode for *visibility*.

        Parameters
        ----------
        visibility : str
            Visibility level (``'public'`` or ``'private'``).

        Returns
        -------
        int
            Permission bits to apply to the file.

        Raises
        ------
        orionis.storage.exceptions.UnsupportedStorageOperationException
            If *visibility* is not a supported level.
        """
        mode = _FILE_MODES.get(str(visibility))
        if mode is None:
            error_msg = f"Unsupported visibility level [{visibility}]."
            raise UnsupportedStorageOperationException(error_msg)
        return mode

    def __statOrFail(self: Self, normalized: str) -> tuple[Path, os.stat_result]:
        """
        Stat the file at *normalized* or raise when it is absent.

        Parameters
        ----------
        normalized : str
            Canonical root-relative file path.

        Returns
        -------
        tuple[pathlib.Path, os.stat_result]
            The absolute path and its ``os.stat_result``.

        Raises
        ------
        orionis.storage.exceptions.StorageFileNotFoundException
            If the path does not reference an existing file.
        OSError
            If metadata cannot be read for a reason other than absence.
        """
        absolute = self.__absolute(normalized)
        try:
            stats = absolute.stat()
        except (FileNotFoundError, NotADirectoryError) as exc:
            error_msg = f"File does not exist at path [{normalized}]."
            raise StorageFileNotFoundException(error_msg) from exc
        if not S_ISREG(stats.st_mode):
            error_msg = f"Path [{normalized}] does not reference a file."
            raise StorageFileNotFoundException(error_msg)
        return absolute, stats

    def __readSync(self: Self, normalized: str) -> bytes:
        """
        Read the file at *normalized* synchronously.

        Parameters
        ----------
        normalized : str
            Canonical root-relative file path.

        Returns
        -------
        bytes
            Complete file contents.

        Raises
        ------
        orionis.storage.exceptions.StorageFileNotFoundException
            If the file does not exist.
        OSError
            If reading is denied or the filesystem reports another I/O failure.
        """
        absolute = self.__absolute(normalized)
        try:
            return absolute.read_bytes()
        except (FileNotFoundError, NotADirectoryError, IsADirectoryError) as exc:
            error_msg = f"File does not exist at path [{normalized}]."
            raise StorageFileNotFoundException(error_msg) from exc

    def __openRead(self: Self, normalized: str, mode: str) -> BinaryIO:
        """
        Open the file at *normalized* synchronously.

        Parameters
        ----------
        normalized : str
            Canonical root-relative file path.
        mode : str
            Binary mode to open the file with.

        Returns
        -------
        typing.BinaryIO
            Open binary handle.

        Raises
        ------
        orionis.storage.exceptions.StorageFileNotFoundException
            If the file does not exist.
        OSError
            If opening is denied or the filesystem reports another I/O failure.
        """
        absolute = self.__absolute(normalized)

        # Write modes must be able to create missing parent directories.
        if "w" in mode or "a" in mode:
            absolute.parent.mkdir(parents=True, exist_ok=True)
        try:
            return absolute.open(mode)
        except (FileNotFoundError, NotADirectoryError, IsADirectoryError) as exc:
            error_msg = f"File does not exist at path [{normalized}]."
            raise StorageFileNotFoundException(error_msg) from exc

    def __openTemp(
        self: Self,
        tmp: Path,
        visibility: str | None,
        cleanup: ExitStack,
    ) -> BinaryIO:
        """
        Open a temporary sibling file for writing synchronously.

        Parameters
        ----------
        tmp : pathlib.Path
            Absolute path of the temporary file.
        visibility : str | None
            Requested permissions applied when the staging file is created.
        cleanup : contextlib.ExitStack
            Collect the removal callback only after exclusive creation succeeds.

        Returns
        -------
        typing.BinaryIO
            Open binary handle in write mode.
        """
        mode = 0o666 if visibility is None else self.__fileMode(visibility)
        tmp.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
        cleanup.callback(tmp.unlink, missing_ok=True)
        try:
            return os.fdopen(descriptor, "wb")
        except BaseException:
            os.close(descriptor)
            raise

    @staticmethod
    def __tempPath(absolute: Path) -> Path:
        """
        Build a unique staging path for an atomic write.

        Parameters
        ----------
        absolute : pathlib.Path
            Final absolute destination path.

        Returns
        -------
        pathlib.Path
            Sibling path carrying a random infix, so concurrent
            writers never share a staging file, and still ending in
            ``.tmp`` so listings keep filtering it out.
        """
        return absolute.with_name(f"{absolute.name}.{secrets.token_hex(8)}.tmp")

    def __writeSync(
        self: Self,
        normalized: str,
        data: bytes,
        visibility: str | None,
    ) -> None:
        """
        Atomically write *data* to *normalized* synchronously.

        Parameters
        ----------
        normalized : str
            Canonical root-relative file path.
        data : bytes
            Raw bytes to persist.
        visibility : str | None
            Visibility to apply, or ``None`` to keep the OS default.

        Returns
        -------
        None
            No return value.

        """
        if visibility is not None:
            self.__fileMode(visibility)
        absolute = self.__absolute(normalized)
        tmp = self.__tempPath(absolute)
        cleanup = ExitStack()
        try:
            with self.__openTemp(tmp, visibility, cleanup) as handle:
                handle.write(data)
            tmp.replace(absolute)
        except BaseException:
            try:
                cleanup.close()
            except OSError as cleanup_error:
                from orionis.failure.runtime import capture_nowait

                capture_nowait(
                    cleanup_error,
                    flow="storage",
                    phase="cleanup",
                    operation="local.write",
                )
            raise

    def __commitStream(
        self: Self,
        tmp: Path,
        absolute: Path,
        visibility: str | None,
        cleanup: ExitStack,
    ) -> None:
        """
        Promote a finished temp file to its final destination.

        Parameters
        ----------
        tmp : pathlib.Path
            Fully written temporary file.
        absolute : pathlib.Path
            Final absolute destination path.
        visibility : str | None
            Visibility to apply, or ``None`` to keep the OS default.
        cleanup : contextlib.ExitStack
            Disarm cleanup before returning to a potentially cancelled caller.

        Returns
        -------
        None
            No return value.

        """
        if visibility is not None:
            tmp.chmod(self.__fileMode(visibility))
        tmp.replace(absolute)
        cleanup.pop_all()

    def __copySync(self: Self, source: str, target: str) -> None:
        """
        Copy *source* to *target* synchronously.

        Parameters
        ----------
        source : str
            Canonical root-relative source path.
        target : str
            Canonical root-relative destination path.

        Returns
        -------
        None
            No return value.

        Raises
        ------
        orionis.storage.exceptions.StorageFileNotFoundException
            If the source file does not exist.
        """
        origin, _ = self.__statOrFail(source)
        destination = self.__absolute(target)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origin, destination)

    def __moveSync(self: Self, source: str, target: str) -> None:
        """
        Move *source* to *target* synchronously.

        Parameters
        ----------
        source : str
            Canonical root-relative source path.
        target : str
            Canonical root-relative destination path.

        Returns
        -------
        None
            No return value.

        Raises
        ------
        orionis.storage.exceptions.StorageFileNotFoundException
            If the source file does not exist.
        """
        origin, _ = self.__statOrFail(source)
        destination = self.__absolute(target)
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            origin.replace(destination)
        except OSError as error:
            if error.errno != EXDEV:
                raise
            from orionis.failure.runtime import capture_nowait

            capture_nowait(
                error,
                flow="storage",
                phase="fallback",
                operation="local.move",
                expected=error.errno == EXDEV,
            )
            shutil.move(origin, destination)

    @staticmethod
    def __walkEntries(base: Path, *, want_dirs: bool) -> Iterator[Path]:
        """
        Yield every nested entry of the requested kind under *base*.

        Parameters
        ----------
        base : pathlib.Path
            Absolute directory used as the traversal root.
        want_dirs : bool
            When ``True``, yield directories; otherwise files.

        Yields
        ------
        pathlib.Path
            Absolute path of each matching entry.
        """
        # Path.walk() traverses the tree without loading it in memory.
        for parent, dirnames, filenames in base.walk(on_error=_raise_walk_error):
            # Windows junctions are not symbolic links; avoid traversing them too.
            dirnames[:] = [
                name for name in dirnames if not (parent / name).is_junction()
            ]
            for name in dirnames if want_dirs else filenames:
                yield parent / name

    @staticmethod
    def __iterEntries(base: Path, *, want_dirs: bool) -> Iterator[Path]:
        """
        Yield the direct children of the requested kind under *base*.

        Parameters
        ----------
        base : pathlib.Path
            Absolute directory to inspect.
        want_dirs : bool
            When ``True``, yield directories; otherwise files.

        Yields
        ------
        pathlib.Path
            Absolute path of each matching entry.
        """
        for entry in base.iterdir():
            mode = _path_mode(entry)
            if mode is not None and S_ISDIR(mode) is want_dirs:
                yield entry

    def __listSync(
        self: Self,
        normalized: str,
        *,
        recursive: bool,
        want_dirs: bool,
    ) -> list[str]:
        """
        List entries under *normalized* synchronously.

        Parameters
        ----------
        normalized : str
            Canonical root-relative directory path.
        recursive : bool
            When ``True``, traverse the whole subtree.
        want_dirs : bool
            When ``True``, collect directories; otherwise files.

        Returns
        -------
        list[str]
            Sorted root-relative entry paths.
        """
        base = self.__absolute(normalized)
        if not S_ISDIR(_path_mode(base) or 0):
            return []

        # Select the traversal strategy and drop in-flight temp files
        # left behind by atomic writers.
        walker = self.__walkEntries if recursive else self.__iterEntries
        results = [
            self.__relative(entry)
            for entry in walker(base, want_dirs=want_dirs)
            if want_dirs or _STAGING_SUFFIX.search(entry.name) is None
        ]
        results.sort()
        return results

    def __hashSync(self: Self, normalized: str, algorithm: str) -> str:
        """
        Compute the content hash of *normalized* synchronously.

        Parameters
        ----------
        normalized : str
            Canonical root-relative file path.
        algorithm : str
            Any algorithm name accepted by ``hashlib.new``.

        Returns
        -------
        str
            Hexadecimal digest of the file contents.

        Raises
        ------
        orionis.storage.exceptions.StorageFileNotFoundException
            If the file does not exist.
        orionis.storage.exceptions.UnsupportedStorageOperationException
            If *algorithm* is not available.
        """
        absolute, _ = self.__statOrFail(normalized)
        try:
            hasher = hashlib.new(algorithm, usedforsecurity=False)
        except ValueError as exc:
            error_msg = f"Unsupported hash algorithm [{algorithm}]."
            raise UnsupportedStorageOperationException(error_msg) from exc
        if hasher.digest_size == 0:
            error_msg = f"Hash algorithm [{algorithm}] requires an output length."
            raise UnsupportedStorageOperationException(error_msg)

        # Hash in fixed-size chunks to bound peak memory usage.
        with absolute.open("rb") as handle:
            while chunk := handle.read(_CHUNK_SIZE):
                hasher.update(chunk)
        return hasher.hexdigest()

    def __visibilityFromMode(self: Self, mode: int) -> str:
        """
        Derive the visibility level from POSIX permission bits.

        Parameters
        ----------
        mode : int
            Raw ``st_mode`` value of the file.

        Returns
        -------
        str
            ``'public'`` when group or others can read the file,
            otherwise ``'private'``.
        """
        return Visibility.PUBLIC.value if mode & 0o044 else Visibility.PRIVATE.value

    def __infoSync(self: Self, normalized: str) -> FileInfo:
        """
        Build a metadata snapshot for *normalized* synchronously.

        Parameters
        ----------
        normalized : str
            Canonical root-relative file path.

        Returns
        -------
        orionis.storage.entities.FileInfo
            Immutable metadata snapshot of the file.

        Raises
        ------
        orionis.storage.exceptions.StorageFileNotFoundException
            If the file does not exist.
        """
        absolute, stats = self.__statOrFail(normalized)

        # Compute both digests in a single read pass over the file.
        etag = hashlib.new("md5", usedforsecurity=False)
        checksum = hashlib.new("sha256", usedforsecurity=False)
        with absolute.open("rb") as handle:
            while chunk := handle.read(_CHUNK_SIZE):
                etag.update(chunk)
                checksum.update(chunk)

        # Prefer the true birth time where the platform provides it.
        created_raw = getattr(stats, "st_birthtime", None)
        created_at = (
            DateTime.fromTimestamp(created_raw) if created_raw is not None else None
        )

        return FileInfo(
            path=normalized,
            size=stats.st_size,
            lastModified=DateTime.fromTimestamp(stats.st_mtime),
            visibility=self.__visibilityFromMode(stats.st_mode),
            mimeType=mimetypes.guess_file_type(normalized)[0],
            createdAt=created_at,
            etag=etag.hexdigest(),
            checksum=checksum.hexdigest(),
            url=self.__buildUrl(normalized) if self._base_url else None,
        )

    def __buildUrl(self: Self, normalized: str) -> str:
        """
        Build the public URL for *normalized*.

        Parameters
        ----------
        normalized : str
            Canonical root-relative file path.

        Returns
        -------
        str
            URL composed from the configured base URL.
        """
        return f"{self._base_url}/{quote(normalized, safe='/')}"

    def __downloadSync(self: Self, normalized: str, destination: str | Path) -> Path:
        """
        Copy *normalized* to a local destination synchronously.

        Parameters
        ----------
        normalized : str
            Canonical root-relative file path.
        destination : str | pathlib.Path
            Local target file or existing directory.

        Returns
        -------
        pathlib.Path
            Absolute local path of the downloaded file.

        Raises
        ------
        orionis.storage.exceptions.StorageFileNotFoundException
            If the file does not exist.
        """
        source, _ = self.__statOrFail(normalized)
        target = Path(destination)

        # Keep the original name when the destination is a directory.
        if target.is_dir():
            target = target / PurePosixPath(normalized).name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        return target.resolve()

    # ── Read operations ──────────────────────────────────────────────────────

    async def read(self: Self, path: str) -> bytes:
        """
        Read the full contents of the file at *path*.

        Parameters
        ----------
        path : str
            Root-relative file path.

        Returns
        -------
        bytes
            Complete file contents.

        Raises
        ------
        orionis.storage.exceptions.StorageFileNotFoundException
            If the file does not exist.
        """
        normalized = normalizeFilePath(path)
        return await complete_on_cancel(asyncio.to_thread(self.__readSync, normalized))

    async def readStream(
        self: Self,
        path: str,
        chunk_size: int = _CHUNK_SIZE,
    ) -> AsyncIterator[bytes]:
        """
        Stream the contents of the file at *path* in chunks.

        Parameters
        ----------
        path : str
            Root-relative file path.
        chunk_size : int
            Maximum number of bytes per yielded chunk.

        Yields
        ------
        bytes
            Consecutive chunks of the file contents.

        Raises
        ------
        orionis.storage.exceptions.StorageFileNotFoundException
            If the file does not exist.
        """
        normalized = normalizeFilePath(path)
        chunks = read_chunks(partial(self.__openRead, normalized, "rb"), chunk_size)
        try:
            async for chunk in chunks:
                yield chunk
        finally:
            await chunks.aclose()

    async def exists(self: Self, path: str) -> bool:
        """
        Check whether a file exists at *path*.

        Parameters
        ----------
        path : str
            Root-relative file path.

        Returns
        -------
        bool
            ``True`` if a file exists at the given path.
        """
        normalized = normalizeFilePath(path)
        return await complete_on_cancel(
            asyncio.to_thread(
                lambda: S_ISREG(_path_mode(self.__absolute(normalized)) or 0),
            ),
        )

    # ── Write operations ─────────────────────────────────────────────────────

    async def write(
        self: Self,
        path: str,
        contents: bytes | str,
        visibility: str | None = None,
    ) -> None:
        """
        Write *contents* to *path*, replacing any existing file.

        The write is atomic: data lands in a sibling temporary file
        that is renamed over the destination once complete.

        Parameters
        ----------
        path : str
            Root-relative file path.
        contents : bytes | str
            Data to persist. Strings are encoded as UTF-8.
        visibility : str | None
            Visibility to apply, or ``None`` to keep the OS default.

        Returns
        -------
        None
            No return value.

        """
        normalized = normalizeFilePath(path)
        data = (
            contents.encode("utf-8") if isinstance(contents, str) else bytes(contents)
        )
        await complete_on_cancel(
            asyncio.to_thread(self.__writeSync, normalized, data, visibility),
        )

    async def writeStream(
        self: Self,
        path: str,
        stream: AsyncIterable[bytes],
        visibility: str | None = None,
    ) -> None:
        """
        Write the chunks produced by *stream* to *path*.

        Chunks are appended to a temporary file that atomically
        replaces the destination once the stream is exhausted, so a
        failed transfer never leaves a partial file behind.

        Parameters
        ----------
        path : str
            Root-relative file path.
        stream : collections.abc.AsyncIterable[bytes]
            Asynchronous byte-chunk producer.
        visibility : str | None
            Visibility to apply, or ``None`` to keep the OS default.

        Returns
        -------
        None
            No return value.

        """
        normalized = normalizeFilePath(path)
        if visibility is not None:
            self.__fileMode(visibility)
        absolute = await complete_on_cancel(
            asyncio.to_thread(self.__absolute, normalized),
        )
        tmp = self.__tempPath(absolute)
        cleanup = ExitStack()
        opener = partial(self.__openTemp, tmp, visibility, cleanup)
        primary = None
        try:
            async with AsyncStream(opener) as target:
                async for chunk in stream:
                    await target.write(chunk)
            await complete_on_cancel(
                asyncio.to_thread(
                    self.__commitStream,
                    tmp,
                    absolute,
                    visibility,
                    cleanup,
                ),
            )
        except BaseException as error:
            primary = error
            raise
        finally:
            await _close_buffer(cleanup.close, primary)

    async def delete(self: Self, path: str) -> bool:
        """
        Delete the file at *path*.

        Parameters
        ----------
        path : str
            Root-relative file path.

        Returns
        -------
        bool
            ``True`` if the file existed and was removed.
        """
        normalized = normalizeFilePath(path)
        try:
            await complete_on_cancel(
                asyncio.to_thread(lambda: self.__absolute(normalized).unlink()),
            )
        except FileNotFoundError:
            return False
        return True

    async def copy(self: Self, source: str, target: str) -> None:
        """
        Copy the file at *source* to *target*.

        Parameters
        ----------
        source : str
            Root-relative path of the existing file.
        target : str
            Root-relative destination path.

        Returns
        -------
        None
            No return value.

        Raises
        ------
        orionis.storage.exceptions.StorageFileNotFoundException
            If the source file does not exist.
        """
        await complete_on_cancel(
            asyncio.to_thread(
                self.__copySync,
                normalizeFilePath(source),
                normalizeFilePath(target),
            ),
        )

    async def move(self: Self, source: str, target: str) -> None:
        """
        Move the file at *source* to *target*.

        Parameters
        ----------
        source : str
            Root-relative path of the existing file.
        target : str
            Root-relative destination path.

        Returns
        -------
        None
            No return value.

        Raises
        ------
        orionis.storage.exceptions.StorageFileNotFoundException
            If the source file does not exist.
        """
        await complete_on_cancel(
            asyncio.to_thread(
                self.__moveSync,
                normalizeFilePath(source),
                normalizeFilePath(target),
            ),
        )

    # ── Metadata operations ──────────────────────────────────────────────────

    async def size(self: Self, path: str) -> int:
        """
        Return the size in bytes of the file at *path*.

        Parameters
        ----------
        path : str
            Root-relative file path.

        Returns
        -------
        int
            File size in bytes.

        Raises
        ------
        orionis.storage.exceptions.StorageFileNotFoundException
            If the file does not exist.
        """
        _, stats = await complete_on_cancel(
            asyncio.to_thread(
                self.__statOrFail,
                normalizeFilePath(path),
            ),
        )
        return stats.st_size

    async def mimeType(self: Self, path: str) -> str | None:
        """
        Guess the MIME type of the file at *path*.

        The guess is derived from the file extension and requires no
        disk access.

        Parameters
        ----------
        path : str
            Root-relative file path.

        Returns
        -------
        str | None
            MIME type, or ``None`` when it cannot be determined.
        """
        return mimetypes.guess_file_type(normalizeFilePath(path))[0]

    async def lastModified(self: Self, path: str) -> datetime:
        """
        Return the last-modification timestamp of the file at *path*.

        Parameters
        ----------
        path : str
            Root-relative file path.

        Returns
        -------
        datetime.datetime
            Modification timestamp in the application timezone.

        Raises
        ------
        orionis.storage.exceptions.StorageFileNotFoundException
            If the file does not exist.
        """
        _, stats = await complete_on_cancel(
            asyncio.to_thread(
                self.__statOrFail,
                normalizeFilePath(path),
            ),
        )
        return DateTime.fromTimestamp(stats.st_mtime)

    async def visibility(self: Self, path: str) -> str:
        """
        Return the visibility of the file at *path*.

        Parameters
        ----------
        path : str
            Root-relative file path.

        Returns
        -------
        str
            ``'public'`` or ``'private'``.

        Raises
        ------
        orionis.storage.exceptions.StorageFileNotFoundException
            If the file does not exist.
        """
        _, stats = await complete_on_cancel(
            asyncio.to_thread(
                self.__statOrFail,
                normalizeFilePath(path),
            ),
        )
        return self.__visibilityFromMode(stats.st_mode)

    async def setVisibility(self: Self, path: str, visibility: str) -> None:
        """
        Change the visibility of the file at *path*.

        Parameters
        ----------
        path : str
            Root-relative file path.
        visibility : str
            Target visibility (``'public'`` or ``'private'``).

        Returns
        -------
        None
            No return value.

        Raises
        ------
        orionis.storage.exceptions.StorageFileNotFoundException
            If the file does not exist.
        orionis.storage.exceptions.UnsupportedStorageOperationException
            If *visibility* is not a supported level.
        """
        mode = self.__fileMode(visibility)
        absolute, _ = await complete_on_cancel(
            asyncio.to_thread(
                self.__statOrFail,
                normalizeFilePath(path),
            ),
        )
        await complete_on_cancel(asyncio.to_thread(absolute.chmod, mode))

    async def hash(self: Self, path: str, algorithm: str = "sha256") -> str:
        """
        Compute the content hash of the file at *path*.

        Parameters
        ----------
        path : str
            Root-relative file path.
        algorithm : str
            Any algorithm name accepted by ``hashlib.new``.

        Returns
        -------
        str
            Hexadecimal digest of the file contents.

        Raises
        ------
        orionis.storage.exceptions.StorageFileNotFoundException
            If the file does not exist.
        orionis.storage.exceptions.UnsupportedStorageOperationException
            If *algorithm* is not available.
        """
        return await complete_on_cancel(
            asyncio.to_thread(
                self.__hashSync,
                normalizeFilePath(path),
                algorithm,
            ),
        )

    async def info(self: Self, path: str) -> FileInfo:
        """
        Collect a metadata snapshot for the file at *path*.

        Parameters
        ----------
        path : str
            Root-relative file path.

        Returns
        -------
        orionis.storage.entities.FileInfo
            Immutable entity with size, MIME type, timestamps, hashes,
            visibility, and URL when available.

        Raises
        ------
        orionis.storage.exceptions.StorageFileNotFoundException
            If the file does not exist.
        """
        return await complete_on_cancel(
            asyncio.to_thread(
                self.__infoSync,
                normalizeFilePath(path),
            ),
        )

    # ── Directory operations ─────────────────────────────────────────────────

    async def createDirectory(self: Self, path: str) -> None:
        """
        Create the directory at *path*, including missing parents.

        Parameters
        ----------
        path : str
            Root-relative directory path.

        Returns
        -------
        None
            No return value.

        """
        normalized = normalizePath(path)
        await complete_on_cancel(
            asyncio.to_thread(
                lambda: self.__absolute(normalized).mkdir(parents=True, exist_ok=True),
            ),
        )

    async def deleteDirectory(self: Self, path: str) -> bool:
        """
        Recursively delete the directory at *path*.

        Parameters
        ----------
        path : str
            Root-relative directory path.

        Returns
        -------
        bool
            ``True`` if the directory existed and was removed.
        """
        normalized = normalizePath(path)

        def delete_directory() -> bool:
            """Check the root boundary and remove the directory on one worker.

            Returns
            -------
            bool
                Whether an existing directory was removed.
            """
            absolute = self.__absolute(normalized)
            if not S_ISDIR(_path_mode(absolute) or 0):
                return False
            shutil.rmtree(absolute)
            return True

        return await complete_on_cancel(asyncio.to_thread(delete_directory))

    async def directoryExists(self: Self, path: str) -> bool:
        """
        Check whether a directory exists at *path*.

        Parameters
        ----------
        path : str
            Root-relative directory path. The empty string denotes
            the disk root.

        Returns
        -------
        bool
            ``True`` if a directory exists at the given path.
        """
        normalized = normalizePath(path)
        return await complete_on_cancel(
            asyncio.to_thread(
                lambda: S_ISDIR(_path_mode(self.__absolute(normalized)) or 0),
            ),
        )

    async def files(
        self: Self,
        path: str = "",
        *,
        recursive: bool = False,
    ) -> list[str]:
        """
        List the file paths contained in the directory at *path*.

        Parameters
        ----------
        path : str
            Root-relative directory path. Empty string for the root.
        recursive : bool
            When ``True``, include files from all nested directories.

        Returns
        -------
        list[str]
            Sorted root-relative file paths.
        """
        return await complete_on_cancel(
            asyncio.to_thread(
                lambda: self.__listSync(
                    normalizePath(path),
                    recursive=recursive,
                    want_dirs=False,
                ),
            ),
        )

    async def directories(
        self: Self,
        path: str = "",
        *,
        recursive: bool = False,
    ) -> list[str]:
        """
        List the directory paths contained in the directory at *path*.

        Parameters
        ----------
        path : str
            Root-relative directory path. Empty string for the root.
        recursive : bool
            When ``True``, include all nested directories.

        Returns
        -------
        list[str]
            Sorted root-relative directory paths.
        """
        return await complete_on_cancel(
            asyncio.to_thread(
                lambda: self.__listSync(
                    normalizePath(path),
                    recursive=recursive,
                    want_dirs=True,
                ),
            ),
        )

    # ── URLs and transfers ───────────────────────────────────────────────────

    async def url(self: Self, path: str) -> str:
        """
        Build the public URL for the file at *path*.

        Parameters
        ----------
        path : str
            Root-relative file path.

        Returns
        -------
        str
            Publicly accessible URL for the file.

        Raises
        ------
        orionis.storage.exceptions.UnsupportedStorageOperationException
            If the disk has no base URL configured.
        """
        normalized = normalizeFilePath(path)
        if self._base_url is None:
            error_msg = f"This disk does not expose public URLs for [{normalized}]."
            raise UnsupportedStorageOperationException(error_msg)
        return self.__buildUrl(normalized)

    async def temporaryUrl(
        self: Self,
        path: str,
        expires_in: int,
    ) -> str:
        """
        Build a signed, time-limited URL for the file at *path*.

        The local driver cannot sign URLs, so this operation always
        fails.

        Parameters
        ----------
        path : str
            Root-relative file path.
        expires_in : int
            Lifetime of the URL in seconds.

        Returns
        -------
        str
            Never returned by this driver.

        Raises
        ------
        orionis.storage.exceptions.UnsupportedStorageOperationException
            Always, since local disks cannot sign URLs.
        """
        error_msg = f"The local driver does not support temporary URLs for [{path}]."
        raise UnsupportedStorageOperationException(error_msg)

    async def download(self: Self, path: str, destination: str | Path) -> Path:
        """
        Copy the file at *path* to a location on the local filesystem.

        Parameters
        ----------
        path : str
            Root-relative file path on the disk.
        destination : str | pathlib.Path
            Local target. When it points to an existing directory the
            file keeps its original name inside that directory.

        Returns
        -------
        pathlib.Path
            Absolute local path of the downloaded file.

        Raises
        ------
        orionis.storage.exceptions.StorageFileNotFoundException
            If the file does not exist.
        """
        return await complete_on_cancel(
            asyncio.to_thread(
                self.__downloadSync,
                normalizeFilePath(path),
                destination,
            ),
        )

    def open(self: Self, path: str, mode: str = "rb") -> AsyncStream:
        """
        Open an asynchronous binary stream for the file at *path*.

        Parameters
        ----------
        path : str
            Root-relative file path.
        mode : str
            Binary mode: ``'rb'``, ``'wb'``, ``'ab'``, ``'rb+'``,
            ``'wb+'``, or ``'ab+'``.

        Returns
        -------
        orionis.storage.AsyncStream
            Lazily opened stream; use it as an async context manager.

        Raises
        ------
        orionis.storage.exceptions.UnsupportedStorageOperationException
            If *mode* is not a supported binary mode.
        """
        normalized = normalizeFilePath(path)
        if mode not in _ALLOWED_MODES:
            error_msg = f"Unsupported stream mode [{mode}]."
            raise UnsupportedStorageOperationException(error_msg)

        # The opener runs on a worker thread once the stream is first used.
        return AsyncStream(lambda: self.__openRead(normalized, mode))
