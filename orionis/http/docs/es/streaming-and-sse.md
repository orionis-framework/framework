# Streaming y eventos enviados por el servidor

Devuelve `response.stream()` para enviar un cuerpo por partes o `response.eventStream()` para publicar un flujo unidireccional de eventos enviados por el servidor (SSE). Ambos empiezan a consumir el origen cuando se envía la respuesta. Devuelve la respuesta desde un [handler de ruta](routing.md) para que el adaptador del servidor la entregue.

## Enviar bytes por partes

```python
import asyncio

from orionis.http import response


async def export_rows():
    yield b"id,name\n"
    yield b"1,Ada\n"


async def example() -> None:
    result = response.stream(export_rows(), media_type="text/csv")
    assert b"".join([chunk async for chunk in result.getStream()]) == (
        b"id,name\n1,Ada\n"
    )


asyncio.run(example())
```

`stream()` acepta iterables de bytes síncronos y asíncronos. Codifica las cadenas antes de entregarlas. Usa un productor asíncrono para E/S asíncrona. Ambos adaptadores avanzan los iteradores síncronos en el bucle de eventos, de modo que una lectura bloqueante dentro de `next()` puede detener otras peticiones. Si partes de un origen bloqueante, espera cada lectura de forma asíncrona y acota cualquier cola entre el productor y el emisor.

## Publicar eventos

```python
import asyncio

from orionis.http import ServerSentEvent, response


async def progress_events():
    yield ServerSentEvent(comment="starting")
    yield ServerSentEvent(event="progress", id="7", retry=1500, data="ready\nsaved")


async def example() -> None:
    result = response.eventStream(progress_events())
    stream = result.getStream()
    try:
        frames = [frame async for frame in stream]
    finally:
        await stream.aclose()

    assert result.getHeader("content-type") == ["text/event-stream; charset=utf-8"]
    assert frames == [
        b": starting\n\n",
        b"event: progress\nid: 7\nretry: 1500\ndata: ready\ndata: saved\n\n",
    ]


asyncio.run(example())
```

`eventStream()` acepta cadenas, que se convierten en tramas con solo datos, e instancias de `ServerSentEvent`. Sus cabeceras por defecto son `Content-Type: text/event-stream; charset=utf-8`, `Cache-Control: no-cache` y `X-Accel-Buffering: no`. Comprueba la entrega a través del proxy, que puede almacenar las tramas en un búfer por su cuenta.

Los argumentos por nombre `data`, `event`, `id` y `comment` aceptan cadenas. Los saltos de línea dividen `data` o `comment` en varias líneas. `event` e `id` rechazan los saltos de línea, e `id` también rechaza NUL. `retry` acepta un entero no negativo en milisegundos e indica al cliente cuándo reconectar. Para mantener una conexión inactiva, emite comentarios periódicos desde el productor. Si necesitas reanudar el flujo, guarda los eventos en tu aplicación y valida el `Last-Event-ID` recibido antes de reproducirlos.

## Entrega, desconexión y cierre

| Comportamiento | ASGI | Granian RSGI |
| --- | --- | --- |
| Control del ritmo | Espera cada mensaje del cuerpo mediante `send` antes de pedir el siguiente fragmento. | Espera `send_bytes()` antes de pedir el siguiente fragmento. |
| Desconexión SSE | Vigila `http.disconnect` en `receive`. | Espera `HTTPProtocol.client_disconnect()`. |
| HEAD | Envía las cabeceras y un cuerpo vacío y cierra el origen sin iterarlo. | Envía las cabeceras y un cuerpo vacío y cierra el origen sin iterarlo. |

SSE tiene su propio observador de desconexiones. `HTTP_MONITOR_DISCONNECTS` controla la supervisión de peticiones HTTP ordinarias, incluido un flujo de bytes enviado como respuesta ordinaria. Una desconexión SSE cancela la tarea de envío y espera su finalización. Si falla la creación de tareas, el adaptador también cierra las corrutinas que quedaron sin programar y libera el emisor que pudo haber arrancado.

Usa `try/finally` dentro del productor para archivos, cursores o suscripciones abiertos durante la iteración. Si adquieres un recurso antes de iterar, proporciona al origen un método explícito `close()` o `aclose()` para que HEAD pueda liberarlo. Python no ejecuta el cuerpo de un generador que nunca empezó. Al encargarse de la entrega, el adaptador cierra el origen o el iterador activo antes de salir, incluso si falla el envío. Si consumes `getStream()` directamente y dejas de leer, llama al método de cierre disponible. Deja que `asyncio.CancelledError` se propague una vez terminada la limpieza.

Un fallo del productor después de enviar las cabeceras termina el flujo en el transporte. Ante un problema recuperable, el productor puede emitir un registro de error válido para el protocolo del flujo.

Consulta la [referencia de la API HTTP](api-reference.md) y la [guía de WebSocket](websockets.md). La entrega se implementa en el [adaptador ASGI](../../adapters/response/asgi.py) y el [adaptador RSGI](../../adapters/response/rsgi.py) y se verifica con las [pruebas de ciclo de vida SSE](../../../../tests/http/adapters/test_sse_lifecycle.py).
