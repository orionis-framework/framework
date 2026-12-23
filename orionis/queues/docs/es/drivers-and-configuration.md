# Elegir y configurar un backend

[Colas](README.md) · [Referencia de API](api-reference.md) · [English](../en/drivers-and-configuration.md)

Configura `queue` en `config/queue.py`. `BootstrapQueue` reúne `default`, `connections`, `failed` y `worker`, utilizando entidades de `orionis.foundation.config.queue`. Una conexión de cola tiene un driver y uno o más canales lógicos; no equivale a un nombre de conexión SQL.

## Comparar drivers

| Driver | Ejecución | Persistencia / requisitos |
|---|---|---|
| `sync` | Durante `await dispatch` en el productor. | Sin almacenamiento durable; no acepta delay ni retry persistente. |
| `database` | Worker separado. | Tabla SQL, restricciones únicas impuestas y conexión de Database. |
| `redis` | Worker separado. | Redis accesible; claves bajo un prefijo propio. |

El default es `sync`. Cambia `QUEUE_CONNECTION=database` o `redis` antes de esperar comportamiento de trabajo diferido. El worker no se puede crear para `sync`: su reserve siempre queda vacío y el manager rechaza esa operación.

El driver database crea su esquema perezosamente. La tabla `jobs` contiene `id`, `queue`, `payload`, `attempts`, `available_at`, `reserved_until`, `reservation_token` y `created_at`. Redis utiliza transiciones atómicas y tokens de reserva. En ambos casos se puede recuperar trabajo después de vencer una reserva; no existe garantía de efectos externos exactamente una vez.

### Dónde se registran los jobs únicos

