# Referencia de API del ORM

[Índice del ORM](README.md) | [English](../en/api-reference.md)

## Importaciones públicas

| Importar desde | Uso |
| --- | --- |
| `orionis.orm` | `Model`, `ModelQueryBuilder`, `ConnectionResolver`, `Collection`, `ModelCollection`, `Paginator`, tipos de relación (`Relation`, `HasOneRelation`, `HasManyRelation`, `BelongsToRelation`, `BelongsToManyRelation`), [tipos de columna](schema-and-type-reference.md) y las excepciones comunes del ORM. |
| `orionis.orm.schema` | `TableDefinition`, `ColumnDefinition`, `ColumnOptions`, `ForeignReference`, `CompositeForeignKey`, `UniqueConstraint`, `TableIndex` y los tipos de columna. |
| `orionis.orm.factories` | `Factory`, `Sequence`, las vistas `Fake`, `UniqueFake` y `OptionalFake`, y las excepciones de factories. |
| `orionis.orm.exceptions` | Todas las excepciones del ORM, incluida `ScopeNotFoundException`, que no se reexporta desde `orionis.orm`. |
| `orionis.support.facades` | `DB` para consultas de tabla y transacciones; `Schema` para DDL. Aquí `DateTime` es el reloj de la aplicación; `orionis.orm.DateTime` declara una columna. |

Usa `Model.query()`, `DB.table(...)` y los métodos de relación del modelo
en vez de instanciar builders o relaciones directamente. Los contratos de
[cláusulas comunes](../../contracts/base_builder.py),
[consultas de modelos](../../contracts/builder.py),
[consultas de tablas](../../contracts/raw_builder.py) y
[operaciones pivote](../../contracts/belongs_to_many_relation.py) sirven
como referencia para integraciones tipadas. Las clases de modelo solo
delegan los métodos listados en el [stub de consultas](../../_model_queries.pyi)
y los scopes locales declarados, no todos los métodos del builder. Ante la
duda, usa `Model.query()`.

## Configuración y selección de conexión

El ORM no tiene configuración propia. Durante el arranque, el proveedor de
Database crea un `ConnectionManager` con `database.default` y
`database.connections` y lo instala en `ConnectionResolver`. El proveedor
del ORM registra `DB` como gateway singleton; cada llamada a `DB.table(...)`
crea un builder nuevo. Database compila planes y definiciones de esquema
con SQLAlchemy Core y se encarga del driver, los préstamos de conexiones y
el cierre. Consulta [conexiones](../../../database/docs/es/connections.md)
y [capacidades de los motores](../../../database/docs/es/dialects-and-production.md).

`Model.connection` vale `None` por defecto. Define una conexión con nombre
en la clase o selecciona una para una sola consulta con
`Model.query().adoptConnection(name)`. `Model.getConnection()` resuelve la
conexión de la clase y se puede sobrescribir si la aplicación controla esa
política. Las instancias recuperadas conservan su conexión de lectura para
las escrituras posteriores. Durante una migración, una llamada sin nombre
al resolver o a `DB` usa la conexión de la migración. Un nombre explícito
tiene prioridad. `DB.connection(name)` devuelve un gateway asociado a la
selección sin cambiar el singleton ni el valor predeterminado de la aplicación.
Usa `ConnectionResolver.setManager(manager)` solo para entornos autónomos
o pruebas aisladas, no para elegir la conexión de una petición.

Los valores temporales utilizan `app.timezone`; las factories leen
`app.locale` cuando se omite `locale`. Consulta los valores predeterminados
y las alternativas en [modelos](models-and-attributes.md) y
[factories](factories-and-testing.md).

## Operaciones del modelo

