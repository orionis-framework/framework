# ruff: noqa: N815, TC003
"""Capture immutable metadata for a stored file."""

from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from orionis.support.facades.datetime import DateTime


def modification_time(value: datetime | None) -> datetime:
    """
    Convert an SDK modification time, falling back to the application clock.

    Parameters
    ----------
    value : datetime or None
        Last modification time supplied by the storage provider.

    Returns
    -------
    datetime.datetime
        An aware modification time in the application timezone.
    """
    return DateTime.fromDatetime(value) if value is not None else DateTime.now()


@dataclass(frozen=True, kw_only=True, slots=True)
class FileInfo:
    """
    Capture immutable metadata for a stored file.

    Instances are produced by storage drivers and returned by
    ``await file.info()``. All values reflect the state of the file at
    the moment the snapshot was taken.

    Attributes
    ----------
    path : str
        Canonical root-relative path of the file on its disk.
    size : int
        File size in bytes.
    lastModified : datetime.datetime
        Last modification instant in the application timezone.
    visibility : str
        Visibility level of the file (``'public'`` or ``'private'``).
    mimeType : str | None
        Guessed MIME type, or ``None`` when it cannot be determined.
    createdAt : datetime.datetime | None
        Creation instant in the application timezone, or ``None`` when the driver
        cannot provide it.
    etag : str | None
        Backend entity tag, which need not be a complete-content MD5 digest,
        or ``None`` when unavailable.
    checksum : str | None
        SHA-256 hex digest of the content, or ``None`` when unavailable.
    url : str | None
        Public URL of the file, or ``None`` when the disk does not
        expose URLs.
    """

    # Field names are intentionally camelCase to match the public API
    # naming convention of the framework (see ruff N815 waiver above).
    path: str
    size: int
    lastModified: datetime  # NOSONAR
    visibility: str
    mimeType: str | None = None  # NOSONAR
    createdAt: datetime | None = None  # NOSONAR
    etag: str | None = None
    checksum: str | None = None
    url: str | None = None

    def __post_init__(self) -> None:
        """Expose modification and creation instants in the application timezone.

        Returns
        -------
        None
            Normalize the datetimes on the constructed file metadata.
        """
        modified = DateTime.fromDatetime(self.lastModified)
        object.__setattr__(self, "lastModified", modified)
        if self.createdAt is not None:
            object.__setattr__(self, "createdAt", DateTime.fromDatetime(self.createdAt))
