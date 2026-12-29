"""Provide cache stores operations through ``build``."""

from __future__ import annotations
from typing import override
from aiocache.backends.redis import RedisCache
from orionis.cache.serializers.json import MsgspecSerializer


class _RedisCache(RedisCache):
    """
    Adapt aiocache's shutdown hook to redis-py.

    Inherit the public ``close`` method so its timeout still applies.
    """

    @override
    async def _close(self, *args: object, **kwargs: object) -> None:
        """
        Release the Redis client and its owned connection pool.

        Parameters
        ----------
        *args : object
            Positional arguments forwarded by aiocache.
        **kwargs : object
            Backend options forwarded by aiocache, including ``_conn``.

        Returns
        -------
        None
            Wait for the client to finish closing its connections.
        """
        await self.client.aclose()


def build(
    endpoint: str = "127.0.0.1",
    port: int = 6379,
    db: int = 0,
    password: str | None = None,
) -> RedisCache:
    """
    Build and return a ``RedisCache`` backend.

    Parameters
    ----------
    endpoint : str
        Redis host address.
    port : int
        Redis port.
    db : int
        Redis database index.
    password : str | None
        Redis authentication password.

    Returns
    -------
    ``aiocache.backends.redis.RedisCache``
        Configured aiocache Redis backend.
    """
    return _RedisCache(
        endpoint=endpoint,
        port=int(port),
        db=int(db),
        password=password or None,
        serializer=MsgspecSerializer(),
        connection_pool_kwargs={"protocol": 2},
    )
