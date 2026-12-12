# Failure handling policies

An application handler receives the original exception or a result that the execution owner has declared a failure. The handler selects deferred effects. The runtime completes logging, and the execution owner decides whether to request presentation. See the [API reference](api-reference.md) for interfaces and [capture and presentation](handling-exceptions.md) for the execution lifecycle.

## Register an application handler

Define an importable subclass of `BaseExceptionHandler` and call `app.withExceptionHandler(YourHandler)` in bootstrap before `app.create()`. The application records the class's module and name. The framework default is `BaseExceptionHandler`. A compiled bootstrap reuses its saved handler selection until the snapshot is invalidated. [Example application handler](../../../../app/exceptions/handler.py) · [Bootstrap caching](../../../foundation/docs/en/paths-and-caching.md)

The application builds the configured handler through the container and caches a shared instance. Its construction runs outside request and operation scopes. Keep request-specific or incident-specific state inside the hook and its callbacks. For a direct implementation of `IBaseExceptionHandler`, implement both async hooks:

- `handleFailure(exception, context)` receives the original exception. Return a `FailureHandling` plan, or return `None` to deliver the event without effects.
- `handleResult(value, context)` receives an explicitly declared failed result. The base implementation returns `None`. A custom plan can log the result and the owner still decides what to do with the result. The runtime does not request presentation for result capture.

## Select or suppress the default effects

| Condition | Logging selected by the base handler | Presentation selected by the base handler |
| --- | --- | --- |
| The exact exception class is in `dont_catch` | None | None |
| The exception is expected or reporting is disallowed | None | Available |
| Other exceptions | One ERROR record with the original exception and traceback | Available |

`dont_catch` defaults to an empty class-level `frozenset`. Adding a class excludes that exact type from the base effects. Subclasses must be listed separately to exclude them. The runtime still delivers the incident to the hook. Use `context.expected` when the execution owner expects the failure and presentation should remain available. Custom policies decide how to handle expected failures. The runtime gates deferred logging when reporting is disabled and marks delivery as degraded, with a stderr diagnostic for unexpected failures. [Base handler](../../base/handler.py) · [Runtime](../../runtime.py)

To preserve existing behavior in an override, start from the inherited plan and return it with any replacements. Leave the callbacks deferred and avoid capturing the same event inside its hook or callbacks. A custom HTTP presenter on a path delegated to the handler should return a framework response when the execution owner needs one.

## Understand default presentation

For HTTP, the base presenter needs the live request or a transport adapter. It walks the exception type's MRO and selects the first mapped status.

| Exception | Status |
| --- | --- |
| `AuthenticationException` | 401 |
| `JwtAuthenticationException` | 401 with a Bearer invalid_token challenge |
| `JwtRequestException`, `JwtRefreshException` | 400 |
| `JwtStorageException` | 503 |
| `AuthorizationException` | 403 |
| `RouteNotFound` | 404 |
| `MethodNotAllowed` | 405 |
| `PayloadTooLargeException` | 413 |
| `UnsupportedMediaTypeException` | 415 |
| `CSRFTokenMismatchException` | 419 |

Mapped responses use the framework's public error messages. With the `token` auth guard, an authentication response includes `WWW-Authenticate: Bearer`. Unmapped exceptions return a sanitized 500 with `Internal Server Error` when `app.debug` is false. These paths use `request.wantsJson()` for JSON or HTML selection. With `app.debug` true, unmapped exceptions render diagnostic HTML with the request path, method, and exception details. Choose debug mode only where those details may be disclosed. [Default responses](../../../http/default/responses.py)

The HTTP kernel observes ordinary exceptions before choosing a response. Endpoint policies and built-in paths for payload limits, validation, or a configured route fallback can supply their own response. The other paths delegate to `Catch.exception()`. For CLI, native presentation calls `Console.exception()` and returns `None`. Other execution flows can report through their own boundaries. [HTTP kernel](../../../http/kernel.py) · [Console reactor](../../../console/core/reactor.py)

## Customize one response while preserving the plan

This handler ignores the exact `PreviewAborted` class and chooses a fixed JSON 503 for `ServiceBusy` when HTTP presentation has a live request. It leaves the inherited logging callback and other presentation paths intact. Use the class in your existing bootstrap registration.

```python
from typing import ClassVar

from orionis.failure.base import BaseExceptionHandler
from orionis.failure.entities import FailureContext, FailureHandling
from orionis.http.responses import JSONResponse


class PreviewAborted(Exception):
    pass


class ServiceBusy(Exception):
    pass


class ExceptionHandler(BaseExceptionHandler):
    dont_catch: ClassVar[frozenset[type[BaseException]]] = frozenset({PreviewAborted})

    async def handleFailure(
        self,
        exception: BaseException,
        context: FailureContext,
    ) -> FailureHandling:
        plan = await super().handleFailure(exception, context)
        fallback = plan.presentation
        if not isinstance(exception, ServiceBusy) or fallback is None:
            return plan

        async def present(*, flow: str, request: object | None = None) -> object:
            if flow == "http" and request is not None:
                return JSONResponse(
                    content={"message": "Service temporarily unavailable"},
                    status_code=503,
                )
            return await fallback(flow=flow, request=request)

        plan.presentation = present
        return plan
```

## Interpret context and callback results

- `FailureContext` is immutable. Its flow, phase, operation, and incident identifiers describe the execution without retaining a request. Metadata keeps up to 32 entries with string keys and scalar values, truncates keys and string values, and replaces values under credential-like keys such as `token` or `authorization` with `[REDACTED]`. Put safe diagnostic values in metadata. The default logger uses the original exception, and metadata filtering does not sanitize its message or traceback.
- `FailureHandling` is mutable and belongs to one incident. `complete()` and `present()` coordinate concurrent consumers, each running its callback at most once. Failed callbacks retain their error and first callback traceback. Calling the same action recursively from its own task raises `RuntimeError`.
- `FailureReceipt.delivered` reflects successful delivery to the configured hook. `reported` indicates successful logging and `degraded` indicates that an effect required fallback or could not complete normally. Expected, ignored, and observation-only events can be delivered with no ERROR record.

The runtime uses a cooperative timeout for handler selection, logging and runtime-managed presentation. A failed or invalid exception hook can fall back to the base policy. A logging failure can still leave the plan available for presentation. A failed presenter is diagnosed once and the original failure propagates, preserving its cause. Genuine caller cancellation and process-control signals propagate from the reporting path. The stderr fallback omits exception messages and tracebacks. [Context](../../entities/context.py) · [Handling plan](../../entities/handling.py) · [Runtime](../../runtime.py)

## Migrate a legacy handler

`BaseExceptionHandler.report()`, `handleHTTP()`, and `handleCLI()` remain available for direct calls and emit `DeprecationWarning`. Runtime and facade dispatch select the current hooks. Move exception policy into `handleFailure()`, return the inherited plan when native effects should remain, and put explicitly failed-result policy in `handleResult()`. [Handler contract](../../contracts/handler.py) · [Base handler](../../base/handler.py)

[Return to the module index](README.md) · [Español](../es/policies-and-reference.md)
