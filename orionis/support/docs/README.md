# Support types and utilities

`orionis.support` supplies the shared Python types and runtime helpers used
by the framework. Use a collection or fluent string to work on in-memory
values, a dataclass entity to export structured data, and a facade to reach
a configured service. These are different boundaries: transforming a
collection does not query a database, and serializing an entity does not
validate incoming data.

| Task | Guide |
| --- | --- |
| Filter, group, deduplicate or transform values | [Collections and strings](en/collections-and-strings.md) |
| Choose a data structure, export nested entities or freeze configuration | [Entities and structures](en/entities-and-structures.md) |
| Locate a facade, work with dates, inspect exceptions or size workers | [Facades and runtime utilities](en/facades-and-runtime-utilities.md) |
| Offload blocking work, bound admission and finish cleanup on cancellation | [Concurrency and cancellation](en/concurrency.md) |

The package root does not re-export these APIs. `orionis.support.types` and
`orionis.support.facades` load named exports on demand. Container-backed
facades depend on the owning module's service configuration; standalone
values and caller-owned thread pools do not require application boot.

[English manual](en/README.md) · [Manual en español](README.es.md) · [Agent index](llms.txt)
