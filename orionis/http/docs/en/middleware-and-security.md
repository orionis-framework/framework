# Middleware and security policies

Register middleware classes at bootstrap with `app.withMiddleware(MyMiddleware)`, on a group with `middleware=MyMiddleware`, or on an individual route with `.middleware(MyMiddleware)`. For a matched HTTP route, the kernel runs the web or API context layers before the application, group and route middleware stack. A `.public()` route bypasses the context layers and keeps the registered stack and the applicable global kernel policies.

## Add a request ID

```python
from collections.abc import Awaitable, Callable
from uuid import uuid4

from orionis.http import BaseMiddleware, Request, Response


class RequestIdMiddleware(BaseMiddleware):
    async def handle(
        self,
        request: Request,
        call_next: Callable[[], Awaitable[Response]],
    ) -> Response:
        request_id = uuid4().hex
        request.state.request_id = request_id
        result = await call_next()
        result.setHeader("X-Request-ID", request_id)
        return result
```

Register `RequestIdMiddleware` on the routes that need the header or with `withMiddleware` for your HTTP route stack. The kernel can reuse middleware instances, so the identifier belongs in `request.state`. Return your own `Response` to end a request early, or await `call_next()` once to continue. A second invocation raises `RuntimeError`. Use `try/finally` around resources that need cleanup during cancellation.

Use group `without_middleware` or route `.withOutMiddleware(...)` to remove a registered middleware class from that route's compiled stack. Kernel policies and built-in web and API context layers are managed separately.

## Global kernel policies

The kernel runs the following checks inside the admitted request scope, before creating the route's `Request`. A response from an earlier check ends route processing.

| Order | Policy | Behavior |
|---|---|---|
| 1 | Trusted proxies | Establishes client IP and scheme. |
| 2 | Maintenance | May return a maintenance response. The health path and packaged framework assets skip the maintenance check. |
| 3 | Baseline header and Host checks | Returns HTTP `400` for invalid header format, duplicate Host or a Host rejected by an active allowlist. |
| 4 | CORS and packaged assets | An allowed preflight returns `204`. Packaged assets support GET and HEAD, and other methods on asset paths return `405` before preflight handling. |
| 5 | Declared body framing and size | Invalid `Content-Length` framing returns `400`. A declared body over the configured limit returns `413`. Body readers enforce limits as data arrives. |
| 6 | Per-IP rate limit | Optionally applies a sliding-window quota using the resolved client address. |

Admission and endpoint policies also affect early responses. See the [request lifecycle](request-lifecycle.md) for the full order, and [requests and validation](requests-and-validation.md) for body limits.

## Trusted proxy and Host configuration

Use `http.proxies.trusted_proxies` or `TRUSTED_PROXIES` to set the IP addresses or CIDR ranges of your reverse proxies. The stock list is `["127.0.0.1"]`. Forwarding headers are considered only for a trusted immediate peer. Orionis resolves the client from `X-Forwarded-For` and accepts `http` or `https` in `X-Forwarded-Proto`. Configure your reverse proxy to control those headers. An empty trust list disables forwarding normalization. Exact proxy peers are indexed at initialization. Network ranges and forwarded hops are checked as requests arrive.

Use `http.security.allowed_hosts` or `ALLOWED_HOSTS` to allow exact hostnames and optional leading-wildcard subdomains such as `*.example.com`. An active allowlist checks the entire Host field before comparing the hostname without regard to case or port. Use brackets for IPv6 literals in the header and omit them in the allowlist. Malformed authorities and ports outside the range 0–65535 return HTTP `400`. The default list starts empty and configuration adds the hostname from `APP_URL` when it identifies a nonlocal host. An effective empty list or `"*"` permits any hostname while retaining the other baseline header checks.

## CORS

Configure origins with `http.cors.allow_origins` or `CORS_ALLOW_ORIGINS`. The stock HTTP policy permits all origins without credentials. For credentialed requests, set `CORS_ALLOW_CREDENTIALS` and restrict origins to the scheme, host and port of your frontends. Boot rejects combining credentials and the wildcard origin. `CORS_ALLOW_ORIGIN_REGEX` adds a full-match origin pattern. Set `CORS_ALLOW_METHODS`, `CORS_ALLOW_HEADERS`, `CORS_EXPOSE_HEADERS` and `CORS_MAX_AGE` as needed. The stock preflight cache age is 600 seconds. A wildcard in allowed methods expands to the supported verbs, including QUERY.

The same bootstrap variable `CORS_ALLOW_ORIGINS` supplies [WebSocket](websockets.md) and [MCP](../../../mcp/docs/en/transports-and-configuration.md) defaults, which are interpreted by their respective transports. MCP requires explicit HTTP or HTTPS origins.

