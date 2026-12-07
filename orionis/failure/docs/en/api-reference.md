# Failure handling API reference

[Module index](README.md) · [Español](../es/api-reference.md)

## Imports

| Interface | Module |
| --- | --- |
| `Catch` service | [`orionis.failure`](../../__init__.py) |
| `Catch` facade | [`orionis.support.facades`](../../../support/facades/__init__.py) |
| `ICatch` | [`orionis.failure.contracts`](../../contracts/__init__.py) |
| `IBaseExceptionHandler` | [`orionis.failure.contracts.handler`](../../contracts/handler.py) |
| `BaseExceptionHandler` | [`orionis.failure.base`](../../base/__init__.py) |
| `FailureContext`, `FailureHandling`, `FailureReceipt`, `Throwable` | [`orionis.failure.entities`](../../entities/__init__.py) |
| `KernelContext` | [`orionis.failure.enums`](../../enums/__init__.py) |
| `capture`, `capture_result`, `capture_nowait`, `operation`, `get_runtime` | [`orionis.failure.runtime`](../../runtime.py) |
| `CatchProvider` | [`orionis.failure.provider`](../../provider.py) |

## Application handler

These are the asynchronous hooks required by `IBaseExceptionHandler`.

```text
async handleFailure(exception: BaseException, context: FailureContext) -> FailureHandling | None
async handleResult(value: object, context: FailureContext) -> FailureHandling | None
```

Register a module-level class with `app.withExceptionHandler(HandlerClass)` before application creation. `BaseExceptionHandler` supplies both hooks. Its `handleFailure()` returns a `FailureHandling` plan, and its `handleResult()` returns `None`. An override may return `None` to select no effects.

```text
BaseExceptionHandler(default_responses: DefaultResponses, application: IApplication)
toThrowable(exception: BaseException) -> Throwable
isExceptionIgnored(exception: BaseException) -> bool
```

`dont_catch` is an empty `frozenset` by default. `isExceptionIgnored()` matches the exact exception class and raises `TypeError` for a non-exception. `toThrowable()` preserves the native traceback and uses `str(exception)` for the message.

These deprecated direct methods emit `DeprecationWarning`. The runtime invokes the two current hooks. See [Error policies](policies-and-reference.md).

```text
async report(exception: BaseException, log: ILogger) -> Throwable | None
async handleCLI(exception: BaseException, console: Console) -> None
async handleHTTP(exception: BaseException, request: Request | TransportAdapter) -> Response | None
```

## Catch service and facade

```text
Catch(app: IApplication)
async capture(exception: BaseException, *, context: FailureContext) -> FailureReceipt | None
async exception(exception: BaseException, request: Request | TransportAdapter | None = None) -> Response | None
```

The service implements `ICatch`. The facade resolves that singleton through `await Catch.resolve()` and exposes both asynchronous methods. `capture()` requires an active runtime and performs observation without presentation. `exception()` needs a scope with a `kernel` entry and selects presentation for `KernelContext.HTTP` or `KernelContext.CONSOLE`. For HTTP, pass the request or transport adapter. A missing scope or kernel raises `RuntimeError`. Explicit service use can present through a standalone coordinator. If deferred presentation fails, the original exception is raised. See [Catch](../../catch.py) and the [facade stub](../../../support/facades/catch.pyi).

## Runtime entry points

```text
async capture(
    exception: BaseException,
    *,
    app: object | None = None,
    runtime: FailureRuntime | None = None,
    flow: str = "runtime",
    phase: str = "execution",
    operation: str | None = None,
    correlation_id: str | None = None,
    parent_event_id: str | None = None,
    expected: bool = False,
    metadata: Mapping[str, object] | None = None,
) -> FailureReceipt | None

async capture_result(
    value: object,
    *,
    app: object | None = None,
    runtime: FailureRuntime | None = None,
    flow: str = "runtime",
    phase: str = "result",
    operation: str | None = None,
    correlation_id: str | None = None,
    expected: bool = True,
    metadata: Mapping[str, object] | None = None,
) -> FailureReceipt | None

capture_nowait(
    exception: BaseException,
    *,
    app: object | None = None,
    runtime: FailureRuntime | None = None,
    flow: str = "runtime",
    phase: str = "execution",
    operation: str | None = None,
    correlation_id: str | None = None,
    expected: bool = False,
    metadata: Mapping[str, object] | None = None,
) -> asyncio.Future | ThreadFuture | None
```

