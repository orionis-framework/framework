# ORM API reference

[ORM index](README.md) | [Español](../es/api-reference.md)

## Public imports

| Import from | Use |
| --- | --- |
| `orionis.orm` | `Model`, `ModelQueryBuilder`, `ConnectionResolver`, `Collection`, `ModelCollection`, `Paginator`, relation types (`Relation`, `HasOneRelation`, `HasManyRelation`, `BelongsToRelation`, `BelongsToManyRelation`), [column types](schema-and-type-reference.md) and the common ORM exceptions. |
| `orionis.orm.schema` | `TableDefinition`, `ColumnDefinition`, `ColumnOptions`, `ForeignReference`, `CompositeForeignKey`, `UniqueConstraint`, `TableIndex` and the column types. |
| `orionis.orm.factories` | `Factory`, `Sequence`, the `Fake`, `UniqueFake` and `OptionalFake` views, and factory exceptions. |
| `orionis.orm.exceptions` | All ORM exceptions, including `ScopeNotFoundException`, which is not re-exported by `orionis.orm`. |
| `orionis.support.facades` | `DB` for table queries and transactions; `Schema` for DDL. Here `DateTime` is the application clock; `orionis.orm.DateTime` is a column declaration. |

Use `Model.query()`, `DB.table(...)` and model relationship methods rather
than constructing builders or relations directly. The typing contracts for
[shared clauses](../../contracts/base_builder.py),
[model queries](../../contracts/builder.py),
[table queries](../../contracts/raw_builder.py) and
[pivot operations](../../contracts/belongs_to_many_relation.py) are useful
when writing typed integrations. Model classes forward only the entry points
listed in the [model query stub](../../_model_queries.pyi) plus declared local
scopes, not every builder method. Use `Model.query()` when in doubt.

## Configuration and connection ownership

There is no separate ORM configuration. The database provider creates a
`ConnectionManager` from `database.default` and `database.connections` and
installs it in `ConnectionResolver` at boot. The ORM provider binds the `DB`
gateway as a singleton; each `DB.table(...)` call creates a fresh builder.
Database compiles plans and schema definitions with SQLAlchemy Core; driver
selection, checkout and disposal belong to Database. See
[connections](../../../database/docs/en/connections.md) and
[backend capabilities](../../../database/docs/en/dialects-and-production.md).

`Model.connection` defaults to `None`. Set it on the class for a named
connection, or select one for a single query with
`Model.query().adoptConnection(name)`. `Model.getConnection()` resolves the
class's connection and can be overridden if the application owns that policy.
Hydrated instances keep the connection that read them for subsequent writes.
An unqualified resolver or `DB` call in a migration uses that migration's
connection. An explicit name takes precedence. `DB.connection(name)` returns
a scoped gateway without changing the singleton or the application's default.
Use `ConnectionResolver.setManager(manager)` only for standalone setup or
isolated tests, not for per-request routing.

Temporal values use `app.timezone`; factories read `app.locale` when
`locale` is omitted. See the [model options](models-and-attributes.md) and
[factory options](factories-and-testing.md) for their defaults and overrides.

## Model operations

