# Referencia de API de base de datos

[Índice del manual](README.md) · [English](../en/api-reference.md)

## Importaciones

| Nombre público | Módulo |
| --- | --- |
| `Connection`, `ConnectionManager`, `Transaction`, `SQLCompiler` | [`orionis.database`](../../__init__.py) |
| `Migration`, `Migrator`, `Seeder`, `SeederRunner`, `SeederEvents` | [`orionis.database`](../../__init__.py) |
| `IConnection`, `IConnectionManager`, `ITransaction` | [`orionis.database.contracts`](../../contracts/__init__.py) |
| `ISchema` | [`orionis.database.contracts.schema`](../../contracts/schema.py) |
| `IMigrator` | [`orionis.database.contracts.migrator`](../../contracts/migrator.py) |
| `InsertResult` | [`orionis.database.entities`](../../entities/__init__.py) |
| `Blueprint`, `Column`, `Comment`, `ForeignKey`, `Index`, `PrimaryKey`, `Timestamps`, `Unique` | [`orionis.database.schema`](../../schema/__init__.py) |
| Servicio de esquemas concreto `Schema` | [`orionis.database.schema.schema`](../../schema/schema.py) |
| `MigrationEvents` | [`orionis.database.migrations.events`](../../migrations/events.py) |
| `TableDefinition` | [`orionis.orm.schema.table`](../../../orm/schema/table.py) |
| Fachadas `DB` y `Schema` | [`orionis.support.facades`](../../../support/facades/__init__.py) |

El paquete `orionis.database` carga sus exportaciones bajo demanda. Las fachadas usan el contenedor de la aplicación. En un programa independiente, instancia `Connection` y desconéctala al terminar.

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

`None` selecciona la conexión predeterminada en `connection()` y `configFor()`, y todas las conexiones en caché en `disconnect()`. Cada nombre se resuelve a un objeto en caché. `addConnection()` cambia el registro y el reemplazo se usa en resoluciones posteriores a la desconexión del objeto en caché. `configFor()` devuelve el diccionario de configuración almacenado. Consulta [Conexiones](connections.md) y la [implementación del gestor](../../connection_manager.py).

## Connection y Transaction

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

`select()` materializa una lista de diccionarios por nombre de columna. Para SQL directo, pasa valores identificados por nombre para los marcadores `:parametro`. Para un plan, incluye los valores en el propio plan. `scalar()` lee la primera columna de la primera fila o devuelve `None`. `execute()`, `update()` y `delete()` devuelven el conteo del driver, que puede ser negativo si el driver no lo conoce. `statement()` devuelve `True` al completarse. `InsertResult(last_insert_id, row_count)` es un resultado inmutable. El primer valor de la clave primaria está disponible en inserciones de una sola fila cuando el motor informa de él.

`toSql()` representa un plan de selección sin abrir el motor. Por defecto conserva los marcadores de parámetros. Usa `literal_binds=True` en diagnósticos controlados porque puede revelar valores y algunos tipos carecen de representación literal. Los planes se definen en las [expresiones de consulta del ORM](../../../orm/query/expressions.py).

```text
transaction() -> ITransaction
inTransaction() -> bool
async begin() -> None
async commit() -> None
async rollback() -> None
supportsUniqueConstraints() -> bool
```

Usa `async with connection.transaction():` para confirmar o revertir automáticamente. La exportación `Transaction(connection: IConnection)` implementa `ITransaction` y usa los mismos controles de conexión. `inTransaction()` corresponde a la tarea y conexión actuales. `supportsUniqueConstraints()` devuelve `False` para Redshift. Consulta [Transacciones](transactions.md) y la [implementación de la conexión](../../connection.py).

## Fachada DB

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

