# Create commands and arguments

A command combines an identity (`signature`), help description, arguments, and a `handle` method. The loader combines built-in commands, classes discovered under `app_console_commands`, and fluent registrations from console routes. In the template, command classes live under `app/console/commands` and fluent routes in `routes/console.py`.

## Create an application command

Use `make:console-command` to create `app:sync_users`, then check its help.

```shell
python reactor make:console-command sync_users --signature app:sync_users --description "Sync application users."
python reactor app:sync_users --help
```

With the default paths, this creates `SyncUsersCommand` in `app/console/commands/sync_users_command.py`. The generator writes `signature` and `description` as double-quoted Python strings. Implement the operation in `handle()`.

You can also define a command class directly, as in this greeting command.

```python
from typing import ClassVar
from orionis.console import Argument
from orionis.console.base import BaseCommand


class GreetCommand(BaseCommand):
    signature = "app:greet"
    description = "Print a greeting."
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
python reactor app:greet Ada --times 2
python reactor app:greet --help
```

The loader scans importable modules and registers the `BaseCommand` subclasses defined in each module. Choose a unique signature. The command name starts with a lowercase ASCII letter and can include digits and single hyphens or underscores between words. An optional namespace such as `app:` starts with a lowercase ASCII letter and contains only lowercase letters and digits. Reactor preserves the spelling, so `app:sync_users` and `app:sync-users` identify separate commands.

`handle()` may request typed container dependencies. Read CLI values through `getArgument()` or receive them through Reactor dispatch. When overriding `__init__` for service injection, call `super().__init__()` to initialize `BaseCommand` state.

## Describe arguments correctly

`Argument` is an immutable validated entity feeding `argparse`. `name_or_flags` accepts a positional name or flags; `type_` converts values; `choices` restricts them; `nargs` controls cardinality; `dest` selects the command's argument key. Additional fields include `default`, `const`, `required`, `help`, `metavar`, `version`, and `extra`.

Check parsing without bootstrapping an application:

```python
import argparse
from orionis.console import Argument

parser = argparse.ArgumentParser(add_help=False)
Argument(
    name_or_flags=("-f", "--format"),
    choices=["json", "csv"],
    default="json",
    dest="format_name",
).addToParser(parser)
assert vars(parser.parse_args(["--format", "csv"])) == {"format_name": "csv"}
```

Orionis reserves `-h`/`--help`. `required` does not make a positional argument optional: use `nargs="?"` and a default. Boolean/const actions reject `type_`; `choices` must be a collection rather than a string; the `version` action requires version text. Invalid definitions fail during `Argument` construction, before work begins.

`getArgument("missing", default)` applies the default only when the key is absent: explicitly supplied `None` is preserved. `getArguments()` returns a shallow copy. Do not use `bool("false")` for boolean parsing; use actions such as `store_true`/`store_false`.

Command metadata preserves literal defaults and constants, including `"__MISSING__"`, when cached. A restored `type_` must resolve to a callable: missing converters, missing converter dependencies, and non-callable references fail explicitly instead of silently disabling conversion.

## Register a fluent operation

In a console route loaded by the application:

```python
from orionis.support.facades import Reactor


class ReportHandler:
    async def run(self) -> int:
        return 0


def register_reports() -> None:
    Reactor.command("reports:build", [ReportHandler, "run"]).description(
        "Build reports."
    ).timestamp(enabled=False)
```

Call `register_reports()` while loading the route, before metadata is cached; the function wrapper lets the example be imported without a booted facade. The handler is a list containing a class and method name, rather than an arbitrary import string. Add `.arguments([...])` as needed.

## Results and diagnostics

Return an integer to control the exit code; other successful results become 0. Normal Reactor failures are logged, delegated to the failure catcher, and return 1. Help and parsing errors use `SystemExit` internally. Test invalid arguments and business results: a process ending without a traceback does not imply exit code 0.

Nonzero results retain their exit code and produce failure feedback, not a successful completion message. They are reported through the active failure runtime, with a fallback error log when no runtime is active.

The kernel recognizes a launcher by its basename, such as `reactor` or `reactor.py`. Command names merely containing that word, such as `app:reactor-status`, remain command names.
