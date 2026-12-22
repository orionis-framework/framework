"""Provide cache operations through ``CacheException``, ``CacheStoreException``."""

from __future__ import annotations


class CacheException(Exception):
    """Represent cache failures."""


class CacheStoreException(CacheException):
    """Report requests for unknown or misconfigured cache stores."""
