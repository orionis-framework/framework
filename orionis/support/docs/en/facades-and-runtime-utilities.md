# Facades, dates, and runtime utilities

[Manual](README.md) · [Español](../es/facades-and-runtime-utilities.md)

## Core concepts

### Facades

A facade is a class-level proxy to an object resolved by the Orionis service container. Imports are lazy, so importing `orionis.support.facades` does not eagerly load every subsystem. Runtime implementations are intentionally small, while adjacent `.pyi` files expose the proxied API to type checkers and editors.

Most facades are process-wide. `Session` follows the active request or execution scope. `Inertia` requires an active Inertia page request. Do not retain resolved request services across scopes.

Ordinary facades can forward directly to a pinned service. For a deferred
service use `manager = await Storage.resolve()` before calling synchronous
selectors on the manager, or `await Storage.pin()` before direct facade
calls. Importing the facade class does not resolve or boot the service.
`await Session.resolve()` instead requires an active scope with a bound
session and raises `RuntimeError` otherwise. See [container facades](../../../container/docs/en/providers-and-facades.md).

## Public API

### Facades

Import facades from `orionis.support.facades`:

| Facade | Service area |
| --- | --- |
| `Application` | Application container and lifecycle. |
| `Auth` | Authentication manager. |
| `Cache` | Cache stores and operations. |
| `Catch` | Exception-reporting service. |
| `Crypt` | Encryption and decryption. |
| `DateTime` | Standalone date, time-zone, duration, and interval helpers. |
| `Debug` | Console/HTTP dump service; see the [facade signatures](../../facades/debug.pyi). |
| `DB` | Database query builder. |
| `Hash` | Password and value hashing. |
| `Http` | Outbound HTTP client, not the incoming request. See the [client guide](../../../http/docs/en/http-client.md). |
| `Inertia` | [Render pages, flash messages and redirect](../../../inertia/docs/en/README.md#use-the-inertia-facade) within the current page request. |
| `Lang` | Translation. |
| `Log` | Structured logging. |
| `Mail` | Mail construction and delivery. |
| `Mcp` | MCP server registration and notifications. |
| `Queue` | Queue dispatch, connections, workers, and failed jobs. |
| `Reactor` | Console command execution. |
| `Realtime` | Realtime hub clients and connections. |
| `Route` | HTTP, WebSocket, MCP, and view routing. |
| `Schedule` | Scheduled commands and callbacks. |
| `Schema` | Database schema operations. |
| `Session` | Scope-local session state. |
| `Storage` | Configured filesystem disks. |
| `Test` | Framework testing engine. |
| `View` | View factory and rendering. |

Except for `DateTime`, these classes obtain their target from the container. Consult the owning module documentation for the complete proxied contract.

### Standalone utilities: imports and results

| Import from | API |
| --- | --- |
| `orionis.support.helpers` | `ternary(condition, if_true, if_false)` returns `if_true` when the condition is true and `if_false` otherwise. Python evaluates both arguments before the call. Use `a if condition else b` to evaluate only the selected branch. |
| `orionis.support.performance` | `PerformanceCounter()`. `start()`/`stop()` and `await astart()`/`await astop()` return the counter. `elapsedTime()` and `getSeconds()` return float seconds; `getMicroseconds()`, `getMilliseconds()` and `getMinutes()` convert units. `restart()`/`arestart()` begin a new interval. |
| `orionis.support.system` | `Workers.calculate() -> int` returns at least one, capped by process CPU availability and total RAM divided by the configured byte budget. `setRamPerWorker(ram_per_worker)` takes GiB and returns `None`; it does not start workers. |
| `orionis.support.formatter.serializer` | `Parser.exception(exception)` returns an `ExceptionParser`. `toDict()` returns a cached dictionary with `error_type`, `error_message`, `error_code` and `stack_trace` (most recent frame first). It may contain paths, source excerpts and exception text; do not expose it as a public error response. |
| `orionis.support.patterns.final` / `orionis.support.patterns.singleton` | Use `Final` / `Singleton` as metaclasses (`class Resource(metaclass=Singleton)`). `Final` prevents subclassing, **not** mutation. Singleton identity is per concrete class and process, not per request. |
| `orionis.support.inspirational` | `Inspire(quotes=None).random()` returns a selected `{"quote": ..., "author": ...}` mapping; `printQuote(console)` writes it via the supplied console and returns `None`. |

For data helpers see [collections](collections-and-strings.md) and
[entities](entities-and-structures.md). For offloading blocking calls use
[bounded concurrency](concurrency.md), not `Workers.calculate()`.

## Examples

### Measure an operation

```python
from orionis.support.performance import PerformanceCounter

with PerformanceCounter() as counter:
    total = sum(range(100))

assert total == 4950
assert counter.getSeconds() >= 0
assert counter.getMilliseconds() >= 0
```

### Work with dates without bootstrapping the container

```python
from orionis.support.facades import DateTime

instant = DateTime.parse("2026-10-06T12:30:00Z", tz="UTC")
later = DateTime.addDays(instant, 2)

assert instant.timezone_name == "UTC"
assert later.to_date_string() == "2026-10-08"
assert DateTime.diffInDays(instant, later) == 2
```

### Call a container-backed facade

```python
from orionis.support.facades import Cache, Log, Storage


async def completed_import() -> None:
    storage = await Storage.resolve()
    cache = await Cache.resolve()
    logger = await Log.resolve()
    await storage.disk("local").put("imports/customers.txt", b"done")
    await cache.set("imports:last", "customers.csv", ttl=300)
    logger.info("Import completed")
```

Run this in a booted application with a writable **test** disk and cache.
The three calls are independent effects, not a transaction.

## Configuration

Facade targets are configured by their owning modules and resolved from the current Orionis container. `DateTime` receives the application timezone and locale through its internal configuration loader during boot; explicit `tz` arguments override its default for individual operations.

`Workers` defaults to 0.5 GiB per worker. `setRamPerWorker()` changes a class-level process-wide budget. `Inspire` accepts a custom list of mappings with mandatory `quote` and `author` keys. The other helper types require no global configuration.

`DateTime.formatLocal()` converts supplied timestamps, including Pendulum values, to the configured timezone and formats them using the configured locale. `today()`, `tomorrow()`, and `yesterday()` return Pendulum `DateTime` values at midnight. `isToday()` compares dates in the configured timezone, including when the input uses another offset.

`parse()`, `fromFormat()`, `fromDatetime()` and `convertToLocal()` interpret offset-free input in the requested or configured timezone. Inputs carrying an offset keep their instant when converted. For example, in `America/Bogota`, `2026-01-15T00:30` is January 15 at 00:30 and `2026-01-15T00:30Z` is January 14 at 19:30. The `startOf` and `endOf` methods and their day/week/month/year shortcuts calculate boundaries in the requested or configured timezone, including when given a datetime. Offset-free text selects the first occurrence of a repeated hour. A Python datetime can select the second occurrence with `fold=1`.

`Inspire` keeps the supplied nonempty quote list by reference. Later changes to that list affect selection; if it becomes empty, `random()` returns the fallback quote. Callers remain responsible for valid entries added after construction.

`DateTime.local()` and calendar operations use `app.timezone`. In `America/New_York`, the local time `2024-03-10 02:30` falls in the spring gap. With `fold=0` it becomes `01:30-05:00`, and with `fold=1` it becomes `03:30-04:00`. An input with an explicit offset retains its instant when converted.

## Integration with Orionis

Use facades at application boundaries—controllers, commands, jobs, listeners, and providers—where concise access to a configured service is useful. Prefer constructor injection inside reusable domain services when explicit dependencies and isolated tests matter.

The lazy facade package avoids importing all subsystems at startup. Service type stubs keep static completion aligned with the actual manager contracts. `BaseEntity`, `Collection`, and `Stringable` are also used throughout Orionis to provide consistent serialization and fluent value operations.

## Errors and edge cases

- A service-backed facade fails when its binding is unavailable or no required scope is active.
- `DotDict.missing` returns `None`; use membership testing when `None` is a meaningful stored value.
- `StdClass` rejects dunder names and names that collide with its class API.
- `Collection.chunk()` and `forPage()` reject non-positive sizes; callback-based operations require callables.
- `FreezeThaw` transforms dictionaries, lists and tuples; existing mapping proxies are retained unchanged. Other objects stored inside containers are not deep-copied. Sequence-only cycles raise `ValueError`.
- `PerformanceCounter` rejects reading before a completed measurement and rejects mixing synchronous and asynchronous start/stop methods.
- `Final` rejects inheritance at class creation time. `Singleton` ignores constructor arguments after the first instance exists.
- Invalid configured time zones raise `ValueError`. Rejecting a locale leaves the previous configured locale unchanged. Incompatible date inputs raise validation errors from `DateTime`/`pendulum`.
- `Workers.setRamPerWorker()` requires a finite positive value large enough to represent at least one byte.

## Performance and concurrency

Facade imports and root facade exports are lazy and cached. `BaseEntity` caches normalized field metadata per entity class. `ExceptionParser` parses once and returns its cached dictionary on subsequent calls. `DateTime` caches `ZoneInfo` instances until its timezone changes.

`Singleton` protects first construction with a per-class `threading.Lock`; its async access method uses the same construction path. Constructors execute synchronously, so keep their work short. Recursive construction of the same singleton raises `RuntimeError`; a failed construction can be retried. `FreezeThaw` uses iterative traversal to avoid recursion depth limits. `Workers` caches CPU count and total RAM at module import, so later calculations are constant-time integer arithmetic.

`Collection` and the mutable helpers are not synchronized. Do not mutate one instance concurrently without application-level coordination.

## Compatibility

The module follows the repository requirement of Python 3.14+. Public names use Orionis's camelCase method convention. The facade `.pyi` files are part of the developer-facing contract and should remain synchronized with their runtime service interfaces. Date formatting tokens passed to `DateTime.fromFormat()` follow Pendulum conventions, which differ from `datetime.strptime()` tokens.

## Module structure

| Path | Responsibility |
| --- | --- |
| `entities/` | Dataclass-oriented `BaseEntity` serialization and field metadata. |
| `facades/` | Lazy service proxies and their `.pyi` public contracts. |
| `formatter/` | Exception-to-dictionary formatting. |
| `helpers/` | Standalone functions grouped by purpose, such as `ternary` in `conditionals.py`. |
| `inspirational/` | Quote provider and quote catalog. |
| `patterns/final/` | `Final` metaclass. |
| `patterns/singleton/` | Thread-safe `Singleton` metaclass. |
| `performance/` | Sync/async `PerformanceCounter`. |
| `structures/` | Recursive `FreezeThaw` conversions. |
| `system/` | CPU/RAM-aware worker calculation. |
| `concurrency.py` | Bounded thread pools, callback offloading and cancellation helpers. |
| `types/` | `Collection`, `DotDict`, `StdClass`, `Stringable`, and `MISSING`. |

## Evidence and next steps

[__init__.py](../../facades/__init__.py) · [datetime.py](../../facades/datetime.py) · [counter.py](../../performance/counter.py) · [workers.py](../../system/workers.py)

[Return to the module index](README.md).
