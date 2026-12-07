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
`python reactor make:job reports/generate_report` generates a job under
`app_jobs`. To change discovery, use `app.withConfigPaths(app_jobs=...)`
before application creation, not a `queue.jobs` setting. Boot discovers
concrete job classes defined in modules under that directory, not classes
merely imported into them. Each execution opens a scope, binds `JobContext`
and invokes `handle` through the container. Keep injectable annotations
available at runtime. Store IDs instead of clients, requests or live models.

## Persistent state and security

The serializer collects public slots and non-`ClassVar` annotations across the hierarchy. `tries`, `timeout`, and `backoff` are class policy, rather than state. Supported values are strings, bytes, integers, finite floats, booleans, `None`, and nested lists/tuples/dictionaries with string keys. Arbitrary objects, private fields, and undeclared instance state are rejected.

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

`PendingDispatch` does not dispatch from a destructor: dropping it without `await` submits nothing. Repeated awaiters share the result of one submission; options are mutable only before the first await. Do not reuse it as a second message or mutate the job while another consumer awaits submission.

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

`dispatch()` rejects non-job instances immediately. The fluent setters
validate name syntax and delay immediately; whether the connection exists,
whether the payload can be encoded, and the effective policy are checked
during submission. Handle errors around the entire expression. Cancelling
a follower awaiting the same pending result does not cancel submission.
Cancelling the initiating await leaves that pending object cancelled; awaiting
it again does not resubmit. This does not undo a backend write already made.
See the [exception reference](api-reference.md#errors).
