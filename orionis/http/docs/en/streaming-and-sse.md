# Streaming and server-sent events

Return `response.stream()` to send a body incrementally, or `response.eventStream()` to publish a one-way feed using server-sent events (SSE). Both start consuming their source when the response is sent. Return the response from a [route handler](routing.md) to let the server adapter drive it.

## Deliver bytes progressively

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

`stream()` accepts synchronous or asynchronous byte iterables. Encode strings before yielding them. Use an asynchronous producer for asynchronous I/O. Both adapters pull synchronous iterators on the event loop, so a blocking read inside `next()` can stall other requests. When bridging a blocking source, await each read and bound any queue between the producer and sender.

## Publish events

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

`eventStream()` accepts strings, which become data-only frames, and `ServerSentEvent` values. Its default headers are `Content-Type: text/event-stream; charset=utf-8`, `Cache-Control: no-cache` and `X-Accel-Buffering: no`. Check actual delivery through your proxy, which can buffer frames independently of the framework.

The keyword fields `data`, `event`, `id` and `comment` accept strings. Line breaks split `data` or `comment` across multiple lines. `event` and `id` reject line breaks, and `id` also rejects NUL. `retry` accepts a nonnegative integer in milliseconds and tells the client when to reconnect. To keep an idle connection active, emit an occasional comment from your producer. To support resumption, store events in your application and check the incoming `Last-Event-ID` before replaying them.

## Delivery, disconnects and ownership

| Behavior | ASGI | Granian RSGI |
| --- | --- | --- |
| Backpressure | Awaits each body message via `send` before pulling the next chunk. | Awaits `send_bytes()` before pulling the next chunk. |
| SSE disconnects | Watches for `http.disconnect` on `receive`. | Awaits `HTTPProtocol.client_disconnect()`. |
| HEAD | Sends headers and an empty body and closes the source without iterating it. | Sends headers and an empty body and closes the source without iterating it. |

SSE has its own disconnect watcher. `HTTP_MONITOR_DISCONNECTS` controls request monitoring for ordinary HTTP, including a byte stream served as an ordinary response. For SSE, a disconnect cancels and joins the sender. If task admission itself fails, the adapter also closes the unscheduled coroutines and cleans up any admitted sender.

Use `try/finally` inside producers for files, cursors or subscriptions acquired during iteration. If acquiring a resource before iteration, give the source an explicit `close()` or `aclose()` hook so a HEAD request can release it. Python skips the body of a generator that has never started. When the adapter owns delivery, it closes the source or active iterator before returning, including on send failure. A consumer that stops reading `getStream()` directly should call the available close hook. Let `asyncio.CancelledError` propagate after cleanup.

A producer error after response headers have been sent ends the stream at the transport level. For recoverable conditions, have the producer emit a valid error record within the stream protocol.

See the [HTTP API reference](api-reference.md) and [WebSocket guide](websockets.md). Implementation and coverage are in the [ASGI adapter](../../adapters/response/asgi.py), [RSGI adapter](../../adapters/response/rsgi.py) and [SSE lifecycle tests](../../../../tests/http/adapters/test_sse_lifecycle.py).
