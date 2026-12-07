# Ejecutar acciones después de responder

`orionis.background` envuelve invocables síncronos y asíncronos para
diferir su ejecución. Adjunta un efecto breve a una respuesta si el trabajo
puede perderse cuando falla la entrega o termina el proceso. Para
persistencia y reintentos, usa un backend duradero de colas. Los ejemplos
usan Orionis con Python 3.14 o posterior. [Colas](../../../queues/docs/es/README.md)

## Adjuntar una acción a la respuesta

Devuelve desde un controlador una respuesta con
`background=BackgroundTask(...)`. Usa la factoría `response` o construye
una `Response` directamente. El callback recibe sus propios argumentos.
Construir la respuesta devuelve el control enseguida y deja el callback
pendiente para el adaptador HTTP.

```python
from orionis.background import BackgroundTask
from orionis.http import JSONResponse, response


def record_acceptance(*, record_id: int) -> None:
    print(f"accepted:{record_id}")


def accept_record(record_id: int) -> JSONResponse:
    task = BackgroundTask(record_acceptance, record_id=record_id)
    return response.json(
        {"id": record_id, "status": "accepted"},
        status_code=202,
        background=task,
    )


result = accept_record(42)
assert result.getStatusCode() == 202
assert isinstance(result.background, BackgroundTask)
```

Las últimas dos líneas comprueban la construcción. Si una ruta registrada
devuelve `accept_record(42)`, el adaptador gestiona la entrega y después
espera la tarea, que imprime `accepted:42`. Usa `.withBackground(task)` para
asignar o reemplazar la tarea en una respuesta construida y
`.withBackground(None)` para quitarla. En una vista renderizada,
`response.view(..., background=task)` y
`response.view(...).withBackground(task)` configuran el `PendingView`.
Espera la vista para renderizar la respuesta y aplicar sus opciones. El
transporte conserva la responsabilidad sobre el callback.
[Respuestas HTTP](../../../http/docs/es/responses.md) ·
[Renderizado de plantillas](../../../view/docs/es/rendering-templates.md)

## Agrupar acciones que requieren un orden

`BackgroundTasks` es una subclase de `BackgroundTask` que cabe en el único
espacio para tareas de una respuesta. En este ejemplo, el adaptador ejecuta
`record` y `refresh` en ese orden y produce
`['recorded:42', 'refreshed:42']`. La lista pertenece a la respuesta del
ejemplo y permite comprobar el orden.

```python
from orionis.background import BackgroundTasks
from orionis.http import Response


def record(events: list[str], *, record_id: int) -> None:
    events.append(f"recorded:{record_id}")


async def refresh(events: list[str], record_id: int) -> None:
    events.append(f"refreshed:{record_id}")


def build_response(record_id: int, events: list[str]) -> Response:
    tasks = BackgroundTasks()
    tasks.addTask(record, events, record_id=record_id)
    tasks.addTask(refresh, events, record_id)
    return Response("accepted", status_code=202).withBackground(tasks)


events: list[str] = []
result = build_response(42, events)
assert events == []
```

La colección espera a que termine cada elemento antes de invocar el
siguiente. La primera excepción o cancelación detiene la secuencia. Si
vuelves a ejecutar la colección, se repiten sus elementos actuales.
Complétala antes de enviarla y mantenla dentro de la respuesta. Para trabajo
que deba completarse de forma independiente, gestiona sus errores por
separado o usa una tarea duradera en cola.

## Entrega y ciclo de vida de la petición

El adaptador espera `Response.runBackground()` al final de un envío
correcto. El método predeterminado espera la tarea adjunta como invocable. Este
límite indica lo que el transporte aceptó. El cliente puede desconectarse
antes de observar el resultado.

| Tipo de respuesta | Cuándo llega el adaptador al trabajo posrespuesta |
| --- | --- |
| ASGI en memoria, vacía, de archivo o stream ordinario | Después del cierre del cuerpo en el protocolo. En el flujo normal debe completarse la limpieza del iterador de stream o archivo. |
| RSGI en memoria, vacía, de archivo o de intervalo | Después de cederla a la operación nativa del protocolo. En un stream ordinario, tras la iteración y la limpieza del iterador. |
| Eventos enviados por el servidor (SSE) | Tras el cierre normal del stream y la limpieza del productor. Si antes se detecta una desconexión, se omite la tarea. Los fallos de envío, producción o limpieza también pueden impedirla. |
| `HEAD` en ambos transportes | Después del cierre del cuerpo vacío en el protocolo y de limpiar el stream. Una respuesta SSE a `HEAD` cierra la fuente sin iniciarla y puede ejecutar la tarea. |

