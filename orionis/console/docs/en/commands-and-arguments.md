# Declare, discover and run commands

Orionis supports command classes discovered in the application and fluent
registrations loaded from console routes. Both run through Reactor and send
arguments through `argparse`. The two styles expose parsed values differently.

## Define a command class

With the stock application paths, the generator below writes
`app/console/commands/sync_users_command.py` with the class `SyncUsersCommand`.
It checks the signature and refuses a registered duplicate. Implement `handle()`
before running the generated operation. [Generator implementation](../../commands/make/console.py)

```shell
orionis make:console-command sync_users --signature app:sync_users --description "Sync application users."
orionis app:sync_users --help
```

For a class written directly, save this example as
`app/console/commands/greet_command.py` under the default command path.

```python
from typing import ClassVar

from orionis.console import Argument
from orionis.console.base import BaseCommand


class GreetCommand(BaseCommand):
    signature = "app:greet"
    description = "Print a greeting."
    timestamps = False
    arguments: ClassVar[list[Argument]] = [
        Argument(name_or_flags="name", help="Name to greet."),
        Argument(name_or_flags=("-n", "--times"), type_=int, default=1),
        Argument(name_or_flags="--quiet", action="store_true", default=False),
    ]

    async def handle(self) -> int:
        count = self.getArgument("times")
        if count < 1:
            self.error("--times must be positive", timestamp=False)
            return 2
        if not self.getArgument("quiet"):
            for _ in range(count):
                self.writeLine(f"Hello, {self.getArgument('name')}!")
        return 0
```

```shell
orionis app:greet Ada --times 2
orionis app:greet --help
```

`BaseCommand` is importable from `orionis.console.base`. Declare `signature`,
an optional `description`, `timestamps=True` or `False`, and a class-level
`arguments` list of `Argument` objects. The defaults are timestamps enabled, an
empty argument list and a generic description. Implement `async def handle(...)`
and annotate dependencies that the container should inject. Reactor constructs
the command in a console scope and calls `setArguments()` with the parsed values
before invoking `handle`. On this path CLI values belong in `getArgument()` or
`getArguments()`, and method parameters are available for injected services.
If you override `__init__()` for injection, call `super().__init__()`.

`getArgument(key, default=None)` uses the fallback for a missing key and
preserves an explicit `None`. `getArguments()` returns a shallow copy.
`setArguments(args)` merges a dictionary into the instance's argument state.

## Define CLI arguments

Construct `Argument` with keyword arguments. It validates its field values
and normalizes `name_or_flags` to a tuple. The table lists options by purpose.

| Purpose | Fields |
| --- | --- |
| Spelling and destination | `name_or_flags` is required. Use one positional name or one or more option flags. `dest=None` lets argparse derive the parsed name. |
| Conversion and accepted values | `type_=None` accepts an optional converter. `choices=None` accepts an optional non-string iterable. |
| Arity and actions | `nargs=None` can be an integer, `"?"`, `"*"`, or `"+"`. `action=None` accepts an argparse action name or `ArgumentAction`. `required=False` applies to options. |
| Defaults and constants | Omitted `default` and `const` use the `MISSING` sentinel. Reactor removes arguments with that sentinel from parsed results. Use an explicit default to include a value when an option is omitted. |
| Help and extensions | `help`, `metavar`, and `version` default to `None`. `extra` defaults to a new dictionary and is forwarded last to argparse, so it can override options. |

`-h` and `--help` are reserved. To make a positional optional, use
`nargs="?"` and a default. Boolean and constant actions such as `store_true`
and `store_const` reject `type_`. Set `version` for the `version` action.
Field validation happens at construction. Argparse validates additional
combinations when building the parser or parsing input. Reactor disables
long-option abbreviation.

You can check an argument independently of the application.

```python
import argparse

from orionis.console import Argument

parser = argparse.ArgumentParser(allow_abbrev=False)
Argument(
    name_or_flags=("-f", "--format"),
    choices=["json", "csv"],
    default="json",
    dest="format_name",
).addToParser(parser)
assert vars(parser.parse_args(["--format", "csv"])) == {"format_name": "csv"}
```

Use importable, module-qualified converters for registered commands. Their paths
are stored in command metadata and resolved back to callables. Use a named
module-level function for a custom converter. Missing converters, failed
imports and non-callable references fail explicitly. Current metadata preserves
a literal `"__MISSING__"` default or constant separately from the sentinel.

## Register a fluent handler

Place the following in a configured console route module such as
`routes/console.py` and call `register_reports()` at module scope. It exposes
`reports:build --format csv`. A fluent operation can use a regular class.

```python
from orionis.console import Argument
from orionis.support.facades import Reactor


class ReportHandler:
    async def run(self, format_name: str) -> int:
        print(f"Report format: {format_name}")
        return 0


def register_reports() -> None:
    (
        Reactor.command("reports:build", [ReportHandler, "run"])
        .description("Build a report.")
        .arguments(
            [
                Argument(
                    name_or_flags="--format",
                    choices=["json", "csv"],
                    default="json",
                    dest="format_name",
                ),
            ]
        )
        .timestamp(enabled=False)
    )
```

Use `[HandlerClass, "method"]` with an importable handler class and callable
method. Use `[HandlerClass]` when its instances implement `__call__`. For a handler that
does not implement `IBaseCommand`, Reactor passes the parsed values as named
arguments using each argument's `dest` or argparse-derived name. For a fluent
handler that implements `IBaseCommand`, use the same instance argument access
as for a discovered class. The builder's `description(str)`,
`arguments(list[Argument])` and `timestamp(*, enabled=True)` methods return the
builder for chaining.

## Discovery and exit status

The loader builds metadata from the core catalog, then classes defined in
importable modules under `app_console_commands`, then configured fluent console
routes. Use unique signatures. If two definitions share a signature, the later
registration replaces the earlier metadata. For discovered classes the loader
strips surrounding whitespace and validates an ASCII lowercase name with
optional single hyphens or underscores between words. An optional namespace
before `:` starts with a lowercase letter and uses only lowercase letters and
digits. Use the same convention for fluent commands. Hyphens and underscores
remain distinct. [Command loader](../../core/loader.py)

Register fluent commands while loading routes or before the first metadata
lookup. `Reactor.call()`, `hasCommand()`, and `info()` can trigger that lookup.
When compilation is enabled, the loader can reuse valid persisted command
metadata. Use `optimize:clear` for stale compiled metadata, and restart a
running process after registration changes. [Optimization](built-in-commands.md)

Return an integer for the status code. Other normal results become `0`.
Handled dispatch or execution exceptions return `1`. Command help and
argument errors raise `SystemExit`; invalid argparse input normally uses code
`2`. For programmatic callers and terminal output, see the
[execution guide](output-and-programmatic-execution.md). Scheduler lifecycle
hooks belong to the [scheduling guide](task-scheduling.md).

[English index](README.md) · [API reference](api-reference.md)
