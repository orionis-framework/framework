# Write application logs

Use `Log` from `orionis.support.facades` in a booted Orionis application, or inject `ILogger` from `orionis.logging.contracts` into a controller, command, or service. The provider registers the shared `Logger` and pins the facade to that instance. Orionis requires Python 3.14 or later and a writable path for the configured file channel.

## Record an event

`info()`, `warning()`, `error()`, `debug()`, and `critical()` synchronously accept one string. In application code the following function can receive its logger from the container.

```python
from orionis.logging.contracts import ILogger
from orionis.support.facades import Log


def record_invoice(invoice_id: int, logger: ILogger) -> None:
    logger.info(f"event=invoice_sent invoice_id={invoice_id}")


Log.info("event=worker_ready")
```

Use a stable event name and include the relevant operation or entity identifier. Exclude credentials and other sensitive values before constructing the message. Normalize line breaks in untrusted values to keep one event readable as one log record. Choose the configured threshold according to the channel's intended use. See [channel configuration](rotation-and-lifecycle.md).

## Use standard-library logging

`getLogger()` returns the initialized Python logger for standard features such as parameterized messages, `extra`, and exception tracebacks. Attach a traceback only when its scope and contents are appropriate for that log.

```python
from orionis.support.facades import Log

native = Log.getLogger()
native.warning("event=retry_pending attempt=%d", 2, extra={"job_id": 17})

try:
    int("invalid")
except ValueError:
    native.exception("event=quantity_parse_failed")
```

The record can carry `job_id` in `extra`. Orionis's built-in file format emits the timestamp, level, and message, so an arbitrary extra field is visible only if a formatter includes it. Use the message for identifiers that need to appear in the standard file format. Timestamps use the application timezone.

Orionis uses the process-wide Python logger name `__orionis__`. Its logger level is `DEBUG` and its active handler applies the channel's severity threshold. Propagation to the root logger is disabled. Initializing another Orionis wrapper can replace handlers on the same standard logger. Keep one framework-managed service in a running application, and use standalone instances in isolated scripts or tests.

## Inspect channels before the first write

`getAvailableChannels()` lists names from the retained configuration without creating a handler. `getActiveChannel()` returns `None` before initialization and `getActiveChannels()` returns an empty list. The first severity call or `getLogger()` initializes the configured default channel. Even a severity call whose record falls below the threshold can initialize the handler.

The following standalone example uses a minimal application double and owns its logger and files.

```python
from pathlib import Path
from tempfile import TemporaryDirectory

from orionis.logging import Logger


class FixtureApp:
    def __init__(self, root: Path) -> None:
        self.root = root

    def config(self, name: str) -> dict:
        assert name == "logging"
        return {
            "default": "stack",
            "channels": {"stack": {"path": "events.log", "level": "INFO"}},
        }

    def path(self, name: str) -> str:
        assert name == "root"
        return str(self.root)


with TemporaryDirectory() as directory:
    root = Path(directory)
    logger = Logger(FixtureApp(root))
    try:
        assert logger.getAvailableChannels() == ["stack"]
        assert logger.getActiveChannels() == []
        assert logger.getActiveChannel() is None
        assert not (root / "events.log").exists()
        assert not logger.switchChannel("unknown")
        assert logger.getActiveChannel() is None

        logger.debug("event=diagnostic")
        logger.info("event=service_ready")
        assert logger.getActiveChannel() == "stack"
    finally:
        logger.close()

    lines = (root / "events.log").read_text(encoding="utf-8")
    assert "event=service_ready" in lines
    assert "event=diagnostic" not in lines
```

## Choose a channel for the running service

Set the startup default in the `logging` configuration, normally through `config/logging.py` or its `LOG_CHANNEL` environment setting. `switchChannel(channel_name)` changes the active handler for the whole service. An unknown name returns `False` without initializing the service. Check the result of a switch because handler setup or teardown can also fail. A successful switch lasts until the next switch, reinitialization, or configuration reload. Choose the default in configuration when the choice needs to survive those boundaries.

Both HTTP handlers and console commands can inject the same service for application events. Reactor uses it to record command outcomes, and the failure handler uses it to report framework errors. The HTTP kernel has its own request printer for debug-mode output. Use the framework lifecycle to release the application-owned logger, and close a directly constructed logger when its owner finishes. See [delivery and shutdown](delivery-and-shutdown.md), the [API reference](api-reference.md), and [failure handling](../../../failure/docs/en/README.md).

[Logger implementation](../../logger.py) · [Provider](../../provider.py) · [Logger tests](../../../../tests/logging/test_logger.py) · [Module index](README.md) · [Español](../es/writing-logs.md)
