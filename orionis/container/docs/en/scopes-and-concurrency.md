# Scopes, isolation, and concurrency

## Scope lifetime and isolation

Call `beginScope()` to create a fresh `ScopeManager` and enter it with `async with`. The block installs the manager as the current scope in a `ContextVar`. A nested scope has its own entries and restores the outer scope on exit. A manager can be entered only once. The container keeps each `scoped()` binding registered, and each scope creates and caches its own instance as needed.

An `asyncio` child task normally inherits the current context when it is created. The inherited context points to the same scope manager and shares its entries with the parent. Put an `asyncio.TaskGroup` inside the scope to finish dependent tasks before it closes. For parallel units of work that need separate state, open a fresh scope inside each task. A child that outlives the owner can still see the inherited manager through `getCurrentScope()`, with `isActive` set to `False`. Trying to resolve a `scoped()` binding from that closed scope raises `RuntimeError`.

`Container()` returns the same instance for each call to a given container class. A separate subclass has its own bindings, aliases, and singleton cache. All container classes read the same current scope for an execution context. Scope entries are keyed by contract, so two containers resolving the same contract in one active scope can see the same entry. Open separate scopes when different containers need independent scoped values for that contract.

## Resolve within a scope

Register the binding during setup. In this example the parent and child share one service instance, and a nested scope and a later scope each create their own.

```python
import asyncio

from orionis.container.container import Container


class RequestState:
    pass


class ExampleContainer(Container):
    pass


async def main() -> None:
    container = ExampleContainer()
    container.scoped(None, RequestState)

    async with container.beginScope() as parent:
        first = await container.make(RequestState)
        async with asyncio.TaskGroup() as group:
            child = group.create_task(container.make(RequestState))
        assert child.result() is first

        async with container.beginScope() as nested:
            assert container.getCurrentScope() is nested
            assert await container.make(RequestState) is not first

        assert container.getCurrentScope() is parent
        assert await container.make(RequestState) is first

    assert container.getCurrentScope() is None
    async with container.beginScope():
        assert await container.make(RequestState) is not first


asyncio.run(main())
```

Calling `instance()` in an active scope stores an existing object there. It may shadow a global binding or cached singleton for that contract until the block exits. Any alias must be registered globally. See [bindings and invocation](bindings-and-invocation.md).

## Scope values and cleanup

- Use `scope[key]` to read the stored value directly and `scope.set(key, value)` to store it. `await scope.get(key)` returns `None` for a missing key, schedules a stored coroutine as a shared task, and awaits a stored `asyncio.Task`. On success it caches the result while the task still occupies the original entry. `await scope.resolve(key)` raises `KeyError` when the result is `None`. The container reads scope entries directly during injection and `make()`. Use `scope.get()` or `scope.resolve()` when the entry itself needs to be awaited.
- If a value is replaced or `clear()` removes it while `get()` is waiting, the waiter still receives the original result and the scope retains the intervening change. If that task completes successfully after scope exit, the waiter gets `RuntimeError`. Cancelling a waiter propagates a cancellation request to the shared task. A failed or cancelled task stays in its entry until it is replaced or cleared.
- Replacing a value, calling `clear()`, or exiting closes any discarded, unstarted native coroutine. Assigning the same object preserves it. The caller remains responsible for borrowed tasks, running coroutines, and resource cleanup. Scope exit discards references and restores the previous context. Close services with their own context managers or a `finally` block. Resolve scoped dependencies inside the unit of work and keep them out of long-lived singleton state.

## Concurrency and failures

- Container allocation and base registry initialization use a thread lock with a second check inside the lock. Repeated construction preserves existing registrations. Set up global bindings before concurrent work because registration mutates unlocked dictionaries. Reflection and invocation plans are cached.
- When resolution uses one event loop, the first construction of a singleton, a scoped instance, or a deferred provider is serialized for the relevant key. Scoped creation locks belong to the scope, and independent scopes can construct the same contract concurrently. Singleton and provider locks belong to the container and are replaced when resolution moves to another event loop. Keep active scopes within one event loop.
- If the construction of a singleton or scoped instance fails or is cancelled, its creation lock is released and another call can retry. If a deferred provider has registered successfully and its boot fails or is cancelled, later resolution retries boot using the same registration. See [providers and facades](providers-and-facades.md).
- Recursive constructor resolution of the same concrete class in one container raises `CircularDependencyException`. The resolution context tracks the container and the class so independent containers can build the same class. A child task created during resolution also inherits the current dependency chain. The cycle check runs before waiting for a creation lock re-entered through that chain.
- Resolving a scoped binding without a scope, writing into a closed scope, and entering a scope manager a second time raise `RuntimeError`. See the [API reference](api-reference.md) for registration and resolution errors.

## Framework integration

The framework opens scopes around admitted HTTP requests, WebSocket connections handled by the HTTP kernel, CLI command execution, queue job attempts, per-method realtime invocations, and MCP stdio request dispatch. For an async entry point you call directly, use `async with app.beginScope()` when it needs scoped services.

Source [HTTP kernel](../../../http/kernel.py), [console reactor](../../../console/core/reactor.py), [queue worker](../../../queues/worker.py), [realtime runtime](../../../realtime/runtime.py), [MCP stdio transport](../../../mcp/transport/stdio.py).

[Module index](README.md) · [Container](../../container.py) · [ScopeManager](../../context/manager.py) · [ScopedContext](../../context/scope.py)
