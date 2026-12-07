# Conexiones WebSocket

Registra un endpoint WebSocket con `Route.websocket(path, action)`. Usa su propio protocolo y resolución de rutas, por lo que puede compartir la ruta con un endpoint HTTP GET. La acción recibe un `WebSocket` y puede usar los parámetros convertidos, las cabeceras y el estado de la conexión.

## Registrar un handler

Desde la raíz de la aplicación, genera un handler invocable.

```shell
python -B reactor make:realtime-socket chat
```

La estructura por defecto crea `app/realtime/sockets/chat_socket.py` con `ChatSocket`, que devuelve los mensajes de texto y cierra al terminar. El generador respeta `app_realtime_sockets`, admite subdirectorios y conserva los archivos existentes. Registra la clase en un módulo de rutas que cargue la aplicación.

```python
from app.realtime.sockets.chat_socket import ChatSocket
from orionis.support.facades import Route

Route.websocket("/ws/chat", ChatSocket)
```

Para RPC tipado y grupos, consulta los [hubs de Realtime](../../../realtime/docs/es/hubs-and-methods.md).

## Recibir y enviar datos

```python
from orionis.http import WebSocket, WebSocketDisconnected


async def echo(socket: WebSocket) -> None:
    await socket.accept()
    try:
        while True:
            value = await socket.receiveJson()
            await socket.sendJson({"echo": value})
    except WebSocketDisconnected:
        return
    finally:
        await socket.close()
```

Para registrar esta función en un módulo de rutas, importa `Route` de `orionis.support.facades` y llama a `Route.websocket("/ws/echo", echo)`. Expón el ejemplo solo a conexiones autorizadas a usar el endpoint.

Llama a `accept()` antes de intercambiar datos. `receiveJson()` decodifica un mensaje JSON de texto o binario y `sendJson()` envía una trama de texto. Usa `receiveText()`/`sendText()` o `receiveBytes()`/`sendBytes()` para tipos específicos. `receive()` devuelve un `WebSocketMessage`, que puede representar una desconexión. Los métodos de recepción tipados elevan `WebSocketDisconnected` y `async for message in socket` finaliza al detectar una desconexión. Mantén una sola operación de recepción a la vez. La API serializa los envíos.

## Autorizar antes de aceptar

El kernel admite la conexión en un scope propio, ejecuta los controles globales de WebSocket y el límite de frecuencia del handshake si está configurado, verifica el origen y luego resuelve la ruta y su `WebSocketMiddleware`. Implementa `handle(socket, call_next)` con una continuación sin argumentos. Para interrumpir el handshake, recházalo explícitamente con `await socket.reject(status_code=403)`. El middleware y las acciones convencionales devuelven `None`. Usa `socket.routeParams()`, `socket.headers` y `socket.state` para consultar o administrar la conexión.

El control de origen acepta el mismo origen, los adicionales definidos en `CORS_ALLOW_ORIGINS` y las solicitudes sin cabecera `Origin`. Autentica y comprueba los permisos en un control o handler antes de `accept()`. Aplica autorización a las operaciones individuales que la requieran. [Middleware y seguridad](middleware-and-security.md).

| Handshake y cierre | ASGI | Granian RSGI |
| --- | --- | --- |
| `accept()` | Puede seleccionar un subprotocolo ofrecido por el cliente. Las cabeceras personalizadas requieren ASGI HTTP 2.1 o posterior. | Acepta sin cabeceras ni selección de subprotocolo. |
| `reject(status_code=...)` antes de aceptar | Envía el estado HTTP solicitado con la extensión `websocket.http.response`. En su ausencia aplica la denegación del servidor antes de aceptar, normalmente HTTP 403. | Pasa el estado HTTP a Granian. |
| `close()` tras aceptar | Admite códigos de cierre. Para enviar un motivo requiere ASGI HTTP 2.3 o posterior. | Usa el cierre por defecto. Los códigos o motivos personalizados elevan `NotImplementedError`. |

Consulta `accepted`, `closed` o `connectionState` para conocer el estado local. `supportsCloseDetails` distingue la capacidad de cierre de los adaptadores. Usa `await socket.close()` con los argumentos por defecto para cerrar de forma portable una conexión aceptada.

## Acotar la duración de la conexión

`WEBSOCKET_MAX_CONNECTIONS` admite por defecto 128 conexiones simultáneas por kernel, normalmente uno por worker. `WEBSOCKET_MAX_MESSAGE_SIZE` admite por defecto 1 MiB por mensaje entrante. El kernel deniega handshakes cuando se alcanza la capacidad. Un mensaje que excede el tamaño cierra la conexión con el código `1009` si el transporte admite detalles de cierre.

El kernel cancela las tareas de conexiones activas durante el apagado. Administra las tareas hijas y los recursos de la conexión en la acción o el middleware. Cancela las tareas hijas y espera su finalización en `finally`. Deja que la cancelación se propague después de limpiar.

Consulta la [referencia de la API HTTP](api-reference.md), la [API de WebSocket](../../websocket.py), las [pruebas de transporte](../../../../tests/http/test_websocket_transport.py) y las [pruebas de apagado](../../../../tests/http/test_websocket_shutdown.py).
