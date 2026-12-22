# Routes, parameters and groups

The [HTTP reference](openapi.md) is disabled by default. Enable it with `docs="/docs"` or a custom static path in `withRouting()`. Use `.document()` to complete an operation's contract or set its visibility. Contract visibility is independent of `.public()`.

Declare routes in the files registered by `Application.withRouting(web=..., api=..., inertia=..., websocket=...)`. Each argument accepts one path or a list of paths relative to the application root. The router provider binds the application router and pins the `Route` facade at boot. When compiling routes, the loader imports web files first, followed by API files, optional Inertia files and finally WebSocket files. Inertia actions use the web middleware profile, as do connection routes from WebSocket files.

## A small API

Put this example in the configured API route file.

```python
from orionis.http import Response, response
from orionis.support.facades import Route


async def show_product(product_id: int) -> Response:
    return response.json({"id": product_id})


async def create_product() -> Response:
    return response.json({"created": True}, status_code=201)


Route.group(
    prefix="/catalog",
    routes=[
        Route.get("/products/{product_id:int}", show_product).name("products.show"),
        Route.post("/products", create_product).name("products.create"),
    ],
)
```

A GET to `/catalog/products/42` returns `{"id":42}` with an integer ID. A POST to `/catalog/products` returns HTTP `201`. A group takes already registered `FluentRoute` objects and can contain other `RouteGroup` objects. The outer group prepends its prefix and middleware to all descendants. A group requires at least one member.

`middleware`, `without_middleware` and `public` are group options. An explicit route-level `.public()` or `.public(enabled=False)` has priority over inherited settings. For nested groups, the descendant group keeps its explicit public setting. At compilation, middleware is ordered application, outer group to inner group, then route. Exclusions apply to the whole stack, and repeated classes run once.

## Path parameters

| Syntax | Value |
|---|---|
| `{name}` or `{name:str}` | Nonempty text within one path segment. |
| `{name:slug}` | Lowercase ASCII letters, digits and hyphens. |
| `{name:int}` | An `int` from a sequence of digits. |
| `{name:uuid}` | A `uuid.UUID` from a hyphenated UUID. |

Orionis passes converted path parameters to the action as keyword arguments. Accept each parameter by its declared name or capture them with `**kwargs`. In middleware or when working with `Request`, use `request.routeParam("name")` for one converted value and `request.routeParams()` for all of them. Route patterns and conversions determine whether the URL matches. Validate payloads separately with [requests and validation](requests-and-validation.md).

## Registration helpers

- `get`, `post`, `put`, `patch` and `delete` register HTTP actions. `query` registers the HTTP `QUERY` method for a body-bearing read. URL query parameters are read from `Request`.
- `view(path, template)` registers a GET route that renders a template. `auth()` registers built-in web authentication routes and accepts optional login, registration and password recovery controllers. Call it once from a web route file.
- `websocket` and `hub` register connection routes in a separate dispatch table. See [WebSockets and Hubs](websockets.md).
- An action can be a function, an invokable class or `[Controller, "method"]`. A deferred controller action must be set with `.action(Controller, "method")` before compilation. The builder also exposes `.name(...)`, `.prefix(...)`, `.middleware(...)`, `.withOutMiddleware(...)` and `.public()`. A name is compiled route metadata.

Extend the API file above to require a token for another route.

```python
from orionis.auth.middleware import AuthenticateTokenMiddleware

Route.get("/private/products/{product_id:int}", show_product).middleware(
    AuthenticateTokenMiddleware
)
```

## Dispatch, fallback and caching

The compiler rejects duplicate static routes for a method, conflicting names and dynamic patterns with the same structure for a method. Static paths use direct lookup. Dynamic patterns are ordered by specificity. The default GET registrations for `/favicon.ico`, `/robots.txt` and `/sitemap.xml` are replaceable at the same paths. An application GET at `app.routeDocs` or `/openapi.json` disables both built-in documentation routes.

GET supplies HEAD automatically. Ordinary OPTIONS returns HTTP `200` and lists available methods in `Allow`, including HEAD for GET and OPTIONS for a recognized path. Introspection requires path converters to succeed. When QUERY is available, the response includes `Accept-Query: application/json, application/x-www-form-urlencoded`. For an unmatched path, `Allow` is empty or lists `GET, HEAD, OPTIONS` if a fallback exists. CORS preflight follows the separate policy described in [middleware and security](middleware-and-security.md).

A method mismatch goes through HTTP `405` handling and the kernel attaches `Allow` to a resulting `405` response. Register one fallback for unmatched requests with `Route.fallback(handler)`. The handler must return `Response` and choose its status, such as `404`.

Compiled applications can restore routes directly from a versioned cache. Keep handlers and middleware importable by name from stable modules so their cached references can be resolved. On a cache miss or version mismatch, the loader imports the configured route files and compiles their declarations.

## Related documentation and source

See the [HTTP API reference](api-reference.md), [request lifecycle](request-lifecycle.md) and [authentication guide](../../../auth/docs/en/README.md).

Implementation is in the [router provider](../../routes/provider.py), [route loader](../../routes/loader.py), [builder](../../routes/fluent.py), [compiler](../../routes/route_compiler.py), [resolver](../../routes/route_resolver.py) and [cache](../../routes/route_cache.py). Tests cover [nested routes](../../../../tests/http/routes/test_nested_routing.py), [route resolution](../../../../tests/http/routes/test_routing_runtime.py) and [compiler conflicts](../../../../tests/http/routes/test_route_compiler.py).

## Inertia v3

Declare a separate page file with `app.withRouting(inertia="routes/pages.py")`. Keep existing registrations in that call. Each page file must be inside the application, appear only once and register at least one route. Configure pages in `config/inertia.py` or supply defaults with `app.withConfigInertia(...)` before `create()`. Fields in the file take precedence. See [page actions and browser sessions](../../../inertia/docs/en/README.md).
