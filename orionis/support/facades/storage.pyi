# ruff: noqa: PYI021
# Keep public facade methods documented alongside their static signatures.
"""Declare the typed facade for the storage manager."""

from collections.abc import Callable
from orionis.container.facades.facade import Facade
from orionis.http.payload.contracts.uploaded_file import (
    IUploadedFile as IHttpUploadedFile,
)
from orionis.storage.contracts.disk import IDisk
from orionis.storage.contracts.driver import IStorageDriver
from orionis.storage.contracts.manager import IStorageManager
from orionis.storage.contracts.uploaded_file import IUploadedFile

class Storage(Facade):
    """Select disks, register drivers and wrap uploaded files."""

    @classmethod
    def getFacadeAccessor(cls) -> type[IStorageManager]:
        """Return the container key for the storage manager.

        Returns
        -------
        type[IStorageManager]
            The ``IStorageManager`` interface registered with the application.
        """

    @classmethod
    async def resolve(cls, *args: object, **kwargs: object) -> IStorageManager:
        """Resolve the storage manager from the application container.

        Parameters
        ----------
        *args : object
            Positional arguments passed to the container when resolving the service.
        **kwargs : object
            Named arguments passed to the container when resolving the service.

        Returns
        -------
        IStorageManager
            The storage manager bound to the active application.
        """

    @classmethod
    def disk(cls, name: str | None = None) -> IDisk:
        """Resolve the disk registered under *name*.

        Parameters
        ----------
        name : str | None, optional
            Disk name as declared in the filesystems configuration, or ``None`` for
            the default disk.

        Returns
        -------
        IDisk
            Disk bound to its configured driver.
        """

    @classmethod
    def default(cls) -> IDisk:
        """Resolve the default disk from the configuration.

        Returns
        -------
        IDisk
            The disk configured as default.
        """

    @classmethod
    def extend(
        cls,
        driver: str,
        factory: Callable[[object], IStorageDriver],
    ) -> None:
        """Register a custom driver factory under *driver*.

        Parameters
        ----------
        driver : str
            Driver name as referenced by disk configurations.
        factory : Callable[[object], IStorageDriver]
            Callable building the driver from a disk configuration.

        Returns
        -------
        None
            The named driver can resolve disks using the registered factory.
        """

    @classmethod
    def uploaded(cls, source: IHttpUploadedFile) -> IUploadedFile:
        """Wrap an HTTP multipart payload as a storable uploaded file.

        Parameters
        ----------
        source : IHttpUploadedFile
            Buffered multipart payload produced by the HTTP layer.

        Returns
        -------
        IUploadedFile
            Uploaded file bound to this manager for disk resolution.
        """
