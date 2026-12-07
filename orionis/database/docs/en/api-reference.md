# Database API reference

[Module index](README.md) · [Español](../es/api-reference.md)

## Imports

| Public name | Module |
| --- | --- |
| `Connection`, `ConnectionManager`, `Transaction`, `SQLCompiler` | [`orionis.database`](../../__init__.py) |
| `Migration`, `Migrator`, `Seeder`, `SeederRunner`, `SeederEvents` | [`orionis.database`](../../__init__.py) |
| `IConnection`, `IConnectionManager`, `ITransaction` | [`orionis.database.contracts`](../../contracts/__init__.py) |
| `ISchema` | [`orionis.database.contracts.schema`](../../contracts/schema.py) |
| `IMigrator` | [`orionis.database.contracts.migrator`](../../contracts/migrator.py) |
| `InsertResult` | [`orionis.database.entities`](../../entities/__init__.py) |
| `Blueprint`, `Column`, `Comment`, `ForeignKey`, `Index`, `PrimaryKey`, `Timestamps`, `Unique` | [`orionis.database.schema`](../../schema/__init__.py) |
| Concrete schema service `Schema` | [`orionis.database.schema.schema`](../../schema/schema.py) |
| `MigrationEvents` | [`orionis.database.migrations.events`](../../migrations/events.py) |
| `TableDefinition` | [`orionis.orm.schema.table`](../../../orm/schema/table.py) |
| `DB` and `Schema` facades | [`orionis.support.facades`](../../../support/facades/__init__.py) |

The `orionis.database` package loads exports on demand. The facades use the application's service container. For a standalone script, instantiate `Connection` directly and disconnect it when finished.

## ConnectionManager

```text
ConnectionManager(app: IApplication)
connection(name: str | None = None) -> IConnection
addConnection(name: str, config: dict[str, Any]) -> None
hasConnection(name: str) -> bool
getDefaultName() -> str
setDefaultName(name: str) -> None
configFor(name: str | None = None) -> dict[str, Any]
async disconnect(name: str | None = None) -> None
```

`None` selects the configured default in `connection()` and `configFor()`, and all cached connections in `disconnect()`. A name resolves to one cached connection object. `addConnection()` changes the registry and the replacement takes effect for future resolutions after disconnecting the cached object. `configFor()` returns the stored configuration dictionary. See [Connections](connections.md) and the [manager implementation](../../connection_manager.py).

## Connection and Transaction

```text
Connection(name: str, config: dict[str, Any])
getName() -> str
toSql(plan: SelectPlan, *, literal_binds: bool = False) -> str
async select(query: SelectPlan | str, bindings: Mapping[str, Any] | None = None) -> list[dict[str, Any]]
async scalar(plan: SelectPlan) -> Any
async insert(plan: InsertPlan) -> InsertResult
async update(plan: UpdatePlan) -> int
async delete(plan: DeletePlan) -> int
async execute(sql: str, bindings: Mapping[str, Any] | None = None) -> int
async statement(sql: str, bindings: Mapping[str, Any] | None = None) -> bool
async createTable(table: TableDefinition, *, if_not_exists: bool = True) -> bool
async dropTable(name: str, schema: str | None = None, *, if_exists: bool = True) -> bool
async disconnect() -> None
```

`select()` materializes a list of column-name dictionaries. For raw SQL, pass named values for `:parameter` placeholders. For a plan, pass values through the plan. `scalar()` reads the first column of the first row or returns `None`. `execute()`, `update()`, and `delete()` return the driver row count, which can be negative when the driver cannot determine it. `statement()` returns `True` on success. `InsertResult(last_insert_id, row_count)` is an immutable result. The first primary-key value is available for a single-row insert when the backend reports it.

`toSql()` renders a select plan without opening an engine. Its default leaves values bound. `literal_binds=True` is for controlled diagnostics because it can disclose values and some types cannot be rendered literally. Plans are defined in the [ORM query expressions](../../../orm/query/expressions.py).

```text
transaction() -> ITransaction
inTransaction() -> bool
async begin() -> None
async commit() -> None
async rollback() -> None
supportsUniqueConstraints() -> bool
```

Use `async with connection.transaction():` for automatic commit or rollback. The exported `Transaction(connection: IConnection)` implements `ITransaction` and uses the same connection controls. `inTransaction()` concerns the current task and connection. `supportsUniqueConstraints()` returns `False` for Redshift. See [Transactions](transactions.md) and the [connection implementation](../../connection.py).

## DB facade

```text
async resolve(*args: object, **kwargs: object) -> IQueryBuilder
connection(name: str | None = None) -> IQueryBuilder
table(name: str | TableDefinition, *, alias: str | None = None, connection: str | None = None) -> IRawQueryBuilder
getDefaultName() -> str
setDefaultName(name: str) -> None
async select(sql: str, bindings: dict[str, object] | None = None, name: str | None = None) -> list[dict[str, object]]
async execute(sql: str, bindings: dict[str, object] | None = None, name: str | None = None) -> int
async statement(sql: str, bindings: dict[str, object] | None = None, name: str | None = None) -> bool
async beginTransaction(name: str | None = None) -> None
async commit(name: str | None = None) -> None
async rollback(name: str | None = None) -> None
transaction(name: str | None = None) -> ITransaction
```