An allowed CORS preflight is an OPTIONS request with `Origin` and `Access-Control-Request-Method`. It receives HTTP `204` with the configured permission headers. A disallowed origin continues through normal HTTP handling without CORS permission headers. CORS governs browser access to responses. Require authentication and authorization on protected routes.

## Session and CSRF

The web context restores the session, applies CSRF, then resolves session identity. Require authentication middleware explicitly for protected routes. See the [authentication guide](../../../auth/docs/en/README.md) for session middleware.

`CSRF_ENABLED` is true by default. GET, HEAD, OPTIONS and TRACE are safe for this check. Other methods look for the session token first in `X-CSRF-Token` or `X-XSRF-Token`, then in `_csrf` or `csrf_token` for URL-encoded and multipart forms. Form media types are case-insensitive. A form name inside a parameter of another media type does not trigger body parsing. JSON clients use a header. Use `request.csrfToken()` or `request.csrf_token` when rendering a form. The stock failure handler maps an absent or invalid token to HTTP `419`. `CSRF_TOKEN_LENGTH` sets the number of random bytes before URL-safe encoding and defaults to 32. `CSRF_SESSION_KEY` controls where the token is stored in the session. Keep the session and CSRF layers enabled for endpoints that accept browser session credentials.

`CSRF_XSRF_COOKIE` is off by default. If enabled, the default cookie is `XSRF-TOKEN`, readable by JavaScript so it can send `X-XSRF-Token`. The cookie uses `Secure` on HTTPS or when `CSRF_COOKIE_SECURE` is enabled. Set `CSRF_COOKIE_NAME`, `CSRF_COOKIE_PATH`, `CSRF_COOKIE_DOMAIN` and `CSRF_COOKIE_SAME_SITE` to customize this cookie. The web session has its own cookie.

## API authentication

Non-public HTTP API routes default to personal access tokens (`auth.api_guard="token"`). After enabling JWT, use `.authGuard("jwt")` on an individual API route or set `auth.api_guard="jwt"` and keep individual PAT routes with `.authGuard("token")`. The selected guard resolves the identity before route middleware runs. Add `AuthenticateJwtMiddleware` and the required permission or policy checks to protect a JWT route. Startup rejects pinned JWT middleware on a public or web route, and a conflicting guard on a JWT route. Authentication takes place when the request enters the kernel. Applications serving long-lived streams must enforce their own revalidation or disconnect deadline. See the [JWT guide](../../../auth/docs/en/jwt.md).

On a public route, generic authentication middleware initially falls back to `auth.default`. Startup checks the combined application and route middleware in execution order and rejects an implicit JWT selection there. If the pipeline first resolves an explicitly selected PAT, subsequent generic middleware reuses that guard.

## Rate limiting

Rate limiting is off by default. Enable `http.rate_limit.rate_limit_enabled` or `RATE_LIMIT_ENABLED` to apply the global quota. The stock quota is 100 requests per IP in a 60-second sliding window, configured with `RATE_LIMIT_REQUESTS` and `RATE_LIMIT_WINDOW`. Requests with an unresolved client address skip the check. A denial returns HTTP `429` with `Retry-After` set to the configured window in seconds.

`RATE_LIMIT_STORE=memory` uses worker-local storage and is the default. The stock limits are 10,000 keys and 100,000 retained events, configurable with `RATE_LIMIT_MAX_KEYS` and `RATE_LIMIT_MAX_EVENTS`. Exhausting that capacity can also return `429`. `RATE_LIMIT_STORE=redis` shares quotas across workers that use the same Redis connection settings and key prefix. Use `RATE_LIMIT_REDIS_PREFIX` for the key namespace and `RATE_LIMIT_REDIS_TIMEOUT` for the timeout of each complete Redis attempt. The stock settings read `REDIS_HOST`, `REDIS_PORT`, `REDIS_DB` and `REDIS_PASSWORD`. Redis is opened on demand. Redis errors are reported to the failure runtime and return HTTP `503` with `Retry-After: 1`.

## Related documentation and source

See the [HTTP API reference](api-reference.md), [routing](routing.md) and [HTTP configuration](../../../../config/http.py).

Implementation is in the [kernel](../../kernel.py) and the [proxy](../../layer/shared/proxies.py), [Host](../../layer/shared/security.py), [CORS](../../layer/shared/cors.py), [CSRF](../../layer/web/csrf_token.py) and [rate limit](../../layer/shared/rate_limit.py) policies. Coverage includes [middleware](../../../../tests/http/test_middleware.py), [headers and Host](../../../../tests/http/layer/shared/test_security.py), [proxies](../../../../tests/http/layer/shared/test_proxies.py), [CORS](../../../../tests/http/layer/shared/test_cors.py), [CSRF](../../../../tests/http/layer/web/test_csrf_token.py) and [limits](../../../../tests/http/layer/shared/test_rate_limit.py).
