# Orionis background tasks

`orionis.background` wraps synchronous and asynchronous callables for deferred
execution in the current process. `BackgroundTask` wraps one callable, and
`BackgroundTasks` runs an ordered collection. Attach either to an HTTP response
or await it explicitly from an asynchronous Orionis application.

The ASGI and RSGI adapters run the attached callback after their response send
step succeeds and await it before returning. Work that must survive process
restarts or be retried belongs on a persistent queue backend.
[Queues](../../queues/docs/en/README.md)

| Topic | English | Español |
| --- | --- | --- |
| Attach and run tasks, understand response timing and handle failures | [Execution guide](en/response-tasks.md) | [Guía de ejecución](es/response-tasks.md) |
| Look up imports, signatures, return values and extension points | [API reference](en/api-reference.md) | [Referencia de API](es/api-reference.md) |

[English index](en/README.md) · [Índice en español](README.es.md) · [Agent index (`llms.txt`)](llms.txt)
