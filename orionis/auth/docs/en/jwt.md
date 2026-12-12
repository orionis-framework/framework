# JWT access and rotating refresh tokens

JWT is opt-in and separate from personal access tokens (PAT). The `jwt` guard
verifies short-lived signed access credentials without looking up a token or
refresh family in SQL. It still loads the current identity, and authorization
still uses current permissions and resource policies.

**Revoking refresh does not revoke an already-issued access JWT.** Access can
remain usable until its expiration plus configured clock skew. Account
eligibility and current authorization can independently deny a request.
Use PAT or a separately designed online-validation profile when immediate
individual access-token revocation is required.

This is a first-party profile, not an OAuth/OIDC authorization server or an
arbitrary external-provider JWT verifier. No login, refresh or logout routes
are registered automatically by `Route.auth()`.

## Install and configure

Use an Orionis build containing this feature with its `jwt` extra. In this
checkout, run `uv sync --locked --extra jwt`. A consuming application installs
the corresponding distribution with `uv add "orionis[jwt]"`.

Provision RSA keys of at least 3072 bits outside the repository. Restrict access
to the unencrypted private PEM file to the issuer. Use a dedicated signing key
and keep `APP_KEY` for its existing services. Key generation, passphrase files
and KMS/HSM signing are outside the built-in PEM loader.

With the stock authentication configuration, set the following values in the
issuer's `.env`. Replace the example identifiers and PEM paths with your own.
Leave `AUTH_API_GUARD` at its default, `token`, to select JWT only on individual
routes. Set `AUTH_API_GUARD=jwt` to make JWT the API default.

```dotenv
AUTH_JWT_ENABLED=true
AUTH_JWT_ISSUER=https://auth.example.invalid
AUTH_JWT_AUDIENCE=https://api.example.invalid
AUTH_JWT_CLIENT_ID=first-party-client
AUTH_JWT_PUBLIC_KEYS='{"key-2026":"/run/secrets/jwt/public.pem"}'
AUTH_JWT_PRIVATE_KEY=/run/secrets/jwt/private.pem
AUTH_JWT_ACTIVE_KID=key-2026
AUTH_JWT_ALLOWED_SCOPES='["reports.read","update"]'
```

On Windows, replace the two PEM settings with absolute Windows paths. Forward
slashes keep paths readable inside the JSON object.

```dotenv
AUTH_JWT_PUBLIC_KEYS='{"key-2026":"C:/secrets/jwt/public.pem"}'
AUTH_JWT_PRIVATE_KEY=C:/secrets/jwt/private.pem
```

A verifier uses the same issuer, audience, client ID and trusted public keys.
Omit `AUTH_JWT_PRIVATE_KEY` and `AUTH_JWT_ACTIVE_KID` on that deployment.
Only the issuer needs refresh tables. Keys are loaded locally at startup;
the configuration contains file paths.

The three trust identifiers must be nonempty printable strings of at most
255 characters when JWT is enabled. In a dotenv file, enclose the key map and
scope list in single quotes with double-quoted strings inside. When supplying a
process environment value directly, pass the JSON object or array without those
outer dotenv quotes. For identifiers
that look like numbers, booleans or null, use `str:` to preserve their text,
as in `AUTH_JWT_CLIENT_ID=str:123`. Omit unused optional values or set them to
`null`. The disabled defaults for issuer, audience and client ID are empty
strings; omit these variables or use `str:` to express an empty string.

