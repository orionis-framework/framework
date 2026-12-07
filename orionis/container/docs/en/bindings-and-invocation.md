# Registering and invoking services

## Resolve a service graph

Use `make` to resolve a registered contract or alias. An unbound class key falls back to construction if a [deferred provider](providers-and-facades.md) does not register it. Use `build` when you want a fresh instance of the class you pass. Dependencies of that class still use the active registrations.

```python
import asyncio
from abc import ABC, abstractmethod

from orionis.container.container import Container


class Greeter(ABC):
    @abstractmethod
    def greet(self, name: str) -> str:
        raise NotImplementedError


class EnglishGreeter(Greeter):
    def greet(self, name: str) -> str:
        return f"Hello, {name}!"


class WelcomeService:
    def __init__(self, greeter: Greeter) -> None:
        self.greeter = greeter


class GreetingContainer(Container):
    pass


async def main() -> None:
    container = GreetingContainer()
    container.singleton(Greeter, EnglishGreeter, alias="greeter")

    service = await container.make(WelcomeService)
    assert service.greeter is await container.make("greeter")
    assert service is not await container.build(WelcomeService)
    print(service.greeter.greet("Orionis"))  # Hello, Orionis!


asyncio.run(main())
```

`build(EnglishGreeter)` constructs a fresh `EnglishGreeter` even if `make(Greeter)` has already cached one. `build(Greeter)` requires `Greeter` itself to be constructible and fails for this abstract contract. `build` can activate or wait for a deferred provider before constructing the requested class.

## Choose a lifetime and register a binding

| Registration | Where resolution gets the object |
| --- | --- |
| `transient` | Creates a fresh object on every resolution. |
| `singleton` | Builds on first resolution and reuses the cached object for that container. |
| `scoped` | Builds on first resolution in the active scope and reuses the object until scope exit. Requires an active scope. |
| `instance` | Returns the supplied object. Stores it in the active scope when one exists or as a cached singleton when called outside a scope. |

`transient`, `singleton`, and `scoped` register bindings globally, even when called inside a scope. With `abstract=None`, the concrete class becomes the contract. With an explicit contract, the registration checks `issubclass(concrete, abstract)`. `instance` accepts an initialized object, infers `type(instance)` when `abstract=None`, and uses `isinstance(instance, abstract)` for an explicit contract. Successful registrations return `True`. See the [API reference](api-reference.md) for signatures and the [scope guide](scopes-and-concurrency.md) for scope ownership and concurrency.

### Aliases, overrides, and existing instances

- Aliases are optional strings. Registration strips surrounding whitespace and rejects empty aliases. Lookups use the registered spelling. Only global registrations accept aliases, including `instance` when called outside a scope.
- Duplicate global contracts or aliases and duplicate entries within the active scope raise `ValueError` unless `override=True`. An instance can shadow a global registration in the active scope without `override=True` when the scope has no entry for that contract. The override is visible by contract, by any global alias for the contract, and during injection. Scope exit restores global resolution.
- Re-registering a class binding clears that contract's cached singleton. Existing aliases for the contract continue to resolve it, even when the new registration omits `alias`. Reusing an alias with `override=True` can point that alias to a different contract. An object already cached in the active scope stays available there until replaced or the scope exits.
- `bound` checks installed bindings and active-scope entries. `bound` can be true for a scoped binding outside its scope and false for an unbound class or a deferred provider's contract before registration.

```python
import asyncio

from orionis.container.container import Container


class ReportStore:
    pass


class LifetimeContainer(Container):
    pass


async def main() -> None:
    container = LifetimeContainer()
    container.transient(None, ReportStore, alias=" report-store ")
    assert await container.make("report-store") is not await container.make(ReportStore)

    container.singleton(None, ReportStore, override=True)
    shared = await container.make(ReportStore)
    assert await container.make("report-store") is shared

    async with container.beginScope():
        local = ReportStore()
        container.instance(ReportStore, local)
        assert await container.make("report-store") is local

    assert await container.make("report-store") is shared


asyncio.run(main())
```

`make` forwards caller arguments when it constructs an object. If it reuses an already cached or supplied instance, it returns that instance as-is. Pass an explicit argument to the consumer, or use `build` when you need a fresh object with different constructor arguments.

## Invoke a function or method with injection

`invoke` takes a Python function, lambda, or method. `call` retrieves a named callable on an existing object and uses the same dependency resolution. Both await targets recognized as coroutine functions. A synchronous target returns its result as-is. If that result is an awaitable, await it separately. Built-in functions, `functools.partial` objects, and ordinary callable instances are rejected by callable reflection. Pass their Python wrapper function or bound method to use injection.

