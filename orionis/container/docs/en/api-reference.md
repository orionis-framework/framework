# Container API reference

[Module index](README.md) · [Español](../es/api-reference.md)

## Imports

| Interface | Module |
| --- | --- |
| `Container` | [`orionis.container.container`](../../container.py) |
| `IContainer` | [`orionis.container.contracts.container`](../../contracts/container.py) |
| `ScopeManager` | [`orionis.container.context.manager`](../../context/manager.py) |
| `ServiceProvider`, `DeferrableProvider` | [`orionis.container.providers`](../../providers/__init__.py) |
| `IServiceProvider` | [`orionis.container.contracts.service_provider`](../../contracts/service_provider.py) |
| `IDeferrableProvider` | [`orionis.container.contracts.deferrable_provider`](../../contracts/deferrable_provider.py) |
| `Facade`, `ScopedFacade` | [`orionis.container.facades.facade`](../../facades/facade.py) |
| `IFacade` | [`orionis.container.contracts`](../../contracts/__init__.py) |
| `Lifetime`, `Binding` | [`orionis.container.enums`](../../enums/__init__.py), [`orionis.container.entities`](../../entities/__init__.py) |
| `CircularDependencyException` | [`orionis.container.exceptions`](../../exceptions/__init__.py) |

Import `Container` from its defining submodule. The `facades` namespace also exports `Facade`. Import `ScopedFacade` from `facades.facade`.

## Container

`Container()` implements `IContainer` and returns one instance per concrete container class. Use `Application` as the container for Orionis application services.

### Register and check services

```text
instance(abstract: type[Any] | None, instance: object, *, alias: str | None = None, override: bool = False) -> bool
transient(abstract: type[Any] | None, concrete: type[Any], *, alias: str | None = None, override: bool = False) -> bool
singleton(abstract: type[Any] | None, concrete: type[Any], *, alias: str | None = None, override: bool = False) -> bool
scoped(abstract: type[Any] | None, concrete: type[Any], *, alias: str | None = None, override: bool = False) -> bool
bound(key: type[Any] | str) -> bool
```

All four registration methods return `True` on success. Pass `None` as `abstract` to infer the contract from the registered object or class. `alias` registers an optional global string key, and `override=True` permits replacing a conflicting registration. `instance()` publishes into the current scope when one is present, otherwise into the container's singleton cache. The three class registration methods install bindings in the container's registry.

`bound()` checks the current scope and installed registrations. A deferred declaration alone does not count as a binding. A scoped binding may be registered even when the caller cannot resolve it without entering a scope.

### Resolve and invoke

```text
async make[T](key: type[T], *args: object, **kwargs: object) -> T
async make(key: str, *args: object, **kwargs: object) -> Any
async build[T](type_: type[T], *args: object, **kwargs: object) -> T
async invoke(fn: Callable[..., Any], *args: object, **kwargs: object) -> Any
async call(instance: object, method_name: str, *args: object, **kwargs: object) -> Any
```

| Method | Result |
| --- | --- |
| `make` | Resolves a type or alias through registered bindings or a deferred provider. It can also construct an unbound class. |
| `build` | Constructs the supplied class with dependency injection, independently of any registered implementation or cached instance for that class. |
| `invoke` | Injects missing arguments into a supported function or method, awaits an async callable, and returns its result. |
| `call` | Looks up a named method on the supplied object and invokes it with the same injection rules. |

Explicit arguments are forwarded to construction or invocation. When `make()` finds an already created instance, it reuses that instance. See [Bindings and invocation](bindings-and-invocation.md) for annotation, alias, and rebinding behavior.

## ScopeManager

```text
Container.beginScope() -> ScopeManager
Container.getCurrentScope() -> ScopeManager | None

ScopeManager.isActive: bool
ScopeManager.set(key: object, value: Any) -> None
async ScopeManager.get(key: object) -> Any | None
async ScopeManager.resolve(key: object) -> Any
ScopeManager.clear() -> None
```

Use `async with container.beginScope() as scope:` to enter a fresh manager. `getCurrentScope()` returns the manager stored in the current context, which a child task may retain after closure. Use the boolean property `scope.isActive` to check whether it is open.

The manager also supports `key in scope`, `scope[key]`, and `scope[key] = value`. Bracket access returns the raw entry or `None`. `get()` awaits a stored task or starts a stored coroutine. `resolve()` raises `KeyError` if `get()` returns `None`. See [Scopes and concurrency](scopes-and-concurrency.md) for cleanup and concurrency semantics.

## Provider and facade hooks

```text
ServiceProvider(app: IApplication)
ServiceProvider.register() -> None
async ServiceProvider.boot() -> None
DeferrableProvider.provides() -> list[type | str]
```

`register()` is synchronous and `boot()` is asynchronous. A deferred provider also inherits from `DeferrableProvider` and implements its `@classmethod provides()` to declare the class and alias keys it owns. `Application` controls discovery and activation.

```text
Facade.getFacadeAccessor() -> str | type
async Facade.resolve(*args: object, **kwargs: object) -> object
async Facade.pin() -> None
Facade.unpin() -> None

ScopedFacade.scopedInstance() -> object
async ScopedFacade.resolve(*_args: object, **_kwargs: object) -> object
async ScopedFacade.pin() -> None
ScopedFacade.unpin() -> None
```

Facade hooks are class methods. Implement `getFacadeAccessor()` in each concrete facade. `Facade.pin()` retains the resolved instance for forwarded member access until `unpin()`; `Facade.resolve()` still calls the application container. `ScopedFacade` reads an already populated active scope. Its `pin()` validates current availability and its `unpin()` has no effect. See [Providers and facades](providers-and-facades.md) for dispatch modes and lifecycle.

## Errors and implementation types

| Exception | Common trigger |
| --- | --- |
| `TypeError` | Invalid registration type, incorrect invocation target or arguments, or an injectable dependency that cannot be resolved in the call. |
| `ValueError` | Invalid or duplicate alias, conflicting registration without override, or unresolved alias in `make()`. |
| `AttributeError` | `call()` cannot find the requested method. |
| `RuntimeError` | Scoped resolution without an active scope, reuse of a closed scope, or facade resolution that requires application or scope setup. |
| `KeyError` | `scope.resolve()` finds no usable value. |
| `CircularDependencyException` | Dependency resolution encounters a cycle. |
| `NotImplementedError` | A facade inherits the base accessor without defining its key. |

Errors raised by constructors, callables, and provider hooks propagate to callers. `Lifetime` contains `TRANSIENT`, `SINGLETON`, and `SCOPED`. `Binding` describes the registry entry. Use the registration methods to install services. Invocation plans, the scope context variable, creation locks, and deferred-provider caches support the implementation.
