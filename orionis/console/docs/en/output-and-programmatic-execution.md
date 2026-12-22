# Output and programmatic execution

Choose the execution boundary you need. A launch from the application root
runs the CLI lifecycle. A Reactor call dispatches a registered command inside
the running process.

## Choose how to invoke the operation

| Entry point | Scope and result |
| --- | --- |
| `orionis <signature>` | Load the application’s `bootstrap.app` from the working directory, run the CLI lifecycle and report a process exit status. |
| `await app.handleCommand(args)` | Run the application's CLI startup and shutdown hooks around dispatch. The kernel can remove a leading launcher token and leading interpreter flags from the supplied list. Pass a fresh list if you need to keep the original. An empty list or top-level help dispatches `list`. |
| `await Reactor.call(signature, args=None)` | Dispatch inside the booted process with an isolated failure operation and a console-marked dependency scope. The signature and argument tokens are separate. It runs the command without another CLI startup/shutdown cycle. |
| `await app.invoke(fn, *args, **kwargs)` or `await app.call(instance, method_name, *args, **kwargs)` | Use ordinary dependency injection and return the actual service result. These calls do not perform CLI parsing or status normalization. |

The kernel recognizes a leading `reactor` token by its path stem, including
`reactor.py`. Names such as `app:reactor-status` remain command signatures.
Startup and dispatch skip the same leading interpreter flags. For example,
`orionis -B mcp:start example` reserves stdout for the protocol from bootstrap
through shutdown. Tokens after the command are passed to its handler.
When selecting a specific Python interpreter, use `python -B -m orionis.console.cli <signature>` from the application root.
[CLI entry point](../../cli.py) · [CLI kernel](../../kernel.py) · [Dependency injection](../../../container/docs/en/README.md)

With a booted application and `app:greet` registered, call it with the same
individual argument tokens you would pass on the command line.

```python
from orionis.support.facades import Reactor


async def run_greeting() -> int:
    if not await Reactor.hasCommand("app:greet"):
        return 1
    return await Reactor.call("app:greet", ["Ada", "--quiet"])
```

`Reactor` is importable from `orionis.support.facades`. To inject the service
instead, use `IReactor` from `orionis.console.core.contracts.reactor`.
`await Reactor.hasCommand(signature)` checks the registry directly.
`await Reactor.info()` returns a cached list sorted by signature, omitting
signatures enclosed in double underscores. Its entries have `signature`,
`timestamps`, `description`, `arguments`, `object`, and `method`. The command
class and argument parser are Python objects, so extract the fields you need
before transporting this metadata. Treat the cached list as read-only.
[Reactor implementation](../../core/reactor.py)

## Handle results and failures

- `Reactor.call()` returns the integer from the handler and maps other normal
  results to `0`. A nonzero code is reported as a failure result and retained.
- A handled dispatch or execution exception normally returns `1`. Reactor
  reports it through the active failure runtime and the console exception
  handler, with a logger fallback when the failure runtime cannot observe it.
  Exceptions outside the handled dispatch boundary can still propagate.
- Help for an individual command and argument parsing errors raise
  `SystemExit`, including for programmatic callers. Command help uses code
  `0`; invalid argparse input normally uses `2`. Cancellation can propagate.

Use the exit code to decide what happened and keep business results in
services when the caller needs structured values. Programmatic dispatch shares
the process and its side effects. Register fluent commands before the first
metadata lookup. If persisted command metadata is stale, use `optimize:clear`
and let the next application load rebuild it. [Built-in commands](built-in-commands.md) ·
[Declaring commands](commands-and-arguments.md) · [Failure handling](../../../failure/docs/en/README.md)

## Write output and request input

`BaseCommand` inherits `Console`, so commands can call `self.writeLine()`,
`self.success()`, or `self.table()` directly. Outside a command, import
`Console` from `orionis.console` or `orionis.console.output.console`.

```python
from orionis.console import Console

console = Console()
console.writeLine("Import summary")
console.table(["Status", "Rows"], [["created", 12], ["skipped", 3]])
console.success("Finished", timestamp=False)
```

