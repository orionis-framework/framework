# Deployment and diagnostics

Configure the application's bootstrap and its environment before launching a worker. The [application lifecycle](application-lifecycle.md) describes readiness and shutdown. The [API reference](api-reference.md) lists the methods and contracts.

## Resolve the server launch

The project's `orionis serve` command prepares a Granian development launch. Its default interface is RSGI. Choose `--interface asgi` for ASGI. Explicit `--host` and `--port` override application values where configured. When those values are absent, the fallback port is 8000 and the fallback host is `127.0.0.1` in development or `0.0.0.0` in production. The launcher uses the application's recorded import target and mounts the public disk when its directory exists. [Serve command](../../../console/commands/serve/serve.py) · [Launch options](../../../console/commands/serve/launch.py)

Use `--export` to print the resolved command without opening a socket. Development reload watches existing bootstrap invalidation paths or falls back to the application root. Production mode and `--no-reload` disable reload. [Console command reference](../../../console/docs/en/built-in-commands.md)

```shell
uv run --locked orionis serve --interface asgi --host 127.0.0.1 --port 8000 --no-reload --export
uv run --locked orionis serve --interface rsgi --host 127.0.0.1 --port 8000 --no-reload --export
```

## Run the HTTP application under a supervisor

Set the environment and debug mode in the stock application configuration before starting workers. Configure allowed hosts and forwarded-header trust for the actual proxy topology. Keep `APP_KEY` consistent across workers that share encrypted data. [Stock app settings](../../../../config/app.py) · [Host and proxy settings](../../../http/docs/en/middleware-and-security.md) · [Application key setup](../../../encrypter/docs/en/README.md)

```dotenv
APP_ENV=production
APP_DEBUG=false
```

With the stock bootstrap, Granian imports `bootstrap.app:app` from the application root. This example binds an ASGI listener to loopback for a local proxy or smoke test. Use `--interface rsgi` for Granian's RSGI adapter. If the application changed its import target or serves a public disk through Granian, use the values shown by `serve --export` in the supervisor configuration. [Granian CLI and deployment settings](https://github.com/emmett-framework/granian#readme) · [Stock bootstrap](../../../../bootstrap/app.py)

```shell
uv run --locked python -B -m granian --interface asgi --host 127.0.0.1 --port 8000 --no-reload bootstrap.app:app
```

The HTTP server owns startup and shutdown. Give it time to stop accepting work and run shutdown hooks before replacing a worker. Bootstrap can reuse compiled configuration across starts. Update or invalidate stale snapshots when settings change and protect the cache as application configuration. [Application lifecycle](application-lifecycle.md) · [Paths and caching](paths-and-caching.md)

## Check health, maintenance, and background workloads

The built-in health path defaults to `/up` and can be set with `withRouting(health=...)`. The built-in response reports 200 outside maintenance and 503 in maintenance. Use a probe that matches the configured path and add a dedicated check if readiness depends on a downstream service. `orionis down` and `orionis up` change the framework maintenance marker. A corrupt or unreadable marker is treated as maintenance. [Default health response](../../../http/default/responses.py) · [Maintenance commands](../../../console/docs/en/built-in-commands.md)

The [HTTP reference](../../../http/docs/en/openapi.md) is disabled by default. If you enable it with `docs="/docs"` or another path in `withRouting()`, review access before exposing a server. Development with debug enabled shows an internal inventory. Other configurations show only explicitly public operations. Restrict access to both HTML and JSON or set `docs=None` in `withRouting()` to disable the built-in route. After enabling, moving or disabling it, refresh bootstrap and route caches and restart every HTTP process.

Run long-lived queue and scheduler commands as separate supervised processes when the application uses them. `orionis queue:work` consumes jobs from the selected queue connection and `orionis schedule:work` runs scheduled tasks. Configure their stores before starting them. MCP servers over STDIO use `orionis mcp:start NAME`. Protocol messages go to stdout. [Queue workers](../../../queues/docs/en/workers-and-failures.md) · [Task scheduling](../../../console/docs/en/task-scheduling.md) · [MCP transports](../../../mcp/docs/en/transports-and-configuration.md)

## Diagnose runtime problems

| Symptom | Check |
| --- | --- |
| Console cannot import the application | Start from the application root and verify its `bootstrap.app` module and `app` export. |
| Server target or bind address differs from the deployment | Inspect `serve --export` and the supervisor's working directory, interface, and explicit flags. |
| Providers are initialized but HTTP is unavailable | Inspect kernel startup separately from `app.areProvidersBooted`. `app.isHttpReady` requires both. |
| A change to bootstrap config or routes is missing | Review the invalidation paths and [compiled cache state](paths-and-caching.md). |
| HTTP returns a maintenance response | Check the application setting and shared maintenance marker. |

Async locks coordinate concurrent provider boot and kernel initialization on the serving loop. Request scopes are context-local. Keep mutable application state on its owning runtime when using multiple threads or event loops. Optional HTTP disconnect monitoring uses a bounded ASGI queue of eight messages plus one producer-held message, or an RSGI watcher. It can cancel HTTP work on client disconnect. WebSocket dispatch bypasses that body monitor. [Application implementation](../../application.py) · [HTTP request lifecycle](../../../http/docs/en/request-lifecycle.md)

[Module index](README.md)
