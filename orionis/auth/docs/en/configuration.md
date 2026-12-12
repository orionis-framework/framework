# Auth configuration and storage

The core `auth` section is a typed `Auth` configuration entity. Import it and
the nested types from `orionis.foundation.config.auth`. The entity is separate
from the operational `Auth` facade in `orionis.support.facades`.

## Apply settings during bootstrap

For the stock application, set the relevant variables in its environment
or update its discovered `config/auth.py`. Applications without a discovered
override can call `app.withConfigAuth(...)` before creating the application.
On a fresh load, the application merges programmatic options before discovered
configuration values, which take precedence for fields they supply. A cached
compiled bootstrap already has its settings. Rebuild or invalidate that
snapshot when deploying a change, then restart workers. Shared services read
some options at construction, so plan configuration changes at startup
instead of assuming a write to `app.config()` updates existing guards.

`Auth` takes keyword options. Its nested sections accept their configuration
entity or a dictionary, which it converts to the corresponding entity.
Types and values are validated during construction. This example checks the
entity without opening a database connection or booting an application.

```python
from orionis.foundation.config.auth import Auth, SessionAuth

settings = Auth(
    default=" TOKEN ",
    session=SessionAuth(redirect_to=None),
    tokens={"expiration": 30},
)

assert settings.default == "token"
assert settings.toDict()["tokens"]["expiration"] == 30
assert settings.toDict()["session"]["redirect_to"] is None
```

## Settings and defaults

The table gives the core fallbacks and notes where the stock application
template differs. The listed environment variables can override those
fallbacks.

| Setting | Environment variable | Fallback | Meaning and validation |
| --- | --- | --- | --- |
| `auth.default` | `AUTH_GUARD` | `session` | Fallback for `Auth.guard()` and unpinned middleware. Accepts session, token or enabled jwt, normalized by case and surrounding whitespace. Web keeps session; API uses its own selection. |
| `auth.api_guard` | `AUTH_API_GUARD` | `token` | API resolver: token or enabled jwt. A non-public API route can override it with `.authGuard(...)`. |
| `auth.jwt` | `AUTH_JWT_*` | Disabled | Each field has its own variable. For all 16 names, defaults and dotenv examples, see the [JWT configuration guide](jwt.md#install-and-configure). |
| `auth.identity.model` | `AUTH_MODEL` | `app.models.user.User` | Nonempty dotted path with identifier components. The provider checks that the resolved class is a concrete ORM model implementing `IAuthenticatable`. |
| `auth.identity.username` | `AUTH_USERNAME` | `email` | Nonblank username field in the native provider's credential mapping and ORM lookup. |
| `auth.session.key` | `AUTH_SESSION_KEY` | `_auth_identifier` | Nonblank session key for the authenticated identifier. |
| `auth.session.redirect_to` | `AUTH_REDIRECT_TO` | Core `None`; stock `/login` | String target for eligible browser guests or `None` for HTTP 401. An empty string also disables the redirect in middleware. |
| `auth.session.home` | `AUTH_HOME` | `/home` | Nonblank redirect control for the stock login controller and guest-only routes. |
| `auth.tokens.table` | `AUTH_TOKEN_TABLE` | `personal_access_tokens` | Nonblank table name for personal access tokens. |
| `auth.tokens.expiration` | `AUTH_TOKEN_EXPIRATION` | `None` | Positive integer minutes, or no default expiration. An explicit `expires_at` at creation supplies the individual deadline. |
| `auth.tokens.secret_bytes` | `AUTH_TOKEN_SECRET_BYTES` | `40` | Integer from 32 to 128 inclusive. Controls how many random bytes are used for a newly generated secret. |
| `auth.passwords.expiration` | `AUTH_PASSWORD_RESET_EXPIRATION` | `60` | Positive integer minutes for password-reset tokens. |
| `auth.passwords.throttle` | `AUTH_PASSWORD_RESET_THROTTLE` | `60` | Minimum time between reset credential issuances for a normalized email, in positive integer seconds. |
| `auth.passwords.table` | `AUTH_PASSWORD_RESET_TABLE` | `password_reset_tokens` | Nonblank table name for password-reset state. |
| `auth.remember.cookie` | `AUTH_REMEMBER_COOKIE` | `orionis_remember` | Nonempty ASCII letters/digits, `_` and `-`. It must differ from the session cookie name. |
| `auth.remember.lifetime` | `AUTH_REMEMBER_LIFETIME` | `43200` | Positive integer minutes for a remember-me credential. |
| `auth.remember.secure` | `AUTH_REMEMBER_SECURE` | `True` | Boolean controlling the Secure cookie flag and HTTPS issuance. The `__Host-` and `__Secure-` prefixes require `True`. |

The native provider always reads the submitted password under `password`.
`Authenticatable.AUTH_PASSWORD` is the model class attribute naming its
stored hash column. If you change `AUTH_USERNAME`, supply the new field in
your login handler. The stock login form and controller use `email`, and
the native reset broker also uses `email` for its lookup.

The regular session cookie, store and lifetime are configured in the session
subsystem. The login guard uses the application's HTTP CSRF settings for
token rotation. The built-in reset controller builds links from
`request.baseUrl`. Configure request hosts and trusted proxies through the
HTTP subsystem. [Sessions](../../../session/docs/en/README.md) ·
[HTTP middleware and security](../../../http/docs/en/middleware-and-security.md) ·
[Account recovery](account-recovery.md)

## Prepare authentication storage

For a new database, run the application migrations from the project root,
prepare framework auth storage, and then seed application roles and permissions.

```shell
orionis migrate
orionis auth:migrate
orionis seed
```

By default, `auth:migrate` prepares seven tables on the application's default SQL
connection. It creates `permissions`, `roles`, `model_has_permissions`,
`model_has_roles` and `role_has_permissions` plus the configured access-token
and password-reset tables. The connection applies its configured table prefix
and must enforce unique constraints. Table names must be distinct ignoring
case. The command returns `0` on success or `1` on connection or schema
failures caught as database exceptions.

Existing tables and records are preserved. Keep the identity model and
its migration, capability names, role assignments and policies in the
application. Application migrations track their own history, and seeders
run as a separate step. If stores use other connections, prepare the
required tables on the connections those services actually use. For example,
the native password broker uses the identity model's connection when
specified and needs its reset and access-token tables there.
An enabled JWT issuer additionally prepares its two refresh tables on
`auth.jwt.connection`. Access tokens are never stored. See [JWT storage](jwt.md).
[Storage preparation and upgrades](../../../database/docs/en/migrations-and-seeders.md#prepare-framework-storage-tables) ·
[`auth:migrate` implementation](../../../console/commands/auth/migrate.py)

[English index](README.md) · [Core config types](../../../foundation/config/auth/__init__.py) ·
[Stock configuration](../../../../config/auth.py) · [Configuration tests](../../../../tests/auth/test_config.py)
