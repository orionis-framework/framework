# Protocol, streams and bidirectional results

[Realtime index](README.md) · [Español](../es/protocol-and-streaming.md)

Protocol v1 uses envelopes with a `type` field. Clients must await `ready`, correlate identifiers and distinguish ordinary results from streams and events. JSON uses WebSocket text; MessagePack uses bytes. Sending the wrong frame type is a protocol error.

## Calling and cancelling

There is no client handshake envelope. After WebSocket acceptance and a
successful connect hook, the **server** sends (ID shown for illustration):

```json
{"type":"ready","version":1,"connection_id":"example-connection"}
```

Then the **client** calls `MathHub`'s `sum` alias:

```json
{"type":"invoke","id":"call-1","target":"sum","args":[2,3],"kwargs":{}}
```

The **server** replies with a `completion`; its `id` is the call ID, not
the connection ID:

```json
{"type":"completion","id":"call-1","result":5}
```

To cancel a call that is *still active*, send:

```json
{"type":"cancel","id":"call-1"}
```

Invocation IDs are nonempty printable ASCII without spaces, at most 128
characters. `args` and `kwargs` are each limited to 64 entries. An explicit
`null` result is valid and distinct from a missing result.

| Direction | Allowed envelope and fields |
| --- | --- |
| Client → server | `invoke`: required `id`, `target`; `args` defaults to `[]`, `kwargs` to `{}`, `timeout` to `null` (seconds). Keyword names must be nonempty and at most 128 characters. |
| Client → server | `cancel` with `id` requests cooperative cancellation; an unknown ID does nothing. `ping` and `pong` have no other fields. `ping` elicits `pong`. |
| Server → client | `ready` once per connection; `send` with `target` and `args` is an event and needs **no** completion. |
| Server → client | `invoke` with server-generated `id`, `target` and `args` expects one client `completion`. |
| Either direction | `completion` with `id` and exactly one of `result` or `error`. Client-supplied `error` requires `code` (1–64 chars) and `message` (up to 1024 chars). |
| Server → client | `stream_item` with `id`, `item`; `stream_complete` with `id` and optionally `error`, never an array of all items. |

Unknown inbound types and extra fields are protocol errors. A duplicate
**active invocation** ID closes the connection; a valid completion for an
unknown/already-completed server call is simply ignored. Unknown target,
invalid arguments and exhausted invocation capacity instead produce a
call-local error (`method_not_found`, `invalid_arguments`, `busy`).

## Producing a sequence

```python
from collections.abc import AsyncIterator
from orionis.realtime import Hub, remote


class FeedHub(Hub):
    @remote
    async def updates(self, count: int) -> AsyncIterator[int]:
        for value in range(count):
            yield value
```

Calling `updates` with `[2]` yields items `0`, `1`, then `stream_complete`,
all with the same ID. Each item write is awaited before advancing. Use
`try/finally` in resource-owning generators. The runtime awaits `aclose()`
when the iterator provides it; success is sent only after iterator and
invocation-scope cleanup. An error after some items ends the stream with
an error, not a successful completion. Admission errors before the stream
starts use ordinary `completion`.

Ordinary calls default to `invocation_timeout`. Declared streams have no
default lifetime timeout; for a broadly typed method returning an async
iterable, the ordinary deadline applies until the iterable is recognized.
An explicit timeout must be finite and positive and **cannot exceed**
`invocation_timeout`, even for streams. Exceeding that cap rejects the call
with `invalid_arguments`; a nonpositive wire timeout is a protocol error.

## Requesting a client result

Within a hub, `await self.clients.caller.invoke("confirm", payload, timeout=5.0)` sends an invocation and awaits its correlated completion; `payload` must be a serializable value prepared by your method. This also works on `clients.client(id)`. Multi-recipient targets cannot `invoke` because there is no single result to correlate. Use `send` for events without a returned result.

The connection reader remains available while awaiting results, which may arrive out of order. Pending calls have bounded capacity and deadlines. Client errors become sanitized `ClientInvocationError`; arbitrary peer text is not copied into internal diagnostics.

For example, the server sends `{"type":"invoke","id":"s1","target":"confirm","args":[42]}`;
the client can reply `{"type":"completion","id":"s1","result":true}`.
Echo the received ID; do not generate a new one. The client-result timeout
covers both the outbound write and waiting for the reply. Timeout or caller
cancellation removes the pending result; it is not remote cancellation of
work already performed by the peer.

## Closing and compatibility

The runtime selects close code `1002` for malformed protocol, `1003` for
the wrong frame kind, and `1009` for a frame over the incoming byte budget
(JSON counts UTF-8 bytes). These are not guaranteed peer-visible codes:
when the adapter lacks close-detail support (RSGI), the runtime requests
a plain close with `1000`. Do not rely on a close reason for application
logic. Ping/pong is not an automatic heartbeat. Release pending callbacks
on disconnect and reconcile state on reconnect; there is no replay.

Evidence: [protocol](../../protocol.py), [connection](../../connection.py), [runtime](../../runtime.py). Tests: [wire](../../../../tests/realtime/test_protocol.py), [correlation](../../../../tests/realtime/test_connection.py), [streams](../../../../tests/realtime/test_runtime.py). Continue with [groups and deployment](groups-and-deployment.md).
