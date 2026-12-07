# Service container

The container associates a contract class or alias with an implementation. It uses runtime type annotations to resolve dependencies and can create a fresh service, reuse one per container, or reuse one within the active scope.

## Where to start

| Goal | Guide |
| --- | --- |
| Register a class or instance, resolve a service, or inject arguments into a callable | [Bindings and invocation](bindings-and-invocation.md) |
| Register eager or deferred services with `Application` or expose a service through a facade | [Providers and facades](providers-and-facades.md) |
| Isolate request or command state, understand child tasks, or manage scope-owned values | [Scopes and concurrency](scopes-and-concurrency.md) |
| Look up an import, method signature, default, or exception | [API reference](api-reference.md) |

## Components

- `Container` implements `IContainer`. Standalone examples use distinct subclasses because the constructor returns one container per concrete container class.
- `ScopeManager` holds instances for an asynchronous context. The HTTP and console kernels open scopes at their respective entry points.
- `Application` extends `Container` and owns the provider lifecycle. Facades resolve through the application or read from the active scope, depending on the facade class.

Orionis requires Python 3.14 or later. Import dependency types at runtime when you want the container to inject them. Resolve scoped bindings inside `async with container.beginScope():`.

The container itself has no environment settings. Configure provider discovery and startup in `Application`.

For application startup and schema integration, see [foundation](../../../foundation/docs/en/README.md) and [schemas](../../../schemas/docs/en/README.md).

[Module index](../README.md) · [Español](../es/README.md) · [llms.txt](../llms.txt)