El proveedor del ORM fija `DB` durante el arranque. `DB.connection()` devuelve un `IQueryBuilder` asociado a una selección de conexión y `DB.table()` devuelve un constructor fluido para consultar filas. Construir consultas y seleccionar la conexión son operaciones síncronas tras el arranque. Usa `await` para ejecutar consultas, controlar transacciones o llamar a `DB.resolve()`. Consulta el [stub de la fachada](../../../support/facades/db.pyi) y las [consultas del ORM](../../../orm/docs/es/querying.md).

## Servicio Schema y Blueprint

```text
Schema(conn_manager: IConnectionManager)
connection(name: str | None = None) -> Self
create(name: str) -> TableCreation
async createFromDefinition(definition: TableDefinition) -> bool
async createFromModel(model: type[Model]) -> bool
async drop(name: str) -> bool
```

Estas son las firmas del servicio concreto. En la fachada estándar sin fijar, usa `async with Schema.create(name) as table:` y resuelve `schema = await Schema.connection(name)` antes de encadenar operaciones con la conexión elegida. El bloque de creación entrega un `Blueprint` y ejecuta el DDL al salir sin excepciones. Usa `createFromDefinition()` con definiciones versionadas y estables, y `createFromModel()` con la definición actual de un modelo concreto.

Estas son algunas declaraciones de `Blueprint`. El [catálogo tipado del blueprint](../../schema/blueprint.pyi) lista todas sus factorías. Consulta [Esquemas](schema.md) para las declaraciones admitidas y los [tipos del ORM](../../../orm/docs/es/schema-and-type-reference.md) para los modificadores de columna.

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

Para ejecutar DDL directamente, usa `await connection.createTable(table, if_not_exists=True)` con un `TableDefinition` o `await connection.dropTable(name, schema=None, if_exists=True)`. El DDL completado devuelve `True`, también cuando una operación condicional encuentra el estado solicitado.

## Servicios de migración y seeding

Implementa estos hooks en subclases locales de `Migration` y `Seeder` dentro de las rutas de descubrimiento de la aplicación.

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

Las operaciones de cambio devuelven los nombres de archivo procesados sin extensión o una lista vacía. `status()` crea la tabla de historial si hace falta y devuelve un diccionario por migración descubierta con `migration`, `ran` y `batch`. Las migraciones pendientes tienen `batch=None`. `MigrationEvents` y su alias `SeederEvents` aceptan por palabra clave los callbacks `on_start(name)`, `on_success(name, elapsed)` y `on_error(name, elapsed)`. El valor predeterminado de los tres es `None`. Los callbacks son síncronos y el tiempo transcurrido se expresa en segundos. Consulta [Migraciones y seeders](migrations-and-seeders.md) para el descubrimiento, el historial y los límites de las transacciones.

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

Usa estos métodos para integrar planes del ORM o definiciones de tablas con SQLAlchemy Core. Devuelven sentencias. La ejecución y el control de transacciones corresponden a la conexión. `Connection` coordina la reflexión del catálogo y su caché. Consulta la [implementación del compilador](../../compiler.py) y la [guía de dialectos](dialects-and-production.md).

## Excepciones

Todas estas excepciones se importan de `orionis.database` y heredan de `DatabaseException`.

| Excepción | Causa habitual |
| --- | --- |
| `ConnectionNotFoundException` | La conexión solicitada o predeterminada falta en el registro. |
| `UnsupportedDriverException` | El driver falta o está fuera de los admitidos. |
| `MissingDatabaseDependencyException` | El dialecto SQL o el driver seleccionado no se puede cargar. |
| `QueryException` | Falla la compilación, la ejecución SQL o la limpieza de la conexión. |
| `TransactionException` | La propiedad o el ciclo de vida de una transacción son inválidos, o el motor rechaza un control de transacción. |
| `MigrationNotFoundException` | La reversión requiere una migración aplicada cuyo archivo falta. |

La validación de configuración, las declaraciones de esquema inválidas y los hooks de aplicación también pueden propagar sus excepciones originales. Consulta las [definiciones de excepciones](../../exceptions.py).