- `capture()` observes an exception and returns a receipt. Pass `parent_event_id` to associate an earlier incident across task boundaries.
- `capture_result()` observes a result classified as a failure by its owner. Each call gets a receipt and leaves the original value with the caller.
- `capture_nowait()` returns an asyncio task or future on the serving loop or a `concurrent.futures.Future` (shown as `ThreadFuture`) across threads. `None` also covers unavailable scheduling or excluded signals.

`capture()` and `capture_nowait()` exclude top-level `CancelledError`, `KeyboardInterrupt`, `SystemExit`, and `GeneratorExit`. Exception groups are passed intact. Capturing requires an active runtime. Genuine caller cancellation and process-control signals from policy or effects can propagate. See [Handling exceptions](handling-exceptions.md).

```text
operation(
    app: object | None = None,
    *,
    runtime: FailureRuntime | None = None,
    flow: str = "runtime",
    operation: str | None = None,
    correlation_id: str | None = None,
    isolated: bool = False,
)
get_runtime(app: object | None = None) -> FailureRuntime | None
```

`operation()` returns a synchronous context manager for failure metadata and deduplication. The owner still catches or propagates its own failures. The helpers inherit the matching live operation's flow, name, and correlation when their corresponding defaults are used. `isolated=True` owns a separate ledger. `get_runtime()` finds an active runtime for the supplied application or current operation. Foundation owns runtime activation, shutdown, and draining in normal applications.

The runtime's default cooperative timeout is 5.0 seconds per protected action, including hook selection, logging, or presentation. Framework adapters can use `current_operation()` and `handoff()` to transfer an observed incident to a compatible live owner. Application code usually uses the capture helpers and leaves runtime ownership to Foundation.

## Incident entities

### FailureContext

Frozen keyword-only context. The defaults are `flow="runtime"`, `phase="execution"`, `expected=False`, and `reporting_allowed=True`. `operation`, `correlation_id`, `event_id`, and `parent_event_id` default to `None`. `metadata` defaults to an empty mapping and becomes read-only.

Metadata retains up to 32 entries with string keys. Keys and string values are limited to 128 and 1,024 characters respectively. Supported ordinary values are strings, integers, floats, booleans, and `None`. Values under keys containing `password`, `secret`, `token`, `authorization`, or `cookie` are replaced with `[REDACTED]` by a case-insensitive check. Supply safe identifiers and keep live request or scope objects with the execution owner. [Context implementation](../../entities/context.py)

### FailureHandling

Mutable keyword-only plan. `logging` and `presentation` default to `None`, and `reported` and `degraded` default to `False`. Logging takes no arguments. Presentation receives the keyword arguments `flow` and `request`. Both callbacks are asynchronous.

```text
async complete() -> None
async present(*, flow: str, request: object | None = None) -> object
```

Each method runs its effect at most once and caches the result or failure. Recursive calls to the same effect in its owning task raise `RuntimeError`. Return the plan to the runtime for protected completion and let the protocol owner request presentation. [Plan implementation](../../entities/handling.py)

### FailureReceipt and Throwable

`FailureReceipt` is frozen and keyword-only. It requires `event_id`. Its flags default to `False`.

| Flag | Meaning |
| --- | --- |
| `delivered` | The configured hook returned successfully, including a valid `None`. |
| `reported` | The selected logging effect completed, possibly through a fallback. |
| `duplicate` | The exception reused an incident in the same operation. A duplicate can reflect delivery still in progress. |
| `degraded` | Reporting used fallback or effects could not complete normally. |

`Throwable` is a frozen, keyword-only record with `classtype`, `message`, `args`, and `traceback=None`. The base handler stringifies each argument and retains the original traceback. [Throwable implementation](../../entities/throwable.py)
