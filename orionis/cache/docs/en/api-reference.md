# `orionis.cache` API reference

Import `Cache` from `orionis.support.facades` or inject `ICacheManager`
from `orionis.cache.contracts` in a booted application. `orionis.cache`
lazily exports `CacheManager`, `CacheRepository`, and `FileBasedCache`.
Each reexport is the same class as in its defining module.

## Store selection

These signatures omit the instance parameter.

```text
def __init__(app: IApplication) -> None: ...
def store(name: str | None = None) -> CacheRepository: ...
```

`CacheManager(app)` reads the application's cache configuration and base
path. `store()` uses the configured default if the name is omitted or empty.
Pass a canonical name to choose `memory`, `file`, `redis`, `memcached`, or
`database`. The manager lazily constructs and reuses a repository per store.
`ICacheManager.store()` returns the `ICacheRepository` contract.

The built-in deferrable `CacheProvider` binds the manager as a singleton
and pins the facade on resolution. Use `await Cache.pin()` before expecting
a concrete return from `Cache.store()` or `Cache.lock()`. A bare
`async with Cache.lock(...)` can also resolve the facade on entry. You can
use `manager = await Cache.resolve()` and call the manager directly.
Await the facade's asynchronous value methods. [Store configuration](stores-and-locks.md)

## Repository construction and replacement

```text
def __init__(backend: Any, prefix: str = "") -> None: ...
async def replace(key: str, value: Any, ttl: float | None = None) -> bool: ...
```

`CacheRepository` wraps an existing backend. A non-empty `prefix` changes a
logical key `key` to `prefix:key`. For a custom backend, implement the async
operations used by the repository, including `get(..., default=...)` for
cache-aside reads and `multi_get()` or `multi_set()` for batches you use.

`replace()` is available on the repository, for example
`await Cache.store("memory").replace(key, value, ttl=30)` after pinning
the facade. It uses a backend replacement primitive or the aiocache
compare-and-set path. Its result is `False` when the entry is absent or the
replacement is rejected. A backend with neither supported path raises
`CacheStoreException`. Details follow the selected backend.

## Shared value operations

`CacheRepository` and `CacheManager` expose the methods below. The built-in
manager and facade forward them to the default repository. The facade stub
annotates each resolver as `Callable[[], object]` to express the zero-argument
call. [Facade type stub](../../../support/facades/cache.pyi)

```text
async def get(key: str) -> Any: ...
async def set(key: str, value: Any, ttl: float | None = None) -> bool: ...
async def has(key: str) -> bool: ...
async def delete(key: str) -> bool: ...
async def clear() -> bool: ...
async def getMany(keys: list[str]) -> dict[str, Any]: ...
async def setMany(values: dict[str, Any], ttl: float | None = None) -> bool: ...
async def remember(key: str, ttl: float | None, resolver: Callable) -> Any: ...
async def rememberOnce(
    key: str,
    ttl: float | None,
    resolver: Callable,
    *,
    wait_timeout: float = 10,
    lease: float | None = None,
) -> Any: ...
async def rememberForever(key: str, resolver: Callable) -> Any: ...
async def pull(key: str) -> Any: ...
async def add(key: str, value: Any, ttl: float | None = None) -> bool: ...
async def increment(key: str, amount: int = 1) -> int: ...
async def decrement(key: str, amount: int = 1) -> int: ...
def lock(key: str, timeout: float | None = None) -> CacheLock: ...
```

| Operation | Result and scope |
| --- | --- |
| `get`, `has` | Read the value or test for a live entry. `get` returns `None` for a miss or a stored `None`. |
| `set`, `add` | Set overwrites. Add attempts conditional insertion and translates a backend `ValueError` into `False`. Use a TTL in seconds. `None` requests no expiry. |
| `delete`, `clear` | Delete reports whether an entry was removed. Clear reports whether backend clearing succeeded and does not restrict the operation to the repository prefix. |
| `getMany`, `setMany` | Reads return a dictionary keyed by the requested logical keys, with `None` on misses. Writes forward a common TTL and report the backend result. Atomicity depends on the backend. |
| `remember`, `rememberForever` | Return a hit or call a zero-argument resolver, await an awaitable result, store it and return it. `rememberForever` uses `ttl=None`. |
| `rememberOnce` | Coalesce concurrent misses on the same backend instance, prefixed key, and event loop. Both `wait_timeout` and a supplied `lease` must be finite positive seconds. See the value guide for the phases they bound. |
| `pull` | Read, then delete. Returns `None` for a miss. The two operations are separate. |
| `increment`, `decrement` | Apply `amount` or its negation and return the backend's new counter value. The backend determines behavior for missing or unsuitable values. |
| `lock` | Return a `CacheLock` for `async with`. Acquisition happens on entry. The selected store determines the effect of `timeout`, default lease, and coordination scope. |

An unknown or unavailable configured store can raise `CacheStoreException`,
a subclass of `CacheException` in `orionis.cache.exceptions`. Backend and
serialization errors can propagate directly. `rememberOnce()` raises
`ValueError` for an invalid wait or lease, `RuntimeError` on active same-key
recursion, and `TimeoutError` for a timed-out admission phase. File and
database locks can also raise `TimeoutError` at their acquisition boundary.
[Caching values](caching-values.md) · [Lock guarantees](stores-and-locks.md)

## Source-derived artifacts

`FileBasedCache` uses a synchronous `get`/`save`/`clear` interface for one
artifact. Its interface matches the separate `IFileBasedCache` contract.
`Serializer` from `orionis.cache.serializer` is the rich format for
trusted artifacts. Value stores use msgspec JSON. [Artifact and serializer API](source-artifacts.md)

[English index](README.md) · [Manager contract](../../contracts/cache_manager.py) · [Repository contract](../../contracts/repository.py) · [Español](../es/api-reference.md)
