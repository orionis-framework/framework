# Remember-me, password recovery and email verification

Remember-me restores a browser login. A password-reset link authorizes a password
change, and a verification link activates the account. Each uses its own credential
and lifecycle. [Identity and sessions](identity-and-session.md) · [Auth configuration](configuration.md)

## Remember a browser

Call `await Auth.attempt(credentials, remember=True)` in a web request after
validating the submitted form. `remember` is keyword-only and defaults to `False`.
Orionis verifies the password and requires `active is True` before issuing the
credential. The built-in model provider requires the identity's application
migration to include a nullable `remember_token` column. A custom
`IIdentityProvider` can implement the optional async
`updateRememberToken(identity, expected, token) -> bool` hook. The update must
atomically check the expected stored token and current password, and require an
active identity when writing a non-null credential.

The web response sends an `HttpOnly` cookie with `SameSite=Lax`, `Path=/` and
`Cache-Control: no-store` on the response. With `auth.remember.secure=True`
(the default), the cookie is `Secure`. In this mode, issuance raises
`AuthException` on an insecure request and restoration over HTTP is skipped.
Issuance also raises `AuthException` if the provider cannot persist the
credential. The remember cookie needs a different name than the session cookie.

The store keeps one credential digest per identity, bound to the password hash
and original expiration. A later opt-in replaces the previous remembered
credential. Restoring a login rotates the credential atomically and opens a fresh
session without extending the original deadline. The guard rejects missing or
inactive identities, malformed or expired credentials, a changed password and
rotation failures. A successful password login with `remember=False`, or an
authenticated web logout, requests revocation of the remembered credential and
expires the browser cookie. An existing session checks its stored password
fingerprint and rejects an identity whose explicit `active` attribute has ceased
to be `True`.

## Reset a password through `PasswordBroker`

Import `PasswordBroker` from `orionis.auth.passwords.broker` and receive it through
dependency injection in a booted application. The built-in broker resolves the
configured ORM identity model, uses its mapped email and password fields, and
depends on the application's `IQueryBuilder` and `IHashManager`. It selects the
model's connection from the injected gateway, falling back to that gateway's
default connection. Prepare the reset and personal-token tables there when the
reset flow needs them. `auth:migrate` creates missing framework storage on the
default SQL connection, while the identity table and its columns are defined by
application migrations. [Storage preparation](configuration.md)

| Async method | Result |
| --- | --- |
| `issue(email: str) -> tuple[Model, str] \| None` | Return the identity and one-time plaintext token. Return `None` for an unknown address, a request in the cooldown, or a competing issuance. The caller owns private delivery. |
| `valid(email: str, token: str) -> bool` | Check whether the link currently resolves to an identity. The token stays available to other requests. |
| `reset(email: str, token: str, password: str) -> Model \| None` | Consume the link and return the refreshed identity on success. Return `None` for an invalid or stale link or if a concurrent change prevents updating the account. The plaintext `password` is hashed by the broker. |

The broker normalizes email with `strip().lower()`, stores a digest of the token
and binds it to the account ID and current password hash. A replacement issued
after the cooldown invalidates the old link, and a consumed record retains its
issuance timestamp for throttling. Expiration is in minutes, and the per-address
cooldown is in seconds. `valid` is a read-only check for form display. Use `reset`
to perform the write because a link can expire, be consumed, or become stale
between calls. Validate your application's password requirements before calling
the broker. Hashing and database errors can propagate.

The following helper belongs in an application controller or service. Call it
after validating the submitted password and while handling the reset link. The
arguments are the injected broker and validated form values.

```python
from orionis.auth.passwords.broker import PasswordBroker


async def reset_password(
    broker: PasswordBroker, email: str, token: str, password: str
) -> bool:
    identity = await broker.reset(email, token, password)
    return identity is not None
```

