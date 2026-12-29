# Workers, reintentos y fallos

[Colas](README.md) · [Referencia de API](api-reference.md) · [English](../en/workers-and-failures.md)

## Consumir trabajo durable

Para preparar todas las tablas SQL de colas configuradas y el almacenamiento de fallos antes de iniciar workers, ejecuta `orionis queue:migrate`; consulta la [configuración del backend](drivers-and-configuration.md#preparar-las-tablas-de-colas). La creación perezosa de tablas sigue disponible.

Arranca un worker desde la raíz de la aplicación con la misma versión de código y configuración que el productor:

```shell
orionis queue:work database --queue high,default --concurrency 4
orionis queue:work database --queue reports --stop-when-empty --max-jobs 100
```

Las colas se recorren en orden de prioridad; un flujo continuo en `high` puede retrasar `default`. Cada worker tiene consumidores propios hasta su concurrencia y cada ejecución recibe un scope de DI aislado. `--max-jobs` cuenta reservas procesadas, incluidos intentos fallidos y reintentos, no solamente jobs únicos completados.

`--stop-when-empty` termina cuando no hay trabajo **listo**; puede haber mensajes con delay futuro. Para servicio continuo omite esa opción y configura supervisión/reinicio externo. No existe en esta capa un supervisor distribuido integrado.

La API de servicio equivalente es:

```python
from orionis.support.facades import Queue


async def drain_reports() -> int:
    worker = await Queue.worker("database", queues=("reports",), concurrency=2)
    return await worker.run(stop_when_empty=True, max_jobs=100)
```

`worker.stop()` solicita dejar de reservar y permite terminar ejecuciones activas. Las señales del comando CLI siguen este flujo. Cancelar la ejecución interna intenta liberar reservas pendientes cuando es posible; un lease perdido no se puede confirmar. La parada no deshace efectos de negocio ya realizados.

Cancelar `run()` solicita detenerse y espera a los consumidores antes de
propagar la cancelación; no cancela de inmediato todos los handlers. No
inicies un segundo `run()` sobre un worker activo. Un error al reservar puede
terminar la ejecución; los errores ordinarios de `handle` se gestionan por
intento para permitir procesar otros jobs.

## Reservas, timeout y recuperación

El driver reserva atómicamente durante `retry_after` y entrega un token de fencing. La finalización exige que la reserva siga perteneciendo a ese intento. Tras caída del worker y vencimiento del lease, otro consumidor puede reservar de nuevo. Ese mecanismo evita confirmar con un token obsoleto, pero no impide que un proveedor externo haya recibido ya la acción.

`timeout` debe ser estrictamente menor que el `retry_after` efectivo del job.
El worker limita la ejecución al 95 % del tiempo restante de la reserva para
dejar margen para la confirmación y el manejo de fallos. El límite usa
`asyncio.timeout` y requiere que el handler ceda el control al bucle de
eventos. Divide operaciones extensas y usa APIs asíncronas.

Al enviar, el envelope guarda `timeout`, el máximo de intentos, `backoff`
y el plazo que devuelve `retryUntil()` (segundos epoch absolutos o `None`).
Si el envío o la clase definen `retry_after`, el mensaje también lo conserva.
Para mensajes sin ese campo, incluidos los ya encolados, el driver usa el
`retry_after` vigente de la conexión en cada reserva.

**Actualiza y reinicia todos los workers antes de habilitar jobs únicos en los
productores.** Para colas SQL, ejecuta `orionis queue:migrate` para preparar la
tabla auxiliar. Los workers anteriores rechazan los campos desconocidos del
mensaje, incluidos `retry_after` por job y los datos de unicidad. Al retirar
mensajes pueden dejar claves sin liberar. Los mensajes existentes sin clave
siguen siendo independientes. Activar la política no los agrupa retroactivamente.

## Reintentos y decisiones explícitas

`tries=3` permite el primero y dos reintentos. Para `backoff=(1.0, 5.0)`, el primer fallo espera un segundo y los siguientes usan cinco; si se agota la secuencia se repite su último valor. El worker no reintenta fallos de payload, configuración o elegibilidad de retry como si fueran errores temporales de negocio. Un deadline vencido o agotamiento de intentos lleva a fallo terminal.

Para reintentar automáticamente, el *próximo instante de disponibilidad*
(ahora más backoff) debe ser estrictamente anterior a `retryUntil()`. Es
un límite de elegibilidad, no una orden de interrumpir un handler que ya
está en ejecución.

Un `handle(self, context: JobContext)` puede decidir:

| Operación async | Efecto |
|---|---|
| `await context.release(delay=5.0)` | Libera para otro intento. |
| `await context.delete()` | Confirma y elimina la reserva. |
| `await context.fail(error)` | Registra fallo terminal y confirma. |

`id`, `attempts`, `queue`, `connection`, `finished` y `failure` permiten inspección. Tras una transición completa, otra produce `QueueLeaseError`. Después de `release`, `delete` o `fail`, devuelve de `handle`: continuar puede producir efectos aunque el contexto ya terminó. Si termina normalmente sin decisión, el worker confirma automáticamente.

## Inspeccionar y recuperar fallos

```shell
orionis queue:failed
orionis queue:retry failure-id
orionis queue:forget failure-id
```

Se guarda el payload original con detalles de excepción y traceback. Protege ese almacenamiento: puede contener datos de negocio sensibles. `await Queue.failed()` devuelve el repositorio, con `all()`, `find(id)` y `forget(id)` async. `await Queue.retryFailed(id)` reenvía el envelope por su conexión original y elimina el registro de fallo **después** de un push correcto; conserva la identidad del job y reinicia intentos en el backend. Un deadline original vencido impide retry; un push fallido conserva el registro.

Usa `await repo.find(failed_id=failure.id)` o `await repo.forget(failed_id=failure.id)` con el identificador del registro de fallo. También puedes pasarlo por posición. El repositorio SQL conserva el alias `failure_id` y rechaza una llamada que incluya ambos nombres.

Al reenviar un [job único](jobs-and-dispatch.md#evitar-jobs-duplicados) se usan
la clave y el modo de liberación almacenados. Si otro job ocupa la clave,
`retryFailed()` lanza `QueueRetryError` y conserva el fallo para reintentarlo
después. Espera a que el job activo libere la clave antes de volver a intentar.

`queue:forget` elimina la evidencia del fallo sin ejecutar trabajo.
`queue:clear [connection] --queue reports` elimina los jobs listos, retrasados
**y reservados** junto con sus claves de unicidad. Puede invalidar trabajo en
curso y permitir de inmediato otro envío con la misma clave.

Usa el **ID del fallo** que muestra `queue:failed`, no el `job_id` original,
para `retry` y `forget`. Registrar dos veces la misma reserva identifica el
mismo fallo; otra reserva puede producir un ID nuevo. El reintento envía
primero y olvida después: no es una operación atómica. Si falla el segundo
paso, comprueba ambos almacenes antes de repetir. Al omitir `--queue`,
`queue:clear` apunta al canal literal `default`, no necesariamente al canal
predeterminado de la conexión elegida.

Si falla el repositorio de fallos, el worker puede conservar una reserva sin confirmar para recuperación tras vencimiento y registra el problema. Monitoriza tanto fallos de negocio como fallos de almacenamiento. Ningún registro/ACK de cola coordina atómicamente un pago o envío externo: aplica claves de idempotencia, operaciones condicionales o reconciliación en el servicio de negocio.

## Driver sync y límites actuales

Sync ejecuta un solo intento en el envío, propaga su error y no conserva retry; también puede necesitar el repositorio SQL para un fallo terminal. No uses `.delay()` ni `context.release()` con él. No hay APIs incluidas de cadenas, batches de jobs, routing por decorador, heartbeat de lease o cancelación remota de efectos externos. Estas capacidades requieren diseño de aplicación/extensión y no deben inferirse de otros frameworks.
