# Orionis console

`orionis.console` provides application commands, argument parsing, terminal
output, and task scheduling with APScheduler 3. The console kernel passes
CLI arguments to Reactor. Reactor loads the command registry and runs each
handler in a container scope with dependency injection. The scheduler
dispatches registered commands through the same service.

Start from the application root with `orionis list` or, in a checkout with a
local launcher, `python -B reactor list`. The active application determines
which commands are available.

| Topic | English | Español |
| --- | --- | --- |
| Define commands and parse arguments | [Commands and arguments](en/commands-and-arguments.md) | [Comandos y argumentos](es/commands-and-arguments.md) |
| Call commands from code and use terminal helpers | [Output and execution](en/output-and-programmatic-execution.md) | [Salida y ejecución](es/output-and-programmatic-execution.md) |
| Configure schedules, triggers, and listeners | [Task scheduling](en/task-scheduling.md) | [Programación de tareas](es/task-scheduling.md) |
| Look up framework commands and their effects | [Built-in commands](en/built-in-commands.md) | [Comandos incluidos](es/built-in-commands.md) |
| Look up public imports, signatures, and extensions | [API reference](en/api-reference.md) | [Referencia de API](es/api-reference.md) |

[English index](en/README.md) · [Índice en español](README.es.md) · [Agent index (`llms.txt`)](llms.txt)