The broker hashes before opening the transaction. In the transaction it consumes
the token, conditionally replaces the same identity's previous password hash,
clears `remember_token` if mapped, and revokes personal tokens if the model
implements `IAuthorizable`. On a configured JWT issuer, the same transaction
revokes the owner's refresh families for its trust profile. Existing access JWTs
can remain usable until expiry plus leeway. [JWT lifecycle](jwt.md)

The broker reads the updated identity before committing and
returns the freshly loaded model with the committed hash. If the account changes
or disappears during the transaction, the broker rolls back and returns `None`.
The reset reads and writes use the same gateway connection, even when the global
ORM resolver changes. Existing sessions fail their password fingerprint check
on later resolution, while normal session-store expiration handles physical removal.

## Register the built-in web routes

Declare `Route.auth()` once from a registered web route file. The synchronous
helper returns `None` and raises `ValueError` outside that route context. The web
pipeline adds session and CSRF middleware. The three optional controller
arguments each default to `None` and replace their route family independently.
Preserve the action names in the table when replacing a controller.

```python
from orionis.support.facades import Route


Route.auth()
```

| Controller argument | Paths, actions and route names | Access |
| --- | --- | --- |
| `login_controller` | GET `/login` → `index`. POST `/login` → `login` (`login`). POST `/logout` → `logout` (`logout`). | Login requires a guest. Logout requires an authenticated session. |
| `register_controller` | GET `/sign-up` → `index`. POST `/sign-up` → `register` (`register`). GET `/verify-email` → `verifyEmail` (`verify-email`). | Sign-up requires a guest. Verification accepts guests and authenticated browsers. |
| `forgot_password_controller` | GET `/forgot-password` → `index`. POST `/forgot-password` → `sendResetLinkEmail` (`forgot-password`). GET `/reset-password` → `showResetForm` (`password.reset`). POST `/reset-password` → `resetPassword` (`password.update`). | Guest routes. |

### Recovery responses and mail

The built-in forgot-password controller returns the same redirect and public
receipt for valid requests, then checks the account and sends the reset link
in a response background task. A successful reset redirects to login and queues
a confirmation email. Both mail actions are process-local. A stopped process can
prevent delivery. Use the [background task guide](../../../background/docs/en/README.md)
for response hooks and the [queue guide](../../../queues/docs/en/README.md) for
durable work. The default reset pages send `Cache-Control: no-store`,
`Referrer-Policy: no-referrer` and `X-Robots-Tag: noindex, nofollow`. Keep CSRF and
request-rate controls when replacing the handlers. Return a uniform public receipt
for link requests and keep link tokens and passwords out of logs and flashed input.

### Built-in registration and verification

The built-in registration controller resolves the ORM model in `auth.identity.model`
when it handles a registration or verification. The default is `app.models.user.User`.
It uses the application's migrations, views, hashing and mail setup. Its transaction
runs on the model's connection and rolls back on failure, cancellation or a model persistence veto. Ordinary
failures go to the failure runtime and render a generic form error. If `User`
uses the `MustVerifyEmail` marker, the controller writes the new identity as
inactive and sends verification after commit. The marker is importable from
`orionis.auth`.

The verification endpoint decrypts the identifier and loads the account. For an
unverified account it sets `active=True` and `email_verified_at`, then renders
the result when persistence succeeds. It reports an invalid or already verified
result where applicable. A model veto raises `RuntimeError`. This flow activates
the account without logging it in. The built-in link has no dedicated expiration
or single-use credential record. Applications that require either must implement
the policy in their verification flow.

[Public API](api-reference.md) · [Remember service](../../remember.py) · [Password broker](../../passwords/broker.py) · [Default route registration](../../../http/routes/auth.py) · [Registration controller](../../../http/default/controllers/register_controller.py) · [Recovery controller](../../../http/default/controllers/forgot_password_controller.py) · [Remember tests](../../../../tests/auth/test_remember.py) · [Password reset tests](../../../../tests/auth/test_password_reset.py) · [Controller override tests](../../../../tests/auth/test_auth_routes.py) · [HTTP pages](../../../http/docs/en/default-responses.md)