| Field under `auth.jwt` | Environment variable | Default | Meaning |
| --- | --- | --- | --- |
| `enabled` | `AUTH_JWT_ENABLED` | `false` | Enable the JWT profile. The API guard is selected separately. |
| `issuer` | `AUTH_JWT_ISSUER` | `""` | Exact issuer accepted in `iss`. |
| `audience` | `AUTH_JWT_AUDIENCE` | `""` | Exact resource audience accepted in `aud`. |
| `client_id` | `AUTH_JWT_CLIENT_ID` | `""` | Exact first-party client identifier. |
| `algorithm` | `AUTH_JWT_ALGORITHM` | `PS256` | Use one algorithm, either `PS256` or `RS256`. |
| `public_keys` | `AUTH_JWT_PUBLIC_KEYS` | `{}` | Map each trusted ASCII key ID to an absolute public PEM path. |
| `private_key` | `AUTH_JWT_PRIVATE_KEY` | `null` | Set an absolute private PEM path on the issuer. |
| `active_kid` | `AUTH_JWT_ACTIVE_KID` | `null` | Choose the public key matching the issuer’s private key. |
| `access_ttl` | `AUTH_JWT_ACCESS_TTL` | `300` | Access lifetime, 1–300 seconds. |
| `leeway` | `AUTH_JWT_LEEWAY` | `30` | Permitted clock skew, 0–30 seconds. |
| `refresh_ttl` | `AUTH_JWT_REFRESH_TTL` | `2592000` | Absolute family lifetime, 1–2592000 seconds. |
| `refresh_idle_ttl` | `AUTH_JWT_REFRESH_IDLE_TTL` | `604800` | Idle lifetime, 1–604800 seconds, capped by the absolute family lifetime. |
| `allowed_scopes` | `AUTH_JWT_ALLOWED_SCOPES` | `[]` | List up to 64 OAuth scope-token names of at most 255 characters each. The selected combination must fit the payload. |
| `connection` | `AUTH_JWT_CONNECTION` | `null` | Use the default SQL connection when omitted. The issuer and native identity provider must share a connection. |
| `families_table` | `AUTH_JWT_FAMILIES_TABLE` | `jwt_refresh_families` | Logical name of the refresh family table. |
| `refresh_table` | `AUTH_JWT_REFRESH_TABLE` | `jwt_refresh_tokens` | Logical name of the refresh history table, distinct from the family table. |

The stock template and a new `Jwt()` read the environment at bootstrap.
Explicit constructor arguments take precedence for their fields. Unknown JWT
configuration fields are rejected. Coordinate configuration changes
with bootstrap-cache invalidation and process restarts. A previously created
codec does not reload settings or keys when `app.config()` changes.

## Prepare refresh storage

Run application identity migrations and then `orionis auth:migrate`.
For an enabled issuer with a private-key reference, that command additionally
creates **two refresh tables** on the configured JWT connection:

- Families: provider subject, authorization owner, client/audience/issuer, scope, deadlines, password fingerprint,
  current refresh-record identifier and revocation timestamp.
- Refresh history: random record IDs, SHA-256 secret digests, generations,
  deadlines and consumption timestamps.

There is no table of access JWTs and no access-token denylist. Verification-only
deployments do not create JWT tables through this command. Missing storage is
an operational error; requests never create tables or silently skip validation.
Reserve both names for JWT storage. The command preserves existing tables and
does not inspect or upgrade their columns or constraints. The database must
enforce uniqueness. Redshift is unsuitable for refresh storage.

If you deployed the preliminary schema, migrate it before starting the new
issuer. For each family, resolve `subject` through your identity provider,
backfill `profile_key` from the exact issuer, audience and client ID, and
`owner_key` from the authorization type and ID. Use the canonical encoding in
the schema implementation to compute both digests. Preserve deadlines,
consumed history and revocations. The final schema permits a null `scope`
for an empty grant. [Refresh tables and binding digests](../../jwt/storage.py)

On SQL Server the new schema uses `NVARCHAR(510)` for `issuer`, `audience`,
`client_id`, `subject`, `owner_type` and `owner_id`. Each field can hold up
to 255 supplementary characters. If these columns already use `VARCHAR(255)`,
widen them in an application migration before enabling the issuer. Conversion
preserves the text already stored. If the code page replaced characters in an
existing family, revoke that family and issue a new grant from an authenticated
session.

## Select a guard and require authorization

In an API route file:

