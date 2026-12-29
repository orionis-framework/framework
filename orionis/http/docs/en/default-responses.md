# Health, errors and default routes

The router registers GET handlers for `/favicon.ico`, `/robots.txt`, `/sitemap.xml` and the application's health path. `DefaultResponses` renders pages through `IViewEngine` and serves an allowlist of packaged page assets.

## Browsing the HTTP reference

With `app.withRouting(..., docs="/docs")`, `GET /docs` opens Swagger UI and `GET /openapi.json` returns the OpenAPI contract (3.2.1 by default or 3.1.0 via `config/openapi.py`). Omitting `docs` or setting it to `None` disables both routes. See [interactive API documentation](openapi.md). Middleware and maintenance mode apply to both routes.

The viewer shares the default response styles and font. It loads your site's favicon from `/favicon.ico` (ICO, SVG or PNG). To serve the reference at another path, use `docs="/reference"` in your existing `withRouting()` call. A GET registered by your application at that path takes precedence. Refresh the bootstrap and route caches and restart HTTP processes after changes.

## Checking application state

The health path defaults to `/up` and can be changed with `app.withRouting(health=...)`. The maintenance check lets this route continue through the HTTP pipeline. It returns 200 during normal operation and 503 during maintenance. `Accept: application/json` selects a JSON object with a `message` field, obtained from the current maintenance state. Otherwise the service renders HTML. To include dependency checks, supply an application endpoint that checks those dependencies. [Application routing](../../../foundation/docs/en/README.md)

The service caches up to two rendered health bodies per instance, one per state. Changes to the application name, locale or timezone invalidate both. The footer clock uses the application's IANA timezone. The response instance and headers are independent on each call.

## Serving the public files

The built-in routes first look in the application's public storage. Favicon and robots have packaged fallbacks. The sitemap handler serves the supplied `sitemap.xml` or returns an HTML 404 if it is absent. Declare a GET at one of these three fixed paths in your application routes to replace its built-in handler.

The service retains the selected path and headers while that file remains available. Requests see changes to the selected file, and removal triggers candidate selection again. To select a newly added higher-priority file while the previous file still exists, restart the application or remove the matching cache entry from the resolved service with `del responses["favicon"]`, `del responses["robots_txt"]` or `del responses["sitemap_xml"]`. The open can still fail after the response is built.

## Presenting a public error

```python
from orionis.http.default.responses import DefaultResponses


async def unavailable(pages: DefaultResponses):
    return await pages.error(
        503,
        {"message": "Catalog temporarily unavailable"},
        expects_json=True,
        headers={"Retry-After": "30"},
    )
```

The container can build the concrete `DefaultResponses` in a booted application. Bind `IDefaultResponses` explicitly if you want handlers to depend on that contract. `error()` accepts an integer status from 100 to 599 or the framework's `HTTPStatus`, and text or dictionary content. JSON wraps text in `message` and preserves dictionary values. HTML renders the description as escaped text. A supplied cache policy takes precedence, otherwise the service emits `Cache-Control: no-cache, no-store, must-revalidate`.

Error and exception pages are rendered per request. `exception()` is intended for diagnostics and can display traceback details and an assistance link containing diagnostic data. Restrict access to these pages through the application's debug and error policy. [Failure handling](../../../failure/docs/en/README.md)

## Enabling authentication pages

Call the route helper once from a web route file.

```python
from orionis.support.facades import Route

Route.auth()
```

| Method and path | Middleware |
|---|---|
| GET and POST `/login`, `/sign-up`, `/forgot-password`, `/reset-password` | `GuestMiddleware` |
| GET `/verify-email` | Web pipeline, including for signed-in users |
| POST `/logout` | `AuthenticateSessionMiddleware` |

The web pipeline provides sessions and CSRF handling. Supply `login_controller`, `register_controller` or `forgot_password_controller` to override the corresponding controller. Implement the methods shown in the route registration. The stock registration controller resolves the ORM model configured in `auth.identity.model` when an account is created or verified and the default account flows use the application's views and configured auth, hashing and mail services. Registration schedules verification mail after its transaction commits for accounts that require verification. Cancellation or a write failure inside the transaction body rolls it back. The controller reports ordinary failures centrally and shows a generic form error. During verification, a persistence veto raises an error before the success page. Read the [route registration](../../routes/auth.py), [registration controller](../../default/controllers/register_controller.py) and [account recovery](../../../auth/docs/en/account-recovery.md).

Applications can extend [`ProfileController`](../../default/controllers/profile_controller.py) to display the profile and handle password changes. The default auth routes leave `/profile` unregistered. Register these routes in the application with authenticated session middleware.

See the [HTTP API reference](api-reference.md) and [default response service](../../default/responses.py). Tests cover [caches](../../../../tests/http/default/test_response_cache.py), [templates](../../../../tests/http/default/test_templates.py), the [assistance link](../../../../tests/http/default/test_assistance.py) and [auth routes](../../../../tests/auth/test_auth_routes.py).
