# ruff: noqa: ANN401, PYI021
# Cache operations accept and return arbitrary stored values.
"""Declare the typed facade for the cache manager."""

from collections.abc import Callable
from typing import Any
from orionis.cache.contracts.cache_manager import ICacheManager
from orionis.cache.locks.lock import CacheLock
from orionis.cache.repository import CacheRepository
from orionis.container.facades.facade import Facade

class Cache(Facade):
    """Read, write and lock entries in configured cache stores."""

    @classmethod
    def getFacadeAccessor(cls) -> type[ICacheManager]:
        """Return the container key for the cache manager.

        Returns
        -------
        type[ICacheManager]
            The ``ICacheManager`` interface registered with the application.
        """

    @classmethod
    async def resolve(cls, *args: object, **kwargs: object) -> ICacheManager:
        """Resolve the cache manager from the application container.

        Parameters
        ----------
        *args : object
            Positional arguments passed to the container when resolving the service.
        **kwargs : object
            Named arguments passed to the container when resolving the service.

        Returns
        -------
        ICacheManager
            The cache manager bound to the active application.
        """

    @classmethod
    def store(cls, name: str | None = None) -> CacheRepository:
        """Return the named or default cache repository.

        Parameters
        ----------
        name : str | None, optional
            Store name: file, memory, Redis, Memcached or database. Defaults to the
            configured default store.

        Returns
        -------
        CacheRepository
            Repository for the selected backend.
        """

    @classmethod
    async def get(cls, key: str) -> Any:
        """Retrieve the value for *key* from the default store.

        Parameters
        ----------
        key : str
            Cache key.

        Returns
        -------
        Any
            Cached value, or ``None`` when absent.
        """

    @classmethod
    async def set(cls, key: str, value: Any, ttl: float | None = None) -> bool:
        """Store *value* under *key* in the default store.

        Parameters
        ----------
        key : str
            Cache key.
        value : Any
            Value to cache.
        ttl : float | None, optional
            Time-to-live in seconds.  ``None`` means no expiry.

        Returns
        -------
        bool
            ``True`` on success.
        """

    @classmethod
    async def has(cls, key: str) -> bool:
        """Check whether *key* exists and has not expired in the default store.

        Parameters
        ----------
        key : str
            Cache key.

        Returns
        -------
        bool
            ``True`` if the key is present and valid.
        """

    @classmethod
    async def delete(cls, key: str) -> bool:
        """Remove *key* from the default store.

        Parameters
        ----------
        key : str
            Cache key.

        Returns
        -------
        bool
            ``True`` if the key existed, ``False`` otherwise.
        """

    @classmethod
    async def clear(cls) -> bool:
        """Remove all entries from the default store.

        Returns
        -------
        bool
            ``True`` on success.
        """

    @classmethod
    async def getMany(cls, keys: list[str]) -> dict[str, Any]:
        """Retrieve multiple values from the default store.

        Parameters
        ----------
        keys : list[str]
            Cache keys to fetch.

        Returns
        -------
        dict[str, Any]
            Mapping of key to value. Missing keys map to ``None``.
        """

    @classmethod
    async def setMany(
        cls,
        values: dict[str, Any],
        ttl: float | None = None,
    ) -> bool:
        """Store multiple key/value pairs in the default store.

        Parameters
        ----------
        values : dict[str, Any]
            Mapping of key to value.
        ttl : float | None, optional
            Shared TTL in seconds.

        Returns
        -------
        bool
            ``True`` on success.
        """

    @classmethod
    async def remember(
        cls,
        key: str,
        ttl: float | None,
        resolver: Callable[[], object],
    ) -> Any:
        """Return the cached value for *key*. Resolve and cache if absent.

        Parameters
        ----------
        key : str
            Cache key.
        ttl : float | None
            TTL applied when caching the resolved value.
        resolver : Callable[[], object]
            Zero-argument callable (sync or async) producing the value.

        Returns
        -------
        Any
            Cached or freshly computed value.
        """

    @classmethod
    async def rememberOnce(
        cls,
        key: str,
        ttl: float | None,
        resolver: Callable[[], object],
        *,
        wait_timeout: float = 10,
        lease: float | None = None,
    ) -> Any:
        """Coalesce misses in the default store with explicit admission bounds.

        Parameters
        ----------
        key : str
            Cache key.
        ttl : float | None
            Result lifetime according to the selected backend.
        resolver : Callable[[], object]
            Zero-argument synchronous or asynchronous producer.
        wait_timeout : float, optional
            Maximum seconds waiting for the current local resolver.
        lease : float | None, optional
            Optional backend lock lease. Backend lock guarantees apply.

        Returns
        -------
        Any
            Shared result, including None for overlapping calls.
        """

    @classmethod
    async def rememberForever(cls, key: str, resolver: Callable[[], object]) -> Any:
        """Return the cached value for *key*. Resolve and cache forever if absent.

        Parameters
        ----------
        key : str
            Cache key.
        resolver : Callable[[], object]
            Zero-argument callable (sync or async) producing the value.

        Returns
        -------
        Any
            Cached or freshly computed value.
        """

    @classmethod
    async def pull(cls, key: str) -> Any:
        """Return and immediately delete *key* from the default store.

        Parameters
        ----------
        key : str
            Cache key.

        Returns
        -------
        Any
            Cached value, or ``None`` when absent.
        """

    @classmethod
    async def add(cls, key: str, value: Any, ttl: float | None = None) -> bool:
        """Store *value* only if *key* is absent in the default store.

        Parameters
        ----------
        key : str
            Cache key.
        value : Any
            Value to store.
        ttl : float | None, optional
            Optional TTL in seconds.

        Returns
        -------
        bool
            ``True`` on success, ``False`` when the key already exists.
        """

    @classmethod
    async def increment(cls, key: str, amount: int = 1) -> int:
        """Increment the integer at *key* by *amount* in the default store.

        Parameters
        ----------
        key : str
            Cache key.
        amount : int, optional
            Amount to add.

        Returns
        -------
        int
            New value after increment.
        """

    @classmethod
    async def decrement(cls, key: str, amount: int = 1) -> int:
        """Decrement the integer at *key* by *amount* in the default store.

        Parameters
        ----------
        key : str
            Cache key.
        amount : int, optional
            Amount to subtract.

        Returns
        -------
        int
            New value after decrement.
        """

    @classmethod
    def lock(cls, key: str, timeout: float | None = None) -> CacheLock:
        """Return an async context-manager lock for *key* on the default store.

        Parameters
        ----------
        key : str
            Resource key to lock.
        timeout : float | None, optional
            Store-specific acquisition deadline or lease duration in seconds.

        Returns
        -------
        CacheLock
            Async context manager.
        """
