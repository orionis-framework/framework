# Foundation API reference

[Module index](README.md) · [Español](../es/api-reference.md)

## Imports

| Interface | Module |
| --- | --- |
| `Application`, `IApplication` | [`orionis`](../../../__init__.py) |
| `Application` facade | [`orionis.support.facades`](../../../support/facades/__init__.py) |
| `Directory` | [`orionis.foundation.directory`](../../directory.py) |
| `IDirectory` | [`orionis.foundation.contracts.directory`](../../contracts/directory.py) |
| `Runtime`, `Lifespan` | [`orionis.foundation.enums`](../../enums/__init__.py) |
| Configuration option types | [`orionis.foundation.config.options`](../../config/options.py) |

The method signatures below describe the concrete application. In a created application the default unpinned facade dispatches through awaitables. For example, use `await ApplicationFacade.config("app.name")` or resolve the application with `await ApplicationFacade.resolve()` before accessing methods and properties directly. See the [facade stub](../../../support/facades/application.pyi).

## Construction and lifecycle

```text
Application(base_path: Path = _CWD)
current() -> Self | None
create() -> Self
async boot() -> Self
async aclose() -> None
async handleCommand(args: list[str] | None = None) -> int
```

`_CWD` is the working directory recorded when the application module was imported. The constructor also accepts a string path at runtime. Use an explicit absolute root in a reusable bootstrap. A concrete application class has one instance per process. `current()` returns the existing instance or `None` without constructing one.

| Method | Effect |
| --- | --- |
| `create()` | Loads configuration, resolves paths, and registers eager providers. Synchronous provider boot hooks run in this phase. |
| `boot()` | Creates the application if needed, awaits pending eager startup, and acquires headless runtime ownership. |
| `aclose()` | Releases headless ownership and closes resources that have no remaining owner. |
| `handleCommand()` | Runs the configured CLI kernel and its lifecycle, returning an exit code. Omit `args` for an empty argument list. |

See [Application lifecycle](application-lifecycle.md) for readiness, retry, and shutdown behavior.

### Application properties

| Property | Type | Meaning |
| --- | --- | --- |
| `isCreated` | `bool` | Configuration and eager registration have finished. |
| `isBooted` | `bool` | Legacy name for the same creation flag. |
| `areProvidersBooted` | `bool` | The application is created and has no pending eager provider startup. |
| `isHttpReady` | `bool` | Eager providers and both HTTP handlers are ready. |
| `basePath` | `Path` | Resolved project root. |
| `entryPoint` | `str \| None` | Caller file recorded when `create()` initializes the application. |
| `startAt` | `int` | Singleton initialization time in Unix nanoseconds. |
| `routeHealthCheck` | `str` | Configured health-check path, defaulting to `/up`. |
| `routePages` | `tuple[Path, ...]` | Resolved Inertia route files in registration order. Defaults to an empty tuple. |
| `routeDocs` | `str` or `None` | Configured path of the [HTTP reference](../../../http/docs/en/openapi.md), defaulting to `None`. Omitting `docs` registers no built-in documentation route. |
| `compiled` | `bool` | Bootstrap caching has been enabled. |
| `compiledPath` | `Path \| None` | Resolved cache directory if configured. |
| `compiledInvalidationPathsDirs` | `list[Path]` | Configured directories monitored for invalidation. |
| `compiledInvalidationPathsFiles` | `list[Path]` | Configured files monitored for invalidation. |

`isHttpReady` measures in-process readiness. The server owns listening sockets and deployment health probes.

## Bootstrap registration

```text
compile(path: str | None = None, invalidation_paths: list[str] | None = None) -> None
on(lifespan: Lifespan, *callbacks: Callable[..., Any] | Callable[..., Awaitable[Any]], runtime: Runtime | None = None) -> Self
withProviders(*providers: type[IServiceProvider]) -> Self
withMiddleware(*middleware: type[IBaseMiddleware]) -> Self
getMiddleware() -> list[type[IBaseMiddleware]]
withRouting(api: str | list[str] | None = None, web: str | list[str] | None = None, console: str | list[str] | None = None, health: str | None = None, ai: str | list[str] | None = None, *, websocket: str | list[str] | None = None, docs: str | None = None, inertia: str | list[str] | None = None) -> Self
withExceptionHandler(handler: type[IBaseExceptionHandler]) -> Self
async getExceptionHandler() -> IBaseExceptionHandler
withScheduler(scheduler: type[IBaseScheduler]) -> Self
async getScheduler() -> IBaseScheduler
```

Call the setters before creation. `compile()` configures the cache and may restore a valid snapshot. Run it as a separate statement. A restored snapshot supplies cached bootstrap registrations and settings. See [Paths and caching](paths-and-caching.md).

`withRouting()` accepts route files for `api`, `web`, `console`, `ai`, `websocket`, and `inertia`, plus the health and documentation paths. `health=None` selects `/up`. The viewer and JSON are disabled by default (`docs=None`). Set the keyword-only `docs` to a nonempty static path such as `"/docs"` to enable both. Rebuild bootstrap and route caches and restart HTTP processes after changing either path. A route file is registered only if it meets the runtime's validation for that protocol. `withExceptionHandler()` and `withScheduler()` select classes. Their getters resolve the configured instances lazily through the container.

Pass `inertia="routes/pages.py"` or a list of dedicated page files in the same `withRouting()` call as your other routes. Omitting `inertia` or passing `None` disables [Inertia pages](../../../inertia/docs/en/README.md), even when `withConfigInertia()` supplies page settings.

`on()` registers callbacks for `Lifespan.STARTUP` or `Lifespan.SHUTDOWN`. Pass `Runtime.HTTP` or `Runtime.CLI` for one runtime, or keep `runtime=None` for shared callbacks. The enums use `"lifespan.startup"`, `"lifespan.shutdown"`, `"http"`, and `"cli"`. Register hooks in each process because they are stored outside the compiled bootstrap snapshot.

