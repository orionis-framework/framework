# Session API reference

[Manual](README.md) · [Español](../es/api-reference.md)

## Imports and ownership

| Import | Use |
| --- | --- |
| `from orionis.session.contracts import ISession, ISessionStore` | Inject `ISession` into handlers. `ISessionStore` is the async persistence contract. |
| `from orionis.support.facades import Session` | Access the already-bound request session, not a global store. `Session.scopedInstance()` and `await Session.resolve()` return that instance; missing or closed scope raises `RuntimeError`. |
| `from orionis.session.session import Session` | Construct standalone state, e.g. for a unit test. This does not bind it to a request or persist it. |
| `from orionis.foundation.config.session import Session as SessionConfig` | Configure behavior, not data. See [field defaults](configuration-and-security.md). |
| `from orionis.session.manager import SessionManager` | Infrastructure coordinating a request's session with a store and the outgoing cookie. |

`Session(id=None, data=None, *, started=False, is_new=True)` starts with no
ID and clean state. A supplied dictionary is used by reference. Leave ID and
flags to the manager in applications. Properties are synchronous and read-only:
`id` is `str` or `None`; `started`, `dirty`, `invalidated`, `isNew` and
`wantsRegenerate` are booleans. `started` is not proof of persistence.

## Request data

All methods in this table are synchronous, on either the injected session or
the scoped facade. Mutators return `None`; do not chain them.

| Call | Behavior |
| --- | --- |
| `get(key, default=None)` / `has(key)` | Stored value or default / key presence, even if its value is `None`. No activation. |
| `put(key, value)` / `forget(key)` | Set a value / remove it if present. A changed write activates a lazy session and allocates its ID; an equal value is a no-op. |
| `clear()` / `all()` | Remove all data without requesting revocation / return a shallow dictionary copy, including reserved values. |
| `flash(key, value)` / `getFlash(key, default=None)` | Store in the new flash bag / read new before old, or default. Reads do not consume the value. |
| `flashInput(values)` / `getOldInput(key, default=None)` | Merge filtered form input from a mapping / read one old-input field. |
| `flashErrors(errors)` / `getErrors()` | Merge field messages from a mapping or validation exception / return `dict[str, list[str]]` (empty if no usable bag). Unsupported error inputs raise `TypeError`. |
| `setPreviousUrl(url)` / `getPreviousUrl(default=None)` | Store the string / return it or the default. The setter is not URL validation. |
| `regenerate()` / `invalidate()` | Request a fresh ID at save, preserving data / clear data and request revocation and cookie expiry. Neither performs store I/O itself. |

Use the [state and flash guide](state-and-flash.md) for redirect helpers and
old-input filtering. Avoid application keys used by framework flash, CSRF,
identity or navigation state.

## Infrastructure

`SessionManager(app, cache)` selects one store using the application's session
configuration. `tracksPreviousUrl` exposes the configured flag. In a web
pipeline, let middleware call these methods:

- `await start(request) -> Session`: restore a live record or return fresh lazy
  state, age flash and bind `ISession`. An unknown ID is not reused for new state.
- `await save(response, session) -> None`: invalidate, rotate, persist or skip
  renewal as appropriate; update the response cookie only where required.
- `await abort(session) -> None`: handle pending revocation on an exceptional
  exit; do not use as a general save or undo operation.

`SessionRecord(id, data, expires_at)` is a mutable dataclass from
`orionis.session.entities.record`. It expects a string ID, a data dictionary
and an offset-aware `datetime`; a naive expiration raises `ValueError`.
It represents the same instant in the application timezone.

| Async store method | Result |
| --- | --- |
| `read(session_id)` | `SessionRecord` or `None` when unavailable. |
| `write(record)` | `None`; create or overwrite, used for a new ID. |
| `update(record)` | `bool`; replace only a live record. Never substitute `write()` when this returns `False`. |
| `delete(session_id)` | `True` if removed, `False` if already absent. |
| `gc()` | `None`; backend-specific expiry cleanup. |

Store constructors live in their defining modules under `orionis.session.stores`:
`memory.MemorySessionStore()`, `file.FileSessionStore(directory: Path)`,
`cache.CacheSessionStore(cache, store=None)` and
`database.DatabaseSessionStore(connection, table="sessions")`.
The SQL store additionally provides `await migrate() -> None`. See
[storage semantics](stores-and-concurrency.md) before choosing or implementing one.

`SessionStorageException` extends `SessionException` (both in
`orionis.session.exceptions`). For example, an invalid identifier passed
directly to the file store raises the former. It is not a universal wrapper:
filesystem, lock, codec, cache and SQL errors can propagate from their
respective backends. Distinguish such failures from a legitimate `None`
on read or `False` on conditional update.
