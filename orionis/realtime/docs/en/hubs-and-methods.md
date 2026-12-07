# Building a hub with typed operations

[Realtime index](README.md) · [Español](../es/hubs-and-methods.md)

Use a Hub to group operations sharing an audience and protocol. Only ordinary instance methods marked `@remote` are callable remotely. A public method without the decorator remains outside the remote surface.

## Generate a hub

```shell
python -B reactor make:realtime-hub chat
```

This creates `app/realtime/hubs/chat_hub.py` with `ChatHub(Hub)` and an asynchronous `echo(message: str) -> str` method marked with `@remote`. Register it explicitly in your WebSocket routes:

```python
from app.realtime.hubs.chat_hub import ChatHub
from orionis.support.facades import Route

Route.hub("/realtime/chat", ChatHub)
```

The generator respects `app_realtime_hubs`, supports nested directories and never overwrites existing files. The `Hub` suffix is appended only once. For text connections without RPC, use `make:realtime-socket`, described under [WebSocket](../../../http/docs/en/websockets.md).

## Typed operations

```python
from orionis.realtime import Hub, remote


class MathHub(Hub):
    @remote(name="sum")
    async def add(self, first: int, second: int = 2) -> int:
        return first + second
```

Declare the class in an importable application module. In the registered
WebSocket routes file, use `Route.hub("/realtime/math", MathHub)` with `Route`
from `orionis.support.facades`. The client calls `sum`, **not** `add`. With
`args: [3]` it receives `5`; with `[2, 3]` it also receives `5`. See the
[complete wire example](protocol-and-streaming.md). `protocol="msgpack"`
selects binary frames for the whole route; the default is JSON text.

## Data and services

Annotate every parameter after `self`. Scalars, enums, `Literal`, supported
collections, data-only unions and `msgspec.Struct` are client data. A service
class resolves from the container: positional arguments skip it, and the
client cannot supply it by keyword. A union mixing service and client data
is ambiguous and is rejected (an optional service is resolved as a service).
Defaults and keyword-only parameters are supported. Missing, duplicate or
unknown arguments give `invalid_arguments`; conversion or schema-rule
failures give `validation_error`. Nested Orionis schemas inside collections
and plain structs run their sync or async rules before the method is called.

Conversion remains strict unless an annotation explicitly uses `Coerce`. The shared schema preparation applies that marker to nullable schemas, collections, plain Struct wrappers and marked scalars without mutating caller data. Existing Struct instances are expanded and revalidated instead of bypassing native field types or constraints.

For an importable application `Calculator` service, a method can declare `async def add(self, first: int, calculator: Calculator, second: int = 2) -> int`. Register/resolve Calculator normally. Keep imports available at runtime when reflection requires them; do not hide every injectable annotation under `TYPE_CHECKING` without a resolution strategy.

Compilation rejects private names, duplicate aliases, class/static methods, positional-only parameters, variadics and ambiguous annotations. Aliases must be public Python identifiers of at most 128 characters. A registration failure is preferable to exposing a signature with unclear input ownership.

The router checks the hub class and codec when the route is declared; the
kernel compiles remote methods when it prepares that route. The decorator
keeps the original Python function. Overriding an inherited remote method
without decorating the override removes its exposure.

## Context and lifecycle

Each invocation receives a fresh instance with `context`, `clients` and `groups`. `context.connection_id` identifies the connection, `.socket` exposes WebSocket and `.user` contains the pipeline-established identity. Do not use instance attributes to retain state between calls; use domain services or an appropriate registry.

`onConnect()` runs after registration and before readiness; it may join groups or reject setup. `onDisconnect(code, reason)` runs after owned work is cancelled and registration removed. Release application resources idempotently. The decorator controls exposure rather than permission; authorize individual operations as well as the handshake where needed.

The runtime accepts the socket if the connect hook has neither closed nor
already accepted it. Do not expect `.caller` delivery before `ready`.
Each invocation gets its own DI scope and fork of the authentication context.
Converted route parameters are available via `self.context.socket.routeParams()`,
not inserted into RPC arguments. Disconnect uses a newly built hook instance
and a five-second timeout; do not rely on the connect hook's instance fields.

## Deliberate failures

For a client-visible business condition, raise
`RPCError("conflict", "Operation is no longer available")` from
`orionis.realtime.errors`. **Only the code is forwarded**: the client sees
`{"code":"conflict","message":"Invocation failed"}`. Choose a stable,
non-sensitive code, not exception text. Unexpected exceptions produce
`internal_error` with `"Internal server error"`. See the [API reference](api-reference.md).

Evidence: [Hub](../../hub.py), [decorator](../../decorators.py), [compilation](../../metadata.py), [runtime](../../runtime.py). Tests: [metadata](../../../../tests/realtime/test_metadata.py), [kernel](../../../../tests/realtime/test_kernel.py), [runtime](../../../../tests/realtime/test_runtime.py). Continue with [protocol](protocol-and-streaming.md).