| Driver | Alcance de la [unicidad](jobs-and-dispatch.md#evitar-jobs-duplicados) |
| --- | --- |
| `database` | El driver inserta el mensaje y su clave en la misma transacción. Un rollback en esa conexión revierte ambas inserciones. Una restricción única sobre la clave resuelve los envíos concurrentes. |
| `redis` | El driver modifica la cola y su hash `:unique` en la misma operación Lua. El hash comparte el slot de clúster con las demás claves de la cola. |
| `sync` | La clave en memoria solo cubre ejecuciones simultáneas en la misma instancia del driver. Si envías dos jobs consecutivos, ambos se ejecutan. Como no hay espera, `unique_until_processing=True` permite ejecuciones simultáneas. |

La clave sigue el ciclo del mensaje sin un TTL independiente. Usa las
operaciones de la cola para eliminar trabajo. Borrar directamente filas SQL o
claves Redis puede dejar claves huérfanas o permitir envíos duplicados.

## Variables y defaults

| Área | Variables | Defaults |
|---|---|---|
| Selección | `QUEUE_CONNECTION` | `sync` |
| Sync | `QUEUE_SYNC_QUEUE`, `QUEUE_SYNC_RETRY_AFTER` | `default`, 90 s |
| Database | `QUEUE_DB_CONNECTION`, `QUEUE_TABLE`, `QUEUE_DB_QUEUE`, `QUEUE_DB_RETRY_AFTER` | DB default, `jobs`, `default`, 90 s |
| Redis | `REDIS_HOST`, `REDIS_PORT`, `REDIS_DB`, `REDIS_PASSWORD` | `127.0.0.1`, 6379, 0, sin contraseña |
| Redis namespace | `QUEUE_REDIS_PREFIX`, `QUEUE_REDIS_QUEUE`, `QUEUE_REDIS_RETRY_AFTER` | `orionis:queues`, `default`, 90 s |
| Fallos | `QUEUE_FAILED_DB_CONNECTION`, `QUEUE_FAILED_TABLE` | DB default, `failed_jobs` |
| Worker | `QUEUE_WORKER_CONCURRENCY`, `QUEUE_WORKER_SLEEP`, `QUEUE_WORKER_TIMEOUT`, `QUEUE_WORKER_TRIES`, `QUEUE_WORKER_BACKOFF` | 1, 1 s, 60 s, 3, `(0.0,)` |

Las duraciones son segundos finitos, no booleanos. `worker.sleep`,
`worker.timeout` y `retry_after` deben ser positivos en la configuración.
Backoff admite una lista o tupla no vacía de demoras no negativas; `tries`
y concurrencia son enteros positivos. `tries` incluye el primer intento.

Mantén `worker.timeout` **estrictamente por debajo** del `retry_after` de
cada conexión configurada. El timeout efectivo de cada job también debe ser
menor que su propia reserva. El [envío o la clase del job](jobs-and-dispatch.md)
pueden definir `retry_after` en segundos positivos y finitos para sustituir
el valor de la conexión. El valor del envío tiene prioridad.

Los nombres de colas y conexiones cumplen `[A-Za-z0-9][A-Za-z0-9_.-]{0,127}`. Las tablas
SQL usan identificadores ASCII sin calificar, con letra o guion bajo inicial.

Por ejemplo, antes de `app.create()` se puede seleccionar una tabla
independiente en la conexión SQL predeterminada. Un nombre personalizado
requiere un `driver` reconocido; `default` debe identificar una conexión
configurada.

```python
def configure_reports(app):
    app.withConfigQueue(
        default="reports",
        connections={
            "reports": {
                "driver": "database",
                "table": "report_jobs",
                "queue": "high",
                "retry_after": 90.0,
            }
        },
        worker={"timeout": 30.0, "tries": 3, "backoff": (1.0, 5.0)},
    )
```

Usa tablas SQL o prefijos Redis distintos para las conexiones durables con
nombre. Reserva `<tabla>` y `<tabla>_unique` en la misma conexión SQL. Separa
ambos nombres de la tabla de fallos y de otras colas. Comprueba que los
nombres con prefijo respeten el límite de identificadores de tu motor.

Redis recibe `endpoint`, `port` (1–65535), `db` (no negativo), `password`
y `prefix`, no una URL de conexión. El prefijo no debe contener llaves:
el driver añade la etiqueta de cada cola para colocar juntas sus claves de
mensajes listos, reservas, datos, intentos y tokens. Las transiciones atómicas
usan `EVALSHA`; solo `NOSCRIPT` provoca un `EVAL` de recuperación en el mismo
nodo. Esto recupera la caché de scripts, no errores arbitrarios de transporte
ni datos perdidos. La persistencia y replicación del servidor dependen del despliegue.

## Fallos requieren SQL incluso con Redis

El repositorio de fallos usa SQL incluso para jobs Redis y sync. Se resuelve
cuando se necesita. Elige un motor que imponga claves únicas, no Redshift.
El driver de colas database comprueba esta capacidad al construirse; la
migración la comprueba para *cada* tabla. Resolver el repositorio de fallos
por sí solo no demuestra compatibilidad.

Si falla la creación concurrente del esquema o la inserción de un fallo, la recuperación comprueba si otra operación ya la completó. Si esa consulta también genera un error de base de datos, se conservan el error original de creación o inserción y su causa; el error de recuperación se observa mediante el runtime central de fallos. Una tabla no confirmada no se marca lista y un registro no confirmado no se informa como persistido.

## Preparar las tablas de colas

Crea el almacenamiento antes de enviar jobs o iniciar workers:

```shell
orionis queue:migrate
```

El comando crea la tabla de jobs y la tabla auxiliar `<tabla>_unique` de
**todas** las conexiones de colas `database` configuradas, además de la
tabla central de fallos. Con los nombres predeterminados son `jobs`,
`jobs_unique` y `failed_jobs`. Respeta los prefijos SQL y se ejecuta incluso
si la conexión predeterminada de cola es `sync` o `redis`. No se conecta a Redis.

Puedes repetirlo: conserva las tablas existentes y sus datos. No modifica esquemas existentes ni ejecuta migraciones de la aplicación. La creación automática y perezosa de tablas sigue disponible. La operación de servicio equivalente es `await Queue.migrate()`.

Puedes comprobar los esquemas sin acceder a una base:

```python
from orionis.queues.schema import (
    build_failed_jobs_table,
    build_jobs_table,
    build_unique_jobs_table,
)

jobs = build_jobs_table("jobs")
claims = build_unique_jobs_table("jobs")
failed = build_failed_jobs_table("failed_jobs")
assert jobs.hasColumn("reservation_token")
assert claims.hasColumn("unique_key")
assert failed.hasColumn("traceback")
```

## Transacciones y ciclo de vida

Una inserción en cola database utiliza la conexión SQL administrada y participa en la [transacción](../../../database/docs/es/transactions.md) propiedad de la tarea si usa esa misma conexión. Al revertir, el mensaje tampoco queda enviado. Otra conexión o Redis no forman parte de esa unidad SQL. No hay API general de dispatch `afterCommit` ni protocolo distribuido que coordine esos sistemas.

Enviar y consumir no son equivalentes: **no** reserves ni ejecutes un worker
database dentro de una transacción existente en su conexión de cola. La
reserva lanza `QueueStorageError` para que se confirme antes de ejecutar el
job. Prepara las tablas antes de usar la cola si no puedes garantizar DDL
transaccional en el motor.

El provider registra serializer y manager como singletons, descubre jobs y fija la facade `Queue`; durante shutdown cierra recursos propios. `await Queue.connection(name)` obtiene el driver cacheado; `await Queue.close()` cierra clientes de cola sin desconectar servicios database compartidos. Normalmente el ciclo de aplicación debe encargarse del cierre.

El cierre espera las inicializaciones admitidas, separa los recursos en caché
e intenta cerrarlos todos. Entre errores de cierre tiene prioridad una
cancelación; si no la hay, se propaga el primer error y se informan los
secundarios centralmente. La cancelación del llamador espera la limpieza.
Una inicialización no puede cerrar su propio gestor. Detén los workers y
espera a que terminen primero: una resolución posterior puede crear otro
driver. El cierre no impide permanentemente que se envíe trabajo nuevo.

Las duraciones y los deadlines absolutos deben tener una representación de punto flotante finita. Los enteros demasiado grandes generan errores de configuración o payload de colas, no un desbordamiento numérico sin traducir; un deadline finito pasado sigue siendo una declaración válida que el worker rechazará como vencida.

Para extensiones, `IQueueDriver` define `push`, `reserve`, `release`, `delete`, `size`, `clear` y `close`, todos async. Un driver debe respetar fencing, vencimiento y los contratos de envelope/reserva. La configuración stock solo reconoce los tres drivers incluidos; implementar el contrato no registra automáticamente un nuevo nombre en el manager.
