# Connecting synchronous and asynchronous code

`Loop` coordinates asyncio loop ownership, task scheduling and callable
dispatch. The examples run as standalone Python scripts with Orionis installed
on Python 3.14 or later. They require no application bootstrap, provider or
external service.

## Architecture

The package initializer resolves and caches the public `Loop` class on first
access. Importing the package does not start a loop, executor or application.
The class uses asyncio for the calling thread's running loop and registration,
`asyncio.Runner` for owned loop cleanup, and the active loop's default executor
for synchronous callable dispatch. Internal concurrency helpers coordinate
worker completion and disposal of abandoned results. [Package initializer](../../__init__.py) · [Loop implementation](../../loop.py)

| Where your code runs | Operation |
| --- | --- |
| Script or CLI with no running loop in this thread | `Loop.run(main())` |
| Async code calling a known coroutine function | `await main()` |
| Async code calling a blocking or dynamically selected callable | `await Loop.execute(callback, ...)` |
| Async code scheduling a coroutine for concurrent progress | `task = Loop.createTask(work())`, then `await task` |
| Integration that needs an event loop object for a block | `with Loop.eventLoopContext() as loop:` |
| Synchronous adapter with no running loop in this thread | `Loop.runSync(work())` |

## Run a script and dispatch callables

```python
from collections.abc import Coroutine
from time import sleep
from typing import Any

from orionis.aio import Loop


def blocking_label(*, value: int) -> str:
    sleep(0.01)
    return f"job-{value}"


async def format_label(label: str) -> str:
    return label.upper()


def defer_formatting(label: str) -> Coroutine[Any, Any, str]:
    return format_label(label)


async def main() -> tuple[str, str]:
    label = await Loop.execute(blocking_label, value=7)
    direct = await Loop.execute(format_label, label)
    deferred = await Loop.execute(defer_formatting, label)
    return direct, deferred


print(Loop.run(main()))  # ('JOB-7', 'JOB-7')
```

Pass the callable itself to `execute`. Functions recognized by
`inspect.iscoroutinefunction` run on the caller's loop. Other callables go
to its default executor. For example, a callable instance with an async
`__call__` typically enters through the executor and returns a coroutine
that `Loop` awaits on the caller's loop. Generator-based coroutines also
work as awaitable worker results. An ordinary generator is returned as-is,
so consuming it later runs its body wherever it is iterated.

The worker starts with a copy of the caller's `contextvars` bindings. A
worker setting a `ContextVar` does not rebind it in the caller. Mutable
objects held by those bindings can still be shared. When returning a pending
`asyncio.Future` from a worker, it must belong to the caller's loop for
the caller to await it. Keep loop-bound state on its owning loop. Use
`execute` for blocking synchronous work and keep asynchronous callables
cooperative so they yield control to the event loop.

## Schedule and observe work

```python
from contextvars import ContextVar

from orionis.aio import Loop


request_id = ContextVar("request_id", default="missing")


async def read_request() -> str:
    return request_id.get()


async def main() -> tuple[str, str]:
    token = request_id.set("req-42")
    try:
        task = Loop.createTask(read_request(), name="read-request")
        request_id.set("next-request")
        return task.get_name(), await task
    finally:
        request_id.reset(token)


print(Loop.run(main()))  # ('read-request', 'req-42')
```

Task creation captures the current context and schedules the coroutine.
Keep the task and await it to observe its result or error. If you cancel
it explicitly, await it to give cancellation and cleanup a chance to
complete. With an active failure runtime in the current Orionis operation,
the runtime wraps the coroutine as supervised background work, observes its
failures and can cancel it during application shutdown. Otherwise `Loop`
uses `asyncio.create_task`. Tasks live in memory for the current process.
Use the [background task guide](../../../background/docs/en/README.md) for
response-specific hooks and the [queue guide](../../../queues/docs/en/README.md)
for persistent work.

## Own or borrow a loop

`Loop.getEventLoop()` checks the running loop, then the open asyncio
registration in the current thread. With neither, it creates and registers
a loop and makes the caller responsible for its lifecycle. If that call has
already registered a loop, `eventLoopContext()` borrows it. Close a loop only
when you own it, after finishing its work. For automatic ownership, enter the
context directly in a synchronous thread with no open loop registered.

