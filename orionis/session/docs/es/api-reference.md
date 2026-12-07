# Referencia de API de sesiones

[Manual](README.md) · [English](../en/api-reference.md)

## Importaciones y responsabilidades

| Importación | Uso |
| --- | --- |
| `from orionis.session.contracts import ISession, ISessionStore` | Inyecta `ISession` en los handlers. `ISessionStore` es el contrato asíncrono de persistencia. |
| `from orionis.support.facades import Session` | Accede a la sesión vinculada a la petición, no a un almacén global. `Session.scopedInstance()` y `await Session.resolve()` devuelven esa instancia; sin ámbito activo o vínculo se lanza `RuntimeError`. |
| `from orionis.session.session import Session` | Construye un estado independiente, por ejemplo en una prueba unitaria. No lo vincula a una petición ni lo persiste. |
| `from orionis.foundation.config.session import Session as SessionConfig` | Configura el comportamiento, no los datos. Consulta los [valores predeterminados](configuration-and-security.md). |
| `from orionis.session.manager import SessionManager` | Coordina la sesión de la petición con el almacén y la cookie de respuesta. |

Con los valores predeterminados, `Session(id=None, data=None, *, started=False,
is_new=True)` no tiene ID ni cambios pendientes. Si le pasas un diccionario,
lo usa por referencia. En la aplicación, deja el ID y los flags al gestor.
Las propiedades son síncronas y de solo lectura: `id` es `str` o `None`;
`started`, `dirty`, `invalidated`, `isNew` y `wantsRegenerate` son booleanos.
`started` no demuestra que la sesión esté guardada.

## Datos de la petición

Todos los métodos de la tabla son síncronos, tanto en la sesión inyectada
como en la fachada. Los que modifican el estado devuelven `None`; no los encadenes.

| Llamada | Comportamiento |
| --- | --- |
| `get(key, default=None)` / `has(key)` | Valor guardado o predeterminado / presencia de la clave, incluso si contiene `None`. No activan la sesión. |
| `put(key, value)` / `forget(key)` | Asigna el valor / elimina la clave si existe. Una asignación distinta activa la sesión y genera su ID; un valor igual no cambia el estado. |
| `clear()` / `all()` | Vacía los datos sin pedir revocación / devuelve una copia superficial del diccionario, incluidos valores reservados. |
| `flash(key, value)` / `getFlash(key, default=None)` | Escribe en la bolsa nueva / lee primero la bolsa nueva, después la anterior y finalmente el valor predeterminado. Leer no consume el dato. |
| `flashInput(values)` / `getOldInput(key, default=None)` | Combina datos filtrados de un mapping de formulario / lee un campo de entrada anterior. |
| `flashErrors(errors)` / `getErrors()` | Combina mensajes por campo desde un mapping o excepción de validación / devuelve `dict[str, list[str]]` (vacío si no hay una bolsa válida). Una entrada no admitida produce `TypeError`. |
| `setPreviousUrl(url)` / `getPreviousUrl(default=None)` | Guarda la cadena / la devuelve o usa el valor predeterminado. El setter no valida destinos. |
| `regenerate()` / `invalidate()` | Solicita un nuevo ID al guardar, conservando los datos / vacía los datos y solicita revocación y expiración de la cookie. Ninguno accede al almacén al llamarlo. |

Consulta [estado y flash](state-and-flash.md) para los helpers de redirección
y el filtrado de formularios. Evita claves de aplicación reservadas por
flash, CSRF, identidad o navegación.

## Infraestructura

`SessionManager(app, cache)` selecciona un almacén según la configuración de
la aplicación. `tracksPreviousUrl` expone el flag de seguimiento. En el
pipeline web, deja las siguientes llamadas al middleware:

- `await start(request) -> Session`: restaura un registro vivo o devuelve una
  sesión perezosa nueva, envejece el flash y vincula `ISession`. No reutiliza
  un ID desconocido para crear otra sesión.
- `await save(response, session) -> None`: invalida, rota, persiste u omite la
  renovación según el estado; actualiza la cookie cuando corresponde.
- `await abort(session) -> None`: atiende la revocación pendiente en una salida
  excepcional. No es un guardado ni una operación general de deshacer.

`SessionRecord(id, data, expires_at)` es una dataclass mutable de
`orionis.session.entities.record`. Espera un ID de texto, un diccionario y un
`datetime` con desplazamiento efectivo; un vencimiento sin zona provoca
`ValueError`. Representa el mismo instante en la zona de la aplicación.

| Método asíncrono del store | Resultado |
| --- | --- |
| `read(session_id)` | `SessionRecord` o `None` si no está disponible. |
| `write(record)` | `None`; crea o sobrescribe, se usa para un ID nuevo. |
| `update(record)` | `bool`; reemplaza solo un registro vivo. No uses `write()` si devuelve `False`. |
| `delete(session_id)` | `True` si se eliminó, `False` si ya estaba ausente. |
| `gc()` | `None`; limpieza de vencidos específica del backend. |

Cada constructor está en su propio módulo bajo `orionis.session.stores`:
`memory.MemorySessionStore()`, `file.FileSessionStore(directory: Path)`,
`cache.CacheSessionStore(cache, store=None)` y
`database.DatabaseSessionStore(connection, table="sessions")`.
El store SQL añade `await migrate() -> None`. Revisa la
[semántica de almacenamiento](stores-and-concurrency.md) antes de elegir o implementar uno.

`SessionStorageException` hereda de `SessionException` (ambas en
`orionis.session.exceptions`). Por ejemplo, pasar un identificador inválido
directamente al store de archivos lanza la primera. No es una envoltura
universal: pueden propagarse errores del sistema de archivos, locks, códec,
caché o SQL. No los confundas con un `None` legítimo al leer ni con `False`
al intentar una actualización condicional.
