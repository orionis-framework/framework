# Write and dispatch jobs

[Queues](README.md) · [API reference](api-reference.md) · [Español](../es/jobs-and-dispatch.md)

## Declare an importable class

Workers discover jobs under `app_jobs`, normally `app/jobs`. Keep classes at module scope: the persisted identity is `module:qualname` and must remain available when another process consumes the message.

```python
from orionis.logging.contracts.logger import ILogger
from orionis.queues import BaseJob


class GenerateReport(BaseJob):
    __slots__ = ("report_id",)
    report_id: str
    tries = 3
    timeout = 30.0
    backoff = (1.0, 5.0)

    def __init__(self, report_id: str) -> None:
        self.report_id = report_id

    async def handle(self, logger: ILogger) -> None:
        logger.info(f"Report requested: {self.report_id}")


job = GenerateReport("report-42")
assert job.report_id == "report-42"
```

This example only constructs a job; the logger is resolved when it runs.
`orionis make:job reports/generate_report` generates a job under
`app_jobs`. To change discovery, use `app.withConfigPaths(app_jobs=...)`
before application creation, not a `queue.jobs` setting. Boot discovers
concrete job classes defined in modules under that directory, not classes
merely imported into them. Each execution opens a scope, binds `JobContext`
and invokes `handle` through the container. Keep injectable annotations
available at runtime. Store IDs instead of clients, requests or live models.

## Persistent state and security

The serializer collects public slots and non-`ClassVar` annotations across the hierarchy. Reserve `tries`, `timeout`, `retry_after`, and `backoff` for class policy. Supported values are strings, bytes, integers, finite floats, booleans, `None`, and nested lists/tuples/dictionaries with string keys. Arbitrary objects, private fields, and undeclared instance state are rejected.

Postponed annotations, including `from __future__ import annotations`, are evaluated in the registered class's defining module. `ClassVar` declarations remain class policy rather than payload fields, and resolved persistent annotations retain strict type validation. This evaluates trusted application declarations, not type names supplied by a message.

MessagePack preserves tuples via an extension. Use built-in container types,
not subclasses. The serializer limits the encoded state **and the encoded
JSON envelope** to 1 MiB each; the envelope includes the encoded bytes and
metadata, so a state that fits need not fit the outer limit. Keep nesting
within 32 levels including the state mapping, and send keys for large data.
SQL and Redis encode the outer envelope on push; their workers enforce the
outer size limit on decode. A returned dispatch ID is not proof that this
check has passed.
On decode, field names must exactly match the registered class. Restoration
sets the fields without running `__init__` or importing from the message.
Do not depend on constructor side effects during execution.

Verify a round trip without executing work:

```python
from orionis.queues.serializer import JobSerializer

serializer = JobSerializer()
serializer.register(GenerateReport)
identity, payload = serializer.encode(job)
restored = serializer.decode(identity, payload)
assert isinstance(restored, GenerateReport)
assert restored.report_id == "report-42"
```

The provider discovers classes during boot; the manager also registers the type during dispatch. Producer registration does not replace discovery in the consumer. Moving/renaming a class may leave pending messages with unknown identities; preserve compatibility or drain/migrate them during deployment.

## Dispatch and select a destination

Inside a booted application with the job installed in its module and the
`database` queue connection configured:

```python
from orionis.support.facades import Queue


async def enqueue_report() -> str:
    return await (
        Queue.dispatch(GenerateReport("report-42"))
        .onConnection("database")
        .onQueue("reports")
        .delay(5.0)
    )
```

The connection selects a backend/storage namespace; the queue is a logical channel within it; delay is measured in seconds. Defaults apply without explicit selection. Zero delay means immediately available, rather than inline execution except on `sync`. That driver rejects nonzero delay.

Each call to `dispatch` creates a new `PendingDispatch`. Dropping it without
`await` submits nothing. Awaiting the same pending object twice shares one
submission. Set options before the first await and keep the job unchanged
while its submission is in progress.

This example verifies the protocol without a backend:

```python
import asyncio
from orionis.queues import PendingDispatch


async def prove_dispatch() -> None:
    calls = []

    async def submit(job, connection, queue, delay):
        calls.append((connection, queue, delay))
        return "job-1"

    pending = PendingDispatch(submit, GenerateReport("report-42"))
    pending.onQueue("reports").delay(2.0)
    assert calls == []
    assert await pending == "job-1"
    assert await pending == "job-1"
    assert len(calls) == 1


asyncio.run(prove_dispatch())
```

If you construct `PendingDispatch` directly, the callback receives the four
positional arguments shown above. It must also accept any timing or uniqueness
options you set as keywords. Only explicitly selected options are passed.

