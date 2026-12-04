# ruff: noqa: TC001, TC003
"""Define the low-level contract every storage backend must implement."""

from __future__ import annotations
from abc import ABC, abstractmethod
from collections.abc import AsyncIterable, AsyncIterator
from datetime import datetime
from pathlib import Path
from orionis.storage.contracts.stream import IStorageStream
from orionis.storage.entities.file_info import FileInfo
from orionis.storage.exceptions import UnsupportedStorageOperationException


class IStorageDriver(ABC):
    """
    Define the low-level contract every storage backend must implement.

    A driver translates canonical root-relative paths into operations
    against a physical medium (local disk, memory, S3, Azure, GCS...).
    Drivers contain **no business logic**; higher-level behavior lives
    in :class:`orionis.storage.File`,
    :class:`orionis.storage.Directory`, and
    :class:`orionis.storage.Disk`. Prefer those interfaces when application
    code does not need a backend-specific operation.
    """

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    def absolutePath(self, path: str) -> str:
        """
        Return the absolute filesystem path of the file at *path*.

        Drivers with a local filesystem representation may override this
        operation. The file does not need to exist.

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
        orionis.storage.exceptions.UnsupportedStorageOperationException
            If the driver does not expose local filesystem paths.
        orionis.storage.exceptions.StoragePathException
            If *path* is invalid or escapes the disk root.
        """
        error_msg = (
            f"Driver [{type(self).__name__}] does not expose an absolute "
            f"filesystem path for [{path}]."
        )
        raise UnsupportedStorageOperationException(error_msg)

    def relativePath(self, path: str) -> str:
        """
        Return the filesystem path relative to the application base path.

        Drivers with a local filesystem representation and an application
        base path may override this operation. The file need not exist.

        Parameters
        ----------
        path : str
            Root-relative file path.

        Returns
        -------
        str
            Path from the application base path using ``/`` as separator.
            Roots outside the project may require leading ``..`` segments.

        Raises
        ------
        orionis.storage.exceptions.UnsupportedStorageOperationException
            If local filesystem paths or the application base are unavailable.
        orionis.storage.exceptions.StoragePathException
            If *path* is invalid, escapes the disk root, or cannot be expressed
            relative to the application base path.
        """
        error_msg = (
            f"Driver [{type(self).__name__}] does not expose an application-relative "
            f"filesystem path for [{path}]."
        )
        raise UnsupportedStorageOperationException(error_msg)

    @abstractmethod
    async def read(self, path: str) -> bytes:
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

    @abstractmethod
    def readStream(
        self,
        path: str,
        chunk_size: int = 65536,
    ) -> AsyncIterator[bytes]:
        """
        Stream the contents of the file at *path* in chunks.

        Parameters
        ----------
        path : str
            Root-relative file path.
        chunk_size : int
            Maximum number of bytes per yielded chunk.

        Returns
        -------
        collections.abc.AsyncIterator[bytes]
            Asynchronous iterator yielding consecutive chunks.

        Raises
        ------
        orionis.storage.exceptions.StorageFileNotFoundException
            If the file does not exist.
        """

    @abstractmethod
    async def write(
        self,
        path: str,
        contents: bytes | str,
        visibility: str | None = None,
    ) -> None:
        """
        Write *contents* to *path*, replacing any existing file.

        Parameters
        ----------
        path : str
            Root-relative file path.
        contents : bytes | str
            Data to persist. Strings are encoded as UTF-8.
        visibility : str | None
            Visibility to apply (``'public'`` or ``'private'``), or
            ``None`` to keep the medium default.

        Returns
        -------
        None
            No return value.
        """

    @abstractmethod
    async def writeStream(
        self,
        path: str,
        stream: AsyncIterable[bytes],
        visibility: str | None = None,
    ) -> None:
        """
        Write the chunks produced by *stream* to *path*.

        Parameters
        ----------
        path : str
            Root-relative file path.
        stream : collections.abc.AsyncIterable[bytes]
            Asynchronous byte-chunk producer.
        visibility : str | None
            Visibility to apply, or ``None`` for the medium default.

        Returns
        -------
        None
            No return value.
        """

    @abstractmethod
    async def delete(self, path: str) -> bool:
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

    @abstractmethod
    async def exists(self, path: str) -> bool:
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

    @abstractmethod
    async def copy(self, source: str, target: str) -> None:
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

    @abstractmethod
    async def move(self, source: str, target: str) -> None:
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

    @abstractmethod
    async def size(self, path: str) -> int:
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

    @abstractmethod
    async def mimeType(self, path: str) -> str | None:
        """
        Guess the MIME type of the file at *path*.

        Parameters
        ----------
        path : str
            Root-relative file path.

        Returns
        -------
        str | None
            MIME type, or ``None`` when it cannot be determined.
        """

    @abstractmethod
    async def lastModified(self, path: str) -> datetime:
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

    @abstractmethod
    async def createDirectory(self, path: str) -> None:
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

    @abstractmethod
    async def deleteDirectory(self, path: str) -> bool:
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

    @abstractmethod
    async def directoryExists(self, path: str) -> bool:
        """
        Check whether a directory exists at *path*.

        Parameters
        ----------
        path : str
            Root-relative directory path. The empty string denotes the
            disk root.

        Returns
        -------
        bool
            ``True`` if a directory exists at the given path.
        """

    @abstractmethod
    async def files(
        self,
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

    @abstractmethod
    async def directories(
        self,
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

    @abstractmethod
    async def url(self, path: str) -> str:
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
            If the disk does not expose public URLs.
        """

    @abstractmethod
    async def temporaryUrl(self, path: str, expires_in: int) -> str:
        """
        Build a signed, time-limited URL for the file at *path*.

        Parameters
        ----------
        path : str
            Root-relative file path.
        expires_in : int
            Lifetime of the URL in seconds.

        Returns
        -------
        str
            Temporary URL valid for *expires_in* seconds.

        Raises
        ------
        orionis.storage.exceptions.UnsupportedStorageOperationException
            If the driver does not support temporary URLs.
        """

    @abstractmethod
    async def visibility(self, path: str) -> str:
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

    @abstractmethod
    async def setVisibility(self, path: str, visibility: str) -> None:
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

    @abstractmethod
    async def download(self, path: str, destination: str | Path) -> Path:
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

    @abstractmethod
    async def hash(self, path: str, algorithm: str = "sha256") -> str:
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
        """

    @abstractmethod
    async def info(self, path: str) -> FileInfo:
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

    @abstractmethod
    def open(self, path: str, mode: str = "rb") -> IStorageStream:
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
        orionis.storage.contracts.IStorageStream
            Lazily opened stream; use it as an async context manager.

        Raises
        ------
        orionis.storage.exceptions.UnsupportedStorageOperationException
            If *mode* is not a supported binary mode.
        """
