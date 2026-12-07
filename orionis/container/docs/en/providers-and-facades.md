# Service providers and facades

A service provider declares bindings and initializes services for `Application`.
A facade exposes a service through a class. Use injection when a dependency
belongs in the consumer's signature. Use a facade when the consuming API
needs class-level access. See the [API reference](api-reference.md) for imports
and signatures.

## Register and start providers

Import `ServiceProvider` from `orionis.container.providers`. Its constructor
stores the application in `self.app`. Override synchronous `register()` to
declare bindings. Override `async def boot()` to initialize a service or resolve
another service with `await self.app.make(...)`. The base hooks are no-ops.
Keep the inherited constructor and call the container explicitly for any
dependencies your hooks need. Application invokes the hooks without arguments.

Pass provider classes to `app.withProviders(...)` before `app.create()` or
`await app.boot()`. Declare them at module level so Application can load them
by module and class name. Application also discovers concrete `ServiceProvider`
subclasses defined in modules under the configured `app_providers` path, which
defaults to `app/providers`. Discovery skips classes imported from other modules.

`app.create()` applies configuration, registers eager providers and queues their
asynchronous startup hooks for the runtime. `app.isBooted` becomes true after
creation and `app.areProvidersBooted` becomes true after the eager hooks finish.
HTTP and CLI startup run the pending hooks. Use `await app.boot()` for headless
code that needs initialized providers. Concurrent startup shares the same eager
hooks. A failed or cancelled hook remains pending for a retry. Keep `boot()` safe
to retry and let the runtime drive startup. Calling `await self.app.boot()` from
a provider's startup hook can wait on startup that already depends on that
hook. [Application documentation](../../../foundation/docs/en/README.md)

## Defer a provider until first resolution

Inherit from both `ServiceProvider` and `DeferrableProvider` and implement
`provides()` as a class method. Application calls it while building the provider
registry. List every contract and alias that should activate the provider on
first resolution, and bind them during `register()`. An alias left out of
`provides()` is usable once `register()` creates it. Calling `bound()` checks
current registrations. Resolving a published key with `make()` can trigger the
provider.

The first resolution imports the provider's module if necessary, registers its
bindings, then runs its `boot()` hook. The first request for any key triggers the
whole provider. Concurrent resolutions of its published services share the same
startup, and the provider's own hook can resolve its already registered services
without restarting the provider. If `boot()` fails or is cancelled after
registration succeeds, a later resolution can retry `boot()` with that same
provider instance. Keep startup dependencies acyclic and assign each contract
and alias to one provider. A later declaration of the same deferred key replaces
the earlier lookup entry. A pre-existing binding can satisfy a request before
the deferred provider runs. See [bindings](bindings-and-invocation.md) for the
rules for replacing explicit bindings.

## Access a service through a facade

Subclass `Facade` from `orionis.container.facades` and implement
`getFacadeAccessor()` as a class method returning a contract class or alias.
`await MyFacade.resolve()` asks the created application to resolve that key
each time, including when the facade is pinned. Await full application startup
first if the service depends on eager hooks.

An unpinned `await MyFacade.method(...)` resolves the service on each call,
forwards the method arguments and awaits an awaitable result. Use
`await MyFacade.value()` for a plain attribute, or
`async with MyFacade.open(...)` when `open()` returns an async context manager
directly, as with a factory decorated by `@asynccontextmanager`. The generated
dispatchers share a bounded cache of 1,024 facade-class and attribute pairs.
Missing Python special methods such as `__wrapped__` raise `AttributeError`.

`await MyFacade.pin()` retains the current resolution on that facade class.
After pinning, attributes and methods are forwarded directly, so synchronous
methods return values immediately, async methods still need `await`, and plain
attributes are read as `MyFacade.value`. Use pinning for process-wide services
such as singletons. Pinning a transient service keeps the one resolved
instance. Pinning a scoped service lets that instance escape its scope.
`MyFacade.unpin()` clears the retained instance and restores deferred dispatch.

### Example with a deferred singleton

Save the provider in `app/providers/catalog_provider.py`. Both the type and
the alias can trigger it. The facade uses the alias.

```python
from abc import ABC, abstractmethod

from orionis.container.facades import Facade
from orionis.container.providers import DeferrableProvider, ServiceProvider


class ICatalog(ABC):
    @abstractmethod
    def names(self) -> list[str]:
        raise NotImplementedError


class MemoryCatalog(ICatalog):
    def names(self) -> list[str]:
        return ["book", "lamp"]


class CatalogFacade(Facade):
    @classmethod
    def getFacadeAccessor(cls) -> str:
        return "catalog"


class CatalogProvider(ServiceProvider, DeferrableProvider):
    @classmethod
    def provides(cls) -> list[type | str]:
        return [ICatalog, "catalog"]

    def register(self) -> None:
        self.app.singleton(ICatalog, MemoryCatalog, alias="catalog")
```

Run this headless example from the consuming project's root after adding the
provider module. In a project with its own bootstrap, use the application
configured there. An eager provider can pin its own singleton during its async
`boot()` hook when consumers need direct synchronous facade access.

```python
import asyncio
from pathlib import Path

from app.providers.catalog_provider import CatalogFacade, CatalogProvider, ICatalog
from orionis import Application


async def main() -> None:
    app = Application(base_path=Path.cwd()).withProviders(CatalogProvider)
    await app.boot()
    try:
        assert await CatalogFacade.names() == ["book", "lamp"]
        assert await CatalogFacade.resolve() is await app.make(ICatalog)
        await CatalogFacade.pin()
        assert CatalogFacade.names() == ["book", "lamp"]
    finally:
        CatalogFacade.unpin()
        await app.aclose()


asyncio.run(main())
```

## Access an active scope through a facade

Import `ScopedFacade` from `orionis.container.facades.facade`. Its accessor must
match a key containing a materialized instance in the current active scope.
Bind a ready instance within the scope, or resolve a `scoped` binding by its
contract to populate the scope before facade access. `scopedInstance()` and
forwarded attributes raise `RuntimeError` when there is no active scope or the
entry is missing. An inherited scope stops being active for child tasks when its
owner exits. `await ScopedFacadeSubclass.resolve()` returns the same instance.
`pin()` only checks its presence, and `unpin()` leaves ownership with the scope.
[Scopes and concurrency](scopes-and-concurrency.md)

```python
import asyncio

from orionis.container.container import Container
from orionis.container.facades.facade import ScopedFacade


class LocalContainer(Container):
    pass


class RequestLabel:
    def __init__(self, value: str) -> None:
        self.value = value


class LabelFacade(ScopedFacade):
    @classmethod
    def getFacadeAccessor(cls) -> type[RequestLabel]:
        return RequestLabel


async def main() -> None:
    container = LocalContainer()
    async with container.beginScope():
        label = RequestLabel("request-123")
        container.instance(RequestLabel, label)
        assert LabelFacade.scopedInstance() is label
        assert LabelFacade.value == "request-123"


asyncio.run(main())
```

For an example in the framework, see the request-local
[`Session` facade](../../../support/facades/session.py) and its
[scope registration](../../../session/manager.py). See also
[provider implementation](../../providers/service_provider.py), [facade implementation](../../facades/facade.py)
and [Application](../../../foundation/application.py).

[Module index](README.md)
