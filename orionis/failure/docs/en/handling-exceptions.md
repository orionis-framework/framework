# Observe and handle application failures

Failure observation delivers the original exception or declared failed result to application policy. The handler selects deferred logging and presentation. The execution boundary still owns the response, exit code, retry, or propagation.

## Start observation

Register the handler class with `app.withExceptionHandler(Handler)` during bootstrap, before `app.create()` or `app.boot()`. A subclass of `BaseExceptionHandler` inherits both hooks. An implementation of `IBaseExceptionHandler` supplies both `handleFailure(exception, context)` and `handleResult(value, context)`. The application prepares one shared handler outside active scopes, so its constructor dependencies must be available there and any per-incident state belongs in local variables or the returned plan.

HTTP and CLI enable observation after successful startup. HTTP without a lifespan uses lazy kernel startup. Headless code acquires its own runtime ownership with `await app.boot()` and releases it with `await app.aclose()`. `create()` configures the application. Observation starts at the runtime boundary, and ordinary Python code outside that boundary needs an explicit owner. [Application lifecycle](../../../foundation/application.py)

## Observe an exception or a failed result

Use a regular `with operation(app, ...):` block around the whole logical operation, including stream consumption when applicable. It supplies execution metadata and incident deduplication. Catch an exception where the owner can preserve propagation or deliberately recover, then call `await capture(error, ...)` with the original instance. To propagate after observation inside an `except` block, use a bare `raise`. If a result itself represents failure, call `await capture_result(value, ...)` before returning the original value or applying recovery. This calls `handleResult()` with the supplied value and creates no synthetic exception or traceback.

The example accepts a fresh application, registers the default handler, and exercises two separate outcomes. The expected validation error reaches `handleFailure()` and skips default error logging. The exit code reaches `handleResult()`. In an application's own bootstrap, register its chosen handler there and keep startup and shutdown with the execution owner.

```python
from orionis.failure.base import BaseExceptionHandler
from orionis.failure.runtime import capture, capture_result, operation
from orionis.foundation.contracts.application import IApplication


async def check_failure_reporting(app: IApplication) -> None:
    app.withExceptionHandler(BaseExceptionHandler)
    await app.boot()
    try:
        with operation(app, flow="worker", operation="parse-row", isolated=True):
            try:
                int("not a number")
            except ValueError as error:
                receipt = await capture(
                    error,
                    phase="validation",
                    expected=True,
                    metadata={"row": 1},
                )
                assert receipt is not None and receipt.delivered
                assert not receipt.reported

        with operation(app, flow="worker", operation="check-exit", isolated=True):
            receipt = await capture_result(2)
            assert receipt is not None and receipt.delivered
    finally:
        await app.aclose()
```

An injected `ICatch` can also observe an exception using `await catch.capture(error, context=FailureContext(...))` without a scope. `capture()` and that method may return `None` when observation is inactive or the exception is a control signal. A receipt identifies the incident and distinguishes delivery to the handler, completed logging, duplicate observation, and degradation. A failed result has its own receipt when an active runtime delivers it. See the [API reference](api-reference.md).

A live operation deduplicates repeated observation of the same exception object. Compatible nested operations can share that incident. When an exception escapes a nested operation back to its parent, the runtime can transfer the existing receipt and plan. Use `isolated=True` for a separate attempt. Carry an existing correlation identifier for related incidents where available. Include only safe scalar metadata such as an operation name or numeric job identifier. Keep live requests, scopes, transports, and credential-bearing values with their owner. [Context and redaction policy](policies-and-reference.md)

## Schedule observation from a callback

Use `capture_nowait()` when the caller is synchronous and cannot await `capture()`. Pass `app=` or `runtime=` when the callback lacks the originating operation context. The owning loop returns an asyncio task or future. A native worker thread receives a `concurrent.futures.Future`, which async code can await using `asyncio.wrap_future()`. The function can return `None` when reporting is inactive, the exception is a control signal, or scheduling fails. Keep the owner active until the report has settled.

This check runs on the owning loop of an already booted headless app.

```python
import asyncio

from orionis.failure.runtime import capture_nowait, operation
from orionis.foundation.contracts.application import IApplication


async def check_callback_reporting(app: IApplication) -> None:
    with operation(app, flow="worker", operation="callback", isolated=True):
        pending = capture_nowait(ValueError("Invalid input"), expected=True)
        assert isinstance(pending, asyncio.Future)
        receipt = await pending
        assert receipt is not None and receipt.delivered
```

The runtime tracks admitted callbacks through cleanup. Its `drain()` waits for pending report work. Within a live operation, use Orionis `Loop.createTask()` for a task the runtime should supervise, and await the task to consume its original result or failure. A direct `asyncio.create_task()` has the ownership and exception-handling policy supplied by its caller. When the final headless owner closes, the application cancels and drains supervised tasks, then closes logging. An active HTTP or CLI owner can keep those shared resources alive. Cleanup observation may continue with `reporting_allowed=False`; custom logging callbacks must respect that flag. [Task supervision](../../../aio/docs/en/async-execution.md)

## Present an HTTP response or CLI exception

Use the `Catch` facade from `orionis.support.facades` in the booted container. Use `orionis.failure.Catch` to construct the service explicitly. `Catch.exception()` raises `RuntimeError` unless the application has an active scope containing `kernel`. An HTTP kernel requests presentation with `flow="http"` and the live request or adapter. A console kernel requests `flow="cli"`. Other kernel values produce no presentation.

The facade can reuse an incident plan selected by earlier capture in the same operation, including an in-flight callback report. If it observes an incident first, it obtains the plan and completes logging before asking for presentation. The explicitly constructed service can also handle an exception through its standalone coordinator with scope and kernel set, while ordinary automatic observation still requires an active runtime. [Catch implementation](../../catch.py)

Call this helper from a booted HTTP boundary that owns the response. Its caller handles any fallback and sends the resulting response.

```python
from orionis.http.adapters.request.contracts.transport import TransportAdapter
from orionis.http.request import Request
from orionis.http.responses import Response
from orionis.support.facades import Catch


async def present_http_failure(
    exception: BaseException,
    request: Request | TransportAdapter,
) -> Response | None:
    return await Catch.exception(exception, request)
```

The primary failure remains available if application policy or logging fails. The coordinator may select built-in fallback policy and writes bounded diagnostics to stderr when reporting fails, using the incident identifier and exception types. If presentation itself fails or exceeds its timeout, `Catch.exception()` raises the original exception. A genuine caller cancellation or process-control signal from the reporting path still propagates.

`CancelledError`, `KeyboardInterrupt`, `SystemExit`, and `GeneratorExit` passed as the original exception bypass normal failure reporting. Exception groups reach the hook intact. Keep handling of cancellation and process control at their execution boundary. [Reporting and presentation policy](policies-and-reference.md)

[Module index](README.md) · [Español](../es/handling-exceptions.md)
