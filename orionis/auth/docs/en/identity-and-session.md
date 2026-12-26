# Identities and browser authentication

Use the session guard for browser requests with a session and CSRF protection.
Use the token guard for API requests with a personal access token. Both
resolve an identity before the route's own middleware can require it or check
its authorization.

## Define the identity model

The native `IIdentityProvider` loads the class at `auth.identity.model` on
first use and caches the class, without retaining a current identity. It raises
`IdentityProviderException` if it cannot import a concrete Orionis ORM model
implementing `IAuthenticatable`. Use the virtual-contract mixin
`Authenticatable` to avoid an ORM metaclass conflict. Add `Authorizable` if the
model participates in permissions, roles or personal access tokens.

```python
from typing import ClassVar

from orionis.auth import Authenticatable, Authorizable
from orionis.orm import Boolean, Integer, Model, String


class User(Model, Authenticatable, Authorizable):
    id = Integer().primary().autoIncrement()
    email = String(255).unique()
    password = String(255)
    active = Boolean().default(True)

    casts: ClassVar[dict[str, str]] = {"active": "bool"}
    hidden: ClassVar[list[str]] = ["password"]
```

Place the model in the application, migrate its table, and configure its dotted
class path. `Authenticatable.getAuthIdentifierName()` and
`getAuthIdentifier()` read the ORM primary key. The native provider normalizes
stored integer, string and UUID identifiers to the model column type for lookup.
`getAuthPassword()` reads the stored hash from the column named by the
`AUTH_PASSWORD` class attribute, which defaults to `"password"`. Store encoded
password hashes and keep the password and any remember-me credential out of
serialized output. [Configuration](configuration.md) · [Password hashing](../../../hashing/docs/en/README.md)

## Start and end a session

The HTTP kernel starts the session, runs the CSRF middleware, then resolves the
session identity on web routes. It resolves Bearer credentials without starting
a session on API routes. Authentication resolution lets guests continue. Add
authentication middleware whenever a route requires an identity.
[HTTP kernel](../../../http/kernel.py) · [Session lifecycle](../../../session/docs/en/README.md)

In an application with the model and storage above, place these definitions in
a module and call `register_auth_routes()` from its registered web routes file.
Use the `email` username field and provide a `GET /login` form for the logout
redirect. This alternative defines its own endpoints, so use it in a route set
where `Route.auth()` has not already registered the login and logout paths.
Submit a CSRF token with both POST requests. The HTTP kernel validates the
annotated schema before invoking the login handler and injects the authentication
contracts.

```python
from orionis.auth.contracts import IAuthenticationContext, IAuthManager
from orionis.auth.middleware import AuthenticateSessionMiddleware, GuestMiddleware
from orionis.http import HttpResponse, response
from orionis.schemas import Schema
from orionis.schemas.constraints import Email, MinLength
from orionis.schemas.fields import Field
from orionis.support.facades import Route


class LoginInput(Schema):
    email: Field[str, Email()]
    password: Field[str, MinLength(1)]


async def login(payload: LoginInput, auth: IAuthManager) -> HttpResponse:
    if not await auth.attempt({"email": payload.email, "password": payload.password}):
        return response.json({"message": "Invalid credentials"}, status_code=401)
    return response.redirect("/home", status_code=303)


async def home(auth_context: IAuthenticationContext) -> HttpResponse:
    return response.json({"id": str(auth_context.identifier())})


async def logout(auth: IAuthManager) -> HttpResponse:
    await auth.logout()
    return response.redirect("/login", status_code=303)


def register_auth_routes() -> None:
    Route.post("/login", login).middleware(GuestMiddleware)
    Route.get("/home", home).middleware(AuthenticateSessionMiddleware)
    Route.post("/logout", logout).middleware(AuthenticateSessionMiddleware)
```

You can also import the `Auth` facade from `orionis.support.facades` and
await the same operations. The eager `AuthProvider` pins that facade during
application boot so its read methods can stay synchronous.

- `await Auth.attempt(credentials, remember=False)` verifies the submitted
  username field and the `password` key. With the native provider the password
  must be a nonempty string of at most 4,096 characters. Failed credentials
  return `False`. Password-based session login requires `active is True`.
  Use `remember=True` for persistent browser login with a supporting model.
  [Remember-me](account-recovery.md)
