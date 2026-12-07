# Realtime API reference

[Manual](README.md) · [Español](../es/api-reference.md)

## Imports and routing

| Import from | Public names and purpose |
| --- | --- |
| `orionis.realtime` | `Hub`, `remote`, `HubContext`, `HubClients`, `HubGroups`, `BroadcastResult`, `ConnectionManager`, `HubProtocol`. |
| `orionis.support.facades` | `Route` registers the endpoint; `Realtime` selects connections using the application's manager. |
| `orionis.realtime.config` | `RealtimeConfig`: keyword-only settings; see [configuration fields and defaults](groups-and-deployment.md#execution-budgets). |
| `orionis.realtime.contracts` | `IConnectionManager` for injection or an alternative registry; `RealtimeConnectionLike` describes the transport-facing objects registered by the runtime. |
| `orionis.realtime.errors` | `RPCError`, `ClientInvocationError`, `ProtocolError`. |

`Route.hub(path, hub, *, protocol="json")` is synchronous and returns a
`FluentRoute`. Pass a **class**, not an instance. Use `"json"` or `"msgpack"`;
a non-hub class raises `TypeError`, an unsupported codec raises `ValueError`.
The eager provider registers immutable configuration and a singleton manager,
then pins the facade during boot. The WebSocket endpoint owns the connection;
do not start a second reader in hub code.

`@remote`, `@remote()` and `@remote(name="alias")` expose an ordinary instance
method under its own name or an alias. Application code should declare
parameters and let the runtime compile and bind them. See
[hubs and methods](hubs-and-methods.md) for accepted parameter types.

## Hub instances and selectors

`HubContext` is immutable: `connection_id: str`, `socket: WebSocket` and
`user: IAuthenticatable | None`. Within a hub use `self.context`,
`self.clients` and `self.groups`. The optional hooks are
`async onConnect() -> None` and `async onDisconnect(code, reason=None) -> None`.
Outside a hub, `Realtime.hub(MyHub) -> HubClients` selects the same hub class
without a caller. `await Realtime.resolve()` obtains the registered manager.

| Selector | Recipients |
| --- | --- |
| `clients.all` | All ready, non-closing connections of the hub class, including the caller when eligible. |
| `clients.caller` / `clients.others` | The single caller / eligible connections excluding the caller. Both require caller context. |
| `clients.client(connection_id)` | One named connection in the hub. An ID must be a nonblank string of at most 128 characters. |
| `clients.clients(connection_ids)` | Iterable of IDs, deduplicated. A single `str` or `bytes` is not a collection of IDs here. |
| `clients.group(name)` | Eligible members of that group on the same hub class. |

- `await selection.send(target, *args) -> BroadcastResult`: fire an event;
  inspect `.sent` and `.failed`. No client result or offline queue.
- `await selection.invoke(target, *args, timeout=None) -> object`: only on
  `.caller` or `.client(id)`, **not** `.clients([id])`. Returns the peer's
  result, including `None`. The timeout defaults to `client_result_timeout`;
  a supplied value must be finite and positive. Both operations accept up
  to 64 positional event arguments and a public identifier of at most 128
  characters as the target name.
- `await self.groups.join(group)` / `await self.groups.leave(group)` return
  `None`. These change membership only for this connection; they do not
  authenticate or authorize it.

## Registry and codec

For diagnostics or an integration, the [manager contract](../../contracts/manager.py)
and [facade signatures](../../../support/facades/realtime.pyi) distinguish
registry operations from the higher-level selectors:

| Operation | Return or effect |
| --- | --- |
| `register(connection)` / `unregister(connection)` | Synchronous lifecycle operations. Duplicate registered ID raises `ValueError`. Unregister removes only the same owned object and its memberships. |
| `get(connection_id, hub=None)` | Ready, non-closing connection or `None`; if supplied, `hub` must match the class. |
| `snapshot()` | Tuple of all registered connections, including provisional ones; not a ready-recipient list. |
| `connectionIds(hub)` / `groupIds(hub, group)` | Tuples of eligible IDs. Do not rely on ordering. |
| `join(connection_id, group)` / `leave(connection_id, group)` | Synchronous on the manager and facade, unlike the async `HubGroups` helpers. A registered provisional connection can join before readiness. |
| `await broadcast(hub, connection_ids, envelope)` | `BroadcastResult`; prefer `hub(MyHub).group(name).send(...)` for application events. |

The built-in manager exposes `config`, `connectionCount` (registered, not
necessarily ready) and `groupCount` (nonempty hub/group pairs). A new
`ConnectionManager(config)` is an independent registry, not a way to find
clients attached to the application singleton.

`HubProtocol(name="json", *, max_message_size=1048576)` is a synchronous
wire codec. `encode(message)` returns `str` for JSON or `bytes` for
MessagePack. `decode(message)` takes an HTTP `WebSocketMessage` and returns
a validated **client-to-server** message, not every envelope `encode` can
produce. See the [directional protocol](protocol-and-streaming.md).

## Failure signals

| Signal | How to handle it |
| --- | --- |
| `ProtocolError(message="Invalid realtime message", close_code=1002)` | `ValueError` subclass for invalid wire input; the connection closes. Not an ordinary RPC completion. |
| `RPCError(code, message)` in a remote method | The call fails with that code and a generic message, not the exception text. |
| `ClientInvocationError` | `RPCError` subclass: the peer answered a server `invoke` with an error. Its public code is `client_error`. |
| `TimeoutError` / `ConnectionError` while awaiting a client | Deadline exceeded / client unavailable or disconnected. Pending correlation is removed. |
| `RuntimeError` from selectors or groups | No caller context, result requested from a multi-client target, or pending-call/group limit reached. |
| Wire error code | `unauthorized` / `forbidden` for authentication / authorization exceptions; `validation_error` for data conversion or rules; `cancelled` / `timeout` for the affected call. An unexpected handler error is reported as `internal_error`. |

One failed invocation normally leaves the reader available for other calls.
A transport write failure is different: the runtime stops using that
connection. Failure reporting retains operational diagnostics separately
from the sanitized reply.