```python
from orionis.auth.middleware import (
    AuthenticateJwtMiddleware,
    RequirePermissionMiddleware,
)
from orionis.http import JSONResponse, response
from orionis.support.facades import Route


class CanReadReports(RequirePermissionMiddleware):
    permissions = ("reports.read",)


async def reports() -> JSONResponse:
    return response.json({"reports": []})


Route.get("/reports", reports).authGuard("jwt").middleware(
    AuthenticateJwtMiddleware,
    CanReadReports,
)
```

`authGuard("jwt")` selects the resolver **before** any PAT lookup; it does not
require authentication by itself. It only applies to non-public HTTP API
routes. `.public()` is not a JWT-enabling shortcut. Conflicting pinned
authentication middleware is rejected during kernel startup.

Alternatively, set `auth.api_guard` / `AUTH_API_GUARD` to `jwt` for the API default.
Its default remains `token`. Use `.authGuard("token")` to retain a PAT route.
Web routes keep session and CSRF handling. `auth.default` does not replace
the API resolver. ASGI and RSGI share these rules.

Use permissions and policies with explicit scopes. Empty scopes grant no
abilities, not full privileges. Scope never grants an identity a permission
it lacks. `RequireRoleMiddleware` continues rejecting restricted credentials.

## Issue, renew and revoke

Inject `IJwtTokenService` from `orionis.auth.contracts`.

| Awaited method | Contract |
| --- | --- |
| `issue(*, abilities)` | Requires the active session identity, `IAuthorizable`, eligibility and permission `tokens.create`. PAT/JWT-authenticated callers cannot issue. Abilities must be explicit and in the configured catalog. |
| `refresh(refresh_token)` | Validates and consumes an opaque refresh secret, then returns one successor pair. Does not require an unexpired access token. |
| `revokeFamily(refresh_token)` | Idempotently revokes renewal for the proven family, including when an earlier consumed secret is presented. Unknown secrets do not affect other grants. |
| `revokeAllFor(identity)` | Requires a session; the owner can revoke its current grants, and another owner requires `tokens.manage`. Returns the count changed. |
| `purgeExpired(*, limit=100)` | Maintenance operation deleting expired families and their history in batches of at most 1000. Schedule from trusted application code. |

Issuance example for an authenticated **web** handler with CSRF enabled and the
`tokens.create` permission assigned by the application:

```python
from orionis.auth.contracts import IJwtTokenService
from orionis.http import JSONResponse, response


async def issue_access(tokens: IJwtTokenService) -> JSONResponse:
    pair = await tokens.issue(abilities=("reports.read",))
    return response.json(
        {
            "access_token": pair.access_token,
            "refresh_token": pair.refresh_token,
            **pair.toDict(),
        },
        headers={"Cache-Control": "no-store, private", "Pragma": "no-cache"},
    )
```

Protect that POST with `AuthenticateSessionMiddleware`. Validate any client
input using schemas rather than accepting arbitrary claims or headers.
The core service additionally enforces issuance authorization.

`JwtTokenPair` exposes `access_token`, `refresh_token`, `expires_at`,
`refresh_expires_at` and `scope`. Deadlines are integer Unix seconds.
`repr()` and `toDict()` omit both secrets. The default HTTP JSON encoder
rejects the pair even when it appears inside a dictionary. Use `pair.toDict()`
for public metadata and select each secret explicitly in the authorized response.
If adding an `expires_in` response field, compute remaining seconds at delivery;
do not report successful delivery of an already-expired credential.

Clients send access only in one `Authorization: Bearer ...` header. Renewal and
logout endpoints should accept the refresh secret in a validated POST body and
**omit Authorization**, especially an expired access token. Never put either
secret in URLs or logs. This profile does not implement refresh-cookie
transport. Browser applications should prefer sessions/BFF; introducing cookies
requires a separate CSRF-protected design.

`Auth.createToken()` remains a PAT API. `Auth.revokeCurrentToken()` raises
`AuthException` on JWT credentials instead of accidentally touching the PAT
table. `Auth.logout()` remains a web-session operation.

## Rotation, concurrency and account changes

