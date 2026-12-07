# Choosing storage and understanding concurrency

[Session index](README.md) · [Español](../es/stores-and-concurrency.md)

Select `SESSION_DRIVER` for your process topology and availability needs. All stores exchange a `SessionRecord` containing an identifier, the data and the `expires_at` deadline in the timezone from `config/app.py`. File and cache stores represent the deadline in UTC, and the database store uses Unix seconds. Renewal, TTL, and garbage collection compare instants. The cookie contains the session identifier.

| Driver | Appropriate use | Operational limit |
|---|---|---|
| `memory` | Tests and single-process development. | Data and revocations are not shared across workers and disappear on restart. |
| `file` | Persistence on an appropriate shared local filesystem. | JSON-compatible data, writable paths and temporary capacity; verify remote filesystem lock semantics. |
| `cache` | Reuse configured cache TTL and atomic replacement. | Guarantees and availability depend on the backend. |
| `database` | Share records across workers through a configured database. | Dedicated table and schema permissions for lazy creation. |

See the [configuration table](configuration-and-security.md) for the store
options. Use small JSON-compatible values if sessions must work across
drivers: memory deep-copies records while file and database encode data
with `msgspec.json`; the cache repository uses its configured serializer.
Changing driver does not move existing sessions.

### Prepare a database table

The database store uses a string primary key `id`, JSON text `payload`
and whole Unix seconds `expires_at`. It requires a connection with enforced
unique constraints or construction raises `orionis.database.QueryException`.
In a deployment, prepare the configured connection and table explicitly:

```shell
python reactor session:migrate
```

The command calls `await DatabaseSessionStore.migrate()` to create a missing
table without dropping existing data. It targets `session.connection` and
`session.table` even if `session.driver` is not `database`. It does not switch
the application driver, migrate existing sessions or upgrade incompatible
columns. Without pre-creation, normal store operations initialize the table
on first use. The store borrows the application's SQL connection; it does not
close it.

## An isolated store contract check

```python
import asyncio
from orionis.session.entities.record import SessionRecord
from orionis.session.stores.memory import MemorySessionStore
from orionis.support.facades import DateTime


async def example():
    store = MemorySessionStore()
    record = SessionRecord(
        id="docs-example",
        data={"count": 1},
        expires_at=DateTime.now().add(minutes=5),
    )
    await store.write(record)
    loaded = await store.read(record.id)
    assert loaded is not None and loaded.data == {"count": 1}
    assert await store.delete(record.id)
    assert not await store.update(record)


asyncio.run(example())
```

The example ID belongs to the store API. The manager validates cookie IDs before sending them to storage; do not use this example to accept a client-selected session ID.

## Preserving revocation across races

`ISessionStore` defines asynchronous `read`, `write`, `update`, `delete` and `gc`. `write` persists a record; `update` must replace only an existing live record and return `False` when this is no longer possible. Do not implement `update` as an unconditional upsert: a delayed request could recreate a session removed by logout.

For a restored session, if `update` returns `False` the manager invalidates
the request-local state and returns without issuing a replacement cookie.
Rotation likewise stops if deletion of a restored ID reports it was already
gone. Neither operation recreates the revoked session. Conditional updates
are **not** version checks: two writers can both update a live ID, and the
last whole payload stored can overwrite the other's edits. Keep critical
counters and transactions in domain storage.

## I/O and cleanup

File storage uses compact JSON, atomic replacement and bounded lock stripes. Cache delegates expiry to backend TTL; database performs conditional updates and creates its structure lazily. `gc()` collects expired records where needed; do not assume every backend removes files immediately at expiry.

Memory and file discard expired records on read; their `gc()` sweeps stale
entries. Database `gc()` deletes expired rows. Cache `gc()` does nothing:
keys use the `session:` prefix and the repository's TTL. The session manager
does not run a sweep on each save. Use a directory dedicated to sessions;
filenames matching the session format are candidates for the file sweep.

File paths are fixed when the store is constructed, including relative directories. Cancellation waits for active file work to finish before it propagates; it does not undo an operation already completed. Garbage collection only considers session filenames and staging names produced by the writer, leaving unrelated files in place. Staging cleanup acquires the session lock and rechecks the file age after active writers have finished.

Cache TTLs use conservative whole seconds: a record can expire up to one second early. A write with less than one second remaining removes its key; a conditional update with that deadline returns `False`. The store never sends TTL zero, which some backends interpret as no expiration. Backend clocks and transport latency still affect eviction timing. Database reads reject malformed or unrepresentable stored deadlines; a failed insert followed by a failed recovery query preserves the original insert error and observes the secondary failure.

For a custom store implement [ISessionStore](../../contracts/store.py), preserve independent copies where appropriate and test expiration, failed update after deletion, corruption and I/O failures. The manager integrates four current drivers: another store needs application service integration; an arbitrary `SESSION_DRIVER` string does not register a class.

Evidence: [manager](../../manager.py), [memory](../../stores/memory.py), [file](../../stores/file.py), [cache](../../stores/cache.py), [database](../../stores/database.py). Tests: [memory](../../../../tests/session/stores/test_memory.py), [file](../../../../tests/session/stores/test_file.py), [database](../../../../tests/session/stores/test_database.py), [cache](../../../../tests/session/stores/test_cache.py).