| Llamada | Resultado |
| --- | --- |
| `Model(attributes=None)` / `model.fill(attributes)` | Instancia sin guardar / misma instancia. `attributes` es un diccionario de columnas declaradas y admitidas en asignación masiva. |
| `Model.query()` | `ModelQueryBuilder` nuevo para el modelo. Úsalo aunque la clase no delegue un método concreto. |
| `await Model.all()` / `await Model.first()` / `await Model.find(key)` | `Collection` de modelos / modelo o `None` / modelo o `None`. |
| `await Model.firstOrFail()` / `await Model.findOrFail(key)` | Modelo o `ModelNotFoundException`. |
| `await Model.create(attributes)` | Modelo; un veto puede dejarlo sin guardar. |
| `await model.save()` / `await model.update(attributes)` | `bool`; `False` ante veto o si una actualización con cambios no encuentra la fila. Guardar sin cambios tiene éxito sin ejecutar `UPDATE`. |
| `await model.delete()` / `await model.restore()` / `await model.forceDelete()` | `bool`. Consulta el [ciclo de vida y la eliminación](events-and-scopes.md) para las condiciones y los eventos. |
| `await Model.destroy(*keys)` | Número de filas afectadas; elimina en bloque por clave primaria. Sin claves devuelve `0`. |
| `model.getAttribute(key, default=None)` / `model.setAttribute(key, value)` | Atributo a través de su accessor / `None` después de asignar con mutador y cast. |
| `model.hasAccessor(key)` | Indica si el atributo tiene un accessor definido. |
| `model.getOriginal(key=None, default=None)` / `model.syncOriginal()` | Copia de la instantánea o el valor original / misma instancia con sus atributos actuales como nueva instantánea. |
| `model.isDirty(*attributes)` / `model.isClean(*attributes)` / `model.wasChanged(*attributes)` | `bool`. `getDirty()` y `getChanges()` devuelven diccionarios. |
| `model.toDict()` / `model.serialize()` / `model.toJson(**kwargs)` | Atributos visibles serializados (`dict`, `dict`, `str`). Las relaciones cargadas se guardan aparte. |
| `model.getRelation(name, default=None)` / `model.relationLoaded(name)` | Resultado guardado o valor por defecto / `bool`, sin consulta. Consulta las [firmas y resultados de las relaciones](relationships.md). |
| `model.setRelation(name, value)` | Misma instancia tras guardar localmente una relación ya resuelta. No escribe en la base de datos. |

## Gateway de base de datos y resultados

| Llamada | Resultado |
| --- | --- |
| `DB.table(name, *, alias=None, connection=None)` | `IRawQueryBuilder` nuevo. `name` es una cadena o una `TableDefinition`. |
| `DB.connection(name=None)` / `await DB.resolve()` | Gateway `IQueryBuilder` asociado a una selección o resuelto, no un engine ni una conexión física prestada. |
| `DB.getDefaultName()` / `DB.setDefaultName(name)` | Nombre predeterminado / `None` después de cambiar la conexión predeterminada de todos los consumidores del gestor. |
| `await DB.select(sql, bindings=None, name=None)` | `list[dict]` para SQL directo; usa parámetros con nombre como `:status` y un diccionario de valores. |
| `await DB.execute(sql, bindings=None, name=None)` / `await DB.statement(sql, bindings=None, name=None)` | Recuento de filas afectadas / booleano de éxito para SQL directo. |
| `async with DB.transaction(name=None): ...` | Contexto transaccional. Ejecuta el trabajo en la tarea propietaria y en la misma conexión. `beginTransaction(name=None)`, `commit(name=None)` y `rollback(name=None)` son las alternativas async manuales. |

Consulta las [firmas de la facade](../../../support/facades/db.pyi) y la
[guía de consultas](querying.md#resultados-y-paginación) para los terminales y
la paginación. `ModelCollection` es un alias de `Collection`, no otro tipo
de contenedor. Recorre los elementos o usa `len()`, `first()` e `isEmpty()`
sin otra consulta. `all()` devuelve los datos del contenedor; `serialize()`
devuelve una lista y usa el método `serialize()` de los modelos. Consulta
las transformaciones en la [API de colecciones](../../../support/types/collection.py).

## Errores y señales de fallo

| Error | Significado |
| --- | --- |
| `OrmConfigurationException` | Falta el gestor del resolver o la configuración del modelo es inválida, por ejemplo por una definición de tabla incompatible. |
| `MassAssignmentException` | Se pasó un atributo desconocido o no admitido en asignación masiva. |
| `InvalidQueryException` | Argumentos inválidos del builder, como una página inválida o una consulta por lotes sin orden. Un tamaño de lote no entero o no positivo lanza `ValueError`. |
| `ModelNotFoundException` | `firstOrFail()` o `findOrFail()` no encontró un modelo. |
| `ScopeNotFoundException` / `RelationNotFoundException` | Nombre de scope desconocido en `scope(...)` / nombre de relación inválido cuando hay modelos sobre los que cargar relaciones. |
| `OrmException` | Base de los errores del ORM; también se usa para nombres de casts y eventos no admitidos. |
| `ConnectionNotFoundException`, `MissingDatabaseDependencyException`, `QueryException` | Errores de Database: conexión desconocida, dialecto o driver no disponible, o fallo de compilación/ejecución SQL. Importa desde `orionis.database`. |

Los errores de los callbacks pueden propagarse sin envolverse. Un veto, un
`None` de una búsqueda o un recuento de cero filas no equivalen a una
excepción SQL. Los errores de factories tienen una
[jerarquía propia](factories-and-testing.md#generar-por-iteración).
