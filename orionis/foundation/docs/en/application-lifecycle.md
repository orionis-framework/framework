# Application lifecycle and resource ownership

Foundation separates bootstrap configuration, provider startup, and runtime entry points. Use the readiness signal that corresponds to your consumer. An `Application` is a singleton per concrete subclass, so constructing the same class again reuses its first root. Use a fresh process for an independent application with its own facade bindings.

## Choose the stage your code needs

| Stage | Behavior and readiness |
| --- | --- |
| `Application(base_path=...)` | Resolves the root and initializes the container. `Application.current()` can return the instance before configuration is available. |
| `app.create()` | Loads or restores bootstrap configuration, registers services, and queues async eager provider hooks. `isCreated` and `isBooted` indicate this stage. |
| `await app.boot()` | Ensures creation and awaits eager provider startup. Acquires the headless lifetime for outbound HTTP and failure reporting. `areProvidersBooted` tracks eager providers. |
| HTTP startup | Completes eager provider startup, invokes HTTP and global startup hooks, and boots the kernel. `isHttpReady` requires eager providers and both HTTP handlers. |
| `await app.handleCommand(args)` | Initializes the console kernel, completes eager provider startup, invokes CLI and global hooks, runs the command, and returns its exit status. |

`create()` registers the instance as `IApplication` and publishes deferred-provider metadata before eager registration. Configuration validation, timezone and locale are applied before eager registration, including on a bootstrap cache hit. Use [configuration](configuration.md) for runtime changes, timezone behavior, and restoring the bootstrap values.

Eager providers register synchronously. A synchronous boot method runs during creation. Async boot methods run in order under a shared lock. If one fails or is cancelled, the unfinished provider stays at the front for retry. Deferred providers register and boot when a declared service is resolved. See [providers and facades](../../../container/docs/en/providers-and-facades.md).

## Web, console, and MCP entry points

ASGI calls the exported application with `http`, `websocket`, or `lifespan` scopes. RSGI servers use `__rsgi__` for requests and `__rsgi_init__` and `__rsgi_del__` for startup and shutdown on the server's event loop. HTTP readiness describes preparation inside the process. Verify listening sockets and external dependencies using your deployment's own readiness checks.

During normal server startup, Foundation runs the startup hooks before publishing both HTTP handlers. A first request without lifespan startup can initialize the HTTP kernel lazily and complete eager providers. This fallback leaves the application startup hooks unrun. Use server lifecycle support when those hooks initialize resources. If a monitored HTTP handler or disconnect watcher cannot be scheduled, Foundation closes the rejected coroutine and drains any owned handler task before propagating the error. [HTTP request lifecycle](../../../http/docs/en/request-lifecycle.md)

The console entry point starts its kernel before running the command lifecycle. Once command execution begins, Foundation attempts shutdown even if execution fails or is cancelled. Tests launched by the console use this lifecycle. The MCP provider loads `ai` declarations during eager provider startup, including when a headless caller boots the app. Local MCP STDIO commands such as `mcp:start` run through the CLI and reserve stdout for the protocol. [MCP transports](../../../mcp/docs/en/transports-and-configuration.md) · [Testing guide](../../../test/docs/en/writing-and-running-tests.md)

## Register callbacks and close owned resources

Register `Lifespan.STARTUP` or `Lifespan.SHUTDOWN` callbacks with `app.on(..., runtime=...)`. Use `Runtime.HTTP` or `Runtime.CLI` to select one runtime. Only `None` applies to both. The matching strings `"http"` and `"cli"` are accepted. An unknown string raises `ValueError`, and a runtime selector of another type raises `TypeError`.

Callbacks can be synchronous or asynchronous. The container resolves their arguments. Global and runtime callbacks form a set for each event, so group dependent steps in one callback when order matters. Shutdown attempts the remaining callbacks after an ordinary callback exception and preserves the first such failure.

Use `await app.boot()` and `await app.aclose()` for work without a server or command. Headless startup and closure leave registered HTTP and CLI callbacks with those runtimes. Closure releases the headless outbound HTTP lifetime. The final failure-reporting owner drains supervised work and closes the shared logger. If another runtime still owns shared resources, it keeps them. Close resources owned by the calling worker in its own cleanup. Creation state and registered services persist across headless close. [Failure lifecycle](../../../failure/docs/en/handling-exceptions.md)

This standalone example confirms that creation leaves the async provider pending and that headless boot and close leave HTTP hooks to the server.

```python
import asyncio
import os
from base64 import b64encode
from pathlib import Path
from secrets import token_bytes
from tempfile import TemporaryDirectory
from unittest.mock import patch

from orionis import Application
from orionis.container.providers import ServiceProvider
from orionis.environment.core.dot_env import DotEnv
from orionis.foundation.enums import Lifespan, Runtime


class Catalog:
    ready: bool = False


class CatalogProvider(ServiceProvider):
    def register(self) -> None:
        self.app.singleton(None, Catalog)

    async def boot(self) -> None:
        catalog = await self.app.make(Catalog)
        catalog.ready = True


async def expect_http_runtime() -> None:
    raise AssertionError("This hook belongs to an HTTP server")


async def main() -> None:
    key = "base64:" + b64encode(token_bytes(32)).decode("ascii")
    with (
        TemporaryDirectory() as directory,
        patch.dict(os.environ, {"APP_KEY": key, "APP_CIPHER": "AES-256-GCM"}),
    ):
        root = Path(directory)
        DotEnv(str(root / ".env"))
        app = Application(base_path=root)
        app.withConfigApp(key=key, env="testing", debug=False)
        app.withProviders(CatalogProvider)
        app.on(Lifespan.STARTUP, expect_http_runtime, runtime=Runtime.HTTP)
        app.on(Lifespan.SHUTDOWN, expect_http_runtime, runtime=Runtime.HTTP)

        app.create()
        assert app.isCreated and app.isBooted
        assert not app.areProvidersBooted

        try:
            await app.boot()
            assert app.areProvidersBooted
            assert not app.isHttpReady
            assert (await app.make(Catalog)).ready
        finally:
            await app.aclose()


asyncio.run(main())
```

## Effective maintenance mode

After creation, `app.underMaintenance()` checks `app.path("storage_framework") / "maintenance"`. The marker `down` enables maintenance and `up` disables it. Missing or unrecognized content falls back to whether `app.maintenance` is `True`. Read or decoding failures enable maintenance. Each worker caches the result for up to 100 ms. See [deployment](deployment-and-reference.md) for operator entry points.

[Application implementation](../../application.py) · [Readiness tests](../../../../tests/foundation/test_application_readiness.py) · [API reference](api-reference.md) · [Module index](README.md) · [Español](../es/application-lifecycle.md)
