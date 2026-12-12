# `orionis.auth` API reference

Use `from orionis.support.facades import Auth` after application startup, or
inject `IAuthManager` from `orionis.auth.contracts`. The same manager contract
backs both entry points. The package exports its models' mixins, value objects
and exceptions from `orionis.auth`. Lazy reexports preserve the identity of
each object from its defining module.

## Auth facade

Call synchronous methods directly and await every method shown as `async def`.
The signatures below omit the class parameter. [Facade type stub](../../../support/facades/auth.pyi) · [Manager contract](../../contracts/manager.py)

### Request identity

```text
def context() -> IAuthenticationContext: ...
def user() -> IAuthenticatable | None: ...
def identifier() -> object | None: ...
def check() -> bool: ...
def guest() -> bool: ...
def guard(name: str | None = None) -> IGuard: ...
```

`user()` and `identifier()` return `None` for a guest. `guard()` selects the
default when the name is omitted. `context()` reads the current scope, with a
guest context as the fallback. `IAuthenticationContext` exposes the read-only
properties `identity`, `guard`, `abilities`, `credentialId`, `isAuthenticated`
and `isGuest`, the synchronous `identifier()` method and the asynchronous
`authorization()` method.
[Identity and sessions](identity-and-session.md)

### Session changes

```text
async def attempt(credentials: Mapping[str, object], *, remember: bool = False) -> bool: ...
async def login(identity: IAuthenticatable) -> None: ...
async def logout() -> None: ...
```

All three methods use the session guard and require an active HTTP request.
`attempt()` returns `False` when the guard does not authenticate the credentials.
`login()` starts a session for an independently verified identity.
[Session workflows](identity-and-session.md) · [Persistent browser sign-in](account-recovery.md)

### Permissions and policies

```text
async def authorization() -> IAuthorizationSnapshot: ...
async def can(permission: str) -> bool: ...
async def cannot(permission: str) -> bool: ...
async def canAny(permissions: Iterable[str]) -> bool: ...
async def canAll(permissions: Iterable[str]) -> bool: ...
async def hasRole(role: str) -> bool: ...
async def authorize(permission: str) -> None: ...
async def allows(ability: str, resource: object) -> bool: ...
async def denies(ability: str, resource: object) -> bool: ...
async def authorizeResource(ability: str, resource: object) -> None: ...
def registerPolicy(resource: type, policy: type[IPolicy]) -> None: ...
```

`authorize()` and `authorizeResource()` return `None` on success and raise for
missing authentication or a denied decision. For policy calls, `resource` is
an instance or its class and `ability` selects the policy method. Register
policy classes during application startup. [Authorization guide](authorization.md)

### Personal access tokens

```text
async def createToken(
    name: str,
    *,
    tokenable: IAuthorizable | None = None,
    abilities: Iterable[str] | None = None,
    expires_at: datetime | None = None,
) -> NewAccessToken: ...

async def revokeCurrentToken() -> bool: ...
```

`tokenable=None` uses the current identity. An explicit owner must be trusted
by the calling code. `abilities=None` leaves the credential unrestricted
within the owner's existing privileges. If `expires_at` is omitted, issuance
uses the configured default expiration. `revokeCurrentToken()` acts on the
credential used by the current request and returns whether a row was revoked.
[Personal access tokens](personal-access-tokens.md)

## Public imports and extension points

### JWT

Inject `IJwtTokenService` from `orionis.auth.contracts`. Its async methods are
`issue(*, abilities) -> JwtTokenPair`, `refresh(refresh_token) -> JwtTokenPair`,
`revokeFamily(refresh_token) -> None`, `revokeAllFor(identity) -> int`, and
`purgeExpired(*, limit=100) -> int`. `JwtTokenPair` is exported from `orionis.auth`
and `orionis.auth.entities`. Its `toDict()` method returns public metadata.
The default HTTP JSON encoder rejects implicit serialization of the pair.
See [JWT requirements and examples](jwt.md) for the issuance policy.

