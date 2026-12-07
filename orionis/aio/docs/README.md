# Orionis asynchronous execution

`orionis.aio` connects synchronous and asynchronous Python code. Its public
class `Loop` runs coroutine entry points, schedules tasks on the current event
loop, and dispatches synchronous callables without blocking the loop thread.
Import `Loop` from `orionis.aio` in a Python 3.14 or newer environment. The
module works without booting an Orionis application.

`Loop` uses `asyncio` for per-thread loop registration, task execution and
executor work. It manages cleanup for loops it owns and borrows existing loops
when requested. An active Orionis failure runtime can supervise scheduled tasks
and observe failures from abandoned executor work.

| Topic | English | Español |
| --- | --- | --- |
| Choose an operation and work through examples | [Execution guide](en/async-execution.md) | [Guía de ejecución](es/async-execution.md) |
| Look up signatures, defaults, return types and exceptions | [API reference](en/api-reference.md) | [Referencia de API](es/api-reference.md) |

[English index](en/README.md) · [Índice en español](README.es.md) · [Agent index (`llms.txt`)](llms.txt)
