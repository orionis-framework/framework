# Referencia de API de colas

[Colas](README.md) · [English](../en/api-reference.md)

## Puntos de entrada

Importa `BaseJob`, `JobContext`, `PendingDispatch` y `JobEnvelope` desde
`orionis.queues`. Importa **`Queue` desde `orionis.support.facades`**:
la clase `Queue` de `orionis.foundation.config.queue` configura el servicio,
no envía jobs. Consulta las [firmas de la fachada](../../../support/facades/queue.pyi).

| Llamada en una aplicación inicializada | Retorno y comportamiento |
| --- | --- |
| `Queue.dispatch(job, *, timeout=None, retry_after=None, backoff=None)` | Síncrona. Recibe una instancia de `BaseJob` y devuelve un nuevo `PendingDispatch`. `await pending` envía el mensaje una sola vez y devuelve su UUID como cadena. |
| `await Queue.resolve()` / `await Queue.boot()` | Resuelve el singleton `IQueueManager` / descubre y registra jobs (`None`). El proveedor se encarga normalmente del arranque. |
| `await Queue.connection(name=None)` | `IQueueDriver` en caché para la conexión indicada o la predeterminada. Resolver un driver Redis no comprueba la conectividad. |
| `await Queue.worker(connection=None, queues=None, concurrency=None)` | Nuevo `IWorker` para una conexión durable. `None` selecciona, respectivamente, la conexión configurada, su canal predeterminado y la concurrencia configurada. Para elegir canales, pasa una tupla no vacía en orden de prioridad. |
| `await worker.run(*, stop_when_empty=False, max_jobs=None)` | `int`: intentos procesados, no éxitos. `max_jobs` es un entero positivo o `None`. `worker.stop()` es síncrono; espera a que termine `run()`. |
| `await Queue.failed()` | `IFailedJobRepository` de resolución diferida, respaldado por la conexión SQL configurada para fallos. |
| `await Queue.retryFailed(failed_id)` | Envía el mensaje con su ID de job y destino originales y después olvida ese fallo. Devuelve el ID del envío. Un registro ausente o un plazo vencido produce `QueueRetryError`. |
| `await Queue.migrate()` / `await Queue.close()` | `None`. Prepara las tablas SQL / cierra recursos propios de colas. Ninguna de las dos operaciones inicia un worker. |

`.onConnection(name)`, `.onQueue(name)`, `.delay(seconds)`, `.timeout(seconds)`,
`.retryAfter(seconds)` y `.backoff(seconds)` devuelven el mismo `PendingDispatch`.
Para cada opción prevalece el último valor indicado antes de `await`. Al omitir
un argumento de envío o pasar `None`, se hereda el valor de la clase o el de
la configuración.

Consulta la [guía de jobs](jobs-and-dispatch.md) para ver ejemplos de opciones
por envío y [workers y fallos](workers-and-failures.md) para las decisiones del contexto.

## Contratos y tipos de mensaje

Importa contratos desde su módulo de definición, no desde la raíz de
`contracts`. Los jobs de aplicación normalmente solo necesitan `BaseJob`
y los servicios inyectados. Para inyección, adaptadores y dobles de prueba:

- [IQueueManager](../../contracts/manager.py): servicio detrás de la fachada.
  Su método `dispatch` tiene la misma firma y comportamiento que `Queue.dispatch`.
- [IJobSerializer](../../contracts/serializer.py): `register(job_type)`,
  `encode(job) -> (identidad, bytes)`, `decode(identity, payload) -> BaseJob`,
  `encodeEnvelope(envelope) -> bytes` y `decodeEnvelope(payload) -> JobEnvelope`
  son síncronos. `JobSerializer` está en `orionis.queues.serializer`.
- [IQueueDriver](../../contracts/driver.py): métodos async `push(envelope, delay=0) -> str`,
  `reserve(queues, retry_after) -> ReservedJob | None`,
  `release(reserved, delay=0) -> bool`, `delete(reserved) -> bool`,
  `size(queue) -> int`, `clear(queue) -> int` y `close() -> None`.
  El argumento `retry_after` de `reserve` indica la duración de la reserva
  cuando el envelope omite ese campo.
  `size` y `clear` incluyen jobs reservados y retrasados. En un driver durable,
  `False` al liberar o eliminar indica que ya no se poseía una reserva válida.
- [IWorker](../../contracts/worker.py): además de `run` y `stop`,
  `await execute(reserved, *, raise_errors=False)` procesa una reserva existente
  y devuelve `None`. Usa `run` para el consumo normal.
- [IFailedJobRepository](../../contracts/failed_repository.py): métodos async
  `record(reserved, connection, exception) -> FailedJob`, `all() -> tuple[FailedJob, ...]`
  (por fecha de fallo y luego ID), `find(id) -> FailedJob | None`,
  `forget(id) -> bool` y `close() -> None`. Pasa el ID de fallo por posición.

| Registro | Contenido |
| --- | --- |
| [JobEnvelope](../../entities/envelope.py) | Inmutable con argumentos por nombre: `id`, `job` (`module:qualname`), `payload` (bytes del estado), `connection`, `queue`, `max_tries`, `timeout`, `backoff`, `retry_after` opcional, `retry_until=None` y `version=1`. El gestor siempre proporciona un timeout positivo al enviar. |
| [ReservedJob](../../entities/reserved_job.py) | `id`, `payload` (el **mensaje entero** codificado, no solo el estado), `queue`, `attempts`, `token`, `reserved_until`. Una reserva nueva cambia el token e incrementa el número de intentos. |
| [FailedJob](../../entities/failed_job.py) | `id` del fallo, `job_id` original, `connection`, `queue`, `payload` del mensaje, `attempts`, `exception_type`, `exception_message`, `traceback` y `failed_at` en segundos epoch. |

Los dos últimos tipos están en `orionis.queues.entities.reserved_job` y
`orionis.queues.entities.failed_job`; no se exportan desde la raíz de colas.

`BaseJob.retry_after: ClassVar[float | None] = None` establece la duración de
reserva predeterminada de la clase. Si ni el envío ni la clase la especifican,
`JobEnvelope.retry_after` toma el valor `msgspec.UNSET` y se omite del JSON.
Si se especifica una duración positiva y finita, el envelope la guarda como `float`.

## Errores

Importa las excepciones de ejecución desde `orionis.queues.exceptions`.
`QueueError` hereda de `RuntimeError`; no todos los errores del job,
la configuración o la base de datos se envuelven en él.

| Tipo | Cuándo se produce |
| --- | --- |
| `QueueConfigurationError` | Destino, declaración de handler, combinación de timeout y reserva, u opciones del worker inválidos. En el arranque las entidades de configuración también pueden lanzar `TypeError` o `ValueError`. |
| `QueuePayloadError` / `UnknownJobError` | Datos inválidos / identidad ausente del registro confiable. El segundo hereda del primero. |
| `QueueDispatchError` | Cambio de opciones después de iniciar el envío, demora no nula en sync o intento de liberar un job sync. |
| `QueueLeaseError` | Se repite una operación del contexto o no puede completarse sobre la reserva original. |
| `QueueRetryError` | El reintento no es admisible por plazo, intentos o ausencia del registro de fallo al reenviar. |
| `QueueStorageError` | Almacenamiento incompatible, transición Redis inválida o intento de reservar dentro de una transacción SQL. También pueden propagarse errores de Database. |
