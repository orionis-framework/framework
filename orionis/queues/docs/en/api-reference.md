# Queue API reference

[Queues](README.md) · [Español](../es/api-reference.md)

## Application entry points

Import `BaseJob`, `JobContext`, `PendingDispatch` and `JobEnvelope` from
`orionis.queues`. Import **`Queue` from `orionis.support.facades`**: the
`Queue` in `orionis.foundation.config.queue` is a settings entity, not the
dispatcher. See the [facade signatures](../../../support/facades/queue.pyi).

| Call in a booted application | Return and behavior |
| --- | --- |
| `Queue.dispatch(job, *, timeout=None, retry_after=None, backoff=None, unique=None, unique_id=None, unique_until_processing=None)` | Synchronous. Takes a `BaseJob` instance and returns a new `PendingDispatch`. `await pending` submits once and returns the UUID string of the new job or the matching active job. |
| `await Queue.resolve()` / `await Queue.boot()` | Resolve the `IQueueManager` singleton / discover and register application jobs (`None`). The provider normally handles boot. |
| `await Queue.connection(name=None)` | Cached `IQueueDriver` for the named or default queue connection. Resolving a Redis driver is not a connectivity check. |
| `await Queue.worker(connection=None, queues=None, concurrency=None)` | New `IWorker` for a durable connection. `None` selects the configured connection, its default channel and the worker's concurrency, respectively. Otherwise pass a nonempty tuple of channel names in priority order. |
| `await worker.run(*, stop_when_empty=False, max_jobs=None)` | `int`: attempts processed, not successes. `max_jobs` is a positive integer or `None`. `worker.stop()` is synchronous; wait for `run()` to finish. |
| `await Queue.failed()` | Lazy `IFailedJobRepository` backed by SQL on its own configured connection. |
| `await Queue.retryFailed(failed_id)` | Replay the stored envelope and return its original job ID. A missing record, expired deadline or uniqueness key held by another job raises `QueueRetryError`. Only a successful replay forgets the failure. |
| `await Queue.migrate()` / `await Queue.close()` | `None`. Prepare SQL tables / close queue-owned resources. Neither operation starts a worker. |

`.onConnection(name)`, `.onQueue(name)`, `.delay(seconds)`, `.timeout(seconds)`,
`.retryAfter(seconds)`, `.backoff(seconds)`, `.unique(identifier=None, *, enabled=True)`
and `.uniqueUntilProcessing(identifier=None, *, enabled=True)` return the same
`PendingDispatch`.
The last value set for each option before `await` wins. Omitting a dispatch
keyword or passing `None` inherits the class value or configuration default.

Both `BaseJob.unique` and `BaseJob.unique_until_processing` default to `False`.
These flags take booleans. The synchronous `BaseJob.uniqueId() -> str | int | None`
defaults to `None` for class-wide uniqueness. The dispatch keyword `unique_id`
and fluent `identifier` accept a nonblank UTF-8 string or an integer.

Use the [job guide](jobs-and-dispatch.md#prevent-duplicate-jobs) for per-dispatch examples and handler declarations
and [workers and failures](workers-and-failures.md) for context decisions.

## Contracts and message types

Import contracts from their defining modules, not the `contracts` package
root. Application jobs normally need only `BaseJob` and injected services.
Use these interfaces for container injection, adapters or test doubles:

- [IQueueManager](../../contracts/manager.py): service behind the facade.
  Its `dispatch` method has the same signature and behavior as `Queue.dispatch`.
- [IJobSerializer](../../contracts/serializer.py): sync `register(job_type)`,
  `encode(job) -> (identity, bytes)`, `decode(identity, payload) -> BaseJob`,
  `encodeEnvelope(envelope) -> bytes` and `decodeEnvelope(payload) -> JobEnvelope`.
  The built-in `JobSerializer` is in `orionis.queues.serializer`.
- [IQueueDriver](../../contracts/driver.py): async `push(envelope, delay=0) -> str`,
  `reserve(queues, retry_after) -> ReservedJob | None`,
  `release(reserved, delay=0) -> bool`, `delete(reserved) -> bool`,
  `size(queue) -> int`, `clear(queue) -> int`, `close() -> None`.
  The `retry_after` argument to `reserve` supplies the lease duration when
  the envelope omits it.
  `size` and `clear` include reserved and delayed jobs. A durable driver's
  `False` on release/delete means it did not own a valid lease.
- [IWorker](../../contracts/worker.py): in addition to `run` and `stop`,
  `await execute(reserved, *, raise_errors=False)` processes one existing
  reservation, returning `None`. Normal consumers use `run`.
- [IFailedJobRepository](../../contracts/failed_repository.py): async
  `record(reserved, connection, exception) -> FailedJob`, `all() -> tuple[FailedJob, ...]`
  (ordered by failure time then ID), `find(id) -> FailedJob | None`,
  `forget(id) -> bool`, `close() -> None`. Pass the failure ID positionally.

| Record | Contents |
| --- | --- |
| [JobEnvelope](../../entities/envelope.py) | Immutable keyword-only `id`, `job` (`module:qualname`), `payload` (state bytes), `connection`, `queue`, `max_tries`, `timeout`, `backoff`, optional `retry_after`, `unique_key` and `unique_until_processing`, `retry_until=None`, `version=1`. Manager dispatch always supplies a positive timeout. |
| [ReservedJob](../../entities/reserved_job.py) | `id`, `payload` (encoded **envelope**, not just state), `queue`, `attempts`, `token`, `reserved_until`. A new reservation changes the token and increments attempts. |
| [FailedJob](../../entities/failed_job.py) | Failure `id`, original `job_id`, `connection`, `queue`, envelope `payload`, `attempts`, `exception_type`, `exception_message`, `traceback`, epoch `failed_at`. |

The last two types are in `orionis.queues.entities.reserved_job` and
`orionis.queues.entities.failed_job`; they are not top-level queue exports.

`BaseJob.retry_after: ClassVar[float | None] = None` sets the class default
for the reservation duration. When neither dispatch nor the class sets it,
`JobEnvelope.retry_after` defaults to `msgspec.UNSET` and is omitted from
JSON. Otherwise, the envelope stores the positive, finite duration as a float.

For unique jobs the manager stores a SHA-256 digest of the scoped identifier
in `unique_key`. It sends `unique_until_processing=True` only for release at
first reservation. Ordinary messages omit both fields (`msgspec.UNSET`).

## Errors

Import runtime exceptions from `orionis.queues.exceptions`. `QueueError`
extends `RuntimeError`; job, configuration-entity and database exceptions
are not necessarily wrapped in it.

| Type | When to expect it |
| --- | --- |
| `QueueConfigurationError` | Invalid routing, handler declaration, uniqueness options, timeout/lease combination or worker settings. Configuration entities can instead raise `TypeError` or `ValueError` during application setup. |
| `QueuePayloadError` / `UnknownJobError` | Invalid stored data / identity absent from the trusted registry. The latter is a subclass of the former. |
| `QueueDispatchError` | Mutation after submission started, nonzero delay on sync, or attempting to release a sync job. |
| `QueueLeaseError` | A context operation is repeated or cannot complete against its original reservation. |
| `QueueRetryError` | Retry eligibility failed (deadline, attempts, missing failure or another job holding the key on replay). |
| `QueueStorageError` | Unsupported storage capabilities, invalid Redis transitions or a SQL reservation attempted inside a transaction. SQL errors can also propagate from Database. |
