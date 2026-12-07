# Running actions after responding

`orionis.background` wraps synchronous and asynchronous callables for
deferred execution. Attach a short side effect to a response when the work
can be lost if delivery fails or the process exits. For persistence and
retries, use a durable queues backend. The examples use Orionis on Python
3.14 or later. [Queues](../../../queues/docs/en/README.md)

## Attach one action to a response

Return a response with `background=BackgroundTask(...)` from a controller.
Use the `response` factory or construct a `Response` directly. The callback
has its own arguments. Constructing the response returns immediately and
leaves the callback pending for the HTTP adapter.

```python
from orionis.background import BackgroundTask
from orionis.http import JSONResponse, response


def record_acceptance(*, record_id: int) -> None:
    print(f"accepted:{record_id}")


def accept_record(record_id: int) -> JSONResponse:
    task = BackgroundTask(record_acceptance, record_id=record_id)
    return response.json(
        {"id": record_id, "status": "accepted"},
        status_code=202,
        background=task,
    )


result = accept_record(42)
assert result.getStatusCode() == 202
assert isinstance(result.background, BackgroundTask)
```

The last two lines verify construction. When a registered route returns
`accept_record(42)`, the adapter handles delivery and then awaits the task,
which prints `accepted:42`. Use `.withBackground(task)` to set or replace
the slot on a constructed response, and `.withBackground(None)` to clear it.
For a rendered view, `response.view(..., background=task)` and
`response.view(...).withBackground(task)` both configure the `PendingView`.
Await the view to render the response and apply its options. The callback
still belongs to transport delivery. [HTTP responses](../../../http/docs/en/responses.md) ·
[Rendering templates](../../../view/docs/en/rendering-templates.md)

## Group actions that must run in order

`BackgroundTasks` is a `BackgroundTask` subclass that fits the single
response slot. In this example the adapter runs `record` and `refresh`
in that order, producing `['recorded:42', 'refreshed:42']`. The list is
local to the example response so the order can be inspected.

```python
from orionis.background import BackgroundTasks
from orionis.http import Response


def record(events: list[str], *, record_id: int) -> None:
    events.append(f"recorded:{record_id}")


async def refresh(events: list[str], record_id: int) -> None:
    events.append(f"refreshed:{record_id}")


def build_response(record_id: int, events: list[str]) -> Response:
    tasks = BackgroundTasks()
    tasks.addTask(record, events, record_id=record_id)
    tasks.addTask(refresh, events, record_id)
    return Response("accepted", status_code=202).withBackground(tasks)


events: list[str] = []
result = build_response(42, events)
assert events == []
```

The collection waits for each item before calling the next. The first
exception or cancellation stops the sequence. Running the collection again
repeats its current items. Assemble it before delivery and keep it local to
the response. Give work that must finish independently its own error handling
or a separate durable job.

## Delivery and request lifetime

The response adapter awaits `Response.runBackground()` at the end of a
successful send path. The default hook then awaits the attached task as a callable.
Completion at this boundary describes what the transport accepted. A client
can disconnect before observing the result.

| Response path | When the adapter reaches background work |
| --- | --- |
| ASGI buffered, empty, file, or ordinary stream | After final body framing. Stream and file iterator cleanup must finish on the successful path. |
| RSGI buffered, empty, file, or range response | After handoff to the native protocol operation. In an ordinary streamed response, after iteration and iterator cleanup. |
| Server-sent events (SSE) | After successful stream completion and producer cleanup. An earlier observed disconnect skips the task. A send, producer, or cleanup failure can also prevent it. |
| `HEAD` on either transport | After empty-body framing and stream cleanup. A `HEAD` SSE response closes the unstarted source and can still run background work. |

The kernel keeps the request scope and its admission slot open while the
adapter awaits background work for an admitted route. Middleware that saves
session state does so before delivery, so complete session mutations before
returning the response. Likewise, commit a transaction the callback depends on
before returning. Pass stable identifiers and data, and open any callback-owned
resources inside the callback. These tasks can extend server request time even
if the transport has already accepted the body. A callback failure cannot
change a status already sent to the client.
[Request lifecycle](../../../http/docs/en/request-lifecycle.md) ·
[Streaming and SSE](../../../http/docs/en/streaming-and-sse.md)

## Execution, cancellation and failure reporting

- The task classifies the callable once at construction. Coroutine functions,
  callable objects with an async `__call__`, and partial wrappers of these
  run on the current event loop. Each async call is awaited once.
- Other callables run in the loop's default executor, with a copy of the
  caller's context variables. Worker assignments to these variables stay in
  the worker's context. Positional and keyword arguments are forwarded.
  If the worker returns an awaitable, Orionis awaits it on the event loop.
  The final return value is discarded. Use an async callback for work that
  needs services bound to the event loop thread.
- If the caller is cancelled while waiting for a sync worker, Orionis waits
  for the submitted work to finish even if it was still queued. It then
  propagates `CancelledError`. An awaitable that arrives after cancellation
  is released where possible without awaiting it. Coroutines are closed.
  Custom awaitables need a synchronous `close()` method for this cleanup.
  Futures receive a cancellation request on their owning loop when possible,
  and an already failed future retains its original exception. With an active
  failure runtime, a late worker error is observed as `cancelled_work`, and
  errors releasing the result as `cancelled_cleanup`. The async callback
  and the awaitable handed back to the loop follow regular asyncio
  cancellation while they are being awaited.
- With an active failure runtime in the current operation, an ordinary
  callback exception is reported in an isolated `background` operation and
  re-raised. Without it, `Log.error` is the fallback. A fallback logging
  error leaves the original error intact. Successful execution attempts a
  `Log.info` message. If that logging call fails, its error propagates after
  the side effect has already run.

The package has no configuration keys or service provider. Executor
capacity and shutdown are managed by the event loop. Logging and failure
policies use the application's regular configuration. The built-in
registration and password-reset controllers use response tasks to send mail.
[Logging](../../../logging/docs/en/README.md) ·
[Failure handling](../../../failure/docs/en/handling-exceptions.md) ·
[Account recovery](../../../auth/docs/en/account-recovery.md)

## Run a task manually

Inside an already booted async application, use `await task.run()` or
`await task()`. Both return `None`. For a headless entry point that owns
startup and shutdown, pass your configured application to the following
helper and await `refresh_after_import(app, 17)`. It prints `indexed:17`.
The explicit operation supplies the application's failure context.

```python
from orionis import Application
from orionis.background import BackgroundTask
from orionis.failure.runtime import operation


async def refresh_index(document_id: int) -> None:
    print(f"indexed:{document_id}")


async def refresh_after_import(app: Application, document_id: int) -> None:
    await app.boot()
    try:
        with operation(app, flow="worker", operation="document-import"):
            await BackgroundTask(refresh_index, document_id).run()
    finally:
        await app.aclose()
```

[English index](README.md) · [API reference](api-reference.md)
