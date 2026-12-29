# Workers, retries, and failures

[Queues](README.md) · [API reference](api-reference.md) · [Español](../es/workers-and-failures.md)

## Consume durable work

To prepare all configured SQL queue tables and failed-job storage before starting workers, run `orionis queue:migrate`; see [backend configuration](drivers-and-configuration.md#prepare-queue-tables). Lazy table creation remains supported.

Start a worker from the application root with the same code version and configuration as the producer:

```shell
orionis queue:work database --queue high,default --concurrency 4
orionis queue:work database --queue reports --stop-when-empty --max-jobs 100
```

Queues are checked in priority order; a continuous `high` stream can delay `default`. Each worker owns consumers up to its concurrency, and each execution receives an isolated DI scope. `--max-jobs` counts processed reservations, including failed attempts and retries, rather than only unique completed jobs.

`--stop-when-empty` exits when no work is **ready**; delayed messages may remain. Omit it for continuous service and configure external supervision/restarts. This layer does not include a distributed supervisor.

The equivalent service API is:

```python
from orionis.support.facades import Queue


async def drain_reports() -> int:
    worker = await Queue.worker("database", queues=("reports",), concurrency=2)
    return await worker.run(stop_when_empty=True, max_jobs=100)
```

`worker.stop()` requests an end to reservation while active executions finish. CLI signal handling follows this flow. Cancelling internal execution attempts to release unfinished reservations where possible; a lost lease cannot be acknowledged. Stopping does not undo completed business effects.

Cancelling `run()` requests a stop and drains consumers before propagating
cancellation; it does not immediately cancel every handler. Do not start a
second `run()` on an active worker. A reservation error can end the run;
ordinary handler failures are recovered per attempt so other jobs can run.

## Reservations, timeout, and recovery

Drivers reserve atomically for `retry_after` and supply a fencing token. Completion requires the reservation still to belong to that attempt. After worker failure and lease expiration, another consumer may reserve the job again. This prevents stale-token acknowledgement, but does not prevent an external provider from having already received the action.

`timeout` must be strictly below the job's effective `retry_after`. The worker
caps execution at 95% of the remaining lease to leave time for acknowledgement
and failure handling. The limit uses `asyncio.timeout` and relies on the
handler yielding to the event loop. Split long operations and use async APIs.

The envelope stores `timeout`, maximum attempts, `backoff`, and the deadline
returned by `retryUntil()` (absolute epoch seconds or `None`) at dispatch.
An explicit `retry_after` set at dispatch or on the class also travels
with the message. For messages without that field, including existing jobs,
the driver uses the connection's current `retry_after` on each reservation.

**Upgrade and restart every worker before enabling unique jobs on producers.**
For SQL queues run `orionis queue:migrate` to prepare the companion table.
Older workers reject unknown envelope fields, including per-job `retry_after`
and uniqueness metadata. They can leave keys behind when removing messages.
Existing messages without uniqueness metadata remain independent. Enabling
the policy does not retroactively merge them.

## Retries and explicit decisions

`tries=3` permits the first attempt plus two retries. With `backoff=(1.0, 5.0)`, the first failure waits one second and subsequent failures use five; exhausted sequences reuse their last value. Payload, configuration, and retry-eligibility errors are not treated as temporary business errors. Expired deadlines or exhausted attempts cause terminal failure.

For automatic retry, the *next availability time* (now plus backoff)
must also be strictly before `retryUntil()`. This is an eligibility deadline,
not an instruction to interrupt a running handler at that instant.

A `handle(self, context: JobContext)` method may decide:

| Async operation | Effect |
|---|---|
| `await context.release(delay=5.0)` | Release for another attempt. |
| `await context.delete()` | Acknowledge and remove the reservation. |
| `await context.fail(error)` | Record terminal failure and acknowledge. |

Inspect `id`, `attempts`, `queue`, `connection`, `finished`, and `failure`. Another transition after completion raises `QueueLeaseError`. Return from `handle` after `release`, `delete`, or `fail`: continuing may cause effects after the context has finished. Normal completion without an explicit decision is acknowledged automatically.

## Inspect and recover failures

```shell
orionis queue:failed
orionis queue:retry failure-id
orionis queue:forget failure-id
```

Original payloads are stored with exception details and tracebacks. Protect this storage: it can contain sensitive business data. `await Queue.failed()` returns a repository providing async `all()`, `find(id)`, and `forget(id)`. `await Queue.retryFailed(id)` pushes the envelope through its original connection and removes the failure record **after** successful push; it preserves job identity and resets backend attempts. Expired original deadlines prevent retry; failed pushes retain the failure record.

Call `await repo.find(failed_id=failure.id)` or `await repo.forget(failed_id=failure.id)` with the failure record ID. Positional IDs also work. The SQL repository still accepts `failure_id` as an alias and rejects calls that supply both names.

Replaying a [unique job](jobs-and-dispatch.md#prevent-duplicate-jobs) uses its
stored key and release mode. If another job owns the key, `retryFailed()`
raises `QueueRetryError` and keeps the failure for a later retry. Wait for the
active job to release its key before trying again.

`queue:forget` removes failure evidence without executing work.
`queue:clear [connection] --queue reports` removes ready, delayed **and
reserved** jobs along with their uniqueness keys. It can invalidate work
still executing and permit another matching submission immediately.

Use the **failure ID** displayed by `queue:failed`, not the original
`job_id`, for retry and forget. Recording the same reservation twice resolves
to the same failure ID; a later reservation can produce a new one. Retry
pushes first and forgets second: these are not one atomic operation. If
forgetting fails, check both stores before retrying again. `queue:clear`
defaults to the literal queue `default` when `--queue` is omitted, not
necessarily the selected connection's configured channel.

When failed-job storage fails, a worker may retain an unacknowledged reservation for expiration recovery and log the problem. Monitor storage failures as well as business errors. Queue recording/acknowledgement does not atomically coordinate an external payment or delivery: use idempotency keys, conditional operations, or reconciliation in the business service.

## Sync driver and current boundaries

Sync executes one attempt during dispatch, propagates its error, and does not retain retries; terminal failures may still require the SQL failure repository. Do not use `.delay()` or `context.release()` with it. Built-in APIs do not provide job chains, job batches, decorator routing, lease heartbeats, or remote cancellation of external effects. Such capabilities require application or extension design and should not be inferred from other frameworks.