`success`, `info`, `warning`, `fail`, and `error` print synchronous status
messages with keyword-only `timestamp=True`. Use the `textSuccess`, `textInfo`,
`textWarning`, `textError`, and `textMuted` families for inline ANSI styles
and their Bold variants. `textUnderline` underlines text. `write()` accepts
Python print-style `sep`, `end`, `file`, and `flush` options. Use `writeLine`,
`newLine` or `line` for layout. `clear` and `clearLine` control the terminal.

| Prompt | Behavior |
| --- | --- |
| `ask(question)` | Returns entered text. |
| `secret(question)` | Uses `getpass` to hide input on a compatible terminal. |
| `confirm(question, *, default=False)` | Empty input selects the default. `Y` and `YES` are accepted case-insensitively. |
| `choice(question, choices, default_index=0)` | Displays a numbered list, re-prompts invalid input and returns the chosen string. Empty choices or an invalid default index raise `ValueError`. |
| `anticipate(question, options, default=None)` | Reads a line, then returns the first prefix match or falls back to the supplied default or entered text. |

Prompts and writes block the calling thread even from `async handle()`.
Expose explicit arguments for non-interactive execution and keep secrets out
of printed values. `await console.sleep(seconds)` is a cooperative delay.
`exitSuccess(message=None)` and `exitError(message=None)` raise `SystemExit`
with codes `0` and `1`. Returning an integer from `handle()` keeps reporting
at the Reactor boundary.

## Display progress

```python
from orionis.console import ProgressBar

bar = ProgressBar(total=3, width=12)
bar.start()
for _ in range(3):
    bar.advance()
bar.finish()
```

`total` and `width` default to `100` and `50`. Use positive dimensions and
nonnegative increments. The drawing code divides by `total`.
`start()` resets progress, `advance(increment=1)` clamps at the upper bound,
and `finish()` draws completion and a newline. The bar captures stdout on
construction and redraws with carriage returns. Keep one bar per output stream
at a time. `console.progressBar` returns a fresh default instance on each access.
Tables and progress bars emit Unicode glyphs. When capturing these examples
through a pipe, use an output encoding such as UTF-8 that supports those glyphs.

## Use diagnostic output

`Console.exception(error)` displays diagnostics. `Console.dump(...)` and
`Dumper.dump(...)` display values. Import `Dumper` from `orionis.console`
for direct use or `Debug` from `orionis.support.facades` for the booted
debug service. `Console.dump` shows types by default; `Dumper.dump` and
`Dumper.dd` default to `show_types=False`. Options include `show_index`,
`expand_all`, `max_depth`, and source-location overrides.

Outside HTTP, `Dumper.dd()` dumps and exits with status `1`. With ordinary
output it raises `SystemExit`, and with `redirect_output=True` it uses
`os._exit(1)`, which skips normal cleanup. In a scoped HTTP request, it raises
an `HttpDump` interruption; the debug kernel can render that request as HTML.
With debug disabled, the HTTP kernel treats it as a runtime error.
`VarDumper.redirectOutput()` temporarily uses the interpreter's original streams
and restores the caller's streams after printing, including after a failed print.

The HTTP debug printer maintains request-local timing, reuses the worker on
repeated `start()` calls and drains admitted lines on `stop()` or propagates a
writer failure. Its bounded queue drops excess debug lines.
[HTTP request output](../../output/http_request.py) · [Logging](../../../logging/docs/en/README.md)

In an interactive terminal, the CLI shows a spinner and a moving bar on
stderr while the application starts. They indicate activity without estimating
completion. A narrow terminal shows just the spinner and label if they fit.
The CLI uses ASCII when necessary and respects `NO_COLOR`. It clears the
indicator before the first output or command execution. CI, redirected
streams and terminals with `TERM=dumb` skip the animation.

The MCP stdio CLI reserves stdout for protocol bytes and redirects ordinary
stdout diagnostics to stderr while it runs. Interactive startup feedback is
suppressed for this command and for non-terminal output. [MCP](../../../mcp/docs/en/README.md)

[English index](README.md) · [API reference](api-reference.md)
