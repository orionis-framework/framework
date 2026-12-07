# Modelos, atributos y persistencia

[Índice del ORM](README.md) | [Referencia de API](api-reference.md) | [English](../en/models-and-attributes.md)

## Definir la entidad

Un modelo concreto hereda de `Model` y declara columnas con los tipos exportados por `orionis.orm`. Este ejemplo es ejecutable sin base de datos:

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

Al definir la clase, el ORM asocia las columnas declaradas en ella y las
heredadas con los atributos del modelo. Usa `__abstract__ = True` para una
clase base que declara columnas compartidas sin ser consultable directamente.
Declarar un modelo no crea su tabla y el constructor no asigna los valores
predeterminados de almacenamiento. Un atributo declarado pero no cargado
se lee como `None`.

| Opción de clase | Valor predeterminado y comportamiento |
| --- | --- |
| `table` | `None`: convierte el nombre de clase a snake case y lo pluraliza (`Article` → `articles`). Un nombre explícito heredado también se aplica. |
| `table_definition` | `None`: usa las columnas de la clase. Si la defines, pasa una [`TableDefinition`](schema-and-type-reference.md) versionada y compartida con la migración. No la mezcles con columnas en la clase ni con valores contradictorios de `table` o `primary_key`. |
| `primary_key`, `incrementing`, `uuids` | `None`, `True`, `False`. Sin clave explícita, los modelos con columnas en la clase usan la primera `.primary()` o `"id"`. Para generar la clave en el cliente, declara la columna, define `uuids=True` e `incrementing=False` y sobrescribe `newUniqueId()` si no quieres un UUID4. |
| `connection` | `None`: usa la [resolución de conexión predeterminada](api-reference.md#configuración-y-selección-de-conexión). Define un nombre registrado para asignar una conexión al modelo. |
| `timestamps`, `CREATED_AT`, `UPDATED_AT` | `True`, `"created_at"`, `"updated_at"`. Solo se mantienen las columnas declaradas. Al insertar prevalecen los valores explícitos. Al guardar cambios, el ORM añade la marca de actualización salvo que se haya cambiado explícitamente. |
| `soft_deletes`, `DELETED_AT` | `False`, `"deleted_at"`. Para activar la [eliminación lógica](events-and-scopes.md#eliminación-lógica), declara además la columna de borrado. |
| `fillable`, `guarded`, `hidden`, `appends`, `casts` | Listas vacías y un diccionario de casts vacío por defecto. Define expresamente las políticas de entrada y salida. |

`freshTimestamp()` usa la zona `app.timezone`. En `America/Bogota`, por
ejemplo, el instante `2026-11-24T02:00:00+00:00` se enlaza como
`2026-11-23 21:00:00` para una columna datetime sin desplazamiento y se lee
como `2026-11-23T21:00:00-05:00`.

## Controlar entrada y salida

El constructor, `fill(attributes)` y `await model.update(attributes)` aplican
las reglas de asignación masiva. Una lista `fillable` no vacía tiene prioridad
sobre `guarded`, incluso sobre `"*"`. Si `fillable` está vacía, `guarded`
bloquea las columnas listadas o todas con `"*"`. Una columna desconocida o no
permitida provoca `MassAssignmentException`. Con ambas listas vacías se
admiten todas las columnas declaradas: valida la entrada externa y usa una
lista explícita de columnas permitidas.

La asignación directa de una columna (`article.status = "published"`) y
`setAttribute(key, value)` no aplican las reglas de asignación masiva. El
mutador `set<Name>Attribute(value)` devuelve el valor que se convierte y
almacena. El accessor `get<Name>Attribute(value)` recibe el valor guardado
(o `None` para un atributo calculado) y devuelve el valor expuesto. Al
hidratar un modelo se aplican los casts, no los mutadores de asignación. Los
casts disponibles son `int`, `float`, `bool`, `datetime`, `date`, `time`,
`json` y `uuid`; `None` no se convierte. Los casts no sustituyen la
validación ni las restricciones de la base.

El cast `datetime` devuelve un `pendulum.DateTime` en la zona horaria de la aplicación. Interpreta los valores sin zona como hora local de la aplicación y convierte los valores con zona y los timestamps POSIX sin cambiar el instante que representan.

El modelo infiere la conversión temporal para `DateTime`, `StrictTimestamp`,
`Date` y `Time`. `StrictTimestamp` conserva valores binarios como los
rowversions de SQL Server. Un cast explícito tiene prioridad en el atributo
Python; el enlace SQL sigue la política de almacenamiento de la columna.
Las fechas de calendario y las horas del día conservan su valor civil. Si
reciben un `datetime`, `date` y `time` extraen el día o la hora en la zona de
la aplicación. Una columna sin desplazamiento no distingue entre dos
ocurrencias de la misma hora local durante un cambio horario.

`toDict()` y `serialize()` aplican los accessors, omiten los atributos
`hidden` y añaden `appends`. Las relaciones cargadas se guardan aparte:
construye la respuesta explícitamente con
[`getRelation()`](relationships.md#cargar-una-lista-sin-n1).
`toJson(**kwargs)` usa ese diccionario y `str` como opción `default` de su
codificador JSON. **`only(*keys)` y `exclude(*keys)` seleccionan atributos
almacenados sin aplicar `hidden`, accessors ni `appends`.** No los uses como
sustituto de la serialización segura. Ocultar una columna no cifra su valor
ni impide consultarla.

## Guardar y actualizar

Después del arranque y con la tabla creada, una función de aplicación puede recibir el modelo anterior:

```python
async def publish(article: Article) -> bool:
    article.status = "published"
    article.published = True
    return await article.save()
```

`save()` inserta una instancia nueva y puede asignarle la clave generada; no
recarga todos los valores generados por el servidor. Una instancia existente
escribe los atributos modificados y la marca de actualización que corresponda.
Sin cambios devuelve `True` sin ejecutar `UPDATE`. Si un evento previo veta
la operación o la actualización no encuentra la fila, devuelve `False`.
`await Article.create({...})` devuelve el modelo aunque `save()` sea vetado:
para confirmar la persistencia, construye el modelo y comprueba
`await model.save()`. Consulta el [orden de eventos](events-and-scopes.md#escuchar-y-vetar-persistencia).

Los modelos recuperados mediante una conexión seleccionada conservan esa conexión exacta para las escrituras posteriores de instancia. Las instancias nuevas utilizan la política de conexión de su modelo.

`find(id)` y `first()` devuelven modelo o `None`; sus variantes `OrFail` lanzan `ModelNotFoundException`. `update({...})` de instancia devuelve booleano; `delete()` devuelve booleano y respeta soft deletes. Las [operaciones de builder](querying.md) devuelven recuentos y no equivalen al ciclo de cada instancia.

`getDirty`, `isDirty`, `isClean`, `getOriginal`, `wasChanged` y `getChanges` ayudan a decidir qué cambió antes/después de guardar. Un atributo recién asignado está sucio aunque no tuviera valor original. `syncOriginal()` publica una nueva instantánea original solo después de copiar correctamente todos los valores. No constituyen bloqueo optimista: dos escritores pueden sobrescribir cambios. Para unidades atómicas utiliza [transacciones](../../../database/docs/es/transactions.md) y, si el motor lo admite, locks adecuados.
