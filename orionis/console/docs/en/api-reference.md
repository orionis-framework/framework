# `orionis.console` API reference

Console APIs have separate entry points for application bootstrap, command
dispatch, terminal helpers, and schedules. The signature excerpts omit
the class or instance parameter.

## Public imports

| Import from | Public entry points |
| --- | --- |
| `orionis.console` | `Argument`, `Console`, `Dumper`, and `ProgressBar`. These are lazy reexports of the same classes in their defining modules. |
| `orionis.console.base` | `BaseCommand`, `BaseScheduler`, and `BaseTaskListener` for application definitions. |
| `orionis.console.contracts` | `ISchedule` for container injection. The console kernel contract is available separately from `orionis.console.contracts.kernel`. |
| `orionis.support.facades` | `Reactor` dispatches commands and `Schedule` configures or controls the scheduler. The application providers pin them during boot. |
| `orionis.console.core.contracts.reactor` | `IReactor` for container injection in services. |
| `orionis.console.enums` and `orionis.console.entities` | Use the `SchedulerEvent` and `TaskEvent` enums when choosing an event. Listener callbacks receive event data from `orionis.console.entities`, which uses the same class names. |

The loader, startup feedback, protocol stream routing, and APScheduler
adapters are implementation components. Use the command and schedule
contracts to integrate application code. [Package exports](../../__init__.py)

## Command entry points

The first signature belongs to `Application`. The other four belong to
the Reactor service and are exposed by the `Reactor` facade.

```text
async def handleCommand(args: list[str] | None = None) -> int: ...

def command(signature: str, handler: list[type[Any] | str | None] | str) -> ICommand: ...
async def hasCommand(signature: str) -> bool: ...
async def call(signature: str, args: list[str] | None = None) -> int: ...
async def info() -> list[CommandInfo]: ...
```

- `handleCommand()` adds the application's CLI lifecycle around dispatch.
  Pass a fresh argument list when reusing the same tokens, since the kernel
  can remove a launcher prefix and leading flags.
- `command()` returns a fluent definition. Pass `[Handler, "method"]`, or
  `[Handler]` to select `__call__`. Use an importable class. The handler's
  string annotation does not make a raw import path a supported handler.
- `call()` opens a command scope and accepts argument tokens without the
  command name. An integer return is the exit status. A successful
  non-integer return becomes `0`, and an ordinary handled exception
  normally becomes `1`. Argparse help or parsing errors can raise `SystemExit`.
- `hasCommand()` checks the registry. `info()` returns sorted, cached metadata
  for non-internal commands, including the parser and handler class.
  Treat the returned metadata as read-only and register fluent commands
  before the first load.

[Application lifecycle](../../../foundation/docs/en/application-lifecycle.md) · [Reactor contract](../../core/contracts/reactor.py) · [Facade stub](../../../support/facades/reactor.pyi) · [Execution guide](output-and-programmatic-execution.md)

## Command definitions

`BaseCommand` defines `signature`, `description`, `arguments`, and
`timestamps`. Override `handle()` with a synchronous or asynchronous
method as appropriate. A subclass may return an integer exit code even
though the base implementation is annotated `-> None`. A custom
constructor initializes the command state with `super().__init__()`.

The first group below is on `BaseCommand`. `addToParser()` is on
`Argument`. The last group is on the `ICommand` fluent definition.

Declare the dependencies your command needs as typed parameters of its
`handle` method. The container resolves them when the command runs.

```text
async def handle(*dependencies: object, **named_dependencies: object) -> None: ...
def getArgument(key: str, default: Any | None = None) -> Any | None: ...
def getArguments() -> dict[str, Any]: ...
def setArguments(args: dict[str, Any]) -> None: ...

def addToParser(parser: argparse.ArgumentParser) -> None: ...

def timestamp(*, enabled: bool = True) -> Self: ...
def description(desc: str) -> Self: ...
def arguments(args: list[Argument]) -> Self: ...
```

`getArgument()` uses its default only when the key is absent.
`getArguments()` returns a shallow copy. `Argument` is a frozen dataclass
with keyword-only fields.

