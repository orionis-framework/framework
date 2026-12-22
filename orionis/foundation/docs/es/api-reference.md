# Referencia de API de Foundation

[Índice del manual](README.md) · [English](../en/api-reference.md)

## Importaciones

| Interfaz | Módulo |
| --- | --- |
| `Application`, `IApplication` | [`orionis`](../../../__init__.py) |
| Fachada `Application` | [`orionis.support.facades`](../../../support/facades/__init__.py) |
| `Directory` | [`orionis.foundation.directory`](../../directory.py) |
| `IDirectory` | [`orionis.foundation.contracts.directory`](../../contracts/directory.py) |
| `Runtime`, `Lifespan` | [`orionis.foundation.enums`](../../enums/__init__.py) |
| Tipos de opciones de configuración | [`orionis.foundation.config.options`](../../config/options.py) |

Las firmas de esta página corresponden a la aplicación concreta. En una aplicación ya creada, la fachada estándar sin fijar delega mediante awaitables. Por ejemplo, usa `await ApplicationFacade.config("app.name")` o resuelve la aplicación con `await ApplicationFacade.resolve()` para acceder directamente a sus métodos y propiedades. Consulta el [stub de la fachada](../../../support/facades/application.pyi).

## Construcción y ciclo de vida

```text
Application(base_path: Path = _CWD)
current() -> Self | None
create() -> Self
async boot() -> Self
async aclose() -> None
async handleCommand(args: list[str] | None = None) -> int
```

`_CWD` es el directorio de trabajo que se guardó al importar el módulo de la aplicación. En ejecución, el constructor también admite una ruta como cadena. Usa una raíz absoluta explícita si el arranque se reutiliza desde varios directorios. Cada clase concreta de aplicación tiene una instancia por proceso. `current()` devuelve la instancia existente o `None` sin construirla.

| Método | Efecto |
| --- | --- |
| `create()` | Carga la configuración, resuelve las rutas y registra proveedores de carga inmediata. En esta fase ejecuta sus hooks de arranque síncronos. |
| `boot()` | Crea la aplicación si hace falta, espera su arranque pendiente y adquiere la responsabilidad por el runtime sin servidor. |
| `aclose()` | Libera la responsabilidad adquirida para la ejecución sin servidor y cierra los recursos sin otro propietario activo. |
| `handleCommand()` | Ejecuta el kernel CLI configurado dentro de su ciclo de vida y devuelve un código de salida. Omite `args` para pasar una lista vacía. |

Consulta [Ciclo de vida](application-lifecycle.md) para conocer los estados de arranque, el reintento y el cierre.

### Propiedades de la aplicación

| Propiedad | Tipo | Significado |
| --- | --- | --- |
| `isCreated` | `bool` | Finalizaron la configuración y el registro de proveedores de carga inmediata. |
| `isBooted` | `bool` | Nombre anterior del mismo indicador de creación. |
| `areProvidersBooted` | `bool` | La aplicación está creada y terminó el arranque de proveedores de carga inmediata. |
| `isHttpReady` | `bool` | Los proveedores de carga inmediata y ambos handlers HTTP están listos. |
| `basePath` | `Path` | Raíz resuelta del proyecto. |
| `entryPoint` | `str \| None` | Archivo del llamador registrado al crear la aplicación. |
| `startAt` | `int` | Instante de inicialización del singleton en nanosegundos Unix. |
| `routeHealthCheck` | `str` | Ruta de verificación de salud, con `/up` por defecto. |
| `routePages` | `tuple[Path, ...]` | Archivos de rutas de Inertia resueltos en orden de registro. El valor predeterminado es una tupla vacía. |
| `routeDocs` | `str` o `None` | Ruta de la [referencia HTTP](../../../http/docs/es/openapi.md), con `None` por defecto. Si omites `docs`, no se registra la ruta de documentación integrada. |
| `compiled` | `bool` | La caché de arranque está habilitada. |
| `compiledPath` | `Path \| None` | Directorio resuelto de la caché cuando está configurada. |
| `compiledInvalidationPathsDirs` | `list[Path]` | Directorios configurados para invalidar la caché. |
| `compiledInvalidationPathsFiles` | `list[Path]` | Archivos configurados para invalidar la caché. |

`isHttpReady` mide la disponibilidad dentro del proceso. El servidor gestiona los sockets y las verificaciones de salud del despliegue.

## Registro durante el arranque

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

Usa los métodos de configuración antes de crear la aplicación. `compile()` configura la caché y puede restaurar una instantánea válida. Llámalo en una sentencia separada. La instantánea restaurada aporta los registros y ajustes de arranque almacenados. Consulta [Rutas y caché](paths-and-caching.md).

`withRouting()` acepta archivos para `api`, `web`, `console`, `ai`, `websocket` e `inertia`, además de las rutas de salud y documentación. `health=None` selecciona `/up`. El visor y el JSON están desactivados por defecto (`docs=None`). Para activar ambos, asigna al argumento por nombre `docs` una ruta fija no vacía como `"/docs"`. Tras cambiar cualquiera de estas rutas, reconstruye las cachés de arranque y de rutas y reinicia los procesos HTTP. El archivo debe cumplir la validación del runtime para su protocolo. `withExceptionHandler()` y `withScheduler()` seleccionan clases. Sus getters resuelven las instancias configuradas bajo demanda mediante el contenedor.

