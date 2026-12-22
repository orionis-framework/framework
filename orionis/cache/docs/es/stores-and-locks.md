# Configurar stores y coordinar regeneraciones

Elige el store según el ámbito en que los llamadores deban compartir valores
y coordinar la regeneración de claves ausentes.

| Store | Alcance de los valores | Coordinación con `lock()` |
| --- | --- | --- |
| `memory` | Una instancia en un proceso. Los valores se pierden al reiniciar. | Lease de aiocache limitado a la instancia. |
| `file` | Entradas JSON en un directorio compartido por llamadores con acceso al mismo sistema de archivos. | Lock de asyncio para el mismo bucle, directorio resuelto y clave con prefijo. Las operaciones sobre archivos usan otros locks. |
| `redis` | El endpoint y la base Redis configurados. La persistencia y la expulsión dependen del servidor. | Lease de aiocache que comprueba el propietario al liberar. Las notificaciones de espera son locales al proceso. |
| `memcached` | El endpoint Memcached configurado. El servidor puede expulsar valores. | Lease de aiocache que elimina la clave al liberar, sin comparar el propietario. |
| `database` | La conexión y las tablas SQL configuradas. | Fila única por clave y un token de propietario, con un lease de tiempo limitado. |

Cada gestor crea y reutiliza un repositorio por store, incluso cuando varias
llamadas lo solicitan por primera vez a la vez. `manager.store()` selecciona
el store predeterminado. `manager.store("redis")` selecciona un nombre
canónico explícito. Los nombres desconocidos y los stores Redis, Memcached o
database deshabilitados lanzan `CacheStoreException`. La configuración admite
los cinco nombres anteriores. Para aportar otra implementación, inyecta tu
propio `ICacheManager` o construye un `CacheRepository` con un backend
compatible. [Referencia de API](api-reference.md)

Los stores asíncronos de clave y valor codifican los datos en JSON con msgspec.
Los tipos de Python pueden cambiar al leerlos, por ejemplo de tupla a lista.
Usa la caché de artefactos si necesitas su serializador con más tipos.
[Valores en caché](caching-values.md) · [Artefactos de código](source-artifacts.md)

## Configurar los stores

Define las variables de entorno antes de iniciar la aplicación. Tanto las
entidades del núcleo en `orionis.foundation.config.cache` como la plantilla
`config/cache.py` leen estas claves. Los valores predeterminados siguientes
se aplican en ausencia de las variables.
Con la carga automática de dotenv habilitada, el valor de `.env` para una
variable como `CACHE_STORE` sustituye al del proceso al cargar el archivo.
[Configuración del entorno](../../../environment/docs/es/typed-configuration.md)

| Opción | Variable de entorno | Valor predeterminado |
| --- | --- | --- |
| `cache.default` | `CACHE_STORE` | `file` |
| `cache.prefix` | `CACHE_PREFIX` | `"orionis"` en el núcleo y `""` en la plantilla |
| `cache.stores.file.path` | `CACHE_FILE_PATH` | `storage/framework/cache/data` |
| `cache.stores.redis.endpoint` | `REDIS_HOST` | `127.0.0.1` |
| `cache.stores.redis.port` | `REDIS_PORT` | `6379` |
| `cache.stores.redis.db` | `REDIS_DB` | `0` |
| `cache.stores.redis.password` | `REDIS_PASSWORD` | `None` |
| `cache.stores.memcached.endpoint` | `MEMCACHED_HOST` | `127.0.0.1` |
| `cache.stores.memcached.port` | `MEMCACHED_PORT` | `11211` |
| `cache.stores.database.connection` | `DB_CACHE_CONNECTION` | `None`, la conexión predeterminada de la aplicación |
| `cache.stores.database.table` | `DB_CACHE_TABLE` | `cache` |
| `cache.stores.database.lock_table` | `DB_CACHE_LOCK_TABLE` | `cache_locks`, también si la opción es `None` |