- `await Auth.login(identity)` uses an identity already verified by application
  code. It skips password and active-status checks, so check eligibility in
  that trusted flow before calling it. It requires a web session and a
  persisted identity key. Successful login through either method requests a
  session ID rotation, regenerates the CSRF token, records the identity and
  a password fingerprint, and replaces the live context. The session manager
  commits the ID rotation when it saves the response's session state.
- `await Auth.logout()` replaces the request context with a guest and clears
  the remember cookie. Invalidating a session also clears its CSRF token from
  the request. `request.csrfToken()` then returns `None`. Token revocation
  uses its own API. [Personal access tokens](personal-access-tokens.md)

All three methods use the session guard regardless of `auth.default` and
raise `AuthException` without an active HTTP request. The native guard also
raises `AuthException` when login lacks a session or a persisted key. During
subsequent web requests the guard reloads the identity. A missing identity,
an `active` value other than `True`, or a password fingerprint mismatch clears the
session's authentication fields before the guard considers a remember-me
credential. The restore path allows identities without an `active`
attribute, while password login requires the explicit boolean.

## Read and require identity

Read the current request through the injected `IAuthenticationContext` or
the synchronous `Auth.context()`, `Auth.user()`, `Auth.identifier()`,
`Auth.check()` and `Auth.guest()` methods. The context exposes `identity`,
`isAuthenticated`, `isGuest`, `guard`, token `abilities` and `credentialId`.
A guest can still have a `guard` name after resolution. Await
`context.authorization()` for the effective snapshot. After bootstrap, a read
with no bound authentication context, such as from a console command, sees
the guest state.

The HTTP scope owns the context. A retained context stops supplying identity
and authorization when it is replaced, its scope closes, or a different scope
attempts to read it. Guard and ability metadata are still readable. The module
serializes concurrent authentication transitions inside each request and
rechecks ownership when waiting for shared permission loads. Read identity at
the point of use and keep it out of shared services.

| Middleware | Behavior |
| --- | --- |
| `ResolveIdentityMiddleware` | Reuses an already resolved guard. Without a pinned/current guard it selects the configured default. Its session and token subclasses pin the guard. A middleware cannot switch an already authenticated request to another guard. |
| `AuthenticateMiddleware` | Requires identity using the same selection rules. The session and token subclasses explicitly require their guard. A guest using the session guard gets a 302 redirect only when a target is configured and the request is neither JSON nor AJAX. Other failures raise `AuthenticationException`, mapped to HTTP 401 by the standard handler. |
| `GuestMiddleware` | Selects the session guard and continues for guests. Redirects authenticated browsers to `auth.session.home` unless the middleware declares `redirect_to`. Authenticated JSON/AJAX clients raise `AuthorizationException` (HTTP 403 with the standard handler). |

Built-in authentication-required middleware sets
`Cache-Control: no-store, private` on responses it returns. Use
[authorization middleware](authorization.md) when the route also needs a
permission, role or policy.

## Customize service bindings

The built-in manager registers its injected `ISessionGuard` and concrete
`TokenGuard` and `JwtGuard` by name and raises `GuardNotFoundException` for a missing
named guard. Replace identity lookup, session authentication, the manager or
the repositories through their container bindings before shared services are
resolved. Adding a configuration name or binding only the generic `IGuard`
contract leaves the built-in guard map unchanged. Application code generally
uses the facade, contracts and middleware. [API reference](api-reference.md) ·
[Provider bindings](../../provider.py)

For signed access and rotating refresh, use the opt-in [JWT profile](jwt.md).
It selects its API resolver before route middleware and retains the same
request context and authorization machinery.

[Identity provider source](../../identity/provider.py) · [Session guard source](../../guards/session_guard.py) ·
[Context source](../../context/context.py) · [Manager source](../../manager.py)

[Identity and session tests](../../../../tests/auth/test_identity_and_session.py) ·
[Request lifetime tests](../../../../tests/auth/test_context_regressions.py) ·
[HTTP integration tests](../../../../tests/auth/test_http.py)

[English index](README.md)
