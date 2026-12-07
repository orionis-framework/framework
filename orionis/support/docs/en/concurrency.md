# Bounded work and cancellation

[Manual](README.md) · [Español](../es/concurrency.md)

Import these helpers from `orionis.support.concurrency`. They do not
require an application container. Use native async APIs when available;
offload a blocking **synchronous** callback when it must run off the event
loop. Threads do not make a client thread-safe or guarantee CPU parallelism.

## Choose who owns the pool

- `@threaded` preserves the wrapped function's metadata for inspection and
  DI and returns an async callable. Await it to obtain the callback's result.
  Decorating a coroutine function raises `TypeError`. Calls share a
  process-local pool with four workers and 32 additional pending slots.
- `BoundedExecutor(max_workers=4, *, max_pending=32, name="orionis-worker")`
  gives the caller its own budget. `max_workers` must be a positive integer;
  `max_pending` a nonnegative integer (not booleans); invalid counts raise
  `ValueError`. Threads are created lazily. Use the same pool across calls
  that should compete for the same capacity.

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

`await pool.run(callback, /, *args, **kwargs)` submits with a copy of the
caller's context variables. It returns the callback result or propagates its
exception. Admission does not wait: at capacity it raises `WorkQueueFullError`
(a `RuntimeError`). Decide explicitly whether to reject or retry. Cancellation
attempts to cancel a queued callback; one already running must finish before
cancellation propagates. Capacity is released by native completion. Set finite
I/O timeouts in the callback; a cancelled caller cannot stop a blocked thread.

`pool.close()` is synchronous and waits for shutdown, cancelling queued work;
`await pool.aclose()` performs that shutdown off the event loop. Closing is
terminal: a closed pool does not accept new work. Close only pools you own.

## Waiting versus draining

| Helper | Behavior |
| --- | --- |
| `await wait_for_completion(pending)` | Takes an `asyncio.Future` (including a task). Returns its result or raises its error. Cancelling the waiter detaches it without cancelling the underlying future; its owner must still handle completion. |
| `await complete_on_cancel(awaitable, *, on_cancel=None)` | Returns the result normally. On cancellation, calls the optional **synchronous** hook, drains the owned task even across repeated cancellation, observes late errors through the failure runtime, then propagates cancellation. Use when returning early would release resources still in use. |
| `close_abandoned_awaitable(result, *, on_error)` | Synchronous cleanup for code that cannot consume a returned awaitable. Requests cancellation of a future on its owning loop, or closes a closeable coroutine. The callback reports errors from cleanup scheduled on another loop; this is not a general async context manager. |

Waiting for completion is not rollback: a write may already have taken
effect. For implementations that use this distinction see [Storage](../../../storage/docs/en/streaming-and-uploads.md)
and the [public concurrency tests](../../../../tests/support/test_concurrency.py).
