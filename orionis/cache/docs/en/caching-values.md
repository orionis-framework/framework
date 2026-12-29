# Storing and regenerating values

Use a value cache for data that can be regenerated. Keep the authoritative
record in persistent storage and choose keys, lifetimes and invalidation
according to how stale the cached result can be.

## Use a repository directly

This standalone example uses the built-in memory store and Python 3.14 or
later. It runs without booting an Orionis application or contacting a
service. The example owns the backend, so it closes it after use.

```python
import asyncio
from datetime import date

from orionis.cache import CacheRepository
from orionis.cache.stores.memory import build


async def main() -> None:
    backend = build()
    cache = CacheRepository(backend, prefix="docs")
    try:
        assert await cache.setMany(
            {"report": (date(2025, 4, 1), 4), "empty": None}, ttl=30
        )
        assert await cache.getMany(["report", "empty", "missing"]) == {
            "report": ["2025-04-01", 4],
            "empty": None,
            "missing": None,
        }
        assert await cache.has("empty")
        assert not await cache.has("missing")

        assert await cache.add("ticket", "ready")
        assert not await cache.add("ticket", "duplicate")
        assert await cache.replace("ticket", "claimed", ttl=30)
        assert await cache.pull("ticket") == "claimed"
        assert not await cache.has("ticket")
        assert await cache.increment("hits") == 1
    finally:
        await backend.close()


asyncio.run(main())
```

The repository passes the key `docs:report` to its backend. Application
callers use `"report"`, including in the mapping returned by `getMany()`.

## Select a store in an application

`CacheProvider` is deferred. It binds `ICacheManager` to a singleton
`CacheManager` and pins the `Cache` facade when the provider boots.
Asynchronous facade operations such as `await Cache.get(key)` can resolve
the service on demand. Before using the synchronous facade method `store()`,
pin the facade explicitly as in this example, or use a resolved manager
with `manager = await Cache.resolve()` and `manager.store("memory")`. A
controller or service can also receive `ICacheManager` from the container.

```python
from orionis.support.facades import Cache


async def featured_products() -> list[str]:
    await Cache.pin()
    cache = Cache.store("memory")

    async def load() -> list[str]:
        return ["desk", "lamp"]

    return await cache.remember("catalog:featured:v1", 60, load)
```

Run `featured_products()` inside a booted application. The resolver returns
example data. It can be replaced by an asynchronous read from the source
that supplies the catalog. The named store lets this example avoid network
backends and disk storage.

Manager operations such as `get()` and `remember()` use the default store.
`store()` selects that same default, and `store(name)` selects a built-in
store by name. The manager reads its default and prefix on construction and
builds a repository once per selected store, on first use. The framework
defaults to `file` unless `CACHE_STORE` changes it. The stock configuration's
`CACHE_PREFIX` fallback is empty, while the core entity's fallback is
`orionis`. [Stores and configuration](stores-and-locks.md)

## Understand reads, writes and expiry

| Operation | Behavior |
| --- | --- |
| `get`, `has`, `getMany` | A miss and a stored `None` both read as `None` through `get` or a batch read. `has` checks for a live entry. A separate existence check and read can race with another caller. |
| `set`, `setMany` | Overwrite values. A batch forwards one TTL to the backend's multi-set operation. Transaction guarantees depend on the store. |
| `add`, `replace` | `add` creates an entry only when absent and turns a backend `ValueError` into `False`. Built-in stores use that error for a conflict. `replace` is a repository operation that updates only a live entry using a backend primitive or aiocache compare-and-set. |
| `increment`, `decrement` | Forward an integer delta and return the resulting value. Missing keys, noninteger values and expiration behavior depend on the store. |
| `pull`, `delete` | `pull` reads and then deletes. Concurrent consumers can both read the same value. `delete` removes one key and reports whether it was removed. |

The database store reads up to 500 keys per batch and rechecks expiration
before removing stale rows. Exact hits take one read. When different key
spellings match under the database collation, the store resolves them in
at most two additional reads per batch.

