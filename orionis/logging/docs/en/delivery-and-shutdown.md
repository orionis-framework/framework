# Log delivery and shutdown

Use `logging.queue_capacity` to choose how the configured channel writes records. Zero is the default and runs the sink on the calling thread. A positive integer enables a bounded in-memory queue per configured handler. Set it with `LOG_QUEUE_CAPACITY`, the logging configuration entity, or `app.withConfigLogging(queue_capacity=1024)` before boot. The limit counts waiting records. The record being written is outside that limit. See the [stock configuration](../../../../config/logging.py).

## Admission and delivery

| Step | Direct delivery | Queued delivery |
| --- | --- | --- |
| Apply the level and prepare the record | On the calling thread | On the calling thread |
| Write the file, rotate, compress and prune when applicable | On the calling thread | On the handler's listener thread |
| Return from the log call | After the handler handles the record | After the record is enqueued |

The queued producer renders the message and makes a shallow copy of the record. Keep values supplied through native `logging` extras stable until delivery. A successful enqueue means the listener accepted the record for processing. Queues are local to the process and can lose pending records on abrupt termination. Multiple worker processes writing the same file pattern still share files and require an operational strategy for rotation. See [rotation and retention](rotation-and-lifecycle.md).

Once the queue is full, `queue.Full` propagates to the caller for any record that passes filtering, including critical records. Handle overload at the producer boundary where the application can count rejected records or apply its own policy. Reporting a full queue through the same logger can encounter the same saturation.

## Observe sink failures

Import `LoggingDeliveryError` from `orionis.logging.handlers.queued`. After a queued sink fails, the listener retains its first error, offers failures to the failure runtime, and continues attempting records already accepted. Future eligible emissions, handler `flush()`, and logger `close()` or `aclose()` can surface the delivery error. With direct delivery the framework observes sink exceptions that reach `handleError()` and generally delegates to the handler's normal error behavior. A sink failure while reporting another application error raises `LoggingDeliveryError` to avoid recursive reporting. See the [failure guide](../../../failure/docs/en/README.md) and the [delivery implementation](../../handlers/queued.py).

## Close the owner

- HTTP and CLI runtimes attempt final logger cleanup after shutdown callbacks, including when a callback raises. When runtime owners overlap, the final owner closes the shared sink.
- In a headless application, pair `await app.boot()` with `await app.aclose()` in `finally`. These calls manage the headless lifetime independently of HTTP and CLI hooks.
- For a standalone `Logger`, close it explicitly. `logger.close()` blocks while handlers drain and close. In async code, `await logger.aclose()` runs that cleanup in a worker thread and waits for it to finish before propagating cancellation.

Stop producers before closing the logger or changing its configuration. Closing one set of handlers releases their resources. A later call on the same `Logger` can lazily open the configured default channel again. On cleanup the logger attempts every owned handler and can raise after cleanup. A stalled sink can delay shutdown. Reload and channel switching also close previous handlers and can wait for accepted records. See [application lifecycle](../../../foundation/docs/en/application-lifecycle.md) and [channel configuration](rotation-and-lifecycle.md).

## Verify accepted records after shutdown

Run this script in a separate process. It uses a temporary file and a small queue. The number of rejected records depends on how quickly the listener drains. The script checks the accepted records in order after the application closes.

```python
import asyncio
from pathlib import Path
from queue import Full
from tempfile import TemporaryDirectory

from orionis import Application
from orionis.logging.contracts import ILogger


async def main(root: Path) -> None:
    log_path = root / "events.log"
    app = Application(base_path=root)
    app.withConfigApp(key=b"x" * 32)
    app.withConfigLogging(
        default="stack",
        queue_capacity=4,
        channels={"stack": {"path": str(log_path), "level": "INFO"}},
    )
    await app.boot()

    accepted = []
    rejected = 0
    try:
        logger = await app.make(ILogger)
        for index in range(20):
            message = f"batch item {index:02d}"
            try:
                logger.info(message)
            except Full:
                rejected += 1
            else:
                accepted.append(message)
    finally:
        await app.aclose()

    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert accepted and len(accepted) + rejected == 20
    assert [line.split(" [INFO]: ", 1)[1] for line in lines] == accepted


with TemporaryDirectory() as directory:
    asyncio.run(main(Path(directory)))
```

See the [logger API](api-reference.md), [recording events](writing-logs.md), and the [queue and shutdown tests](../../../../tests/logging/test_queued.py).

[Module index](README.md) · [Español](../es/delivery-and-shutdown.md)
