# Events, scopes, and soft deletes

[ORM index](README.md) | [API reference](api-reference.md) | [Español](../es/events-and-scopes.md)

These mechanisms add model behavior without repeating filters and checks in every consumer. They do not replace application authorization; raw table queries can bypass them.

## Centralize filters with scopes

A local scope is a static or class method named `scope<Name>`. Its fluent
name removes the prefix and starts lowercase. It takes the builder and any
scope arguments, modifies the builder synchronously, and does not replace
it with its return value:

```python
from orionis.orm import DateTime, Integer, Model, String


class Document(Model):
    id = Integer().primary().autoIncrement()
    title = String(180)
    status = String(30)
    deleted_at = DateTime().nullable()
    timestamps = False
    soft_deletes = True

    @staticmethod
    def scopePublished(query):
        query.where("status", "published")


plan = Document.published().toPlan()
assert len(plan.wheres) == 1
```

Inside an application with `documents` migrated, use
`await Document.published().get()`. The explicit alternative is
`query.scope("published", *args, **kwargs)`, also useful when a name
collides with a builder method. Import `ScopeNotFoundException` from
`orionis.orm.exceptions` to handle a missing local scope name.

Register global scopes with `Document.addGlobalScope(name, callback)`.
The synchronous callback receives and constrains the builder when the
plan is prepared. Use `withoutGlobalScope(name)` or
`withoutGlobalScopes(*names)` before the terminal; no names omits all
currently registered scopes for that builder. `removeGlobalScope(name)`
changes the class registry, not just one request. Use a new builder to
change policy after a terminal has prepared the original plan. If a scope
raises, its plan changes are discarded and execution can retry preparation.
External effects of the callback are not rolled back.

## Listen to and veto persistence

`registerEvent(event, listener)` registers a synchronous or async callable
that receives the model instance. Dispatch awaits awaitable results.

| Operation | Event order on success |
| --- | --- |
| Model retrieval | `retrieved` after hydration and before eager loading. |
| Insert through `save()` | `saving` → `creating` → `created` → `saved`. |
| Save an existing model | `saving` → `updating` → `updated` → `saved`, even if a clean save issued no SQL. |
| `delete()` or `forceDelete()` | `deleting` → `deleted`. |
| Instance `restore()` | `restoring` → `restored`. |

```python
def require_title(document: Document) -> bool:
    return bool(document.title and document.title.strip())


Document.registerEvent("saving", require_title)
```

Only `saving`, `creating`, `updating`, `deleting` and `restoring` allow
veto. Returning exactly `False` stops dispatch of that event and aborts the
operation. Check the boolean return of instance writes when persistence
matters; `Model.create()` returns the instance even after a veto.

Observers expose methods named after events and register through `Document.observe(observer)`. Passing a class instantiates it without arguments: build the object first when it requires dependencies. `flushEvents(event=None)` removes listeners and helps test isolation. Registrations are class-level and inherited when subclasses are created; do not repeatedly register listeners on every request.

If a write was attempted but matched no row, the instance operation
returns `False` without its after-events. Local attributes can still
reflect the attempted change. Listener exceptions propagate. After-events
run on operation success, not after an outer transaction commits; do not
assume a `created` listener proves the row has been committed. Plan external
effects with rollback and retry in mind. Bulk builder writes do not run
instance events.

## Logical deletion

Soft deletion requires **both** `soft_deletes=True` and a declared
deletion column, named `deleted_at` by default (`DELETED_AT` overrides it).
**Without that column, `delete()` deletes physically even when the flag
is set.** Declare it nullable and migrate the table accordingly. Inline
definitions are made nullable by the ORM; a shared definition with a
non-nullable deletion column raises `OrmConfigurationException`.

With the policy enabled, `await document.delete()` stamps the deletion
column instead of removing the row. Reads exclude those rows by default.
`withTrashed()` includes them, `onlyTrashed()` selects just them and
`withoutTrashed()` restores the default when composing a query.
`await document.restore()` clears the stamp; `await document.forceDelete()`
removes the row permanently. `document.trashed()` inspects local state.

Builder `restore()` and `forceDelete()` return counts without per-instance
listeners. `restore()` targets deleted rows and returns `0` if the model
does not soft delete. `forceDelete()` sets deletion visibility to include
all rows before applying filters. Do not rely on `onlyTrashed().forceDelete()`
to narrow a fresh builder: add an explicit `whereNotNull("deleted_at")`
and the intended identity or business filters. `DB.table("documents")`
sees deleted rows unless explicitly filtered.

## Verify rules

Test veto, exception, and success paths separately. Verify ordinary queries exclude deleted rows and administrative access requires an explicit choice. If a scope separates organizations, also test raw queries and writes: a scope is not a database security boundary.