Import `JwtGuard` from `orionis.auth.guards` and
`ResolveJwtIdentityMiddleware` / `AuthenticateJwtMiddleware` from
`orionis.auth.middleware`. Configure the `Jwt` entity exported by
`orionis.foundation.config.auth`. When JWT is enabled, `AuthProvider` resolves
the guard from the container and registers it with the native manager at boot.

`Auth.revokeCurrentToken()` only revokes PAT and raises `AuthException` on JWT.
Revoke refresh through the service; access is not immediately revoked.

| Import from | Names and purpose |
| --- | --- |
| `orionis.auth` | `Authenticatable`, `Authorizable` and `MustVerifyEmail` are model mixins. `AuthenticationContext` and `AuthorizationSnapshot` represent request state. `AccessToken` and `NewAccessToken` represent stored and freshly issued credentials. `Policy` is the base for policy classes. The exceptions are listed below. |
| `orionis.auth.contracts` | `IAuthManager`, `IAuthenticatable`, `IAuthorizable`, `IAuthenticationContext` and `IAuthorizationSnapshot` describe application-facing services and data. `IGuard`, `ISessionGuard`, `IIdentityProvider`, `IAuthorizer`, `IPolicy`, `IPermissionRepository` and `IAccessTokenRepository` define extension contracts. |
| `orionis.auth.middleware` | `ResolveIdentityMiddleware`, `ResolveSessionIdentityMiddleware` and `ResolveTokenIdentityMiddleware` bind identity. `AuthenticateMiddleware`, `AuthenticateSessionMiddleware`, `AuthenticateTokenMiddleware` and `GuestMiddleware` enforce authentication state. `RequirePermissionMiddleware`, `RequireRoleMiddleware` and `RequirePolicyMiddleware` enforce authorization. |
| `orionis.auth.guards` | `SessionGuard`, `TokenGuard` and `JwtGuard` are the built-in guards. Call `await guard.resolve(request)` to resolve a credential. |
| `orionis.auth.entities` | `GuardResult` carries identity, guard, abilities and credential ID. JWT returns `None` without a supported credential and explicitly rejects presented invalid JWTs. |
| `orionis.auth.authorization.registrar` | Inject `PermissionRegistrar` for role and permission data operations. [Registrar methods](authorization.md) |
| `orionis.auth.passwords.broker` | Resolve `PasswordBroker` for password reset flows. [Broker methods](account-recovery.md) |

Use the container's service bindings to customize auth and keep request state
in the scope. Internal context binding, schema construction, token lookup
optimization and cookie queuing are implementation mechanisms. [Provider](../../provider.py) · [Contracts](../../contracts/__init__.py)

## Exceptions

These exceptions are importable from `orionis.auth`. Each specialized exception
below derives from `AuthException`. Validation, database and application code
can also raise their own exceptions.

| Exception | When to expect it |
| --- | --- |
| `AuthException` | General auth precondition failure, such as attempting a session change without an active HTTP request. |
| `AuthenticationException` | A required identity or credential is missing. The default HTTP exception handler maps it to 401. Browser session middleware can redirect instead. |
| `AuthorizationException` | A permission or resource check denied the request, or the current credential cannot perform the operation. The default HTTP exception handler maps it to 403. |
| `AuthConfigurationException` | Required authorization middleware settings are missing or invalid for the operation. |
| `GuardNotFoundException` | The requested guard name has no registration in the manager. |
| `IdentityProviderException` | Native identity model lookup or contract validation failed. |
| `PolicyNotFoundException` | Evaluation reached policy or ability resolution and found no policy class or callable ability. |
| `TokenException` | Token issuance or credential data validation failed. Rejected bearer credentials ordinarily leave the request unauthenticated. |
| `JwtAuthenticationException` | Invalid signed access; HTTP 401 with Bearer invalid_token. |
| `JwtRequestException` | Ambiguous bearer transport; HTTP 400 with Bearer invalid_request. |
| `JwtRefreshException` | Invalid or unusable refresh proof; generic HTTP 400. |
| `JwtStorageException` | JWT state/identity database operation failed; HTTP 503, not guest authentication. |

[English index](README.md) · [Configuration](configuration.md) · [Español](../es/api-reference.md)
