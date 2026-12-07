# Eventos, scopes y soft deletes

[Índice del ORM](README.md) | [Referencia de API](api-reference.md) | [English](../en/events-and-scopes.md)

Estos mecanismos incorporan comportamiento al modelo sin repetir filtros y comprobaciones en cada consumidor. No sustituyen controles de autorización de la aplicación; las consultas de tabla cruda pueden saltarlos.

## Centralizar filtros con scopes

Un scope local es un método estático o de clase llamado `scope<Name>`.
Su nombre fluido elimina el prefijo y usa inicial minúscula. Recibe el
builder y los argumentos del scope, modifica el builder de forma síncrona
y no lo reemplaza por su retorno:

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

En una aplicación con `documents` migrada, usa
`await Document.published().get()`. La alternativa explícita es
`query.scope("published", *args, **kwargs)`, útil si el nombre coincide con
un método del builder. Importa `ScopeNotFoundException` desde
`orionis.orm.exceptions` para manejar nombres de scopes locales inexistentes.

Registra scopes globales con `Document.addGlobalScope(name, callback)`.
El callback síncrono recibe y restringe el builder al preparar el plan.
Usa `withoutGlobalScope(name)` o `withoutGlobalScopes(*names)` antes del
terminal; sin nombres omite todos los scopes registrados en ese momento
para ese builder. `removeGlobalScope(name)` modifica el registro de clase,
no solo una petición. Usa otro builder si necesitas cambiar la política
después de que un terminal prepare el plan original. Si un scope lanza
una excepción, se descartan sus cambios al plan y se puede reintentar la
preparación. No se revierten los efectos externos del callback.

## Escuchar y vetar persistencia

`registerEvent(event, listener)` registra un callable síncrono o async
que recibe la instancia del modelo. El despacho espera los resultados
awaitables.

| Operación | Orden de eventos si tiene éxito |
| --- | --- |
| Lectura de modelos | `retrieved` después de hidratar y antes de cargar relaciones. |
| Insertar con `save()` | `saving` → `creating` → `created` → `saved`. |
| Guardar un modelo existente | `saving` → `updating` → `updated` → `saved`, aunque un guardado sin cambios no ejecute SQL. |
| `delete()` o `forceDelete()` | `deleting` → `deleted`. |
| `restore()` de instancia | `restoring` → `restored`. |

```python
def require_title(document: Document) -> bool:
    return bool(document.title and document.title.strip())


Document.registerEvent("saving", require_title)
```

Solo `saving`, `creating`, `updating`, `deleting` y `restoring` admiten
veto. Devolver exactamente `False` interrumpe ese evento y cancela la
operación. Comprueba el booleano de las escrituras de instancia cuando
importe confirmar la persistencia; `Model.create()` devuelve el modelo
incluso después de un veto.

Un observer es un objeto con métodos nombrados como eventos; se registra con `Document.observe(observer)`. Si pasas una clase, se instancia sin argumentos: construye el objeto antes si necesita dependencias. `flushEvents(event=None)` limpia listeners y resulta útil para aislamiento de pruebas. El registro es por clase y se hereda al crear subclases; no registres listeners repetidamente durante cada petición.

Si se intenta una escritura y no encuentra la fila, la operación de
instancia devuelve `False` sin sus eventos posteriores. Los atributos
locales pueden reflejar el cambio intentado. Las excepciones de los
listeners se propagan. Los eventos posteriores se ejecutan al terminar
bien la operación, no al confirmar una transacción exterior: `created`
no demuestra que la fila se haya confirmado. Planifica los efectos
externos teniendo en cuenta la reversión y los reintentos. Las
escrituras en bloque no ejecutan eventos de instancia.

## Eliminación lógica

La eliminación lógica requiere **tanto** `soft_deletes=True` como una
columna de borrado declarada, llamada `deleted_at` por defecto
(`DELETED_AT` cambia el nombre). **Sin esa columna, `delete()` elimina
físicamente aunque el flag esté activo.** Declárala anulable y migra la
tabla en consecuencia. El ORM marca como anulables las definiciones en
la clase; en una definición compartida, una columna de borrado no
anulable provoca `OrmConfigurationException`.

Con la política activa, `await document.delete()` marca la columna en
vez de quitar la fila. Las lecturas excluyen esas filas por defecto.
`withTrashed()` las incluye, `onlyTrashed()` selecciona solo esas filas
y `withoutTrashed()` restablece el valor predeterminado al componer la
consulta. `await document.restore()` borra la marca;
`await document.forceDelete()` elimina definitivamente.
`document.trashed()` consulta el estado local.

Los terminales de builder `restore()` y `forceDelete()` devuelven
recuentos sin listeners por instancia. `restore()` actúa sobre filas
eliminadas y devuelve `0` si el modelo no usa eliminación lógica.
`forceDelete()` incluye tanto las filas eliminadas como las activas
antes de aplicar filtros. No dependas de `onlyTrashed().forceDelete()`
para acotar un builder nuevo: añade `whereNotNull("deleted_at")` y los
filtros de identidad o negocio correspondientes. `DB.table("documents")`
ve filas eliminadas salvo que añadas el filtro.

## Verificar reglas

Prueba el veto, la excepción y el éxito por separado. Comprueba que una consulta habitual excluya eliminados y que una consulta administrativa requiera una selección explícita. Si usas un scope para separar organizaciones, incluye tests de consultas crudas y de escrituras: el scope no establece una frontera de seguridad de base de datos.