On SQLite and PostgreSQL, `setMany` upserts up to 300 entries per statement
outside a caller-managed transaction. Other drivers and explicit transactions
use ordered single-entry writes. The last value for a repeated key wins.
If a row violates a constraint, Orionis retries the rejected batch in order.
Earlier writes can remain after a later failure. Use an explicit transaction
when the entire call must roll back together.

The file store checks and replaces expired or malformed entries under one lock on
`add`. If reading the file fails with an I/O error, the write stops.

TTL arguments use seconds. With the built-in default store settings,
`None` requests an entry without expiry. Use positive TTLs for bounded
caching and verify fractional TTL support on the selected store. Entry
expiration is separate from acquisition timeouts and lock leases.

Include inputs such as tenant, entity, locale and format version in result
keys where applicable. A prefix provides a naming convention. Apply access
checks before serving protected data. After the source write commits, delete
the affected keys or keep a TTL that tolerates the resulting staleness.
The repository delegates `clear()` to the whole configured backend without
filtering by its own key prefix. Use `delete()` for targeted invalidation.

## Choose a serialization contract

The built-in value stores use msgspec JSON. Memory, Redis and Memcached
wrap it with `MsgspecSerializer`. The file and database stores encode their
payloads directly with msgspec. Favor JSON-shaped data. The first example
shows a tuple coming back as a list and a date as an ISO string. Encode
business types explicitly when the caller needs a stable representation.
The rich `Serializer` used for source-derived artifacts has a separate
format. [Source-derived artifacts](source-artifacts.md)

## Resolve values on a miss

`remember(key, ttl, resolver)` applies cache-aside behavior. It checks the
cache, calls a zero-argument resolver on a miss, awaits an awaitable result
and attempts to store the value before returning it. Sync resolvers run on
the calling loop. For blocking work, use an async resolver that delegates
that work to an executor. `rememberForever()` uses the same procedure with
`ttl=None`.

The built-in stores distinguish cached `None` from an absent key in this
path. With a custom backend, preserve the distinction through its default
handling or serialized representation. Concurrent `remember()` calls can
run the resolver several times for the same miss.

### Share overlapping resolutions

`rememberOnce(key, ttl, resolver, wait_timeout=10, lease=None)` coordinates
overlapping misses on the same event loop, backend instance and fully
prefixed key. Callers can share a result of `None`. The weak registry keeps
a completed result only while concurrent callers retain it. Later reads
use the backend's normal TTL and serialization. A failed or cancelled
owner releases its place so another caller can retry. Recursion into the
same key raises `RuntimeError` while the original resolution is active.
An inherited child context can resolve again after that owner finishes.

```python
import asyncio

from orionis.cache import CacheRepository
from orionis.cache.stores.memory import build


async def main() -> None:
    backend = build()
    cache = CacheRepository(backend)
    calls = 0

    async def find_banner() -> None:
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.01)  # Simulate an asynchronous lookup.
        return None

    try:
        results = await asyncio.gather(
            cache.rememberOnce("banner:en:v1", 30, find_banner),
            cache.rememberOnce("banner:en:v1", 30, find_banner),
        )
        assert results == [None, None]
        assert calls == 1
        assert await cache.has("banner:en:v1")
    finally:
        await backend.close()


asyncio.run(main())
```

`wait_timeout` and a supplied `lease` must be finite and positive. The wait
timeout bounds local admission and, for Redis with a lease, each admission
or cleanup phase. It does not impose an end-to-end deadline on the resolver
or normal I/O. Supplying a lease acquires backend coordination and rechecks
storage before running the resolver. Choose idempotent work when duplicate
execution matters. For explicit mutual exclusion, acquire `lock()` and
recheck inside it. [Store-specific lock and lease behavior](stores-and-locks.md)

## Handle failures deliberately

Resolver, connection, serialization and backend errors may reach the caller.
The repository neither switches stores nor retries the resolver on its own.
The file store reports read or decode errors through the active failure
runtime and returns a miss. The database store reports corrupt JSON and
returns `None` for the existing entry. In that case `has()` still reports a
live row and `remember()` treats it as present until deletion or expiry.
Choose in application code whether to fall back to the source or surface an
error.

[Index](README.md) · [API reference](api-reference.md) · [ORM](../../../orm/docs/en/README.md) · [Application lifecycle](../../../foundation/docs/en/README.md)
