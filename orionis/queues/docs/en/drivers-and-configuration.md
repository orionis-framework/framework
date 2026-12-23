# Choose and configure a backend

[Queues](README.md) · [API reference](api-reference.md) · [Español](../es/drivers-and-configuration.md)

Configure `queue` in `config/queue.py`. `BootstrapQueue` combines `default`, `connections`, `failed`, and `worker`, using entities from `orionis.foundation.config.queue`. A queue connection has a driver and logical channels; it is distinct from a SQL connection name.

## Compare drivers

| Driver | Execution | Persistence / requirements |
|---|---|---|
| `sync` | During `await dispatch` in the producer. | No durable storage; rejects delay and persistent retry. |
| `database` | Separate worker. | SQL table, enforced unique constraints, and a Database connection. |
| `redis` | Separate worker. | Reachable Redis; keys under a dedicated prefix. |

The default is `sync`. Select `QUEUE_CONNECTION=database` or `redis` before expecting deferred work. A worker cannot be created for `sync`: reservation always yields no work and the manager rejects the operation.

The database driver creates its schema lazily. The `jobs` table contains `id`, `queue`, `payload`, `attempts`, `available_at`, `reserved_until`, `reservation_token`, and `created_at`. Redis uses atomic transitions and reservation tokens. Both can recover work after reservations expire; neither guarantees external effects exactly once.

### Where unique jobs are tracked