| Call | Result |
| --- | --- |
| `Model(attributes=None)` / `model.fill(attributes)` | Unsaved instance / same instance. `attributes` is a dictionary of declared, mass-assignable columns. |
| `Model.query()` | Fresh `ModelQueryBuilder` for the model. Use the builder even when the class does not forward a particular method. |
| `await Model.all()` / `await Model.first()` / `await Model.find(key)` | `Collection` of models / model or `None` / model or `None`. |
| `await Model.firstOrFail()` / `await Model.findOrFail(key)` | Model or `ModelNotFoundException`. |
| `await Model.create(attributes)` | Model; a veto can leave it unsaved. |
| `await model.save()` / `await model.update(attributes)` | `bool`; `False` for a veto or a dirty update that matched no row. A clean save succeeds without an update. |
| `await model.delete()` / `await model.restore()` / `await model.forceDelete()` | `bool`. See [lifecycle and deletion](events-and-scopes.md) for the conditions and events. |
| `await Model.destroy(*keys)` | Number of affected rows; bulk deletion by primary key. No keys returns `0`. |
| `model.getAttribute(key, default=None)` / `model.setAttribute(key, value)` | Attribute through its accessor / `None` after assignment, with mutator and cast. |
| `model.hasAccessor(key)` | Whether an accessor is defined for the attribute. |
| `model.getOriginal(key=None, default=None)` / `model.syncOriginal()` | Copied snapshot or value / same instance with its current attributes as the new snapshot. |
| `model.isDirty(*attributes)` / `model.isClean(*attributes)` / `model.wasChanged(*attributes)` | `bool`. `getDirty()` and `getChanges()` return dictionaries. |
| `model.toDict()` / `model.serialize()` / `model.toJson(**kwargs)` | Visible serialized attributes (`dict`, `dict`, `str`). Loaded relationships are separate. |
| `model.getRelation(name, default=None)` / `model.relationLoaded(name)` | Stored result or default / `bool`, without a query. See [relationship signatures and results](relationships.md). |
| `model.setRelation(name, value)` | Same instance after storing an already resolved relationship. It does not write to the database. |

## Database gateway and results

| Call | Result |
| --- | --- |
| `DB.table(name, *, alias=None, connection=None)` | Fresh `IRawQueryBuilder`. `name` is a string or `TableDefinition`. |
| `DB.connection(name=None)` / `await DB.resolve()` | Scoped or resolved `IQueryBuilder` gateway, not an engine or a physical checkout. |
| `DB.getDefaultName()` / `DB.setDefaultName(name)` | Configured default name / `None` after changing the manager's default for all its consumers. |
| `await DB.select(sql, bindings=None, name=None)` | `list[dict]` for handwritten SQL; use named placeholders such as `:status` with a bindings dict. |
| `await DB.execute(sql, bindings=None, name=None)` / `await DB.statement(sql, bindings=None, name=None)` | Affected row count / success boolean for handwritten SQL. |
| `async with DB.transaction(name=None): ...` | Transaction context. Keep work in the owning task and on the same connection. `beginTransaction(name=None)`, `commit(name=None)` and `rollback(name=None)` are the async manual alternatives. |

See the [facade signatures](../../../support/facades/db.pyi) and the
[query guide](querying.md#results-and-pagination) for builder terminals and
pagination. `ModelCollection` is an alias of the framework `Collection`, not a
second container type. Iterate, call `len()`, or use `first()`/`isEmpty()`
without another query. `all()` exposes the backing data shape; `serialize()`
returns a list and uses a model's `serialize()` for model items. See the
[collection API](../../../support/types/collection.py) for its transformations.

## Errors and failure signals

| Error | Meaning |
| --- | --- |
| `OrmConfigurationException` | No resolver manager, or invalid model configuration (for example a conflicting shared table definition). |
| `MassAssignmentException` | A supplied attribute is unknown or disallowed for mass assignment. |
| `InvalidQueryException` | Invalid builder arguments, such as an invalid page or a chunk query without ordering. A nonpositive or non-integer chunk size raises `ValueError` instead. |
| `ModelNotFoundException` | A model lookup using `firstOrFail()` or `findOrFail()` did not match. |
| `ScopeNotFoundException` / `RelationNotFoundException` | Unknown named scope via `scope(...)` / invalid eager-load name when there are models to load. |
| `OrmException` | ORM error base; also used for unsupported cast and event names. |
| `ConnectionNotFoundException`, `MissingDatabaseDependencyException`, `QueryException` | Database-layer errors: unknown connection, unavailable dialect or driver, or SQL compilation/execution failure. Import from `orionis.database`. |

Callback errors can propagate unchanged. Do not treat a veto, `None` from a
lookup, or an affected-row count of zero as a SQL exception. Factory errors
have a [separate hierarchy](factories-and-testing.md#generate-incrementally).