```python
from asyncio import AbstractEventLoop

from orionis.aio import Loop


async def calculate(expected_loop: AbstractEventLoop) -> int:
    assert Loop.isLoopRunning()
    assert Loop.getEventLoop() is expected_loop
    return 42


with Loop.eventLoopContext() as outer:
    assert not Loop.isLoopRunning()
    with Loop.eventLoopContext() as inner:
        assert inner is outer
        result = inner.run_until_complete(calculate(inner))
    assert not outer.is_closed()

print(result, outer.is_closed())  # 42 True
```

The outer context creates and owns the loop in a fresh process. The inner
context borrows it and leaves its tasks and resources untouched. A context
inside async code also borrows the running loop. In that case, await work
directly. Drive a loop with `run_until_complete` only from synchronous code
when the loop is idle and the current thread has no running event loop.

`Loop.run` and `Loop.runSync` always create a fresh owned loop. On exit
from an owned scope, `asyncio.Runner` cancels and drains pending tasks,
finalizes async generators, shuts down the default executor and closes the
loop. The previous open registration is restored, or the registration is
cleared if it is absent or closed. Cleanup also runs when the body raises.
Leave the managed loop open and stopped on exit so the runner can do that
work. Loop lookup follows changes made through asyncio's registration API.

## Call an async operation from a synchronous adapter

```python
from orionis.aio import Loop


async def lookup(code: str) -> str:
    return code.upper()


def lookup_sync(code: str) -> str:
    return Loop.runSync(lookup(code))


print(lookup_sync("orionis"))  # ORIONIS
```

`runSync` uses the same loop and cleanup policy as `run`, on the calling
thread. Independent callers in different threads can run concurrently.
From async code, use `await lookup(...)`. If you attempt a synchronous
entry point under a running loop, it rejects the call and leaves the
coroutine yours to await or close.

## Cancellation and late results

With an async callable, cancellation propagates through the ordinary await.
For a synchronous callable, cancellation of the awaiting task can prevent
queued work if cancellation reaches the startup check first. Once the
callable starts, it can finish and perform side effects after the awaiting
task receives `asyncio.CancelledError`. For example, an SMTP send or file
write may still complete. If the worker result is already being awaited,
cancellation follows that awaitable's ordinary asyncio behavior.

When cancellation interrupts the executor wait, `Loop` observes the
worker's eventual outcome. It closes abandoned coroutine results. For
other awaitables, closing requires a synchronous `close()`. It requests
cancellation of an abandoned future or task on its owner loop while that
loop remains open. If the future fails before cancellation takes effect,
the original failure is observed. Late worker exceptions and cleanup
failures go to the active Orionis failure runtime in the caller's operation,
or to the originating loop's exception handler when no runtime is active.
Keep the loop alive until any worker completion and resource cleanup your
application depends on has finished.

## Platform defaults and framework integration

For newly created loops, the class resolves and caches its factory. On
non-Windows systems it tries `uvloop.new_event_loop` and falls back to
`asyncio.new_event_loop` on `ImportError`. The framework declares `uvloop`
as a non-Windows dependency. On Windows, it uses `asyncio.ProactorEventLoop`
if available, otherwise `asyncio.new_event_loop`. Detection of `uvloop` is
guarded by a lock. Factory caching is class-level, while loop registration
is per thread. Orionis provides no AIO configuration keys, environment
variables, separate installation extra or public factory override. Worker
capacity and shutdown follow the default executor of the actual loop.

The [Orionis CLI](../../../console/cli.py) uses `Loop.run` to dispatch asynchronous commands. Mail composition and single-message SMTP and file transports use
`Loop.execute` to dispatch synchronous work. Task supervision and observation
of abandoned errors integrate with the [failure runtime](../../../failure/docs/en/README.md).
Source evidence includes the [package export tests](../../../../tests/aio/test_package.py),
[loop and dispatch tests](../../../../tests/aio/test_loop.py) and
[worker cancellation tests](../../../../tests/aio/test_cancellation.py).

[English index](README.md) · [API reference](api-reference.md)
