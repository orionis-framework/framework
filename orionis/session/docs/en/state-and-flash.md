# User state and form flash data

[Session index](README.md) · [Español](../es/state-and-flash.md)

Use sessions for small preferences or temporary browser state. Data outlives one request object, but sessions are not permanent domain storage. Avoid passwords, secrets and complete ORM objects.

## Accessing state from a handler

```python
from orionis.http import response
from orionis.session.contracts.session import ISession


async def choose_theme(session: ISession):
    session.put("theme", "dark")
    return response.redirect("/settings", 303).withFlash("notice", "Theme saved")
```

The web middleware binds `ISession` in the active scope and attaches the
same object to `request.state.session` before CSRF checks and session
identity resolution. The `Session` facade from `orionis.support.facades`
uses that binding. Booting an application alone does not provide it to a
CLI job or a stateless API route. State methods are synchronous; see the
[API reference](api-reference.md) for return values.

```python
from orionis.session.session import Session

session = Session()
assert session.id is None and not session.started
assert session.get("theme", "system") == "system"
session.put("theme", "dark")
assert session.started and session.dirty
assert session.get("theme") == "dark"
```

Writing an equal value does not dirty the session. However, mutating a retrieved collection may change data without `put`; renewal conservatively treats mutable payloads. `all()` returns a shallow copy: nested values remain shared. A dictionary passed to `Session(data=...)` is retained by reference. Do not expose `all()` as a public response: it includes internal bags.

## POST, redirect, GET

`flash(key, value)` makes data readable in the current request and the next. At the next start, the manager removes the old bag and promotes the new one. Changes from this aging step are persisted even when the handler makes no further writes. This is neither a message queue nor indefinite persistence.

```python
from orionis.session.session import Session

session = Session()
session.flashInput(
    {"email": "ada@example.test", "password": "secret", "_csrf": "secret"}
)
session.flashErrors({"email": "Already registered"})
assert session.getOldInput("email") == "ada@example.test"
assert session.getOldInput("password") is None
assert session.getErrors() == {"email": ["Already registered"]}
```

Use `getFlash(key, default=None)` for flash, not `get(key)`. Reading flash
does not consume it; a value flashed again takes precedence over the old
value. `flashInput` excludes six **top-level, case-sensitive** names:
`_csrf`, `csrf_token`, `current_password`, `new_password`, `password`,
`password_confirmation`. It does not recursively redact values. Prefer
passing only form fields the next page needs.

`flashErrors` accepts a mapping or a validation exception. It extracts
`message` from structured details and returns lists of strings through
`getErrors()`; rule codes are not part of this presentation format.
Scalar `0` and `False` are preserved as text. A missing or `None` message
on a single failure object becomes an empty string. Repeated input/error
bags merge **within the current request**, replacing an existing field's
value rather than appending to it. They do not merge with last request's bag.

Response `withInput`, `withErrors` and `withFlash` queue data for middleware
to apply before saving; do not write it twice. With tracking enabled, a
`GET` or `HEAD` with a 2xx response that is neither AJAX nor requesting
JSON records `request.url` as the previous URL. This **is a write**: even
a read-only handler can result in a new session and cookie. Form submissions,
redirects and error responses do not replace the last successful page.
Use HTTP's redirect-back helpers rather than trusting an arbitrary `Referer`.

## Lifetime and testing

An isolated `Session()` can test value manipulation but does not demonstrate persistence between requests: that depends on the manager, cookies and store. Do not share the instance between concurrent requests. Read [stores](stores-and-concurrency.md) and [security](configuration-and-security.md).

Evidence: [Session](../../session.py), [flash](../../flash.py), [web middleware](../../../http/layer/web/start_session.py). Tests: [data](../../../../tests/session/test_session.py), [flash](../../../../tests/session/test_flash.py), [web persistence](../../../../tests/http/layer/web/test_session_persistence.py).
