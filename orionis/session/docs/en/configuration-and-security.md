# Cookies, renewal and secure lifecycle

[Session index](README.md) · [Español](../es/configuration-and-security.md)

Configure sessions in `config/session.py`. Frozen configuration validates names, cookie policy, driver and intervals at boot. Environment values are read when bootstrap is constructed; changing an already running worker's environment is not per-request reconfiguration.

| Field / environment variable | Default | Effect |
|---|---|---|
| `driver` / `SESSION_DRIVER` | `"memory"` | Select `memory`, `file`, `cache` or `database`. |
| `lifetime` / `SESSION_LIFETIME` | `120` minutes | Server lifetime measured from persistence, not from ID creation. |
| `expire_on_close` / `SESSION_EXPIRE_ON_CLOSE` | `False` | When true, omit cookie Max-Age; server expiry still applies. |
| `renewal_interval` / `SESSION_RENEWAL_INTERVAL` | `0` seconds | Minimum interval for unchanged scalar-only sessions. |
| `track_previous_url` / `SESSION_TRACK_PREVIOUS_URL` | `True` | Track eligible web navigation. |
| `cookie`, `path`, `domain` / `SESSION_COOKIE`, `SESSION_PATH`, `SESSION_DOMAIN` | `"sessionid"`, `"/"`, `None` | Cookie name, path and domain. `None` omits Domain (host-only). |
| `secure`, `http_only` / `SESSION_SECURE`, `SESSION_HTTP_ONLY` | `False`, `True` | Secure and HttpOnly cookie attributes. |
| `same_site`, `partitioned` / `SESSION_SAME_SITE`, `SESSION_PARTITIONED` | `"lax"`, `False` | `lax`, `strict` or `none`; optionally emit Partitioned. Not a server-side user partition. |
| `files` / `SESSION_FILES` | `"storage/framework/sessions"` | File directory; relative paths resolve under the application root. Provide a directory when selecting `file`. |
| `connection`, `table` / `SESSION_DB_CONNECTION`, `SESSION_DB_TABLE` | `None`, `"sessions"` | SQL connection (default when omitted) and table. |
| `cache` / `SESSION_CACHE_STORE` | `None` | Named cache repository or the cache manager's default. |

Use Secure on production HTTPS. The configuration rejects `same_site="none"`
without `secure=True`. For partitioned or prefixed cookies, configure the
attributes required by the browser; emitting an attribute does not prove a
browser accepted it. `path` must begin with `/`; an explicit domain must be
nonblank, with no leading, trailing or consecutive dots. Flags must be bools.
`lifetime` must be a positive integer; `renewal_interval` must be an integer
from zero to `lifetime * 60 - 1`. Invalid settings raise `TypeError` or
`ValueError` during configuration.

```python
from orionis.foundation.config.session import Session as SessionConfig

config = SessionConfig(
    driver="memory",
    lifetime=120,
    renewal_interval=300,
    secure=True,
    http_only=True,
    same_site="none",
)
assert config.renewal_interval == 300
```

## When a save renews the session

The following rules describe the ordinary manager. With
[guarded sessions](stores-and-concurrency.md#applications-with-page-routes),
page visits compare nested JSON before deciding to renew. Without a
positive interval they refresh unchanged records halfway through the
lifetime, avoiding a write and Set-Cookie on every auxiliary GET.
A positive interval takes precedence. Guarded web requests retain
renewal on every save at interval zero.

With interval `0`, every started, non-invalidated session is persisted on
save, even a clean restored session. With a positive interval, the manager
can skip **both** the store update and `Set-Cookie` if a restored session is
clean and its renewal is not due. The deadline is checked when saving the
response, not when the request arrived. For a lifetime of 120 minutes and an
interval of 300 seconds, a clean scalar read two minutes after persistence
does not extend the original expiry. A save five minutes after persistence
renews the record and cookie together (unless revoked).

The optimization accepts only exact top-level `None`, `bool`, `bytes`,
`float`, `int` and `str` values. Any other type, including a tuple or nested
collection, requires conservative persistence; in-place mutations need not
set `dirty`. New sessions, writes, flash aging and rotation also bypass the
skip. Invalidation takes precedence. Closing the browser does not itself
delete the record, even when the cookie has no Max-Age.

## Rotating after privilege changes

```python
from orionis.session.session import Session

session = Session()
session.put("account", 7)
old_id = session.id
session.regenerate()
assert session.wantsRegenerate
assert session.id == old_id
session.invalidate()
assert session.invalidated
```

`regenerate()` requests rotation; the identifier does not change immediately. The manager deletes the old record before persisting the replacement when saving the response; these are separate store operations, not a transaction across both identifiers. Auth login already integrates rotation: do not build a parallel flow that bypasses its context. `invalidate()` clears data and requests record deletion/an expired cookie. Expiration preserves the configured path, domain, Secure, HttpOnly, SameSite and Partitioned attributes, including secure cookie prefixes and partitioned sessions. `clear()` only removes values; it is not secure logout.

## Recovery and failures

Missing, malformed or expired cookies and corrupt records produce a fresh lazy session. Invalid IDs never reach storage. Storage errors are not silently converted into cookies promising nonexistent persistence; inspect `SessionStorageException` and backend errors.

`SessionManager.start(request)`, `save(response, session)` and `abort(session)`
are asynchronous infrastructure operations owned by web middleware. A
downstream exception rendered into a response can still persist flash or
invalidation. If the flow instead exits with an unhandled error or cancellation
after start, middleware calls `abort`: it deletes an existing ID only for a
pending invalidation or regeneration, without issuing a cookie or saving
ordinary edits. It is not a transaction rollback.

Do not share `Session` objects across requests or assume HttpOnly prevents CSRF. Keep [CSRF protection](../../../http/docs/en/middleware-and-security.md) and use [Auth](../../../auth/docs/en/README.md) for identity. Sessions do not automatically encrypt each storage payload.

Evidence: [configuration](../../../../config/session.py), [manager](../../manager.py), [session lifecycle](../../session.py). Tests: [manager](../../../../tests/session/test_manager.py), [renewal](../../../../tests/session/test_renewal.py), [foundation config](../../../foundation/config/session/entities/session.py).
