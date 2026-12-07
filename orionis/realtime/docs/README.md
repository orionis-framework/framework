# Orionis Realtime: RPC over WebSocket

`orionis.realtime` exposes selected Python methods to connected clients.
A hub route fixes the codec (JSON text or MessagePack binary). A client waits
for `ready`, invokes a named `@remote` method, and correlates the result or
stream by ID. The server can also send events to groups or request a result
from one client.

The HTTP kernel handles the WebSocket connection. Realtime binds client data
separately from container dependencies, builds a hub per invocation, and
tracks ready connections and groups in the current worker. Neither a broadcast
result nor a group membership is a durable delivery receipt.

| Task | Start here |
| --- | --- |
| Register a route, expose a method, inject a service | [Hubs and methods](en/hubs-and-methods.md) |
| Implement a client, stream, cancel or return a client result | [Wire protocol](en/protocol-and-streaming.md) |
| Select recipients, configure limits or deploy multiple workers | [Groups and deployment](en/groups-and-deployment.md) |
| Verify imports, signatures, return types and errors | [API reference](en/api-reference.md) |

[English manual](en/README.md) · [Manual en español](README.es.md) · [Agent index](llms.txt)
