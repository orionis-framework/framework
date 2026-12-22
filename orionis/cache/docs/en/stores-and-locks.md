# Configuring stores and coordinating regeneration

Choose a store by the boundary across which callers need to share values and
coordinate cache misses.

| Store | Value scope | `lock()` coordination |
| --- | --- | --- |
| `memory` | One backend instance in one process. Values disappear on restart. | aiocache lease with instance-local scope. |
| `file` | JSON entries in a directory shared by callers with access to the same filesystem. | An asyncio lock for the same event loop, resolved directory and prefixed key. File operations use a separate layer of filesystem locks. |
| `redis` | The configured Redis endpoint and database. Persistence and eviction follow the server configuration. | aiocache lease with owner-checked release, but wait notifications are process-local. |
| `memcached` | The configured Memcached endpoint. Values can be evicted. | aiocache lease with deletion on release and no owner comparison. |
| `database` | The configured SQL connection and tables. | A unique lock row and an owner token, with a time-limited lease. |

Each manager creates and caches one repository per selected store, including
under concurrent first access. `manager.store()` selects the default;
`manager.store("redis")` selects an explicit, canonical store name. Unknown
names and disabled Redis, Memcached or database stores raise
`CacheStoreException`. Configuration supports the five names above. To supply a
different implementation, inject your own `ICacheManager` or construct a
`CacheRepository` with a compatible backend. [API reference](api-reference.md)

The asynchronous key/value stores use msgspec JSON encoding. Round trips can
change Python types, such as tuples becoming lists. Use the separate artifact
cache when you need its richer serializer. [Cached values](caching-values.md) ·
[Source artifacts](source-artifacts.md)

## Configure the stores

Set the environment before starting the application. The core entities
under `orionis.foundation.config.cache` and the stock `config/cache.py` read
these keys. The defaults below apply with the variables unset.
With automatic dotenv loading enabled, assigned `.env` values such as
`CACHE_STORE` replace matching process variables when the file is loaded.
[Environment configuration](../../../environment/docs/en/typed-configuration.md)

| Setting | Environment variable | Default |
| --- | --- | --- |
| `cache.default` | `CACHE_STORE` | `file` |
| `cache.prefix` | `CACHE_PREFIX` | Core `"orionis"`, stock `""` |
| `cache.stores.file.path` | `CACHE_FILE_PATH` | `storage/framework/cache/data` |
| `cache.stores.redis.endpoint` | `REDIS_HOST` | `127.0.0.1` |
| `cache.stores.redis.port` | `REDIS_PORT` | `6379` |
| `cache.stores.redis.db` | `REDIS_DB` | `0` |
| `cache.stores.redis.password` | `REDIS_PASSWORD` | `None` |
| `cache.stores.memcached.endpoint` | `MEMCACHED_HOST` | `127.0.0.1` |
| `cache.stores.memcached.port` | `MEMCACHED_PORT` | `11211` |
| `cache.stores.database.connection` | `DB_CACHE_CONNECTION` | `None`, the application's default database connection |
| `cache.stores.database.table` | `DB_CACHE_TABLE` | `cache` |
| `cache.stores.database.lock_table` | `DB_CACHE_LOCK_TABLE` | `cache_locks`, also used if the setting is `None` |

Relative file paths resolve from `app.basePath`. Ports are integers in
`1..65535`, the Redis database index is a non-negative integer, and SQL table
names accept only lowercase letters and underscores. Each store's `driver`
field must match that store's type. `Stores` constructs all five configurations
by default. You can set the Redis, Memcached or database configuration to
`None` to disable that store. Memory has no settings beyond its fixed driver
name and still resolves when its configuration is `None`.

The application supports `app.withConfigCache(...)` before bootstrap
configuration is locked. On a fresh configuration load the application merges
those fields first, then applies any overlapping fields from discovered
configuration dataclasses, including the stock `BootstrapCache`. A reused
compiled bootstrap can retain its earlier configuration. Treat this as startup
configuration, since a resolved manager keeps its configuration and repositories.
[Core cache entities](../../../foundation/config/cache/__init__.py) ·
[Stock configuration](../../../../config/cache.py) ·
[Application configuration](../../../foundation/docs/en/configuration.md)

This standalone example validates settings without opening a backend.

```python
from orionis.foundation.config.cache import Cache as CacheConfig

settings = CacheConfig(
    default=" MEMORY ",
    prefix="catalog",
    stores={"file": {"path": "storage/framework/cache/catalog"}},
)
assert settings.default == "memory"
assert settings.prefix == "catalog"
assert settings.stores.file.path == "storage/framework/cache/catalog"
```

### Prepare a database store

Use a connection with enforced unique constraints. The backend rejects engines
without them, including Redshift. Give the entries and locks distinct names on
the same connection and reserve those tables for this cache. Orionis creates
them on first use according to the connection's table prefix rules. It needs to
inspect the schema and create any missing tables. For explicit deployment
preparation, run this command from the application root.