Constructors still run through ordinary Python class construction after dependencies resolve. For asynchronous setup, await an explicit setup method or factory and register the initialized object with `instance`. In an application, a [provider's `boot`](providers-and-facades.md) can coordinate asynchronous initialization after registration.

### How missing parameters are filled

1. Explicit positional and keyword values take precedence, including explicit `None`. The container resolves only omitted parameters. It forwards remaining values to `*args` and `**kwargs` when the target accepts them. A keyword matching a positional-only parameter can be captured by `**kwargs`. Otherwise, Python rejects that keyword.
2. Reflection uses a runtime class annotation for a required parameter. When a default exists, the type of the default is the lookup key. A registered instance matching that type can supply a value before the declared default. For `service: Service | None = None`, the default gives `NoneType` as the lookup key.
3. An omitted parameter with no default and a direct `msgspec.Struct` subclass annotation, including an Orionis schema, is validated from the body returned by `Request.data()`. The HTTP kernel stores the current `Request` in its scope for the container to resolve. Passing a schema value explicitly skips request resolution and validation at this step. See [schema validation](../../../schemas/docs/en/README.md) and the [HTTP request lifecycle](../../../http/docs/en/request-lifecycle.md).
4. For other omitted parameters, the container uses a matching scoped or global registration when available. This includes instances of built-in types such as `int`. With no match, it uses a declared default or attempts to construct an annotated concrete user-defined class. Supply required built-in or unannotated values explicitly, or declare defaults when appropriate.

An omitted parameter can trigger a deferred provider whose declared service matches the parameter's lookup type. Supplying the parameter explicitly skips resolving it through the provider.

Keep dependency names available at runtime, including when using forward references or `from __future__ import annotations`. An unresolved reference raises `TypeError` when the container needs that argument. An alias string is a `make` key. In a type hint, a string is a Python forward reference. Use a plain class annotation for automatic injection. Union, generic, and `Annotated` hints have no mechanism for selecting an implementation or alias through their typing metadata. For a particular alias, resolve it with `await container.make(alias)` and pass the object explicitly.

### Inspect and invoke a handler

Use `ReflectDependencies(fn).callableSignature()` to inspect dependency metadata. `ReflectionCallable(fn).getSignature()` provides the Python `inspect.Signature`. The container caches reflection plans and resolves dependencies against current registrations and scope contents at each invocation. See the [introspection reference](../../../introspection/docs/en/dependencies-and-discovery.md).

```python
import asyncio

from orionis.container.container import Container
from orionis.introspection.dependencies.reflection import ReflectDependencies


class Formatter:
    def format(self, value: int) -> str:
        return f"value={value}"


def render(value: int, *, formatter: Formatter) -> str:
    return formatter.format(value)


class ReportController:
    async def show(self, formatter: Formatter, value: int = 7) -> str:
        return formatter.format(value)


class InvocationContainer(Container):
    pass


async def main() -> None:
    container = InvocationContainer()
    container.singleton(None, Formatter)
    signature = ReflectDependencies(render).callableSignature()
    assert signature.ordered["formatter"].is_keyword_only

    assert await container.invoke(render, 5) == "value=5"
    assert await container.call(ReportController(), "show") == "value=7"
    assert await container.call(ReportController(), "show", value=9) == "value=9"


asyncio.run(main())
```

## Diagnose failures

| Exception | Typical cause |
| --- | --- |
| `ValueError` | Duplicate registration without `override=True`, empty alias, alias passed to scoped `instance`, or unknown alias after deferred lookup. |
| `TypeError` | Incompatible registration types, unsupported construction or invocation target, or a required argument the container cannot supply. |
| `RuntimeError` | Resolving a scoped binding without an active scope. |
| `AttributeError` | `call` cannot find the named method. A non-callable attribute raises `TypeError`. |
| `CircularDependencyException` | Constructor resolution re-enters a class already being constructed by the same container in the current resolution chain. |

Exceptions raised by a target, deferred provider, request parser, or schema validator can propagate to the caller.

```python
import asyncio

from orionis.container.container import Container
from orionis.container.exceptions import CircularDependencyException


class First:
    def __init__(self, second: "Second") -> None:
        self.second = second


class Second:
    def __init__(self, first: First) -> None:
        self.first = first


class CycleContainer(Container):
    pass


async def main() -> None:
    try:
        await CycleContainer().build(First)
    except CircularDependencyException:
        print("cycle detected")
    else:
        raise AssertionError("Expected a circular dependency error")


asyncio.run(main())
```

Source references · [container](../../container.py) · [binding metadata](../../entities/binding.py) · [invocation plans](../../entities/invocation.py) · [resolution tests](../../../../tests/container/test_resolution_regressions.py) · [explicit argument tests](../../../../tests/container/test_explicit_injection.py).

[Return to the module index](README.md).
