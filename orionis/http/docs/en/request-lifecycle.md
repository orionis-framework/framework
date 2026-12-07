# Request lifecycle and controllers

An Orionis application selects its server adapter for ASGI or RSGI and dispatches HTTP through one kernel per worker event loop. WebSocket connections take their own branch with a separate capacity limit and connection scope. HTTP handlers use the same `Request` and `Response` APIs on both transports.

## From admission to cleanup

1. The kernel reads transport metadata. For a path with an `IHttpEndpointPolicy`, `before(adapter)` can return a response ahead of admission. A worker at `http.body_limits.max_concurrent_requests` returns HTTP `503` with `Retry-After: 1` before opening a request scope. The stock setting is 128, configured with `HTTP_MAX_CONCURRENT_REQUESTS`.
2. The container scope opens for admitted requests. Inside it the kernel normalizes trusted proxy metadata, checks maintenance mode and runs baseline header and Host checks. It then handles allowed CORS preflights or packaged assets, checks declared body size and framing, and applies the optional per-IP limit. Each policy can return early as described in [middleware and security](middleware-and-security.md).
3. The kernel resolves the HTTP method and path against the compiled routes. For a matched route it builds `Request` with converted path parameters, binds it in the scope and runs the web, API or public pipeline. Reading the body happens on demand. Ordinary `OPTIONS` is answered during introspection without invoking an action.
4. As middleware unwinds, web sessions are persisted when applicable. The kernel adapts the response through the endpoint policy when present, applies CORS response headers and sends it using the active transport. The scope and admission slot cover delivery and cleanup, including streaming and cancellation. The kernel closes the request and its input resources before exiting the scope, then releases the slot.

`http.monitor_disconnects` enables active HTTP disconnect monitoring from application dispatch. The stock `HTTP_MONITOR_DISCONNECTS` setting is false, and a path-specific endpoint policy can request monitoring. An ASGI body read interrupted before the final frame raises `ConnectionError` without publishing a partial body.

## A read controller

```python
from orionis.http import Response, response
from orionis.http.base.controller import BaseController


class CatalogController(BaseController):
    async def show(self, product_id: int) -> Response:
        return response.json({"id": product_id, "currency": "USD"})
```

Place the class in an importable application module. In the configured API route file, import it alongside `Route` from `orionis.support.facades` and register `Route.get("/products/{product_id:int}", [CatalogController, "show"])`. Orionis passes `product_id` to the handler as a converted keyword argument. Add a typed `request: Request` parameter when the controller also needs the current request.

`BaseController` serves as a marker. Orionis builds the controller through the container and prepares handler dispatch plans at boot. A function or a class implementing `__call__` can also serve as a route action. If you declare a builder without an action, set it with `.action(CatalogController, "show")` before route compilation.

The route action can return an explicit `Response`, a dictionary for JSON or a supported `msgspec.Struct`. Output contracts can validate structured results. A global fallback handler must return a `Response` explicitly. See [responses](responses.md) for factories and return types.

## Web, API and public profiles

`Application.withRouting(web=..., api=...)` assigns each file its registration profile. A web route runs session restoration, CSRF and session identity in order. An API route resolves token identity. Both profiles permit guests until your application requires authentication. A route marked `.public()` skips those session, CSRF and identity layers. It still runs registered application, group and route middleware and the applicable global kernel policies.

Use `async def` for I/O and await the underlying APIs. Both transports support synchronous actions. Delegate lengthy synchronous I/O or CPU work to a service suited to that work. Keep request state, session and identity inside the request scope. Middleware instances can be shared across requests, so keep per-request data in local variables or `request.state`.

## Failure and cancellation

Web validation errors are translated inside the session layer so a redirect can persist its flash data. The kernel returns a structured HTTP `422` for API validation failures. Endpoint policies may provide their own failure response. Other framework responses are covered in [default responses](default-responses.md).

A streaming failure after headers are sent cannot replace the delivered HTTP status. Perform preparation that may fail before returning the stream. If cleanup raises an ordinary exception while a failure already escapes the current request or connection, the kernel preserves the primary failure and records the cleanup error. With no primary failure, the cleanup error propagates.

## Related documentation and source

Continue with [routing](routing.md), [middleware and security](middleware-and-security.md), [requests and validation](requests-and-validation.md), [WebSockets](websockets.md) and the [HTTP API reference](api-reference.md).

See the [HTTP kernel](../../kernel.py), [application bootstrap](../../../foundation/application.py), [endpoint policy contract](../../contracts/endpoint_policy.py) and [failure handling](../../../failure/docs/en/README.md). Coverage includes [ASGI and RSGI dispatch](../../../../tests/http/test_kernel.py), [request resources](../../../../tests/http/test_execution_resources.py) and [handler planning](../../../../tests/http/test_handler_plan_warmup.py).