Pasa `inertia="routes/pages.py"` o una lista de archivos exclusivos para páginas en la misma llamada a `withRouting()` que el resto de las rutas. Si omites `inertia` o pasas `None`, las [páginas de Inertia](../../../inertia/docs/es/README.md) quedan desactivadas, incluso si defines opciones con `withConfigInertia()`.

`on()` registra callbacks para `Lifespan.STARTUP` o `Lifespan.SHUTDOWN`. Pasa `Runtime.HTTP` o `Runtime.CLI` para un runtime específico, o deja `runtime=None` para callbacks compartidos. Los enums usan `"lifespan.startup"`, `"lifespan.shutdown"`, `"http"` y `"cli"`. Registra los hooks en cada proceso porque se guardan por separado de la instantánea compilada.

## Configuración y rutas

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

Los argumentos por palabra clave se describen en las [opciones de configuración](../../config/options.py). La guía de [configuración](configuration.md) explica el descubrimiento de archivos, la validación y la precedencia.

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

`config()` devuelve el mapa activo. Una lectura por clave devuelve el valor o `None` si la clave falta o un nivel intermedio no es un diccionario. Un segundo argumento escribe y devuelve ese valor, incluido un `None` explícito. `resetRuntimeConfig()` restaura una copia de la configuración de arranque.

`path()` devuelve un mapa de solo lectura. Un nombre desconocido devuelve `None`. `routingPaths()` devuelve una copia independiente de las rutas configuradas. La consulta por clave acepta `api`, `web`, `console`, `ai`, `websocket` e `inertia`. Un grupo desconocido o sin configurar devuelve `None`.

```text
isProduction() -> bool
isDebug() -> bool
underMaintenance() -> bool
```

`isProduction()` e `isDebug()` leen indicadores guardados al crear la aplicación. Producción se activa si la cadena de entorno original contiene `prod`. Depuración requiere que el valor original sea `True`. `underMaintenance()` comprueba los ajustes de mantenimiento en ejecución y el archivo marcador. Consulta [Ciclo de vida](application-lifecycle.md).

## Servicio Directory

```text
Directory(app: IApplication)
```

`Directory` implementa `IDirectory` y copia el mapa de rutas configuradas al construirse. Cada método devuelve un `Path` y se llama sin argumentos.

| Área | Métodos |
| --- | --- |
| Proyecto | `root()`, `app()`, `bootstrap()`, `config()`, `routes()`, `tests()` |
| Consola y excepciones | `appConsole()`, `appConsoleCommands()`, `appConsoleListeners()`, `appExceptions()` |
| HTTP | `appHttp()`, `appHttpControllers()`, `appHttpMiddleware()`, `appHttpSchemas()`, `appHttpSchemasRules()` |
| MCP | `appMcp()`, `appMcpServers()`, `appMcpTools()`, `appMcpResources()`, `appMcpPrompts()` |
| Realtime | `appRealtime()`, `appRealtimeSockets()`, `appRealtimeHubs()` |
| Componentes de aplicación | `appModels()`, `appProviders()`, `appNotifications()`, `appServices()`, `appFacades()`, `appJobs()`, `appContracts()` |
| Base de datos | `database()`, `databaseFactories()`, `databaseMigrations()`, `databaseSchemas()`, `databaseSeeders()` |
| Recursos | `resources()`, `resourcesCss()`, `resourcesJs()`, `resourcesLang()`, `resourcesViews()` |
| Almacenamiento | `storage()`, `storageApp()`, `storageAppPrivate()`, `storageAppPublic()`, `storageFramework()`, `storageLogs()` |

## Protocolos de servidor

```text
async __call__(scope: dict, receive: Callable[[], Awaitable[dict[str, Any]]], send: Callable[[dict[str, Any]], Awaitable[None]]) -> Any | None
async __rsgi__(scope: Scope, protocol: HTTPProtocol | WebsocketProtocol | ProtocolError | ProtocolClosed) -> object
__rsgi_init__(loop: asyncio.AbstractEventLoop) -> None
__rsgi_del__(loop: asyncio.AbstractEventLoop) -> None
```

Los adaptadores de servidor llaman estos métodos. Para ejecutar código sin servidor usa `boot()` y `aclose()`. Consulta los ejemplos de arranque de servidor y consola en [Despliegue](deployment-and-reference.md). La resolución de servicios, los registros, los ámbitos y la invocación se heredan del [contenedor](../../../container/docs/es/README.md).

## Errores

- Una versión de Python no admitida o el acceso a la configuración sin inicializar produce `RuntimeError`.
- Los argumentos de arranque de tipo inválido producen `TypeError`. Algunos valores, como las rutas de archivos, los nombres de ciclo de vida o la zona horaria, también tienen validaciones propias.
- Los métodos de configuración rechazan cambios después de la creación si no tienen una instantánea restaurada que reutilizar. Los hooks de ciclo de vida se guardan por separado.
- El arranque y el cierre asíncronos pueden propagar errores de proveedores y callbacks. El runtime propietario gestiona la limpieza.
