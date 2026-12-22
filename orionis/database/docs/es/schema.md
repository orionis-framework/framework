# Crear esquemas de base de datos

Usa el servicio de esquemas para crear y eliminar tablas. Un modelo declara metadatos independientemente de su tabla física. Tanto la declaración fluida como una `TableDefinition` versionada usan la misma conexión y el mismo compilador SQL. Consulta la [referencia de API](api-reference.md) para ver las firmas e importaciones públicas.

La aplicación registra el servicio de esquemas al resolverlo por primera vez.
Usa la fachada `Schema` o `await app.make(ISchema)`. Antes de la primera
resolución, `app.bound(ISchema)` puede devolver `False`. Cada resolución crea
una instancia nueva para que la conexión elegida sea propia de la operación.

## Declarar una tabla en una aplicación iniciada

Importa la fachada `Schema` desde `orionis.support.facades`. Usa `async with Schema.create(name)` para resolver el servicio, reunir las declaraciones en un `Blueprint` y aplicar el DDL cuando el cuerpo termina correctamente. Si el cuerpo lanza una excepción, esta se propaga y se descarta la declaración. Un contexto `TableCreation` rechaza entradas solapadas con `RuntimeError`. Volver a entrar tras la salida inicia una declaración nueva.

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

El servicio concreto es `orionis.database.schema.schema.Schema` e implementa `ISchema`. Su método `create(name)` es síncrono y devuelve un gestor de contexto asíncrono `TableCreation`. En el contenedor de la aplicación el servicio tiene un ciclo de vida transitorio, así que cada resolución de la fachada tiene su propia selección de conexión.

## Declarar columnas, valores predeterminados y restricciones

El blueprint registra las llamadas a las fábricas expuestas por `Column`, como `id()`, `integer(name)`, `string(name, length=255)`, `boolean(name)`, `dateTime(name, timezone=False)` y `uuid(name)`. `id(name="id")` declara una clave primaria de tipo entero grande y autoincremental, con la variante `INTEGER` para esa clave en SQLite. Estas fábricas devuelven una `ColumnDefinition` con modificadores encadenables como `.nullable()`, `.primary()`, `.autoIncrement()`, `.unique()`, `.index()`, `.foreign("users.id")` y `.comment(text)`.

`timestamps()` añade las columnas de fecha y hora anulables `created_at` y `updated_at`. Usa `timezone=True` para solicitar un tipo con zona horaria donde el motor lo admita. Declara explícitamente valores predeterminados cuando corresponda a la base de datos asignarlos.

`.default(value)` guarda un valor predeterminado del lado del cliente y también emite un valor predeterminado del servidor si es estático y distinto de `None`. Un callable se evalúa en el cliente. `.defaultRaw(sql)` acepta una expresión SQL fija que la base de datos evalúa cuando la inserción omite la columna. Pasa solo la expresión y usa SQL de confianza. Algunas expresiones son `SYSDATE` para `DATE` en Oracle, `CURRENT_TIMESTAMP(6)` para `DATETIME(6)` en MySQL o MariaDB y `CURRENT_TIMESTAMP` para SQLite. Se aplica la última declaración de valor predeterminado.

Usa `primaryKey("project_id", "tag_id")` para una clave compuesta. Declara una sola estrategia de clave primaria por tabla. Combinar `.primary()` a nivel de columna con un `primaryKey(...)` explícito, declarar dos veces una columna o llamar a `primaryKey()` sin columnas lanza `ValueError` antes del DDL. Una clave foránea requiere una restricción explícita de columna o tabla y que el motor la haga cumplir. `foreignKey()` declara una referencia de una columna. Para una referencia compuesta, usa `TableDefinition` con `CompositeForeignKey`. Consulta el [catálogo de tipos y restricciones del ORM](../../../orm/docs/es/schema-and-type-reference.md) y las [diferencias entre motores](dialects-and-production.md).

## Compartir una definición versionada con un modelo

Guarda la definición que usa una migración en un módulo estable y versionado y pásala al modelo como `table_definition`. Conserva `await Schema.createFromDefinition(PROJECTS_V1)` en la migración. Usa `await Schema.createFromModel(Project)` para la inicialización o bases temporales que deban seguir los metadatos actuales del modelo. El servicio requiere una clase de modelo concreta y lanza `TypeError` cuando esta carece de metadatos de tabla.

El compilador cachea metadatos SQL de cada definición declarada según la identidad del objeto. Mantén estables la definición y sus constructores anidados una vez compilados. Una versión nueva necesita una definición nueva porque el diccionario de columnas y sus constructores aún son mutables.

Este programa independiente usa la misma definición con una conexión SQLite directa.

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

## Elegir la conexión y gestionar cambios de esquema

- Para seleccionar una conexión por nombre desde la fachada, usa `schema = await Schema.connection("reporting")` y luego `async with schema.create("projects")` o `await schema.drop("projects")`. Un servicio concreto admite una sola selección. Una llamada posterior a su método `connection()` lanza `ValueError`.
- `create()`, `createFromDefinition()` y `drop()` usan la conexión actual de la migración cuando no hay selección explícita y, en su ausencia, la predeterminada de la aplicación. Para `createFromModel()` se usa la selección explícita, la conexión nombrada del modelo, la conexión de la migración o la predeterminada, en ese orden. `connection(None)` selecciona explícitamente la predeterminada.
- Usa nombres `tabla` o `esquema.tabla` con `create()` y `drop()`. En `TableDefinition` usa los campos separados `name` y `schema`. El prefijo de la conexión se aplica a nombres de tablas estructurados. Usa identificadores controlados.
- `createFromDefinition()`, `createFromModel()` y `drop()` devuelven `True` cuando terminan correctamente. La creación conserva una tabla existente de forma predeterminada. Aplica los cambios de esquema en una migración. En una `Connection` directa, `createTable(..., if_not_exists=False)` solicita la creación sin comprobar la existencia y `dropTable(..., if_exists=False)` solicita la eliminación sin protección para una tabla ausente.
- Para alterar un esquema, usa SQL específico del motor en una [migración](migrations-and-seeders.md) con el correspondiente `up()` y `down()`. Comprueba el soporte del destino antes de combinar DDL con transacciones.

[Índice del módulo](README.md) · [English](../en/schema.md)
