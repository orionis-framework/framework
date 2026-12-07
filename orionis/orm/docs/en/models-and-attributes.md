# Models, attributes, and persistence

[ORM index](README.md) | [API reference](api-reference.md) | [Español](../es/models-and-attributes.md)

## Define an entity

A concrete model extends `Model` and declares columns using types exported by `orionis.orm`. This example runs without a database:

```python
from typing import ClassVar
from orionis.orm import Boolean, Integer, Model, String


class Article(Model):
    id = Integer().primary().autoIncrement()
    title = String(180)
    author_id = Integer().nullable()
    status = String(30).default("draft")
    internal_token = String(80).nullable()
    published = Boolean().default(False)
    timestamps = False
    fillable: ClassVar[list[str]] = ["title", "status", "published"]
    hidden: ClassVar[list[str]] = ["internal_token"]
    casts: ClassVar[dict[str, str]] = {"published": "bool"}
    appends: ClassVar[list[str]] = ["label"]

    def setTitleAttribute(self, value: str) -> str:
        return value.strip()

    def getLabelAttribute(self, value=None) -> str:
        return self.title.upper()


article = Article({"title": " Orionis ", "published": "yes"})
article.setAttribute("internal_token", "test-value")
assert article.title == "Orionis"
assert article.published is True
assert article.toDict()["label"] == "ORIONIS"
assert "internal_token" not in article.toDict()
assert article.only("internal_token") == {"internal_token": "test-value"}
assert article.isDirty("title")
```

At class definition time the ORM binds inline columns, including inherited
ones, to model attributes. Use `__abstract__ = True` for a base that declares
shared columns but is not queried directly. Declaring a model does not create
its table, and a column's storage default is not applied by the model
constructor. A declared but unloaded attribute reads as `None`.

| Class option | Default and behavior |
| --- | --- |
| `table` | `None`: convert the class name to snake case and pluralize it (`Article` → `articles`). An explicit inherited table name also applies. |
| `table_definition` | `None`: use inline columns. Otherwise supply a versioned [`TableDefinition`](schema-and-type-reference.md) shared with the migration. Do not mix it with inline declarations or conflicting `table`/`primary_key` values. |
| `primary_key`, `incrementing`, `uuids` | `None`, `True`, `False`. Without an explicit key, inline models use the first `.primary()` column or `"id"`. For a client-generated key, declare the column, set `uuids=True` and `incrementing=False`, and override `newUniqueId()` if UUID4 is not appropriate. |
| `connection` | `None`: use [default connection resolution](api-reference.md#configuration-and-connection-ownership). Set a registered name to route the model explicitly. |
| `timestamps`, `CREATED_AT`, `UPDATED_AT` | `True`, `"created_at"`, `"updated_at"`. Only declared columns are maintained. On insert, explicit attributes take precedence; on a dirty update, the ORM supplies the update timestamp unless it was changed explicitly. |
| `soft_deletes`, `DELETED_AT` | `False`, `"deleted_at"`. To enable [soft deletes](events-and-scopes.md#logical-deletion), also declare the deletion column. |
| `fillable`, `guarded`, `hidden`, `appends`, `casts` | Empty lists and an empty cast dictionary by default. Define the input and output policies explicitly as described below. |

`freshTimestamp()` uses the configured `app.timezone`. For example, in
`America/Bogota`, the instant `2026-11-24T02:00:00+00:00` is bound as local
`2026-11-23 21:00:00` for an offset-less datetime column and read back as
`2026-11-23T21:00:00-05:00`.

## Control input and output

The constructor, `fill(attributes)` and `await model.update(attributes)` apply
mass-assignment rules. A nonempty `fillable` allowlist takes precedence over
`guarded`, even over `"*"`. When `fillable` is empty, `guarded` blocks listed
columns or all columns with `"*"`. Unknown or disallowed columns raise
`MassAssignmentException`. With both lists empty, all declared columns are
assignable: validate and allowlist external input explicitly.

Direct column assignment (`article.status = "published"`) and
`setAttribute(key, value)` bypass mass-assignment rules. A mutator
`set<Name>Attribute(value)` returns the value to cast and store. A
`get<Name>Attribute(value)` accessor receives the stored value (or `None` for
a computed attribute) and returns the exposed value. Hydration applies casts,
not assignment mutators. Available casts are `int`, `float`, `bool`,
`datetime`, `date`, `time`, `json`, and `uuid`; `None` is not cast. Casts do
not replace validation or database constraints.

The `datetime` cast returns a `pendulum.DateTime` in the application timezone. It interprets naive values as application-local time and converts timezone-aware values and POSIX timestamps without changing the instant they represent.

The model infers temporal conversion for `DateTime`, `StrictTimestamp`, `Date`
and `Time`. `StrictTimestamp` preserves byte values such as SQL Server
rowversions. An explicit cast takes precedence for Python attribute values;
binding still follows the SQL column's storage policy. Calendar dates and
times of day retain their civil values. When given a `datetime`, `date` and
`time` extract the day or time in the application timezone. Offset-less
columns cannot distinguish both occurrences of a repeated local hour.

`toDict()` and `serialize()` apply accessors, omit `hidden` attributes and add
`appends`. Loaded relationships are separate: build a response explicitly
using [`getRelation()`](relationships.md#load-a-list-without-n1-queries).
`toJson(**kwargs)` uses that dictionary and defaults its JSON encoder's
`default` option to `str`. **`only(*keys)` and `exclude(*keys)` select stored
attributes without applying `hidden`, accessors, or `appends`.** Do not use
them as substitutes for safe serialization. Hiding a column neither encrypts
its value nor prevents queries.

## Save and update

After bootstrap and table creation, application code can accept the model declared above:

```python
async def publish(article: Article) -> bool:
    article.status = "published"
    article.published = True
    return await article.save()
```

`save()` inserts a new instance and may adopt the generated primary key; it
does not reload every server-generated value. An existing instance writes
only dirty attributes plus any managed update timestamp. An unchanged
instance returns `True` without issuing an update. If a before-event vetoes
the operation or an attempted update matches no row, it returns `False`.
`await Article.create({...})` returns the model even when `save()` was vetoed:
construct the model and check `await model.save()` when persistence must be
confirmed. See [the event order](events-and-scopes.md#listen-to-and-veto-persistence).

Models retrieved through a selected connection retain that exact connection for later instance writes. New instances use their model connection policy.

`find(id)` and `first()` return a model or `None`; their `OrFail` variants raise `ModelNotFoundException`. Instance `update({...})` returns a boolean; `delete()` returns a boolean and respects soft deletes. [Builder operations](querying.md) return counts and differ from each instance's lifecycle.

`getDirty`, `isDirty`, `isClean`, `getOriginal`, `wasChanged`, and `getChanges` describe changes before/after save. A newly assigned attribute is dirty even when it has no original value. `syncOriginal()` publishes a new original snapshot only after every value has been copied successfully. They are not optimistic locking: concurrent writers can overwrite changes. Use [transactions](../../../database/docs/en/transactions.md) and appropriate locks where the backend supports them.