Las rutas relativas de `file` se resuelven desde `app.basePath`. Los puertos
son enteros entre `1` y `65535`, el índice de Redis es un entero no negativo,
y los nombres de tablas SQL solo admiten letras minúsculas y guiones bajos.
El campo `driver` de cada store debe coincidir con su tipo. `Stores` crea
las cinco configuraciones por defecto. Puedes pasar `None` para deshabilitar
Redis, Memcached o database. Memory solo tiene el nombre fijo del driver y
se puede seleccionar incluso si su configuración es `None`.

La aplicación admite `app.withConfigCache(...)` antes de bloquear la
configuración de arranque. En una carga nueva, la aplicación combina primero
esos campos y después aplica los campos coincidentes de las dataclasses de
configuración detectadas, incluida la plantilla `BootstrapCache`. Al reutilizar
un bootstrap compilado puede mantenerse la configuración anterior. Aplica
los cambios al iniciar la aplicación, porque el gestor ya resuelto conserva
su configuración y sus repositorios.
[Entidades del núcleo](../../../foundation/config/cache/__init__.py) ·
[Configuración de la plantilla](../../../../config/cache.py) ·
[Configuración de la aplicación](../../../foundation/docs/es/configuration.md)

Este ejemplo independiente valida la configuración sin abrir un backend.

```python
from orionis.foundation.config.cache import Cache as CacheConfig

settings = CacheConfig(
    default=" MEMORY ",
    prefix="catalog",
    stores={"file": {"path": "storage/framework/cache/catalog"}},
)
assert settings.default == "memory"
assert settings.prefix == "catalog"
assert settings.stores.file.path == "storage/framework/cache/catalog"
```

### Preparar un store de base de datos

Usa una conexión que haga cumplir las restricciones de unicidad. El backend
rechaza motores que carecen de esa capacidad, incluido Redshift. Usa nombres
de tabla distintos para las entradas y los locks en la misma conexión y
reserva esas tablas para esta caché. Orionis las crea en el primer uso según
las reglas de prefijos de la conexión. La conexión debe
poder consultar el esquema y crear las tablas faltantes. Para prepararlas
explícitamente al desplegar, ejecuta este comando en la raíz de la aplicación.

```shell
orionis cache:migrate
```

