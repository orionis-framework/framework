# Application failure handling

Framework execution boundaries observe failures after runtime startup. Use `capture()` for an original exception and `capture_result()` for a value the execution owner classifies as a failure. HTTP and CLI owners can ask the scoped `Catch` service to present an exception.

## Where to start

| Goal | Guide |
| --- | --- |
| Capture a failure, interpret its receipt, or schedule observation | [Handling exceptions](handling-exceptions.md) |
| Register a handler, preserve or customize default effects, or migrate legacy hooks | [Error policies](policies-and-reference.md) |
| Look up an import, signature, default, or entity | [API reference](api-reference.md) |

## Components and prerequisites

- `FailureRuntime` coordinates delivery, operation-local deduplication, reporting safeguards, and supervised tasks.
- `IBaseExceptionHandler` defines `handleFailure()` and `handleResult()`. `BaseExceptionHandler` supplies default exception effects, including logging and HTTP or CLI presentation.
- `FailureContext` holds immutable diagnostic data. `FailureHandling` owns deferred effects for one incident. `FailureReceipt` carries their status.
- `CatchProvider` registers the `ICatch` singleton and pins the facade. `Catch.exception()` uses the active container scope's `kernel` entry. Capture alone requires an active runtime and works without a request scope.

Orionis requires Python 3.14 or later. The module uses the application's HTTP, console, logging, and container services. For headless code, use `await app.boot()` and `await app.aclose()` around the owned execution lifecycle.

See [Foundation startup](../../../foundation/docs/en/README.md), [HTTP](../../../http/docs/en/README.md), and [logging](../../../logging/docs/en/README.md).

[Module index](../README.md) · [Español](../es/README.md) · [llms.txt](../llms.txt)