Call `issue` and `refresh` outside an existing transaction on the JWT connection.
The service must own the commit that publishes a pair or revokes a reused grant.
Refresh rotation uses a transactional compare-and-swap of the family's current
record, conditional consumption and a unique family/generation constraint.
The signature is generated before commit; credentials are returned only after
commit. No process-local or cache lock establishes the consumption invariant.

A recognized consumed refresh revokes the family, and **that revocation commits
before the service raises `JwtRefreshException`**. With two competing renewals,
at most one successor is issued; detected replay revokes further renewal of that
successor too. Access JWTs remain subject to their normal short expiry.

The absolute family deadline never moves. Renewal can shorten scopes to match
the current catalog but cannot add scopes. Consumed digests remain until family
expiry so reuse can still be detected.

A lost response or uncertain commit cannot be retried safely by blindly
reusing the old secret. There is no grace period or plaintext-secret recovery.
Serialize renewals in clients and reauthenticate after an uncertain outcome.

On an enabled issuer, the native password broker revokes the owner's refresh
families for the configured profile in its reset transaction.
Renewal also compares the current password fingerprint and checks identity
eligibility. Applications changing account status directly must revoke grants
through an authorized account service. Revoking current families is not a
global barrier against a concurrently authorized new issuance. It also does
not terminate web sessions, remember-me or PAT.

## Verification profile and operational limits

Access requires exactly `iss`, `aud`, `sub`, `ori_type`, `iat`, `nbf`, `exp`,
`jti`, `sid`, `client_id` and `scope`. The provider must resolve the canonical
text of `getAuthIdentifier()` supplied as `sub`. The authorization owner's
identifier may differ. `ori_type` binds the identity's authorizable type and
is never used to import a class. Use a stable authorizable type
when identities may move between Python modules.

Use a stable account identifier for `sub` and never reassign it to another
account, even after deletion. If a provider recycles an email address or
username as `sub`, a still-valid access token could authenticate the new
account of the same authorization type. A permanent, unique account ID
keeps the token bound to its original owner.

The protected header admits only `alg`, `typ` and `kid`; type is `at+jwt` or
`application/at+jwt`. The implementation rejects duplicate JSON members,
noncanonical base64url, incorrect claim types, unknown claims/extensions,
missing expiry, other algorithms and untrusted keys. `nbf == iat`, lifetime
is bounded by `access_ttl`, and expiration is checked against the application
clock including configured leeway. Maximum sizes are 8192 compact bytes,
1024 decoded header bytes and 4096 decoded payload bytes.

Authentication failures return 401 Bearer challenges; ambiguous Authorization
returns 400. Authorization remains 403. Invalid refresh returns a generic 400;
database failures use `JwtStorageException` and a sanitized 503, not guest
authentication. The default JWT error responses are JSON and non-cacheable.
Custom exception handlers must preserve those semantics.

Use TLS, trusted proxies, explicit allowed hosts and shared issuance/refresh
rate limits; the global HTTP limiter is disabled by default. Do not log tokens,
cookies or sensitive exception locals. JWT is signed, not encrypted, and
Bearer access can be replayed while valid. No absolute security guarantee or
sender-constrained token protocol is implied.

For key rotation, provision the new public key before switching issuance.
Keep the prior public key through its last access expiry plus skew, then
retire it on all workers. Do not reuse key IDs or signing keys across
algorithms/environments. Compromised keys require coordinated removal of trust,
not merely logout. Remote JWKS discovery and automatic key reload are not
implemented.

JWT continuation/revalidation for WebSockets, Realtime and long-lived streams
is outside this HTTP request profile. Do not retain a request identity forever
or serialize its bearer into a job. Independent resource servers skipping
current identity/authorization checks have different guarantees.

[JWT BCP](https://www.rfc-editor.org/rfc/rfc8725.html) ·
[Access profile](https://www.rfc-editor.org/rfc/rfc9068.html) ·
[Refresh protection](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14) ·
[Public tests](../../../../tests/auth/test_jwt.py) ·
[Configuration](configuration.md) · [Español](../es/jwt.md)
