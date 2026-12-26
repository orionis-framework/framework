# Groups, broadcasts and deployment

[Realtime index](README.md) · [Español](../es/groups-and-deployment.md)

Groups select connections belonging to a Hub, such as room participants. They are not security roles: authorize access before joining. Membership disappears on disconnect and is not a durable subscription.

```python
from orionis.realtime import Hub, remote
from orionis.realtime.errors import RPCError


class RoomHub(Hub):
    @remote
    async def join(self, room: str) -> None:
        if self.context.user is None:
            raise RPCError("unauthenticated", "Sign in first")
        if room != "lobby":
            raise RPCError("forbidden", "Only the shared lobby is available")
        await self.groups.join(room)
        await self.clients.group(room).send("joined", self.context.connection_id)
```

This example allows authenticated users into one shared lobby. For private
rooms, authorize the requested room against the user's rights **before**
`join`. `await self.groups.leave(name)` removes membership. Joining twice
is idempotent; leaving a missing membership does nothing. Group names must
be nonblank strings of at most 256 characters. Validation does not trim or
normalize the name. The same group name on two hub classes denotes two groups.

## Selecting recipients

`clients.all`, `.caller` and `.others` are properties; `.client(id)`, `.clients(ids)` and `.group(name)` are methods. Every target supports `await target.send(event, *args)`. `.caller` and `.others` require an invocation caller. From controllers/jobs use `Realtime.hub(RoomHub).all.send(...)`, importing Realtime from `orionis.support.facades`; that selection has no caller.

```python
import asyncio
from orionis.realtime import ConnectionManager
from orionis.realtime.config import RealtimeConfig
from orionis.realtime import Hub


class EmptyHub(Hub):
    pass


async def example():
    manager = ConnectionManager(RealtimeConfig())
    result = await manager.hub(EmptyHub).all.send("refresh", {"version": 1})
    assert (result.sent, result.failed) == (0, 0)


asyncio.run(example())
```

`BroadcastResult.sent` counts successful transport writes, not execution
by the client. `failed` counts recipients that disappeared or whose write
failed. An empty selection returns `(sent=0, failed=0)`; addressing an
explicit unavailable ID counts as one failure. Serialization failure
**raises before any delivery**, rather than incrementing `failed`.

The local manager selects ready connections when each broadcast starts.
If a connection closes or another connection takes its ID before delivery,
the write counts as a failure. A replacement can receive subsequent broadcasts.

## Execution budgets

| `RealtimeConfig` field | Environment variable | Default and scope |
| --- | --- | --- |
| `max_message_size` | `REALTIME_MAX_MESSAGE_SIZE` | 1,048,576 bytes per incoming hub frame; not an outbound encoder limit. |
| `max_concurrent_invocations` | `REALTIME_MAX_CONCURRENT_INVOCATIONS` | 16 per connection, including tasks finishing their terminal write. |
| `max_pending_client_invocations` | `REALTIME_MAX_PENDING_CLIENT_INVOCATIONS` | 32 server calls awaiting client results per connection. |
| `invocation_timeout` | `REALTIME_INVOCATION_TIMEOUT` | 30 seconds for ordinary calls; maximum explicit client-requested timeout. |
| `client_result_timeout` | `REALTIME_CLIENT_RESULT_TIMEOUT` | 30 seconds by default for a single-client `invoke`. |
| `broadcast_concurrency` | `REALTIME_BROADCAST_CONCURRENCY` | Up to 32 simultaneous deliveries **per broadcast**, not a worker-wide ceiling. |
| `max_groups_per_connection` | `REALTIME_MAX_GROUPS_PER_CONNECTION` | 64 distinct groups per connection. |

Budgets are positive integers and timeouts are finite positive values. `config/realtime.py` constructs `RealtimeConfig`; the provider registers immutable configuration. Combine them with HTTP WebSocket message/connection limits. Raising a Realtime limit does not automatically raise the transport limit.

An absent configuration (`None`) or an empty mapping constructs the defaults;
a partial mapping overrides supplied fields. Invalid section values such as
`False`, `0` or `[]` fail before services are registered. Import
`RealtimeConfig` from `orionis.realtime.config` or `orionis.foundation.config.realtime`.

## Workers, ordering and extension

`ConnectionManager` and groups are worker-local. Processes do not see each other's connections; restart loses registrations/membership. Cross-worker delivery needs an application backplane and compatible `IConnectionManager` implementation. Configuring Redis elsewhere does not automatically add pub/sub or offline storage.

Connections serialize writes under a lock and apply backpressure; a failed write closes the connection and cancels its owner to prevent later writes overtaking it. Broadcasts bound fan-out and encode once per codec. Access the manager on the application's event loop; it is not a globally thread-safe registry.

If the event loop rejects task creation, the unscheduled coroutine is closed and write admission releases its lock. Rejection does not leave a phantom active invocation or permanently block later writes.

Remote reflection caches up to 1024 Hub classes. Instances/scopes remain invocation-specific. Do not retain scoped resources in tasks that outlive connections; manage cancellation, joining and closure of your own tasks.

Evidence: [clients](../../clients.py), [groups](../../groups.py), [manager](../../manager.py), [contract](../../contracts/manager.py), [config](../../../../config/realtime.py). Tests: [manager](../../../../tests/realtime/test_manager.py), [connections](../../../../tests/realtime/test_connection.py), [metadata](../../../../tests/realtime/test_metadata.py). See [WebSocket](../../../http/docs/en/websockets.md) for handshake limits.
