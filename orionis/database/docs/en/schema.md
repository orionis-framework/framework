# Create database schemas

Use the schema service for table creation and removal. A model declares metadata independently of its physical table. Both the fluent declaration and a versioned `TableDefinition` reach the same connection and SQL compiler. See the [API reference](api-reference.md) for signatures and public imports.

The application registers the schema service on first resolution. Use the
`Schema` facade or `await app.make(ISchema)`. Before the first resolution,
`app.bound(ISchema)` can return `False`. Each resolution creates a fresh
instance so connection choices stay local to each operation.

## Declare a table in a booted application

Import the `Schema` facade from `orionis.support.facades`. Use `async with Schema.create(name)` to resolve the service, collect declarations in a `Blueprint`, and apply DDL when the body exits successfully. An exception in the body propagates and discards that declaration. A `TableCreation` context rejects overlapping entries with `RuntimeError`. Reentering it after exit starts a fresh declaration.

```python
from orionis.support.facades import Schema


async def create_projects() -> None:
    async with Schema.create("projects") as table:
        table.id()
        table.string("name", 120)
        table.string("slug", 160)
        table.boolean("active").default(True)
        table.timestamps()
        table.unique("slug")
        table.index("active")


async def drop_projects() -> bool:
    return await Schema.drop("projects")
```

The concrete service is `orionis.database.schema.schema.Schema` and implements `ISchema`. Its `create(name)` method is synchronous and returns a `TableCreation` async context manager. In the application container the service has a transient lifetime, so each facade resolution gets its own connection selection.

## Declare columns, defaults, and constraints

A blueprint records calls to the column factories exposed by `Column`, such as `id()`, `integer(name)`, `string(name, length=255)`, `boolean(name)`, `dateTime(name, timezone=False)`, and `uuid(name)`. `id(name="id")` declares an auto-incrementing big-integer primary key, with an `INTEGER` type variant for that key on SQLite. These factories return a `ColumnDefinition` with fluent modifiers such as `.nullable()`, `.primary()`, `.autoIncrement()`, `.unique()`, `.index()`, `.foreign("users.id")`, and `.comment(text)`.

`timestamps()` adds nullable `created_at` and `updated_at` date-time columns. Set `timezone=True` to request a timezone-aware type where the backend supports it. Declare defaults for either column explicitly when the database should assign a value.

`.default(value)` stores a client-side default and also emits a server default for a non-`None` static value. A callable default runs on the client. `.defaultRaw(sql)` takes a fixed SQL expression that the database evaluates when an insert omits the column. Supply the expression alone and use trusted SQL. Examples are `SYSDATE` for Oracle `DATE`, `CURRENT_TIMESTAMP(6)` for MySQL or MariaDB `DATETIME(6)`, and `CURRENT_TIMESTAMP` for SQLite. The last default declaration takes effect.

Use `primaryKey("project_id", "tag_id")` for a composite key. Declare one primary-key strategy per table. Mixing column-level `.primary()` and an explicit `primaryKey(...)`, declaring the same column twice, or calling `primaryKey()` without columns raises `ValueError` before DDL. A foreign key requires an explicit column or table constraint and backend enforcement. The blueprint's `foreignKey()` declares a single-column reference. Use a `TableDefinition` with `CompositeForeignKey` for a composite reference. See the [ORM type and constraint catalog](../../../orm/docs/en/schema-and-type-reference.md) and [backend differences](dialects-and-production.md).

## Share a versioned definition with a model

Store the definition used by a migration in a stable, versioned module and pass it as the model's `table_definition`. Keep `await Schema.createFromDefinition(PROJECTS_V1)` in the migration. Use `await Schema.createFromModel(Project)` for bootstrap or temporary databases that should follow the model's current metadata. The service requires a concrete model class and raises `TypeError` when it has no table metadata.

The compiler caches SQL metadata for each declared definition by object identity. Keep the definition and its nested builders stable once compiled. A new schema version needs a new definition because its column dictionary and builders can still be changed.

This standalone program uses the same definition with a direct SQLite connection.

```python
import asyncio

from orionis.database import Connection
from orionis.database.schema import Column
from orionis.orm.schema.table import TableDefinition


PROJECTS_V1 = TableDefinition(
    name="projects",
    columns={"id": Column.id(), "name": Column.string("name", 120)},
    primary_key="id",
)


async def main() -> None:
    connection = Connection("docs", {"driver": "sqlite", "database": ":memory:"})
    try:
        assert await connection.createTable(PROJECTS_V1)
        await connection.execute(
            "INSERT INTO projects (name) VALUES (:name)", {"name": "Orionis"}
        )
        assert await connection.select("SELECT id, name FROM projects") == [
            {"id": 1, "name": "Orionis"},
        ]
        assert await connection.dropTable("projects")
    finally:
        await connection.disconnect()


asyncio.run(main())
```

## Choose the connection and manage schema changes

- To select a named connection through the facade, use `schema = await Schema.connection("reporting")` and then `async with schema.create("projects")` or `await schema.drop("projects")`. A concrete service allows only one selection. A repeated call to its `connection()` raises `ValueError`.
- `create()`, `createFromDefinition()`, and `drop()` use the migration's current connection when no explicit selection exists, then fall back to the application's default. For `createFromModel()`, an explicit selection takes precedence over the model's named connection, followed by the migration connection and the default. `connection(None)` explicitly selects the default.
- Use `table` or `schema.table` names with `create()` and `drop()`. For `TableDefinition`, use separate `name` and `schema` fields. The connection prefix applies to structured table names. Use controlled identifiers.
- Successful `createFromDefinition()`, `createFromModel()`, and `drop()` return `True`. Creation defaults to keeping an existing table. Apply schema differences in a migration. On a direct `Connection`, `createTable(..., if_not_exists=False)` requests creation without the existence check, and `dropTable(..., if_exists=False)` requests a drop without the missing-table guard.
- For schema alterations, use backend-specific SQL in a [migration](migrations-and-seeders.md) with a corresponding `up()` and `down()`. Check the target's support before combining DDL with transactions.

[Module index](README.md) · [Español](../es/schema.md)