Para una ruta admitida, el kernel mantiene abiertos el scope y el cupo de
la petición mientras el adaptador espera el trabajo posrespuesta. El
middleware que persiste la sesión guarda el estado antes de la entrega.
Termina las mutaciones de sesión y confirma cualquier transacción de la que
dependa el callback antes de devolver la respuesta. Pasa identificadores y
datos estables, y abre dentro del callback los recursos que este administre.
Estas tareas pueden prolongar el tiempo que el servidor dedica a la
petición aunque el transporte ya haya aceptado el cuerpo. Un fallo del
callback carece de efecto sobre un estado HTTP ya enviado.
[Ciclo de vida de la petición](../../../http/docs/es/request-lifecycle.md) ·
[Streaming y SSE](../../../http/docs/es/streaming-and-sse.md)

## Ejecución, cancelación y reporte de fallos

- La tarea clasifica el invocable una vez al construirse. Las funciones
  corrutina, los objetos con `__call__` asíncrono y sus envoltorios
  `functools.partial` se ejecutan en el bucle de eventos actual. Cada llamada
  asíncrona se espera una vez.
- Los demás invocables se ejecutan en el ejecutor predeterminado del bucle,
  con una copia de las variables de contexto del llamador. Las asignaciones
  a estas variables hechas en el worker quedan en su contexto. Se reenvían
  los argumentos posicionales y con nombre. Si el worker devuelve un
  awaitable, Orionis lo espera en el bucle de eventos y descarta el
  resultado final. Usa un callback asíncrono para trabajo que dependa de
  servicios ligados al hilo del bucle de eventos.
- Si se cancela al llamador mientras espera al worker síncrono, Orionis
  espera a que termine el trabajo enviado aunque todavía estuviera en cola.
  Después propaga `CancelledError`.
  Cuando es posible, libera los awaitables que lleguen tras la cancelación
  sin esperarlos. Cierra las corrutinas. Los awaitables personalizados
  requieren un método síncrono `close()` para esta limpieza. Los futuros
  reciben una solicitud de cancelación en su propio bucle cuando es posible,
  y un futuro que ya falló conserva su excepción original. Con un runtime
  de fallos activo, un error tardío del worker se observa como `cancelled_work`
  y los errores al liberar el resultado como `cancelled_cleanup`. El callback
  asíncrono y el awaitable devuelto al bucle se rigen por la cancelación
  habitual de asyncio mientras están siendo esperados.
- Con un runtime de fallos activo en la operación actual, una excepción
  ordinaria del callback se reporta en una operación aislada `background` y
  se vuelve a lanzar. Si el runtime no está activo, se recurre a `Log.error`.
  Un fallo de ese registro conserva el error original. Tras una ejecución
  correcta se intenta `Log.info`. Si falla, su error se propaga cuando el
  efecto secundario ya ocurrió.

El paquete carece de claves de configuración y de proveedor propio. El
bucle de eventos administra la capacidad y el cierre del ejecutor. El
registro y las políticas de fallos siguen la configuración normal de la
aplicación. Los controladores de registro y recuperación de contraseña
incluidos usan tareas posrespuesta para enviar correo.
[Logging](../../../logging/docs/es/README.md) ·
[Manejo de fallos](../../../failure/docs/es/handling-exceptions.md) ·
[Recuperación de cuentas](../../../auth/docs/es/account-recovery.md)

## Ejecutar una tarea manualmente

Dentro de una aplicación asíncrona ya iniciada, usa `await task.run()` o
`await task()`. Ambas devuelven `None`. Para un punto de entrada sin
servidor HTTP que controle su inicio y cierre, pasa la aplicación
configurada al siguiente helper y espera `refresh_after_import(app, 17)`.
Imprime `indexed:17`. La operación explícita aporta el contexto de fallos
de la aplicación.

```python
from orionis import Application
from orionis.background import BackgroundTask
from orionis.failure.runtime import operation


async def refresh_index(document_id: int) -> None:
    print(f"indexed:{document_id}")


async def refresh_after_import(app: Application, document_id: int) -> None:
    await app.boot()
    try:
        with operation(app, flow="worker", operation="document-import"):
            await BackgroundTask(refresh_index, document_id).run()
    finally:
        await app.aclose()
```

[Índice en español](README.md) · [Referencia de API](api-reference.md)
