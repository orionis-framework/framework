# Support manual

[Module overview](../README.md) · [Español](../es/README.md) · [Agent index](../llms.txt)

1. [Collections and strings](collections-and-strings.md): in-memory operations, mutation, return shapes and parsing.
2. [Entities and structures](entities-and-structures.md): dataclass construction, extras, mapping access, copies and immutable snapshots.
3. [Facades and runtime utilities](facades-and-runtime-utilities.md): public imports, application clock, diagnostics, metaclasses, timers and worker counts.
4. [Concurrency and cancellation](concurrency.md): `threaded`, bounded executors and ownership of asynchronous cleanup.

The framework requires Python 3.14+. Support uses Pendulum for dates,
dotty-dict for collection lookups and psutil for memory sizing. For DI and
request scope see [Container](../../../container/docs/en/README.md); for
validating untrusted data see [Schemas](../../../schemas/docs/en/README.md).
