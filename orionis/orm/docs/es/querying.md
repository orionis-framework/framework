# Consultar, actualizar y paginar

[Índice del ORM](README.md) | [Referencia de API](api-reference.md) | [English](../en/querying.md)

## Elegir modelos o tablas

`Article.query()` y los accesos de clase como `Article.where(...)` crean builders nuevos y recuperan modelos. `DB.table("articles")` crea un builder que devuelve diccionarios. Comparten un lenguaje, pero las consultas de tabla cruda no aplican los casts, scopes, eventos, reglas de serialización ni eliminación lógica del modelo. Una consulta de tabla conserva el gestor de su gateway y la conexión seleccionada; instalar otro resolver global no cambia su destino. Consulta la [selección de conexión](api-reference.md#configuración-y-selección-de-conexión).

`DB.table(nombre)` consulta los tipos temporales en el catálogo de la base de datos al ejecutar la consulta. Las escrituras, los filtros y las filas devueltas usan la zona de `config/app.py` para las fechas con hora. `DATE` y `TIME` conservan el día o la hora civil. También puedes pasar una `TableDefinition` con los tipos explícitos. En SQLite, las columnas de texto y sin tipo conservan su representación nativa en los resultados. El SQL directo sigue las reglas del motor.

Al ejecutar la consulta, Database puede consultar el catálogo de cada tabla indicada por nombre en la conexión prestada. Reutiliza esos metadatos en esa conexión y los invalida cuando una operación puede cambiar el catálogo o la ruta de búsqueda. El comodín usa las columnas visibles en el orden del motor. Una columna omitida por `*` puede pedirse por nombre si el motor lo permite. El SQL ejecutado puede incluir conversiones o más columnas que la vista previa.

Una columna binaria leída por nombre conserva su representación nativa. Usa un modelo o una `TableDefinition` explícita con `PickleType` para deserializar datos pickle de confianza.

Las cláusulas son síncronas. Espera el terminal con `await query.get()`, no
`await query.where(...)`. Con `Article` del
[ejemplo de modelos](models-and-attributes.md#definir-la-entidad), puedes
inspeccionar el plan sin conexión:

```python
base = Article.where("status", "published")
recent = base.clone().whereContains("title", "Orionis").orderBy("id", "desc").limit(10)
assert recent.toPlan().limit_value == 10
assert len(base.toPlan().wheres) == 1
```

`toPlan()` devuelve el plan mutable construido hasta ese momento, no una
copia independiente ni el SQL final. Usa los métodos fluidos para
modificarlo. Clona antes de ramificar, no compartas un builder entre tareas
concurrentes y crea uno nuevo si necesitas cambiar scopes o visibilidad
de eliminados después de ejecutar.

## Componer filtros seguros

`where("status", "published")` significa igualdad; `where("id", ">", 10)` especifica operador. Un callback agrupa condiciones:

```python
async def search_articles():
    return await (
        Article.where("status", "published")
        .where(
            lambda group: group.whereContains("title", "Python").orWhere(
                "title", "Orionis"
            )
        )
        .whereIn("id", [1, 2, 3])
        .orderBy("id")
        .get()
    )
```

Ejecuta esta función en una aplicación inicializada con la tabla `articles`. También están disponibles `whereNull(column)`, `whereNotNull(column)`, `whereBetween(column, bounds)`, `whereNotBetween(column, bounds)`, `whereNotIn(column, values)`, `whereColumn(first, operator, second)`, `whereExists(query)`/`whereNotExists(query)`, `whereLike`, `whereILike`, `whereStartsWith`, `whereEndsWith` y `whereRegexpMatch`. El callback que agrupa condiciones es síncrono y no se usa su retorno. El soporte de regex depende del dialecto.

Las subconsultas de modelo utilizadas en `IN`, `EXISTS`, joins, proyecciones escalares o uniones aplican sus scopes globales y política de soft delete sobre un clon. Se conservan las opciones explícitas `withoutGlobalScopes` y `withTrashed`; la preparación no modifica el builder original.

Los valores se enlazan como parámetros. `whereRaw(sql, bindings=None)`,
`selectRaw(sql, bindings=None, alias=None)` y `havingRaw(sql, bindings=None)`
aceptan SQL confiable y un diccionario de parámetros; no interpolan de forma
segura SQL arbitrario. Usa listas permitidas para columnas, operadores y
ordenación provenientes de una petición.

## Inspeccionar SQL

`toSql(*, literal_binds=False) -> str` es síncrono y utiliza el dialecto y prefijo de la conexión seleccionada. Requiere una aplicación inicializada o un `ConnectionResolver` configurado, pero no crea un motor ni abre conexiones a la base de datos. La tabla no necesita existir para compilar el SQL.

```python
query = Article.where("status", "published").whereIn("id", [1, 2]).limit(10)
sql = query.toSql()
debug_sql = query.toSql(literal_binds=True)
```

También funciona con `DB.table(...)` y directamente desde la clase del modelo, como `Article.toSql()`. Por defecto conserva placeholders, cuyo formato depende del dialecto, y expande los parámetros de `IN`. Los scopes globales y el filtro de eliminación lógica se aplican sobre un clon: inspeccionar no modifica el builder original.

`literal_binds=True` incluye valores con el escape del dialecto para depuración. **Puede revelar datos sensibles** y algunos tipos, como JSON o valores personalizados, no tienen representación literal y producen `QueryException`. No uses la salida literal como sustituto de la ejecución parametrizada.

La salida describe el SELECT del plan actual. No anticipa cambios de un terminal posterior ni consultas adicionales de relaciones o paginación, y no compila escrituras.

## Proyectar, unir y agrupar

Este fragmento produce un informe a partir de `articles.author_id` y
`authors.id`/`authors.name` en una aplicación inicializada:

```python
from orionis.support.facades import DB


async def articles_by_author():
    return await (
        DB.table("articles", alias="a")
        .join("authors", "a.author_id", "=", "u.id", alias="u")
        .select("u.id", "u.name")
        .selectRaw("COUNT(*) AS article_count")
        .groupBy("u.id", "u.name")
        .havingRaw("COUNT(*) > :minimum", {"minimum": 1})
        .orderBy("u.id")
        .get()
    )
```

`leftJoin`, `rightJoin`, `fullJoin`, `crossJoin`, `joinSub` y sus variantes
izquierda y derecha cubren otras formas según el motor. Un join puede
recibir un callback `ON` síncrono con `on` y `orOn` en vez de una sola
comparación. Usa nombres calificados para evitar ambigüedad. `select`,
`addSelect`, `selectSub`, `distinct`, `union` y `unionAll` completan
las proyecciones. Para modelos que después se guardarán o cargarán
relaciones, conserva la clave primaria y las claves de relación.

## Resultados y paginación

| Terminal async | Resultado |
|---|---|
| `get()` | `Collection` de los modelos o diccionarios seleccionados. |
| `first()` | Primer modelo o diccionario de fila, o `None`. |
| `find(key)` | Modelo por clave primaria o `None`; no está en los builders de tabla. |
| `firstOrFail()` / `findOrFail(key)` | Modelo o `ModelNotFoundException`; solo en builders de modelo. |
| `value(column)` / `pluck(column)` | Un valor o `None` / `Collection` de valores. |
| `count(column="*")` / `exists()` / `doesntExist()` | `int` / `bool` / `bool`. |
| `min(column)` / `max(column)` / `avg(column)` / `sum(column)` | Mínimo o máximo (o `None`), promedio `float` o `None`, suma o `0`. |
| `paginate(page=1, per_page=15)` | `Paginator` con una `Collection` de elementos y metadatos de página. |

`limit`, `offset`, `take`, `skip` y `forPage(page, per_page=15)` componen
límites sin ejecutar. Usa orden determinista con una clave única para
páginas estables. `first()` respeta el desplazamiento y devuelve `None` con
`limit(0)` sin modificar el builder. Los agregados y `exists()` ignoran el
orden, el límite y el desplazamiento externos. Cada rama añadida con
`union` o `unionAll` conserva su propio orden y sus límites.

Con `distinct`, `groupBy`, `having` o una unión, los agregados operan sobre
las filas proyectadas. `count()` cuenta filas y `count("name")` omite los
nombres nulos. En una consulta agrupada sin proyección explícita solo están
disponibles las columnas de agrupación. Para agregar otro valor, proyéctalo
con un alias. Por ejemplo, `await DB.table("orders").groupBy("user_id").selectRaw("SUM(total)", alias="spent").avg("spent")`
devuelve el gasto promedio por usuario. Una columna ausente de la proyección
produce `QueryException`. En las uniones, proyecta columnas compatibles en cada rama.

`paginate` ajusta los límites del builder. Página y tamaño deben ser
enteros positivos. El recuento y la lectura son dos consultas y pueden
observar estados distintos. Los builders de tabla las ejecutan en
secuencia. Los de modelo las ejecutan concurrentemente fuera de una
transacción y en secuencia dentro de ella. Si una de las consultas
concurrentes falla, la paginación cancela la otra y espera a que termine
antes de propagar el error. `Paginator` ofrece las
propiedades `items`, `total`, `page`, `perPage`, `lastPage`, `hasNext`,
`hasPrevious` y los métodos `toDict()` y `toJson(**kwargs)`. Una búsqueda
vacía conserva `lastPage == 1`; `len(paginator)` cuenta los elementos de
la página, no el total.

## Leer en lotes acotados

Usa `async for batch in query.chunks(size=1000)` en un builder de modelo o
tabla, no `await query.chunks(...)`. `chunks` aplica las políticas en un
clon, respeta el límite y desplazamiento originales y entrega lotes
`Collection` mediante el `get()` habitual. Los casts, eventos `retrieved`
y carga anticipada de modelos se ejecutan en cada lote. Indica un orden
determinista, preferiblemente con una clave única. Si falta el orden,
lanza `InvalidQueryException`; un tamaño inválido lanza `ValueError`
al comenzar la iteración.

Cada lectura materializa el lote y libera los recursos de la consulta
antes de entregarlo, salvo la conexión de una transacción exterior.
Cierra el iterador si terminas antes de consumir todos los lotes:

```python
from contextlib import aclosing


async def first_article_batch():
    query = Article.query().orderBy("id")
    async with aclosing(query.chunks(size=1000)) as batches:
        return await anext(batches, None)
```

La lectura usa `LIMIT`/`OFFSET`, no un cursor del servidor. Las páginas
profundas pueden ser más costosas, las escrituras simultáneas pueden
desplazar filas sin una instantánea adecuada y conservar lotes y
relaciones en memoria sigue teniendo un coste.

## Escrituras y locks

`await DB.table("articles").insert(values)` acepta un diccionario o una
lista de diccionarios y devuelve `InsertResult` con `row_count` y
`last_insert_id`. La clave está disponible para una sola fila si el driver
la proporciona. `await query.update(values)` y `await query.delete()`
devuelven recuentos. Sin predicado pueden afectar toda la tabla, según
los filtros del modelo. `limit()` y `offset()` no acotan las escrituras.

Las filas de `insert()` pueden proporcionar columnas distintas. Un campo
omitido usa su valor predeterminado; pasar `None` no equivale a omitirlo
(el tipo controla su representación nula). Los lotes con columnas
distintas conservan el orden y se ejecutan de forma transaccional donde
el motor lo admite. Redshift usa una sentencia con `DEFAULT` en las celdas
omitidas. `insert([])` y `update({})` lanzan `InvalidQueryException`.

Las escrituras en bloque no hidratan modelos ni aplican `fillable`,
mutadores o eventos de instancia. Una actualización en bloque de modelos
puede añadir la marca de actualización; las actualizaciones y eliminaciones
aplican los filtros del modelo. El `insert()` del builder de modelos es
una inserción de tabla con conversiones de almacenamiento, no la creación
de una instancia: no aplica los filtros ni genera timestamps o UUID de la
instancia.

Usa `lockForUpdate()` y `sharedLock()` para lecturas dentro de una
[transacción](../../../database/docs/es/transactions.md), si el motor lo
admite. Redshift los rechaza. Consulta la
[referencia de errores](api-reference.md#errores-y-señales-de-fallo)
para distinguir validación del builder y compilación o ejecución SQL.