`dispatch()` rejects non-job instances immediately. The fluent setters
validate name syntax and delay immediately; whether the connection exists,
whether the payload can be encoded, and the effective policy are checked
during submission. Handle errors around the entire expression. Cancelling
a follower awaiting the same pending result does not cancel submission.
Cancelling the initiating await leaves that pending object cancelled; awaiting
it again does not resubmit. This does not undo a backend write already made.
See the [exception reference](api-reference.md#errors).

## Prevent duplicate jobs

Uniqueness is off by default. To keep one active job per report, extend
`GenerateReport` above in a discoverable job module. The `make:job` template
also includes both flags and a `uniqueId()` method that returns `record_id`.

```python
from typing import ClassVar
from orionis.support.facades import Queue


class RefreshReport(GenerateReport):
    unique: ClassVar[bool] = True

    def uniqueId(self) -> str:
        return self.report_id


async def refresh() -> str:
    first = await Queue.dispatch(RefreshReport("sales")).onConnection("database")
    second = await Queue.dispatch(RefreshReport("sales")).onConnection("database")
    assert first == second
    return first
```

Run this example with the worker stopped so the first job stays queued.
A duplicate returns the active job's UUID immediately. It leaves the original
payload, availability, retry schedule and release mode unchanged. Once the
driver releases that key, the next dispatch creates a new job.

The key combines the **connection, queue, job class and typed identifier**.
The default `BaseJob.uniqueId()` returns `None` for one job per class on that
queue. A synchronous override can return a nonblank UTF-8 string or an integer,
including zero. `42` and `"42"` are different keys. Booleans are invalid IDs.
Set policy on the class using `ClassVar` or a simple assignment. Existing
instance fields do not enable uniqueness.

You can also select the policy per dispatch with the original `GenerateReport`.
This example assumes a durable default connection.

```python
async def submit_reports() -> None:
    await Queue.dispatch(GenerateReport("sales"), unique_id="sales")
    await Queue.dispatch(GenerateReport("sales")).unique("sales")
    await Queue.dispatch(
        GenerateReport("daily"),
        unique_until_processing=True,
        unique_id=42,
    )
    await Queue.dispatch(GenerateReport("daily")).uniqueUntilProcessing(42)
    await Queue.dispatch(RefreshReport("sales"), unique=False)
```

| Mode | When can another matching submission enter the queue? |
| --- | --- |
| `unique=True` or `.unique()` | After removal on completion, deletion, terminal failure or queue clearing. Delays, reservations, expired leases, `release()` and automatic retries keep the key. |
| `unique_until_processing=True` or `.uniqueUntilProcessing()` | At the first successful reservation, even before `handle()` runs. Further attempts of the original job do not reclaim the key. |

An explicit `unique_id` enables uniqueness and overrides `uniqueId()`. Omitted
keywords and `None` inherit class settings. When both flags are true, the first
reservation releases the key. Use `unique=True, unique_until_processing=False`
for the full lifecycle regardless of class defaults. The last fluent mode wins
and keeps the chosen ID unless replaced. Passing `unique=False` or calling
`.unique(enabled=False)` bypasses the policy for that dispatch only. Combining
`unique=False` with an explicit ID or `unique_until_processing=True` is invalid.

Use [database or Redis](drivers-and-configuration.md) for coordination across
processes. [Upgrade workers first](workers-and-failures.md). Handlers still
need idempotent business operations because a worker can retry the same job.

## Different retry delays on one queue

### Send the same instance twice

With uniqueness disabled, call `dispatch` twice. The messages get separate IDs
and policies. The first becomes eligible for retry after 240 seconds and
the second after 5 seconds. Both use `tries = 3` from `GenerateReport`.

```python
from orionis.support.facades import Queue


async def enqueue_twice() -> tuple[str, str]:
    job = GenerateReport("report-42")
    first = await (
        Queue.dispatch(job)
        .onConnection("database")
        .onQueue("reports")
        .timeout(180)
        .retryAfter(210)
        .backoff(240)
    )
    second = await (
        Queue.dispatch(job, timeout=10, retry_after=30, backoff=5)
        .onConnection("database")
        .onQueue("reports")
    )
    return first, second
```

Keyword arguments and fluent methods set the same options. The last value
set for each option wins. Each option uses the dispatch value first, then
the job class, then configuration. Omitting a keyword or passing `None`
inherits its value. Neither submission changes the job or its class.

`timeout` and `retry_after` take positive, finite seconds. For `backoff`,
pass a finite nonnegative delay or a nonempty list or tuple of such delays.
The pending dispatch copies the schedule into a tuple. Each value is checked
immediately. At `await`, the manager checks that the effective `timeout` is
strictly below `retry_after`.

### Set defaults by job class

Use `backoff` to set the delay after a retryable failure. Both jobs below
inherit `tries = 3` and the handler from `GenerateReport` above. They share
the `reports` queue on the `database` connection.

```python
from orionis.support.facades import Queue


class AnnualReport(GenerateReport):
    timeout = 180.0
    retry_after = 210.0
    backoff = (240.0,)


class DailyReport(GenerateReport):
    timeout = 10.0
    retry_after = 30.0
    backoff = (5.0,)


async def enqueue_reports() -> None:
    for report in (AnnualReport("annual-42"), DailyReport("daily-42")):
        await Queue.dispatch(report).onConnection("database").onQueue("reports")
```

After a retryable error or timeout, the annual report becomes eligible
again in 240 seconds and the daily report in 5 seconds. A single entry in
`backoff` applies to both retries. The worker releases the reservation
when it schedules the retry, so the delay can exceed `retry_after`.

`timeout` limits execution of each attempt. `retry_after` determines when
another worker can reclaim an unacknowledged reservation if the first
worker stops. The connection's reservation duration applies when neither
the submission nor the class sets `retry_after`.
[Upgrade all workers](workers-and-failures.md) before sending this new field.
