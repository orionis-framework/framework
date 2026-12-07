# Trabajo acotado y cancelación

[Manual](README.md) · [English](../en/concurrency.md)

Importa estas utilidades desde `orionis.support.concurrency`. No requieren
un contenedor. Prefiere las API asíncronas nativas; delega un callback
**síncrono** bloqueante cuando deba ejecutarse fuera del event loop. Usar
hilos no vuelve un cliente seguro entre hilos ni garantiza paralelismo de CPU.

## Elegir quién controla el pool

- `@threaded` conserva los metadatos de la función para introspección y DI y
  devuelve un callable async. Espéralo para obtener el resultado. Decorar
  una función de corrutina lanza `TypeError`. Las llamadas comparten un
  pool por proceso con cuatro workers y 32 plazas adicionales en espera.
- `BoundedExecutor(max_workers=4, *, max_pending=32, name="orionis-worker")`
  asigna un presupuesto propio. `max_workers` debe ser un entero positivo y
  `max_pending` uno no negativo (no booleanos); los valores inválidos producen
  `ValueError`. Los hilos se crean al necesitarlos. Reutiliza el mismo pool
  para las llamadas que deban compartir capacidad.

```python
import asyncio
from contextvars import ContextVar
from orionis.support.concurrency import BoundedExecutor

request_id = ContextVar("request_id", default="none")


async def main():
    pool = BoundedExecutor(max_workers=1, max_pending=0)
    token = request_id.set("example")
    try:
        assert await pool.run(request_id.get) == "example"
    finally:
        request_id.reset(token)
        await pool.aclose()


asyncio.run(main())
```

`await pool.run(callback, /, *args, **kwargs)` envía el trabajo con una
copia de las variables de contexto del llamador. Devuelve el resultado o
propaga la excepción del callback. Si no queda capacidad no espera: lanza
`WorkQueueFullError` (subclase de `RuntimeError`). Decide explícitamente si
rechazar o reintentar. La cancelación intenta retirar un callback en cola;
si ya está ejecutándose, debe terminar antes de propagarla. La capacidad se
libera cuando finaliza el trabajo nativo. Configura timeouts finitos de E/S:
cancelar al llamador no detiene un hilo bloqueado.

`pool.close()` es síncrono, cancela trabajo en cola y espera el cierre.
`await pool.aclose()` realiza ese cierre fuera del loop. Un pool cerrado no
acepta nuevos trabajos. Cierra únicamente los pools que te pertenecen.

## Esperar o garantizar la finalización

| Utilidad | Comportamiento |
| --- | --- |
| `await wait_for_completion(pending)` | Recibe un `asyncio.Future` (incluida una tarea). Devuelve su resultado o propaga su error. Cancelar la espera no cancela el futuro: su propietario sigue siendo responsable de su finalización. |
| `await complete_on_cancel(awaitable, *, on_cancel=None)` | En éxito devuelve el resultado. Al cancelar, llama al hook **síncrono** opcional, espera la tarea incluso ante cancelaciones repetidas, informa de errores tardíos al runtime de fallos y propaga la cancelación. Úsalo si salir antes liberaría un recurso aún en uso. |
| `close_abandoned_awaitable(result, *, on_error)` | Limpieza síncrona cuando no se puede consumir un awaitable devuelto. Solicita cancelar un futuro en su loop propietario o cierra una corrutina que admita cierre. El callback informa de errores de la limpieza programada en otro loop; no es un gestor de contexto asíncrono general. |

Esperar la finalización no deshace efectos: una escritura puede haberse
realizado. Consulta un uso concreto en [Storage](../../../storage/docs/es/streaming-and-uploads.md)
y las [pruebas públicas de concurrencia](../../../../tests/support/test_concurrency.py).
