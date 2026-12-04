# Personal access tokens for APIs

Personal tokens represent an authorizable identity without a browser session. Clients send `Authorization: Bearer <token>`; the guard validates secret, record, expiry and owner. These are opaque credentials, not JWT or a refresh-token system.

## Issuing and showing a secret once

```python
from orionis.http import response
from orionis.support.facades import Auth, DateTime


async def issue_read_token():
    issued = await Auth.createToken(
        "report-client",
        abilities=("reports.read",),
        expires_at=DateTime.now().add(days=7),
    )
    return response.json({"token": issued.plain_text, "metadata": issued.toDict()}, 201)
```

Protect this handler with session authentication, CSRF and authorization to issue credentials. Token-authenticated requests cannot mint further tokens through `Auth.createToken`. The current identity is the default owner; trusted code may pass `tokenable=`, which must implement `IAuthorizable`.

The secret appears only in `NewAccessToken.plain_text`. `repr` and `toDict()` omit it. Deliver it once over a protected channel and keep it out of logs. `AccessToken` holds immutable metadata; the repository stores a digest rather than a recoverable secret.

An explicit `expires_at` with an offset identifies an instant. A deadline without an offset uses `app.timezone`. The repository stores `created_at`, `updated_at`, `last_used_at`, `revoked_at`, and `expires_at` in the timezone from `config/app.py`. It also records the exact deadline as Unix microseconds in `expires_at_us` so expiration checks distinguish both occurrences of a repeated local hour, even on databases with offset-less columns. A token with no deadline stores `NULL` in both expiration columns.

`auth:migrate` creates the token table with a nullable `BIGINT` column named `expires_at_us`.

## Restricting permission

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

Snapshots can report roles, but role middleware rejects restricted credentials so grouping cannot bypass ability limits. Use permissions or policies. `abilities=None` adds no restriction; `abilities=()` permits no capabilities. Do not issue broad tokens to compensate for misconfigured permissions.

## Revocation and maintenance

In a token request, `await Auth.revokeCurrentToken()` returns whether the active credential was revoked. `AccessTokenRepository` exposes asynchronous `create`, `findByPlainText`, `touch`, `revoke`, `revokeAll` and `purgeExpired`. Inject it or its contract into trusted administration. `revokeAll(owner)` requires caller authorization to administer that owner.

Validation rejects malformed, expired and revoked credentials. If an identity exposes `active`, its value must be `True` before the guard records token usage; custom identities without that optional attribute remain supported. Owner keys use the shared bounded scalar-key validation. The repository performs an indexed lookup of the SHA-256 digest, without comparing a stored plaintext secret. The combined ORM lookup retains the exact queried connection before retrieved callbacks or eager loading, so subsequent persistence stays on that connection. Do not base client logic on parsing the identifier/secret representation.

## Configuration

`AUTH_TOKEN_TABLE` defaults to `personal_access_tokens`, `AUTH_TOKEN_EXPIRATION` to `None` (no automatic expiry) and `AUTH_TOKEN_SECRET_BYTES` to 40, validated between 32 and 128. Configured expiry uses minutes; `expires_at` takes an explicit timestamp. Deliberately limit lifetime and schedule your own `purgeExpired` task for physical cleanup. Expiry denies access even while a record remains stored.

Evidence: [manager](../../manager.py), [guard](../../guards/token_guard.py), [repository](../../tokens/repository.py), [token config](../../../foundation/config/auth/entities/tokens.py). Tests: [tokens](../../../../tests/auth/test_tokens.py), [secret redaction](../../../../tests/auth/entities/test_new_access_token.py), [HTTP](../../../../tests/auth/test_http.py). Related: [authorization](authorization.md).