| `Argument` field | Type and default |
| --- | --- |
| `name_or_flags` | `str` or `Iterable[str]`, required. |
| `action` | `str`, `ArgumentAction`, or `None`, default `None`. |
| `nargs` | `int`, `str`, or `None`, default `None`. |
| `default`, `const` | `Any`, default `MISSING`. This sentinel differs from `None`. |
| `type_` | `Callable[[str], Any]` or `None`, default `None`. |
| `choices` | `Iterable[Any]` or `None`, default `None`. |
| `required` | `bool`, default `False`. |
| `help`, `dest`, `version` | `str` or `None`, default `None`. |
| `metavar` | `str`, `tuple[str, ...]`, or `None`, default `None`. |
| `extra` | `dict[str, Any]`, with a fresh empty dictionary by default. |

Invalid fields can raise `TypeError` or `ValueError`. Some combinations are
also checked by `argparse` when the parser registers the definition.
[Commands and parsing](commands-and-arguments.md) · [Argument implementation](../../args/argument.py) · [Fluent contract](../../fluent/contracts/command.py)

## Terminal and debug helpers

`Console` provides the synchronous output and prompt operations below.
`BaseCommand` inherits them. Only `sleep()` in this group requires `await`.

```text
def writeLine(message: str) -> None: ...
def table(headers: list, rows: list) -> None: ...
def success(message: str, *, timestamp: bool = True) -> None: ...
def info(message: str, *, timestamp: bool = True) -> None: ...
def warning(message: str, *, timestamp: bool = True) -> None: ...
def fail(message: str, *, timestamp: bool = True) -> None: ...
def error(message: str, *, timestamp: bool = True) -> None: ...
def ask(question: str) -> str: ...
def confirm(question: str, *, default: bool = False) -> bool: ...
def secret(question: str) -> str: ...
def choice(question: str, choices: list, default_index: int = 0) -> str: ...
def anticipate(question: str, options: list, default: None = None) -> str: ...
def exitSuccess(message: str | None = None) -> None: ...
def exitError(message: str | None = None) -> None: ...
async def sleep(seconds: float) -> None: ...
```

`exitSuccess()` and `exitError()` raise `SystemExit`. `Dumper.dump(...)`
and `Dumper.dd(...)` are static debug helpers. `dd()` terminates normal
execution and can interrupt a debug HTTP request with a dump response.
Outside HTTP, `dd(redirect_output=True)` uses `os._exit(1)`, which skips
normal process cleanup.
`ProgressBar` binds the current output stream on construction. Use positive
dimensions and nonnegative increments. Its entry points are shown below.

```text
def __init__(total: int = 100, width: int = 50) -> None: ...
def start() -> None: ...
def advance(increment: int = 1) -> None: ...
def finish() -> None: ...
```

[Console contract](../../output/contracts/console.py) · [Dumper contract](../../debug/contracts/dumper.py) · [Output guide](output-and-programmatic-execution.md)

## Scheduler control

Use `ISchedule` or the `Schedule` facade. The interface shows `on()`
returning `Self`. The facade stub expresses the return as `ISchedule`.

```text
def command(signature: str, args: list[str] | None = None, purpose: str | None = None) -> ITask: ...
async def info() -> list[ScheduledTaskInfo]: ...
async def boot() -> None: ...
def on(event: SchedulerEvent, listener: Callable[[SchedulerEventEntity], object]) -> Self: ...
def state() -> str: ...
def isRunning() -> bool: ...
def isPaused() -> bool: ...
def isStopped() -> bool: ...
def pauseTask(signature: str) -> bool: ...
def resumeTask(signature: str) -> bool: ...
def removeTask(signature: str) -> bool: ...
def removeAllTasks() -> bool: ...
def pause() -> bool: ...
def resume() -> bool: ...
def shutdown(wait: int | None = None) -> None: ...
async def wait() -> None: ...
```

`command()` returns a fluent `ITask`. Set its options and listeners before
selecting a terminal trigger. `boot()` starts the tasks already registered on
the service. The `schedule:work` command also loads the application scheduler
definition and binds its hooks. `shutdown()` requests a stop. Await `wait()`
for completion. The scheduling guide covers preconditions for control
methods, trigger signatures, events, and stores.

[Schedule contract](../../contracts/schedule.py) · [Task contract](../../fluent/contracts/task.py) · [Schedule facade stub](../../../support/facades/schedule.pyi) · [Scheduling guide](task-scheduling.md)

[English index](README.md) · [Español](../es/api-reference.md)
