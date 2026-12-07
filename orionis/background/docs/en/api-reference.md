# Background task API reference

Use `from orionis.background import BackgroundTask, BackgroundTasks`. These
are the package's two lazy exports. They resolve to the same classes as the
imports from `orionis.background.task` and `orionis.background.tasks`.
For response timing and examples, see the [execution guide](response-tasks.md).

## `BackgroundTask`

```text
class BackgroundTask(IBackgroundTask):
    def __init__[**P](self, func: Callable[P, object], *args: P.args, **kwargs: P.kwargs) -> None: ...
    async def __call__(self) -> None: ...
    async def run(self) -> None: ...
```

Pass the callable itself and any arguments to forward. Construction stores
them and classifies the callable, with execution and callback argument
validation deferred until the task is awaited. `func` can be passed
positionally or by name. To pass a callback keyword also named `func`, bind it
first with `functools.partial`.

Await `task()` or `task.run()`. `run()` dispatches to `self()` and both entry
points return `None`. Coroutine functions and objects with an async `__call__`
are awaited on the current event loop, including partials of those callables.
Other callables run in the loop's default executor with a copy of the caller's
`contextvars` context. If the synchronous callable returns an awaitable, the
task awaits that result on the caller's loop. The final result is discarded.
Every invocation executes the callable again.

## `BackgroundTasks`

```text
class BackgroundTasks(BackgroundTask):
    tasks: list[BackgroundTask]
    def __init__(self, tasks: Sequence[BackgroundTask] | None = None) -> None: ...
    def addTask[**P](self, func: Callable[P, object], *args: P.args, **kwargs: P.kwargs) -> None: ...
    async def __call__(self) -> None: ...
```

The optional constructor sequence is copied into the public `tasks` list.
`None` or an empty sequence produces an empty list. `addTask()` wraps the
callable and arguments in a `BackgroundTask`, appends it, and returns `None`.
Populate the collection before executing it or returning the response.

Call `await tasks()` or use the inherited `await tasks.run()`. The collection
awaits each item in insertion order and stops on the first exception or
cancellation. An empty collection returns `None` immediately. Running it again
starts from its first item, using its current contents. Nest collections
directly in the constructor sequence or pass a collection as the callable
to `addTask()`.

## `IBackgroundTask`

Import the abstract contract from `orionis.background.contracts.task`.

```text
class IBackgroundTask(ABC):
    @abstractmethod
    async def run(self) -> None: ...
```

Implement `run()` for consumers of this contract. To customize a task for
a response or collection, subclass `BackgroundTask` and override
`async __call__()`. Responses and collections invoke the task directly,
and the inherited `run()` uses the same override.

## Attaching a task to an HTTP response

Import `Response` from `orionis.http` or `orionis.http.responses`. The
response's background-related interface is shown here.

```text
class Response:
    def __init__(
        self: Self,
        content: Any | None = None,
        status_code: HTTPStatus | int = 200,
        headers: Mapping[str, str] | None = None,
        media_type: str | None = None,
        background: BackgroundTask | None = None,
    ) -> None: ...
    def withBackground(self: Self, background: BackgroundTask | None) -> Self: ...
    async def runBackground(self: Self) -> None: ...
```

A response has one `background` slot. The constructor and `withBackground()`
accept `BackgroundTask`, its subclasses, or `None`. Other values raise
`TypeError`, including an object whose only relevant base is `IBackgroundTask`.
`withBackground(task)` replaces the slot and returns the same response.
`withBackground(None)` clears it.

`runBackground()` awaits the attached task by calling `await background()`
when the slot is truthy. It returns `None` and retains the attachment, so
calling it again can repeat the work. The HTTP adapters call this method
after eligible delivery. Let them own that call in a route handler.

The `response` factory from `orionis.http` accepts `background=None` in
`make`, `html`, `json`, `text`, `redirect`, `stream`, `eventStream`, `file`,
`download`, `noContent` and `view`. For `response.view()` and `View.make()`,
`background` is keyword-only. `PendingView.withBackground(background)`
returns the pending view and queues the change for validation when it is
awaited. [HTTP responses](../../../http/docs/en/responses.md) ·
[Template rendering](../../../view/docs/en/rendering-templates.md)

## Execution failures

- An invalid callable or invalid callback arguments typically raise
  `TypeError` at execution. Exceptions from the callable or its awaited
  result propagate after the task attempts to report them.
- Standard task execution logs success through the application's `Log`
  facade. It identifies the callable by its `__qualname__` when available,
  or by its class name. Keep the logger available for manual runs. A
  success-log failure propagates after the side effect has completed. When
  a callback fails, an error in the fallback logger preserves the original
  callback exception.
- If cancellation arrives while awaiting the executor, the task waits for
  its synchronous worker to finish before propagating `asyncio.CancelledError`.
  It releases an abandoned awaitable when possible. Cancellation during
  async work follows the awaited callable or result.

[English index](README.md) · [Task implementation](../../task.py) ·
[Collection implementation](../../tasks.py) · [Contract](../../contracts/task.py) ·
[Response implementation](../../../http/responses.py)
