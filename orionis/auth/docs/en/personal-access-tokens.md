# Personal access tokens for APIs

Personal access tokens authenticate API clients through `Authorization: Bearer <token>`.
They are opaque credentials backed by SQL records, with optional expiration and
revocation. Treat the returned token as a whole string. The PAT API provides
no JWT claims, refresh exchange, or client-side token parsing contract.
Use the separate [JWT service](jwt.md) for signed access and rotating refresh.

## Issue a credential

Use this handler in a booted Orionis application with a configured, persisted
`IAuthorizable` identity, hashing, and the auth storage created on the repository's
connection. Register it as a POST on the web pipeline and require an authenticated
session. Keep CSRF protection and assign `tokens.create` only to identities allowed
to issue credentials. Use HTTPS for issuance and subsequent API requests.

```python
from orionis.http import JSONResponse, response
from orionis.support.facades import Auth, DateTime


async def issue_read_token() -> JSONResponse:
    await Auth.authorize("tokens.create")
    issued = await Auth.createToken(
        "report-client",
        abilities=("reports.read",),
        expires_at=DateTime.now().add(days=7),
    )
    return response.json(
        {"token": issued.plain_text, "metadata": issued.toDict()},
        status_code=201,
        headers={"Cache-Control": "no-store"},
    )
```

`Auth.createToken(name, *, tokenable=None, abilities=None, expires_at=None)`
returns a `NewAccessToken` when awaited. The current identity owns the token by
default. Trusted administrative code may pass an explicit `tokenable` after
authorizing access to that owner. The owner must implement `IAuthorizable` and
have a valid persisted key. Missing owners raise `AuthenticationException`.
Requests authenticated by a token raise `AuthorizationException` even when an
explicit owner is passed. An unsupported owner or invalid key raises `AuthException`.
The repository raises `TokenException` for invalid names, timestamps or ability
lists, or when a newly inserted token cannot be read back. Names and individual
abilities must be nonblank strings of at most 255 characters. The ability collection
may contain up to 256 distinct values.

`NewAccessToken.plain_text` is the value to deliver once. The database retains
an indexed SHA-256 digest and immutable `AccessToken` metadata is available on
`NewAccessToken.access_token`. `repr()` and the provided `toDict()` omit the
secret. `NewAccessToken.toDict()` returns `{"access_token": <metadata>}`.
Keep the issuance object out of generic serializers, request captures and logs
that could read its `plain_text` field. The public entities are importable from
`orionis.auth`.

## Authenticate and restrict a token

Require token identity on protected API routes with `AuthenticateTokenMiddleware`
from `orionis.auth.middleware`. Identity resolution alone permits guests. A guard
success supplies the owner, the credential ID and the ability restriction for the
request. Invalid, revoked or expired tokens and missing owners resolve as guests.
If the owner has an `active` attribute, the guard requires the value `True`. It also
checks that the resolved identity still matches the recorded owner type and ID.

An explicit ability set narrows identity permissions and policy decisions.
`abilities=None` adds no credential restriction. `abilities=()` adds a restriction
with zero allowed abilities. Permission checks require both the owner's grant and
the credential's ability if restricted. Policy checks require the named ability
in the restriction, then a successful policy decision. Role membership can still
be present on a snapshot, but role middleware denies restricted credentials. Use
explicit permission or policy checks on token routes. [Authorization guide](authorization.md)

Run the snapshot example as a standalone Python script.

```python
from orionis.auth import AuthorizationSnapshot


snapshot = AuthorizationSnapshot(
    permissions={"reports.read", "reports.delete"},
    roles={"analyst"},
    abilities={"reports.read"},
)
assert snapshot.can("reports.read")
assert not snapshot.can("reports.delete")
assert snapshot.hasRole("analyst")
```

## Expiration, revocation and maintenance

An explicit `expires_at: datetime` overrides the configured lifetime. `None`
uses `auth.tokens.expiration` in minutes, and the default setting leaves tokens
without a deadline. An aware timestamp identifies an instant. Naive timestamps
use `app.timezone`. The storage timestamps use the application timezone and
`expires_at_us` records the exact deadline in Unix microseconds. That column
preserves distinctions during repeated local hours on SQL engines with offset-less
storage. A token without a deadline stores `NULL` in both expiration columns.
`auth:migrate` creates missing token tables with this nullable `BIGINT` column.
Use application migrations for schema upgrades on existing tables.
[Storage and configuration](configuration.md)

`await Auth.revokeCurrentToken()` returns `True` when it revoked a row. With a
bound token it clears the current request's authentication context after the
repository call returns, even if that call reports no change. Without a bound
token it returns `False`.

Inject `IAccessTokenRepository` from `orionis.auth.contracts` in trusted
services. Orionis binds it to `AccessTokenRepository`, also importable from
`orionis.auth.tokens`. All operations below are asynchronous. Authorize the
caller before administering another identity's credentials.

| Repository method | Result |
| --- | --- |
| `create(tokenable: IAuthorizable, name: str, *, abilities: Iterable[str] \| None = None, expires_at: datetime \| None = None) -> NewAccessToken` | Persist a credential and return the one-time secret with metadata. |
| `findByPlainText(plain_text: str) -> AccessToken \| None` | Look up the bare token value using its digest. Unknown, revoked, expired or unusable records return `None`. |
| `touch(token_id: object) -> bool` | Update `last_used_at` only if the row remains unrevoked and unexpired. |
| `revoke(token_id: object) -> bool` | Mark an unrevoked row as revoked and report whether it changed. |
| `revokeAll(tokenable: IAuthorizable) -> int` | Mark the owner's unrevoked rows as revoked and return the number updated. |
| `purgeExpired() -> int` | Delete expired and revoked rows and return the number deleted. Schedule physical cleanup in the application when needed. |

## How the guard reads storage

With the native model provider and repository, the guard can join the token lookup
and identity read when both queries share the exact native connection, the primary
key is integer or string, and the scoped query preserves a simple shape. Scope
filters, model hydration, retrieved events and eager relations are preserved.
Metadata is validated before identity callbacks. The hydrated model is bound to
the queried connection before callbacks and eager loading, keeping subsequent
persistence on that connection. Malformed integer owner keys are rejected without
unsafe casts.

The guard still performs the final conditional `touch` after resolving the owner,
so a token revoked or expired before that update fails authentication. The joined
path uses two statements for the base lookup and touch instead of three, excluding
additional queries triggered by model events or eager relations. Authentication
decisions are evaluated per request. The guard uses separate reads when the
repository lacks combined lookup or declines it. This includes overrides of
`findByPlainText`, custom identity providers or connections, UUID primary keys,
separate connections and incompatible scopes. The optimized lookup is internal.
The tests exercise SQLite and compile the joined statement for supported
dialects. Verify integration on the database engines your application deploys.

[Facade and contracts](api-reference.md) · [Repository](../../tokens/repository.py) · [Token guard](../../guards/token_guard.py) · [Repository tests](../../../../tests/auth/test_tokens.py) · [Joined lookup tests](../../../../tests/auth/test_token_combined.py) · [Secret redaction tests](../../../../tests/auth/entities/test_new_access_token.py) · [HTTP tests](../../../../tests/auth/test_http.py)
