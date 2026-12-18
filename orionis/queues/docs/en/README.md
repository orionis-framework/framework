# Queues and jobs

[Module overview](../README.md) · [Español](../es/README.md) · [Agent index](../llms.txt)

1. [Write and dispatch jobs](jobs-and-dispatch.md) covers allowed state, DI, class identities and [duplicate prevention](jobs-and-dispatch.md#prevent-duplicate-jobs).
2. [Choose and configure a backend](drivers-and-configuration.md): persistence, connections, tables, Redis, and transactions.
3. [Workers, retries, and failures](workers-and-failures.md): leases, concurrency, timeout, backoff, and recovery.
4. [API reference](api-reference.md): public entry points, result types, storage contracts and exceptions.

Choose database or Redis for durable work and run a separate worker. The default `sync` driver executes during dispatch without keeping work for another process. Message durability does not guarantee an external effect happens exactly once: make jobs idempotent.

The framework requires Python 3.14+. Facade examples need a
[booted application](../../../foundation/docs/en/README.md). `msgspec` encodes
job state and envelopes. A running Redis server is needed only for a Redis
queue; SQL storage uses the [Database module](../../../database/docs/en/README.md).
