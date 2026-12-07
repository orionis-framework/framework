# Application failure handling

`orionis.failure` delivers exceptions and declared failed results to an application's handler. The handler selects deferred logging and presentation, and the execution boundary retains responsibility for the response, retry, recovery, or propagation.

`FailureRuntime` coordinates observation once an application runtime is active. The `Catch` service provides capture and scoped HTTP or CLI presentation. `FailureContext` describes an incident, `FailureHandling` carries its effects, and `FailureReceipt` records delivery and reporting status.

| Topic | English | Español |
| --- | --- | --- |
| Module overview | [English manual](en/README.md) | [Manual en español](es/README.md) |
| Capture, scheduling, and execution boundaries | [Handling exceptions](en/handling-exceptions.md) | [Gestionar excepciones](es/handling-exceptions.md) |
| Application hooks, default behavior, and migration | [Error policies](en/policies-and-reference.md) | [Políticas de fallos](es/policies-and-reference.md) |
| Imports, signatures, and data types | [API reference](en/api-reference.md) | [Referencia de API](es/api-reference.md) |

[llms.txt](llms.txt) gives coding agents the entry points, lifecycle rules, and a runnable example.