## Configuration and paths

```text
withConfigApp(**app_config: Unpack[options.AppOptions]) -> Self
withConfigAuth(**auth_config: Unpack[options.AuthOptions]) -> Self
withConfigMcp(**mcp_config: Unpack[options.McpOptions]) -> Self
withConfigCache(**cache_config: Unpack[options.CacheOptions]) -> Self
withConfigHttp(**http_config: Unpack[options.HttpOptions]) -> Self
withConfigHttpClient(**http_client_config: Unpack[options.HttpClientOptions]) -> Self
withConfigVite(**vite_config: Unpack[options.ViteOptions]) -> Self
withConfigInertia(**inertia_config: Unpack[options.InertiaOptions]) -> Self
withConfigOpenAPI(**openapi_config: Unpack[options.OpenAPIOptions]) -> Self
withConfigDatabase(**database_config: Unpack[options.DatabaseOptions]) -> Self
withConfigFilesystems(**filesystems_config: Unpack[options.FilesystemsOptions]) -> Self
withConfigLogging(**logging_config: Unpack[options.LoggingOptions]) -> Self
withConfigMail(**mail_config: Unpack[options.MailOptions]) -> Self
withConfigQueue(**queue_config: Unpack[options.QueueOptions]) -> Self
withConfigSession(**session_config: Unpack[options.SessionOptions]) -> Self
withConfigTesting(**testing_config: Unpack[options.TestingOptions]) -> Self
withConfigPaths(**paths: Unpack[options.PathsOptions]) -> Self
```

The keyword arguments are described by [configuration options](../../config/options.py). The [configuration guide](configuration.md) covers file discovery, typed validation, and precedence.

```text
config(key: None = None) -> dict[str, object]
config(key: str) -> object
config[T](key: str, value: T) -> T
resetRuntimeConfig() -> bool
path(key: None = None) -> Mapping[str, Path]
path(key: options.CorePathName) -> Path
path(key: str) -> Path | None
routingPaths(key: None = None) -> options.RoutingPaths
routingPaths(key: str) -> list[Path] | None
```

`config()` returns the live mapping. A keyed read returns the value or `None` for a missing key or a non-dictionary parent. Passing a second argument writes and returns that value, including an explicit `None`. `resetRuntimeConfig()` restores a fresh mapping from bootstrap settings.

`path()` returns a read-only mapping. An unknown name returns `None`. `routingPaths()` returns an independent copy of configured routes. Keyed access accepts `api`, `web`, `console`, `ai`, `websocket`, and `inertia`. An unknown or unconfigured group returns `None`.

```text
isProduction() -> bool
isDebug() -> bool
underMaintenance() -> bool
```

`isProduction()` and `isDebug()` read flags captured at creation. Production is true when the original environment string contains `prod`. Debug requires the original value to be `True`. `underMaintenance()` checks runtime maintenance configuration and the maintenance marker. See [Application lifecycle](application-lifecycle.md).

## Directory service

```text
Directory(app: IApplication)
```

`Directory` implements `IDirectory` and copies the configured mapping at construction. Every accessor takes no arguments and returns a `Path`.

| Area | Accessors |
| --- | --- |
| Project | `root()`, `app()`, `bootstrap()`, `config()`, `routes()`, `tests()` |
| Console and exceptions | `appConsole()`, `appConsoleCommands()`, `appConsoleListeners()`, `appExceptions()` |
| HTTP | `appHttp()`, `appHttpControllers()`, `appHttpMiddleware()`, `appHttpSchemas()`, `appHttpSchemasRules()` |
| MCP | `appMcp()`, `appMcpServers()`, `appMcpTools()`, `appMcpResources()`, `appMcpPrompts()` |
| Realtime | `appRealtime()`, `appRealtimeSockets()`, `appRealtimeHubs()` |
| App components | `appModels()`, `appProviders()`, `appNotifications()`, `appServices()`, `appFacades()`, `appJobs()`, `appContracts()` |
| Database | `database()`, `databaseFactories()`, `databaseMigrations()`, `databaseSchemas()`, `databaseSeeders()` |
| Resources | `resources()`, `resourcesCss()`, `resourcesJs()`, `resourcesLang()`, `resourcesViews()` |
| Storage | `storage()`, `storageApp()`, `storageAppPrivate()`, `storageAppPublic()`, `storageFramework()`, `storageLogs()` |

## Server protocols

```text
async __call__(scope: dict, receive: Callable[[], Awaitable[dict[str, Any]]], send: Callable[[dict[str, Any]], Awaitable[None]]) -> Any | None
async __rsgi__(scope: Scope, protocol: HTTPProtocol | WebsocketProtocol | ProtocolError | ProtocolClosed) -> object
__rsgi_init__(loop: asyncio.AbstractEventLoop) -> None
__rsgi_del__(loop: asyncio.AbstractEventLoop) -> None
```

Server integrations call these methods. Run headless work with `boot()` and `aclose()`. For server and console launcher examples, see [Deployment](deployment-and-reference.md). Container resolution, bindings, scopes, and invocation are inherited. See the [container manual](../../../container/docs/en/README.md).

## Errors

- An unsupported Python version or access to uninitialized runtime configuration raises `RuntimeError`.
- Invalid bootstrap argument types raise `TypeError`. Some values, such as route paths, lifecycle names, or timezone names, also have value checks.
- Bootstrap setters reject changes after creation when they have no restored snapshot to reuse. Lifecycle hooks are stored independently.
- Asynchronous startup and shutdown can propagate provider and callback errors. Ensure the owning runtime handles cleanup.
