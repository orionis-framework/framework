# `orionis.console` documentation

| Guide | Use it to |
| --- | --- |
| [Commands and arguments](commands-and-arguments.md) | Discover or register handlers, supply typed arguments, and choose exit codes. |
| [Output and programmatic execution](output-and-programmatic-execution.md) | Use terminal helpers or dispatch a registered command in the current process. |
| [Task scheduling](task-scheduling.md) | Choose triggers and a store, register listeners, and operate the scheduler. |
| [Built-in commands](built-in-commands.md) | Find generators, data operations, maintenance commands, and workers. |
| [Debug HTTP requests](debugging.md) | Use `serve --debugger` to set Python breakpoints in VS Code, PyCharm, Neovim, or Zed. |
| [API reference](api-reference.md) | Check public entry points, type signatures, defaults, and failure behavior. |

Use Python 3.14 or later with the project's Rich 15 and APScheduler 3
dependencies. Run `uv run orionis list` from the application root to load
that project's `bootstrap.app` and inspect its commands. The CLI reports
a missing local bootstrap if Python resolves it to a different project.
Applications that ship a `reactor` file can continue using their local launcher.
Run [`uv run orionis reactor`](built-in-commands.md#reactor) to search the
catalog and review arguments before running a command.

Use the scheduler to dispatch commands at specific times. For serialized
jobs with reservations and retries, see [Queues](../../../queues/docs/en/README.md).

[Main index](../README.md) · [Español](../es/README.md) · [Agent index (`llms.txt`)](../llms.txt)