El comando usa el store database configurado con independencia del store
predeterminado. Crea las tablas faltantes, conserva los datos existentes y usa
el mismo esquema que la inicialización diferida. El historial de migraciones
de la aplicación se gestiona por separado. El comando devuelve `0` si termina
correctamente y `1` si falta la configuración del store o falla
la base de datos. Para cambios en un esquema existente, usa las migraciones
normales de base de datos.
[Comandos de almacenamiento interno](../../../database/docs/es/migrations-and-seeders.md#preparar-tablas-internas-del-framework) ·
[Implementación del comando](../../../console/commands/cache/migrate.py)

## Coordinar la regeneración con locks

`CacheRepository.lock(key, timeout=None)` devuelve un gestor de contexto
asíncrono. La adquisición ocurre al entrar en `async with`. El contexto
entrega la propia instancia de `CacheLock` e intenta liberarla al salir.
`Cache.lock(...)` usa el store predeterminado. Llama a `await Cache.pin()`
antes de esperar que `Cache.store()` o `Cache.lock()` devuelvan el objeto
concreto directamente. Un `async with Cache.lock(...)` sin fijar la fachada
también puede resolverla al entrar. Usa el mismo prefijo y clave de lock para
los llamadores que deban coordinarse.

| Backend | Aplicación de `timeout` |
| --- | --- |
| `file` | Tiempo límite en segundos para adquirir el lock. `None` espera indefinidamente. Una espera finita puede lanzar `TimeoutError`. El lock sigue activo hasta salir del contexto. |
| `database` | Un valor finito fija el tiempo de espera y la duración del lease. Con `None` la espera es indefinida y el lease dura diez segundos. Se sondea cada 0,05 segundos y puede lanzarse `TimeoutError`. Solo el propietario cuyo token coincide puede eliminar la fila. |
| `memory`, `redis`, `memcached` | Duración del lease en segundos, diez por defecto con `None`. aiocache puede dejar pasar a quien espera sin volver a adquirir el lease. |

La expiración del lease de database usa el reloj de pared y el tiempo de
espera se mide con el reloj del bucle de eventos. Si el lease vence, otro
llamador puede entrar mientras el cuerpo anterior sigue en ejecución.
Redis comprueba el token al liberar, pero `lock()` puede avanzar en otro
proceso al faltar una notificación local. En Memcached, la liberación puede
borrar el lease de un sucesor al vencer el anterior. Usa estos locks para
reducir trabajo duplicado de caché. Protege las invariantes de negocio con
transacciones o restricciones. Los locks de caché carecen de renovación
automática del lease y de tokens de fencing.

`remember()` puede calcular varias veces una misma clave ausente. Haz que
cada llamador adquiera el mismo lock y vuelva a consultar el valor dentro
del bloque o usa `rememberOnce()` para agrupar consultas concurrentes en el
mismo bucle, con el mismo backend y clave. Con un lease explícito,
`rememberOnce()` usa para Redis un bucle de adquisición independiente con
límite de espera y comprueba el token al liberar. `wait_timeout` se aplica
por separado a cada fase de espera y limpieza en Redis. Los demás stores
conservan las garantías de su backend. [Agrupación de consultas](caching-values.md)

Este helper se ejecuta en una aplicación inicializada. Selecciona memory de
forma explícita y usa un lock en torno a la consulta y la regeneración. La
clave del ejemplo solo coordina las llamadas que usan esta instancia de
repositorio.

```python
from orionis.support.facades import Cache


async def load_listing(product_id: int) -> dict[str, int]:
    await Cache.pin()
    store = Cache.store("memory")
    key = f"listing:{product_id}"
    async with store.lock(f"refresh:{key}", timeout=2):
        return await store.remember(key, 30, lambda: {"id": product_id})
```

## Escrituras condicionales de sesión

Para las [sesiones protegidas](../../../session/docs/es/stores-and-concurrency.md#aplicaciones-con-rutas-de-página),
los backends de caché de archivo y SQL comparan el valor JSON exacto bajo
un bloqueo de archivo o dentro de una transacción. Memoria, Redis y Memcached
usan su propio token de comparación. El bloqueo temporal para regenerar
una entrada de caché por sí solo no garantiza exclusividad al guardar una
sesión después de una petición larga.

## Límites operativos

- `clear()` vacía todo el store. El prefijo califica las claves individuales
  y los nombres de locks, pero el vaciado lo ignora. La operación vacía la
  instancia de memoria, los archivos JSON y temporales del directorio de
  caché, la base Redis seleccionada, el servidor Memcached o la tabla de
  entradas SQL. El store memory también cancela los temporizadores de las
  entradas borradas. Usa un store dedicado si necesitas vaciarlo de forma
  independiente. En Memcached, usa segundos enteros para los TTL finitos y
  los leases de locks.
- Las operaciones de archivo se ejecutan en hilos de trabajo. Las
  escrituras y eliminaciones usan locks de archivo que abarcan varios
  procesos, y las escrituras se publican mediante reemplazo atómico. Esto
  protege operaciones individuales. `lock()` protege un bloque solo entre
  usuarios del mismo bucle y directorio. Las operaciones individuales
  terminan el trabajo activo antes de propagar la cancelación. Un lote
  cancelado termina su paso actual y se detiene antes de la siguiente
  entrada. Los timestamps Unix de vencimiento sobreviven a reinicios. Los
  timestamps monotónicos antiguos se interpretan sin conversión.
- La liberación de un lock puede fallar. Cuando el cuerpo ya ha fallado,
  Orionis conserva esa excepción y reporta el fallo de liberación mediante
  un runtime de fallos activo. Un fallo al liberar tras completar el cuerpo
  puede propagarse.
- Resolver un store no comprueba la disponibilidad de un servicio remoto.
  Los repositorios se reutilizan y sus clientes siguen el ciclo de vida
  del backend seleccionado. El gestor carece de un método público para
  cerrar un store individual.

[Índice en español](README.md) · [Store file](../../stores/file.py) ·
[Store database](../../stores/database.py) · [Implementación de locks](../../locks/lock.py) ·
[Leases de regeneración](../../locks/coalescing.py) · [Pruebas de locks](../../../../tests/cache/test_cache_lock.py)