```shell
orionis cache:migrate
```

The command uses the configured database store regardless of the default cache
driver. It creates missing tables, keeps existing data, and uses the same schema
definitions as lazy initialization. Application migration history stays separate.
The command returns exit code `0` on success and `1` for a missing database
store or a database failure. Use normal database
migrations for any required changes to an existing schema.
[Framework storage commands](../../../database/docs/en/migrations-and-seeders.md#prepare-framework-storage-tables) ·
[Command implementation](../../../console/commands/cache/migrate.py)

## Coordinate cache misses with locks

`CacheRepository.lock(key, timeout=None)` returns an async context manager.
Acquisition occurs at `async with` entry. The context yields its own `CacheLock`
instance and attempts release at exit. `Cache.lock(...)` uses the default store.
Call `await Cache.pin()` before expecting `Cache.store()` or `Cache.lock()`
to return the concrete object directly. An unpinned `async with Cache.lock(...)`
can also resolve the facade on entry. Pass the same repository prefix and
lock key wherever callers need to coordinate.

| Backend | How `timeout` is applied |
| --- | --- |
| `file` | Acquisition timeout in seconds. `None` waits indefinitely. Finite waits can raise `TimeoutError`. The lock is held until context exit. |
| `database` | A finite timeout sets the acquisition wait budget and the lease duration. With `None` the wait is unbounded and the lease lasts ten seconds. Waiters poll every 0.05 seconds and can raise `TimeoutError`. Only the matching owner token can remove a lock row. |
| `memory`, `redis`, `memcached` | Lease length in seconds, defaulting to ten seconds with `None`. aiocache may admit a waiter at the end of its wait without reacquiring the lease. |

The database lease expiry uses wall-clock time and its acquisition wait uses
the event loop's clock. Lease expiry can admit another caller while an earlier
body continues. Redis release checks the ownership token, but ordinary
`lock()` can proceed in another process when it receives no local notification.
Memcached release can delete a successor's lease after the earlier one expires.
Use these locks to reduce duplicate cache work. Enforce business invariants
with transactions or constraints. Cache locks provide neither automatic lease
renewal nor fencing.

A plain `remember()` can compute the same miss more than once. Have each caller
take the same lock and recheck the value inside the block, or use
`rememberOnce()` to coalesce overlapping misses in the same event loop for the
same backend and key. With an explicit lease, `rememberOnce()` uses a separate
bounded acquisition loop for Redis and compares the token on release.
The Redis `wait_timeout` applies separately to each wait phase and cleanup.
The other stores retain their own lock guarantees. [Coalescing](caching-values.md)

The following helper runs in a booted application. It selects memory explicitly
and uses a lock around the check and refill. The example key coordinates only
calls using this repository instance.

```python
from orionis.support.facades import Cache


async def load_listing(product_id: int) -> dict[str, int]:
    await Cache.pin()
    store = Cache.store("memory")
    key = f"listing:{product_id}"
    async with store.lock(f"refresh:{key}", timeout=2):
        return await store.remember(key, 30, lambda: {"id": product_id})
```

## Conditional session writes

For [guarded browser sessions](../../../session/docs/en/stores-and-concurrency.md#applications-with-page-routes),
the framework's file and SQL cache backends compare the exact JSON value
inside a file lock or database transaction. Memory, Redis and Memcached
use their own optimistic token. A cache regeneration lease alone cannot
guarantee exclusive ownership of a session after a long-running request.

## Operational limits

- `clear()` is store-wide. A repository prefix qualifies individual keys and
  lock names, but clearing ignores it. The built-in implementations clear the
  memory instance, the JSON and temporary files in the cache directory, the
  selected Redis database, the Memcached server, or the database entry table.
  Memory also cancels the expiry timers of cleared entries. Use a dedicated
  store if callers need to clear it independently. On Memcached, pass integer
  seconds for finite entry TTLs and lock leases.
- File operations run in worker threads. Writes and deletes use cross-process
  file locks, and writes publish by atomic replacement. This protects individual
  operations, while `lock()` protects a block only among users of the same loop
  and directory. Individual operations finish active work before propagating
  cancellation. A cancelled batch finishes its current step and stops before
  the next entry. Wall-clock Unix expiry timestamps survive restarts. Legacy
  monotonic timestamps are interpreted without conversion.
- Lock release can fail. When the body itself failed, Orionis preserves the
  body exception and reports cleanup failures through an active failure
  runtime. A release failure after a successful body can propagate.
- Resolving a store does not establish that a remote service is reachable.
  Repositories are reused and their clients follow the selected backend's
  lifecycle. The manager exposes no public per-store shutdown method.

[English index](README.md) · [File store](../../stores/file.py) ·
[Database store](../../stores/database.py) · [Lock implementation](../../locks/lock.py) ·
[Resolver leases](../../locks/coalescing.py) · [Lock tests](../../../../tests/cache/test_cache_lock.py)
