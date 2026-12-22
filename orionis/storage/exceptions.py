"""Provide storage operations.

Includes ``StorageException``, ``DiskNotFoundException``,
``DriverNotSupportedException``, ``MissingStorageDependencyException``.
"""

from __future__ import annotations


class StorageException(Exception):
    """Represent storage failures."""


class DiskNotFoundException(StorageException):
    """Report a disk missing from the filesystem configuration."""


class DriverNotSupportedException(StorageException):
    """Report an unsupported storage driver."""


class MissingStorageDependencyException(StorageException):
    """Report a missing optional dependency for a storage driver."""


class StoragePathException(StorageException):
    """Report a malformed path or an attempt to leave the disk root."""


class StorageFileNotFoundException(StorageException):
    """Report a file missing from the target disk."""


class UnsupportedStorageOperationException(StorageException):
    """Report an operation unsupported by the storage driver."""