| Driver | Scope of [uniqueness](jobs-and-dispatch.md#prevent-duplicate-jobs) |
| --- | --- |
| `database` | The driver inserts the message and its key in one transaction. A rollback on the same connection undoes both. A unique constraint on the key arbitrates concurrent submissions. |
| `redis` | The driver updates the queue and its `:unique` hash in the same Lua operation. The hash shares the other queue keys' cluster slot. |
| `sync` | Only overlapping executions on the same driver instance share an in-memory key. Sequential dispatches both run. There is no waiting phase, so `unique_until_processing=True` allows concurrent execution. |

The key follows the message lifecycle without a separate TTL. Use queue
operations to remove work. Deleting individual SQL rows or Redis keys can
leave stale keys or allow duplicate submissions.

## Variables and defaults

| Area | Variables | Defaults |
|---|---|---|
| Selection | `QUEUE_CONNECTION` | `sync` |
| Sync | `QUEUE_SYNC_QUEUE`, `QUEUE_SYNC_RETRY_AFTER` | `default`, 90 s |
| Database | `QUEUE_DB_CONNECTION`, `QUEUE_TABLE`, `QUEUE_DB_QUEUE`, `QUEUE_DB_RETRY_AFTER` | default DB, `jobs`, `default`, 90 s |
| Redis | `REDIS_HOST`, `REDIS_PORT`, `REDIS_DB`, `REDIS_PASSWORD` | `127.0.0.1`, 6379, 0, no password |
| Redis namespace | `QUEUE_REDIS_PREFIX`, `QUEUE_REDIS_QUEUE`, `QUEUE_REDIS_RETRY_AFTER` | `orionis:queues`, `default`, 90 s |
| Failures | `QUEUE_FAILED_DB_CONNECTION`, `QUEUE_FAILED_TABLE` | default DB, `failed_jobs` |
| Worker | `QUEUE_WORKER_CONCURRENCY`, `QUEUE_WORKER_SLEEP`, `QUEUE_WORKER_TIMEOUT`, `QUEUE_WORKER_TRIES`, `QUEUE_WORKER_BACKOFF` | 1, 1 s, 60 s, 3, `(0.0,)` |

Durations are finite seconds, not booleans. Configured `worker.sleep`,
`worker.timeout` and `retry_after` must be positive. Backoff is a nonempty
list or tuple of nonnegative delays; `tries` and concurrency are positive
integers. `tries` includes the first attempt.

Keep `worker.timeout` **strictly below** the `retry_after` of every configured
connection. Each job's effective timeout must also be shorter than its own
reservation. A [dispatch or job class](jobs-and-dispatch.md) can set
`retry_after` to a positive, finite number of seconds to override the
connection default. The dispatch value takes precedence.

Queue and connection names match `[A-Za-z0-9][A-Za-z0-9_.-]{0,127}`.
SQL table names are unqualified ASCII identifiers starting with a letter
or underscore.

For example, before `app.create()`, select an independent SQL jobs table
on the application's default SQL connection. A custom connection name
needs a recognized `driver`; `default` must name a configured connection.

```python
def configure_reports(app):
    app.withConfigQueue(
        default="reports",
        connections={
            "reports": {
                "driver": "database",
                "table": "report_jobs",
                "queue": "high",
                "retry_after": 90.0,
            }
        },
        worker={"timeout": 30.0, "tries": 3, "backoff": (1.0, 5.0)},
    )
```

Use distinct SQL tables or Redis prefixes for named durable connections.
Reserve both `<table>` and `<table>_unique` on the same SQL connection.
Keep both names separate from failed-job storage and other queues. Ensure
the prefixed names fit your database's identifier limits.

Redis takes `endpoint`, `port` (1–65535), `db` (nonnegative), `password`
and `prefix`, not a connection URL. Do not put braces in the prefix:
the driver adds its own queue hash tag to colocate ready, reserved, payload,
attempt and token keys. Atomic transitions use `EVALSHA`; only `NOSCRIPT`
triggers one `EVAL` fallback on that node. This handles script-cache loss,
not arbitrary transport errors or Redis data loss. Server persistence
and replication remain deployment choices.

## Failures need SQL even with Redis

The built-in failed-job repository uses SQL even for Redis and sync jobs.
It is resolved lazily. Use a database that enforces unique keys, not Redshift.
The database queue driver checks this capability when constructed; migration
checks it for *every* target table. Merely resolving the failed-job repository
is not a compatibility check.

If concurrent schema creation or failed-job insertion fails, recovery checks whether another operation already completed it. If that lookup also raises a database query error, the original creation or insertion error and its cause are preserved; the recovery error is observed through the central failure runtime. An unconfirmed table is not marked ready, and an unconfirmed record is not reported as persisted.

## Prepare queue tables

Create queue storage before dispatching jobs or starting workers:

```shell
orionis queue:migrate
```

The command creates the jobs table and the companion `<table>_unique` table
for **every** configured `database` queue connection, plus the central
failed-job table. With the default names these are `jobs`, `jobs_unique`
and `failed_jobs`. It respects database prefixes and runs even if the queue
defaults to `sync` or `redis`. It never connects to Redis.

It is safe to repeat: existing tables and their data are preserved. It does not alter existing schemas or run application migrations. Automatic lazy table creation remains available. The equivalent service operation is `await Queue.migrate()`.

Inspect schemas without database access:

```python
from orionis.queues.schema import (
    build_failed_jobs_table,
    build_jobs_table,
    build_unique_jobs_table,
)

jobs = build_jobs_table("jobs")
claims = build_unique_jobs_table("jobs")
failed = build_failed_jobs_table("failed_jobs")
assert jobs.hasColumn("reservation_token")
assert claims.hasColumn("unique_key")
assert failed.hasColumn("traceback")
```

## Transactions and lifecycle

Database dispatch uses the managed SQL connection and participates in a task-owned [transaction](../../../database/docs/en/transactions.md) on that same connection. Rollback removes the pending message too. Another connection or Redis is outside that SQL unit. There is no general dispatch `afterCommit` API or distributed protocol coordinating these systems.

Submission and consumption differ: do **not** reserve or run a database
worker inside an existing transaction on its queue connection. Reservation
raises `QueueStorageError` there so a lease is committed before the handler
runs. Pre-create tables rather than relying on transactional DDL portability.

The provider registers serializer and manager singletons, discovers jobs, pins `Queue`, and closes owned resources during shutdown. `await Queue.connection(name)` returns a cached driver; `await Queue.close()` closes queue clients without disconnecting shared database services. Application lifecycle should normally own cleanup.

Closing waits for admitted initialization, detaches cached resources and tries
every close. A cancellation takes precedence among cleanup errors; otherwise
the first error is raised and secondary errors are reported centrally.
Caller cancellation waits for owned cleanup. Initialization cannot close
its own manager. Stop and drain workers first: a later resolution may
create a fresh driver. Closing is not a permanent ban on new work.

Durations and absolute retry deadlines must have a finite floating-point representation. Oversized integers fail with queue-specific configuration or payload errors rather than an unhandled numeric overflow; finite past deadlines remain valid declarations for the worker to reject as expired.

For extensions, `IQueueDriver` defines async `push`, `reserve`, `release`, `delete`, `size`, `clear`, and `close`. Drivers must honor fencing, expiration, and envelope/reservation contracts. Stock configuration recognizes only the three built-in drivers; implementing the contract does not automatically register a new driver name with the manager.
