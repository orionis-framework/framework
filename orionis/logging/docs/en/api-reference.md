# Logging API reference

[Module index](README.md) · [Español](../es/api-reference.md)

## Public imports

| Names | Import from |
| --- | --- |
| `Logger` | [`orionis.logging`](../../__init__.py) |
| `ILogger` | [`orionis.logging.contracts`](../../contracts/__init__.py) |
| `Log` | [`orionis.support.facades`](../../../support/facades/__init__.py) |
| `Logging`, `Channels`, `Stack`, `Hourly`, `Daily`, `Weekly`, `Monthly`, `Chunked`, `Level` | [`orionis.foundation.config.logging`](../../../foundation/config/logging/__init__.py) |
| `SuffixResolver` | [`orionis.logging.contracts.suffix_resolver`](../../contracts/suffix_resolver.py) |
| `AdvancedRotatingFileHandler` | [`orionis.logging.handlers.advanced_rotating_file_handler`](../../handlers/advanced_rotating_file_handler.py) |
| `RotatingHandlerFactory` | [`orionis.logging.handlers.rotating_handler_factory`](../../handlers/rotating_handler_factory.py) |
| `LoggingDeliveryError` | [`orionis.logging.handlers.queued`](../../handlers/queued.py) |

## Application logger

Inject `ILogger` into application code or use `Log` after startup. Both address the configured singleton. Use `Logger(app)` for a standalone wrapper when you own the process's logger setup and cleanup.

```text
Logger(app: IApplication)
debug(message: str) -> None
info(message: str) -> None
warning(message: str) -> None
error(message: str) -> None
critical(message: str) -> None
getLogger() -> logging.Logger
getAvailableChannels() -> list[str]
getActiveChannels() -> list[str]
getActiveChannel() -> str | None
switchChannel(channel_name: str) -> bool
reloadConfiguration() -> None
close() -> None
async aclose() -> None
```

The five message methods accept a single string. `getLogger()` returns the standard `logging.Logger` and initializes the channel if needed. Read `name` as a string on `Logger`, the service instance, or `Log`. The standard name is `__orionis__`. See [recording events](writing-logs.md).

```text
async resolve(*args: object, **kwargs: object) -> ILogger
```

`await Log.resolve()` returns the configured `ILogger`. The facade exposes all the service methods listed above except the concrete constructor. See the [facade stub](../../../support/facades/logger.pyi).

`getAvailableChannels()` reads the retained configuration. `getActiveChannel()` returns `None` and `getActiveChannels()` returns `[]` before any channel is initialized. `switchChannel()` changes the shared runtime handler. `reloadConfiguration()` reads the application's current `logging` configuration, rebuilds the logger, and restores its configured default. See [delivery and shutdown](delivery-and-shutdown.md).

## Configuration

Configure `default`, `channels`, or `queue_capacity` with `app.withConfigLogging(...)` before bootstrap. The stock default is `stack` and queue capacity defaults to `0`. Configuration uses the core `Logging` and `Channels` types. See [channels and rotation](rotation-and-lifecycle.md) and the [typed settings](../../../foundation/config/options.py).

## Rotating handler extensions

```text
getSuffix(dt: datetime | None = None) -> str
getNextRotationTime(current_time: datetime) -> datetime
```

Implement `SuffixResolver` to supply a file suffix and calculate a boundary for a custom rotating handler. The built-in calendar resolvers use the application timezone. The file handler changes period when the record's suffix changes. Use the public constructor for programmatic handlers and close each handler you own.

```text
AdvancedRotatingFileHandler(path_template: str, suffix_resolver: SuffixResolver, max_bytes: int | None = None, backup_count: int = 5, encoding: str = 'utf-8', *, delay: bool = True, compress_rotated: bool = False, app_root: str = '.')
emit(record: LogRecord) -> None
close() -> None
```

```text
createHandler(channel_name: str, channel_config: dict, app_root: str) -> Handler | None
```

`RotatingHandlerFactory.createHandler()` selects a built-in handler from a channel mapping. It returns `None` for an unsupported name and defaults to `storage/logs/default.log` when the mapping omits `path`. It creates the file handler and leaves common formatter and queue setup to `Logger`. See [rotation and retention](rotation-and-lifecycle.md).

## Delivery and lifecycle errors

- `queue.Full` means the pending queue is full and that record was refused. `LoggingDeliveryError` reports retained queue sink failures and can also surface when direct delivery fails during error reporting. See [delivery modes and failures](delivery-and-shutdown.md).
- `switchChannel()` returns `False` for an unavailable channel or a handled setup or cleanup failure. The previous handler can already be detached. Recheck the active channel after failure.
- `reloadConfiguration()` wraps failures in `RuntimeError`. `close()` attempts every handler and can raise a queued delivery error or another retained error after cleanup. Use `await aclose()` for standalone asynchronous cleanup.