The ORM provider pins `DB` at application boot. `DB.connection()` returns an `IQueryBuilder` bound to a connection choice, and `DB.table()` returns a fluent row query builder. Construction and selection are synchronous after boot. Await query execution, transaction control, and `DB.resolve()`. See the [facade stub](../../../support/facades/db.pyi) and [ORM queries](../../../orm/docs/en/querying.md).

## Schema service and Blueprint

```text
Schema(conn_manager: IConnectionManager)
connection(name: str | None = None) -> Self
create(name: str) -> TableCreation
async createFromDefinition(definition: TableDefinition) -> bool
async createFromModel(model: type[Model]) -> bool
async drop(name: str) -> bool
```

These are signatures of the concrete service. Through the standard unpinned facade, use `async with Schema.create(name) as table:` and `schema = await Schema.connection(name)` before chaining on a selected connection. The creation block yields a `Blueprint` and performs DDL on successful exit. Use `createFromDefinition()` for stable versioned definitions and `createFromModel()` for a concrete model's current definition.

Some common `Blueprint` declarations follow. The [typed blueprint catalog](../../schema/blueprint.pyi) lists the full factory surface. See [Schemas](schema.md) for supported definitions and [ORM types](../../../orm/docs/en/schema-and-type-reference.md) for column modifiers.

```text
id(name: str = 'id') -> BigInteger
string(name: str, length: int | None = 255, collation: str | None = None) -> String
dateTime(name: str, *, timezone: bool = False) -> DateTime
timestamps(*, timezone: bool = False) -> None
primaryKey(*columns: str) -> PrimaryKey
unique(*columns: str, name: str | None = None) -> Unique
foreignKey(column: str, ref_table: str, ref_column: str, name: str | None = None) -> ForeignKey
index(*columns: str, name: str | None = None, unique: bool = False) -> Index
comment(text: str) -> Comment
columns() -> tuple[ColumnDefinition, ...]
definitions() -> tuple[ColumnDefinition | Comment | ForeignKey | Index | PrimaryKey | Unique, ...]
```

For explicit DDL on a connection, use `await connection.createTable(table, if_not_exists=True)` with a `TableDefinition`, or `await connection.dropTable(name, schema=None, if_exists=True)`. Successful DDL returns `True`, including conditional operations that find the requested state already in place.

## Migration and seeder services

Implement these hooks in local subclasses of `Migration` and `Seeder` in the application's discovery paths.

```text
async up() -> None
async down() -> None
```

```text
async run() -> None
```

```text
Migrator(app: IApplication, conn_manager: IConnectionManager)
async migrate(*, connection: str | None = None, events: MigrationEvents | None = None) -> list[str]
async rollback(steps: int = 1, *, connection: str | None = None, events: MigrationEvents | None = None) -> list[str]
async reset(*, connection: str | None = None, events: MigrationEvents | None = None) -> list[str]
async refresh(steps: int | None = None, *, connection: str | None = None, events: MigrationEvents | None = None) -> list[str]
async fresh(*, connection: str | None = None, events: MigrationEvents | None = None) -> list[str]
async status(*, connection: str | None = None) -> list[dict[str, Any]]
```

```text
SeederRunner(app: IApplication, conn_manager: IConnectionManager)
async seed(*, connection: str | None = None, events: SeederEvents | None = None) -> list[str]
```

The mutation methods return a list of processed file stems or an empty list. `status()` creates the history table if needed and returns a dictionary per discovered migration with `migration`, `ran`, and `batch`. Pending migrations have `batch=None`. `MigrationEvents` and its alias `SeederEvents` take keyword-only `on_start(name)`, `on_success(name, elapsed)`, and `on_error(name, elapsed)` callbacks. All three default to `None`. Progress callbacks are synchronous and elapsed time is in seconds. See [Migrations and seeders](migrations-and-seeders.md) for discovery, history and transaction boundaries.

## SQLCompiler

```text
SQLCompiler(prefix: str = '', *, driver: str | None = None)
compileSelect(plan: SelectPlan) -> Select[Any] | CompoundSelect
compileInsert(plan: InsertPlan, *, parameterized: bool = False) -> Insert
compileUpdate(plan: UpdatePlan) -> Update
compileDelete(plan: DeletePlan) -> Delete
compileCreateTable(definition: TableDefinition, *, if_not_exists: bool = True) -> Executable
compileDropTable(name: str, schema: str | None = None, *, if_exists: bool = True) -> Executable
```

Use these methods when integrating ORM plans or table definitions with SQLAlchemy Core. They produce statements. Execution and transaction ownership belong to the connection. Connection-local catalog reflection and caching are coordinated by `Connection`. See the [compiler implementation](../../compiler.py) and [backend guide](dialects-and-production.md).

## Exceptions

All of the following are imported from `orionis.database` and inherit from `DatabaseException`.

| Exception | Typical trigger |
| --- | --- |
| `ConnectionNotFoundException` | A requested connection or default is missing from the registry. |
| `UnsupportedDriverException` | A connection configuration has a missing or unsupported driver. |
| `MissingDatabaseDependencyException` | The selected SQL dialect or driver cannot be loaded. |
| `QueryException` | SQL compilation, execution, or connection cleanup fails. |
| `TransactionException` | Transaction ownership or lifecycle is invalid, or the backend rejects transaction control. |
| `MigrationNotFoundException` | Reversal needs a previously applied migration whose file is missing. |

Configuration validation, invalid schema declarations, and application hooks can also raise their original exceptions. See the [exception definitions](../../exceptions.py).
