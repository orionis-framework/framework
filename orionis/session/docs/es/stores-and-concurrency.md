# Elegir almacenamiento y entender concurrencia

[Índice de sesiones](README.md) · [English](../en/stores-and-concurrency.md)

Selecciona `SESSION_DRIVER` según el alcance de tus procesos y la disponibilidad necesaria. Todos los stores intercambian `SessionRecord`, con un identificador, los datos y el vencimiento `expires_at` en la zona de `config/app.py`. Los stores de archivo y caché representan el vencimiento en UTC y el de base de datos usa segundos Unix. La renovación, el TTL y la recolección de sesiones expiradas comparan instantes. La cookie contiene el identificador de sesión.

| Driver | Cuándo usarlo | Límite operativo |
|---|---|---|
| `memory` | Pruebas y desarrollo de un proceso. | Datos y revocaciones no se comparten entre workers; se pierden al reiniciar. |
| `file` | Persistencia en un filesystem local compartido apropiado. | JSON serializable, permisos de escritura y capacidad de temporales; comprobar semántica de locks en filesystem remoto. |
| `cache` | Reutilizar una caché configurada con TTL y reemplazo atómico. | Garantías y disponibilidad dependen del backend. |
| `database` | Compartir registros entre workers mediante una base configurada. | Tabla dedicada y permisos de esquema cuando se crea de forma perezosa. |

Consulta las opciones en la [tabla de configuración](configuration-and-security.md).
Si necesitas portabilidad entre drivers, guarda valores pequeños compatibles
con JSON: memoria copia en profundidad los registros, archivo y base de datos
codifican los datos con `msgspec.json`, y el repositorio de caché usa su
serializador configurado. Cambiar de driver no traslada las sesiones existentes.

### Preparar la tabla SQL

El store de base de datos usa `id` como clave primaria de texto, `payload`
como texto JSON y `expires_at` en segundos Unix enteros. Exige una conexión
que imponga restricciones únicas; en caso contrario, su constructor lanza
`orionis.database.QueryException`. En un despliegue puedes preparar la tabla:

```shell
python reactor session:migrate
```

El comando llama a `await DatabaseSessionStore.migrate()` para crear la tabla
si falta, sin eliminar los datos existentes. Usa `session.connection` y
`session.table` incluso si `session.driver` no es `database`. No cambia el
driver, traslada sesiones ni actualiza columnas incompatibles. Sin preparación
previa, las operaciones normales inicializan la tabla en su primer uso. El
store usa la conexión SQL de la aplicación sin hacerse cargo de cerrarla.

## Un store aislado para comprobar el contrato

```python
import asyncio
from orionis.session.entities.record import SessionRecord
from orionis.session.stores.memory import MemorySessionStore
from orionis.support.facades import DateTime


async def example():
    store = MemorySessionStore()
    record = SessionRecord(
        id="docs-example",
        data={"count": 1},
        expires_at=DateTime.now().add(minutes=5),
    )
    await store.write(record)
    loaded = await store.read(record.id)
    assert loaded is not None and loaded.data == {"count": 1}
    assert await store.delete(record.id)
    assert not await store.update(record)


asyncio.run(example())
```

El ID del ejemplo pertenece a la API de store. El manager valida IDs de cookies antes de enviarlos al backend; no utilices este ejemplo para fijar un ID elegido por un cliente.

## Mantener revocaciones ante carreras

`ISessionStore` define `read`, `write`, `update`, `delete` y `gc`, todos asíncronos. `write` crea/persiste el registro; `update` debe reemplazar únicamente un registro existente y vivo y devolver `False` si ya no puede hacerlo. No implementes `update` como un upsert incondicional: una petición atrasada podría recrear una sesión borrada por logout.

Si `update` devuelve `False` para una sesión restaurada, el gestor invalida
el estado local y termina sin emitir una cookie de reemplazo. La rotación
también se detiene si al eliminar el ID restaurado se descubre que ya no
estaba. Ninguna de las dos operaciones recrea la sesión revocada. Una
actualización condicional **no compara versiones**: dos peticiones pueden
actualizar un ID vivo y la última escritura del registro completo puede
sobrescribir los cambios de la otra. Guarda los contadores críticos y las
transacciones en el almacenamiento de dominio.

## I/O y limpieza

File escribe JSON compacto mediante reemplazo atómico y locks de bandas acotadas. Cache delega expiración al TTL del backend; database realiza updates condicionales y crea su estructura al necesitarla. `gc()` proporciona recolección de expirados en stores que la requieren; no supongas que cualquier backend elimina todos los archivos inmediatamente al expirar.

Memoria y archivo descartan registros expirados al leer y limpian entradas
vencidas mediante `gc()`. En SQL, `gc()` elimina filas expiradas. En caché
no hace nada: las claves usan el prefijo `session:` y el TTL del repositorio.
El gestor no hace un barrido en cada guardado. Dedica un directorio exclusivo
a sesiones: un archivo cuyo nombre coincida con el formato de sesión es
candidato a la limpieza.

Las rutas de archivos quedan fijadas al construir el store, también cuando el directorio es relativo. La cancelación espera a que termine el trabajo de archivo activo antes de propagarse; no revierte una operación ya completada. La recolección sólo considera nombres de sesión y temporales con el formato del escritor, y conserva los archivos ajenos. La limpieza de temporales adquiere el lock de la sesión y vuelve a comprobar su edad cuando termina cualquier escritura activa.

Los TTL de caché usan segundos enteros conservadores: un registro puede expirar hasta un segundo antes. Una escritura con menos de un segundo restante elimina su clave; una actualización condicional con ese plazo devuelve `False`. El store nunca envía TTL cero, que algunos backends interpretan como ausencia de expiración. Los relojes del backend y la latencia del transporte siguen influyendo en la eliminación. Las lecturas de base de datos rechazan plazos corruptos o no representables; si fallan tanto la inserción como su consulta de recuperación, se conserva el error original y se observa el fallo secundario.

Para un store propio implementa [ISessionStore](../../contracts/store.py), conserva copias independientes cuando corresponda y verifica expiración, fallo de update tras delete, corrupción y errores de I/O. La selección del manager está integrada para los cuatro drivers existentes: incorporar otro requiere integración de servicios propia; añadir una cadena arbitraria a `SESSION_DRIVER` no registra una clase.

Evidencia: [manager](../../manager.py), [memory](../../stores/memory.py), [file](../../stores/file.py), [cache](../../stores/cache.py), [database](../../stores/database.py). Pruebas: [memory](../../../../tests/session/stores/test_memory.py), [file](../../../../tests/session/stores/test_file.py), [database](../../../../tests/session/stores/test_database.py), [cache](../../../../tests/session/stores/test_cache.py).
