# WebSocket connections

Register a WebSocket endpoint with `Route.websocket(path, action)`. It uses its own protocol and route matching, so a WebSocket endpoint and an HTTP GET endpoint can share a path. The action receives a `WebSocket` and can use converted route parameters, headers and per-connection state.

## Register a handler

From your application root, generate an invokable handler.

```shell
python -B reactor make:realtime-socket chat
```

The default layout creates `app/realtime/sockets/chat_socket.py` with `ChatSocket`, which echoes text and closes on completion. The generator respects `app_realtime_sockets`, accepts nested directories and preserves existing files. Register the class in a route module loaded by the application.

```python
from app.realtime.sockets.chat_socket import ChatSocket
from orionis.support.facades import Route

Route.websocket("/ws/chat", ChatSocket)
```

For typed RPC and groups, see [Realtime hubs](../../../realtime/docs/en/hubs-and-methods.md).

## Receive and send data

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

To register this function in a route module, import `Route` from `orionis.support.facades` and call `Route.websocket("/ws/echo", echo)`. The example should be exposed only to connections authorized to use the endpoint.

Call `accept()` before handling data. `receiveJson()` decodes a text or binary JSON message and `sendJson()` sends a text frame. Use the paired `receiveText()`/`sendText()` or `receiveBytes()`/`sendBytes()` for specific message types. `receive()` returns a `WebSocketMessage` whose type can include disconnect, the typed receivers raise `WebSocketDisconnected`, and `async for message in socket` ends when a disconnect is observed. Allow one receive operation at a time. The API serializes sends.

## Authorize before accepting

The kernel admits the connection into a per-connection scope, runs global WebSocket guards and any handshake rate limit, checks the origin, then resolves the route and runs its `WebSocketMiddleware`. Implement `handle(socket, call_next)` with a no-argument continuation. Reject a short-circuited handshake explicitly with `await socket.reject(status_code=403)`. Plain middleware and actions return `None`. Use `socket.routeParams()`, `socket.headers` and `socket.state` to work with the connection.

The origin check accepts same-origin requests, additional origins configured in `CORS_ALLOW_ORIGINS` and requests with no `Origin` header. Authenticate and check access in a guard or handler before `accept()`. Apply authorization to individual operations that require it. [Middleware and security](middleware-and-security.md).

| Handshake and closure | ASGI | Granian RSGI |
| --- | --- | --- |
| `accept()` | May choose a client-offered subprotocol. Custom headers require ASGI HTTP spec 2.1+. | Uses acceptance without headers or a selected subprotocol. |
| `reject(status_code=...)` before acceptance | Sends the requested HTTP status with the `websocket.http.response` extension. The fallback is the server's pre-accept denial, typically HTTP 403. | Passes the HTTP status to Granian. |
| `close()` after acceptance | Supports close codes; sending a reason requires ASGI HTTP spec 2.3+. | Uses default closure. Custom codes or reasons raise `NotImplementedError`. |

Check `accepted`, `closed` or `connectionState` for the local state. `supportsCloseDetails` distinguishes the close capability of the adapters. Call `await socket.close()` with default arguments for portable accepted-connection cleanup.

## Bound the connection lifetime

`WEBSOCKET_MAX_CONNECTIONS` defaults to 128 concurrent connections per kernel, normally one kernel per worker. `WEBSOCKET_MAX_MESSAGE_SIZE` defaults to 1 MiB per inbound message. The kernel rejects handshakes at capacity. An oversized message closes the connection, using code `1009` when the transport can send close details.

The kernel cancels active connection tasks during shutdown. Own child tasks and connection resources in the action or middleware, and cancel and join any child tasks in `finally`. Let cancellation propagate after cleanup.

See the [HTTP API reference](api-reference.md), [WebSocket API](../../websocket.py), [transport tests](../../../../tests/http/test_websocket_transport.py) and [shutdown tests](../../../../tests/http/test_websocket_shutdown.py).
