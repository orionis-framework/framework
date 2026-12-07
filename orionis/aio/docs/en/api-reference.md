# Loop API reference

Import the class with `from orionis.aio import Loop` and call its methods
directly on the class. `Loop` is the package's only declared export.
`from orionis.aio.loop import Loop` resolves to the same class.

## Synchronous entry points

### `Loop.run`

```text
def run[T](coro: Coroutine[Any, Any, T]) -> T: ...
```

Run a native coroutine object in a new event loop on the calling thread and
return its result. Pass `main()`, the object produced by calling an `async def`.
The new loop has managed cleanup even when an idle loop is already registered.
The previous registration is restored if its loop is still open.

- `TypeError` with the message `A coroutine object is required` for a coroutine
  function, a task, a future, a generator-based coroutine or another value that
  fails the native coroutine check. This validation runs first.
- `RuntimeError` for a valid coroutine when the calling thread already has a
  running loop. The rejected coroutine is still yours to await or close.
- Exceptions from the coroutine, including `asyncio.CancelledError`, and
  `KeyboardInterrupt` propagate to the caller. The loop's cleanup can also
  raise if the loop was closed prematurely or remains running.

### `Loop.runSync`

```text
def runSync[T](coro: Coroutine[Any, Any, T]) -> T: ...
```

Delegate to `Loop.run(coro)` with the same validation, return value, loop
ownership and exception behavior. Execution stays on the calling thread and
uses its context. Use `await` directly when a loop is already running in that
thread.

## Loop access and ownership

### `Loop.getEventLoop`

```text
def getEventLoop() -> asyncio.AbstractEventLoop: ...
```

Return the loop running in this thread, otherwise its open asyncio
registration. If neither exists, create and register a loop on this thread.
You own any loop this call creates and are responsible for its shutdown and
closure. Treat an existing loop as borrowed.

### `Loop.eventLoopContext`

```text
def eventLoopContext() -> Generator[asyncio.AbstractEventLoop]: ...
```

The source annotates a generator wrapped by `contextmanager`. The caller gets
a synchronous context manager for use with `with`, which yields an
`asyncio.AbstractEventLoop`. An existing open loop is borrowed. Otherwise the
context creates, registers and owns a loop. Ownership determines whether the
context runs cleanup on exit. The owned case raises `RuntimeError` if the loop
was closed before cleanup or is still running at exit.

### `Loop.isLoopRunning`

```text
def isLoopRunning() -> bool: ...
```

Return `True` if an event loop is running in the current thread. An idle
registered loop or a loop running in another thread yields `False`.

## Dispatch and scheduling

### `Loop.execute`

```text
@overload
async def execute[R, **P](
    func: Callable[P, Awaitable[R]],
    /,
    *args: P.args,
    **kwargs: P.kwargs,
) -> R: ...

@overload
async def execute[R, **P](
    func: Callable[P, R],
    /,
    *args: P.args,
    **kwargs: P.kwargs,
) -> R: ...
```

The implementation accepts `func: Callable[..., Any]`, `*args: Any` and
`**kwargs: Any`, and annotates its result as `Any`. `func` is positional-only.
All additional positional and keyword arguments are passed to the callable.
Await `Loop.execute(...)` on a running loop.

- If `inspect.iscoroutinefunction(func)` is true, call and await `func` on the
  current loop. Its return value becomes the result.
- Otherwise, call `func` in the current loop's default executor in a copy of
  the caller's context. Await its result on the current loop if
  `inspect.isawaitable(result)` is true. Return other values as-is.
- Each path resolves one level of awaitable. For example, if an `async def`
  returns another coroutine object, the caller receives that coroutine.
- A non-callable raises `TypeError` with the message
  `The provided object is not callable`. Argument binding errors and
  exceptions from the callable or from awaiting its result propagate to the
  awaiting caller. Submitting synchronous work after the default executor has
  shut down can raise `RuntimeError`. See the [execution guide](async-execution.md#cancellation-and-late-results)
  for errors that occur after cancellation.

### `Loop.createTask`

```text
def createTask[T](
    coro: Coroutine[Any, Any, T],
    *,
    name: str | None = None,
) -> asyncio.Task[T]: ...
```

Schedule a coroutine on the running loop and return the task immediately.
`name` is keyword-only and defaults to `None`. The call is synchronous. Keep
the task and await it for the result, exception or cancellation.

Scheduling requires a running loop in the calling thread and raises
`RuntimeError` without one. The default `asyncio.create_task` path raises
`TypeError` for an invalid coroutine argument. If scheduling rejects a
coroutine you created, you still own it. An active Orionis failure runtime
in the current operation supervises the task. During runtime shutdown, a
new supervised task may be cancelled before the coroutine starts.
The public contract accepts coroutine objects across both paths.

[English index](README.md) · [Execution guide](async-execution.md)
