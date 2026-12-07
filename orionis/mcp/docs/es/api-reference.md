# Referencia de la API de MCP

[Índice del módulo](README.md) · [English](../en/api-reference.md)

## Importaciones públicas

| Nombres | Importar desde |
| --- | --- |
| `MCP_PROTOCOL_VERSION`, `McpConfig`, `Server`, `Tool`, `Resource`, `Prompt` | [`orionis.mcp`](../../__init__.py) |
| `McpContext`, `McpRequest`, `McpResponse`, `InputRequiredResult`, `Completion`, `McpState`, `ToolCatalog`, `McpExtension` | [`orionis.mcp`](../../__init__.py) |
| `CacheHint`, `ContentAnnotations`, `Icon`, `PromptArgument`, `ToolAnnotations` | [`orionis.mcp`](../../__init__.py) |
| `Mcp` | [`orionis.support.facades`](../../../support/facades/__init__.py) |
| `IMcpManager`, `IMcpEventBus` | [`orionis.mcp.contracts.manager`](../../contracts/manager.py) · [`orionis.mcp.contracts.event_bus`](../../contracts/event_bus.py) |
| `CallToolResult`, `ReadResourceResult`, `GetPromptResult` | [`orionis.mcp.protocol.results`](../../protocol/results.py) |
| `compile_server` | [`orionis.mcp.server.compiler`](../../server/compiler.py) |
| `McpTestClient`, `McpTestResponse` | [`orionis.test`](../../../test/__init__.py) |

## Registro y ciclo de vida

Usa `Mcp` después de que los proveedores de la aplicación vinculen el gestor. `web()` registra una ruta HTTP `POST` nativa y fija y devuelve su objeto de configuración fluida. `local()` registra un nombre para STDIO. `servers()` devuelve tuplas de transporte, clave de registro y clase del servidor.

```text
async resolve(*args: object, **kwargs: object) -> IMcpManager
web(path: str, server: type[Server]) -> FluentRoute
local(name: str, server: type[Server]) -> None
getWebServer(path: str) -> CompiledMcpServer
getLocalServer(name: str) -> CompiledMcpServer
servers() -> tuple[tuple[str, str, type[Server]], ...]
```

```text
finalizeRoutes() -> None
async dispatchHttp(request: http_module.Request) -> http_module.Response
async startLocal(name: str) -> None
async shutdown() -> None
async toolsChanged(server: type[Server]) -> None
async promptsChanged(server: type[Server]) -> None
async resourcesChanged(server: type[Server]) -> None
async resourceUpdated(server: type[Server], uri: str) -> None
```

El ciclo de vida de la aplicación finaliza el registro de rutas, despacha las peticiones nativas y cierra el gestor. `startLocal()` ejecuta el servidor registrado para STDIO. Los métodos de notificación publican cambios para los suscriptores del servidor registrado. Consulta [HTTP y STDIO](transports-and-configuration.md) y [suscripciones](advanced-workflows.md).

## Declaraciones y contexto de petición

Crea una subclase de `Server` y enumera las clases en sus atributos `tools`, `resources` y `prompts`. Declara `Tool[Input, Output]` o sus atributos `input` y `output`. Define `handle()` para recibir los campos validados o el modelo y los servicios anotados. Usa `shouldRegister()` para la visibilidad y `authorize()` para el acceso. Consulta [herramientas tipadas](servers-and-tools.md) y [recursos y prompts](resources-and-prompts.md).

`McpRequest` y su alias `McpContext` representan una llamada. Lee las propiedades `identity` y `clientCapabilities` junto con `authentication`, `arguments`, `params`, `uri_variables`, `input_responses` y `request_state`. Los valores JSON son instantáneas de esa llamada. `native_request` expone la petición HTTP subyacente en llamadas HTTP. Usa los campos portables en código que se ejecute con ambos transportes.

El tipo público `McpConfig` describe límites y orígenes permitidos para navegadores. Configura la sección `mcp` antes del arranque o pasa una configuración a `McpTestClient` para probar límites. Consulta [configuración y límites](transports-and-configuration.md).

## Resultados y metadatos

Usa los constructores de `McpResponse` para la salida habitual. Si una herramienta declara un tipo de salida, el gestor valida el valor estructurado contra ese contrato. Usa `error()` para un fallo de negocio de la herramienta. Los mensajes de prompt usan las operaciones de rol. Los métodos de metadatos se aplican a la respuesta o a sus elementos. Consulta [contenido y serialización](responses-and-content.md).

```text
text(value: str) -> Self
image(value: bytes, mime_type: str) -> Self
audio(value: bytes, mime_type: str) -> Self
resource(uri: str, value: object, mime_type: str | None = None) -> Self
resourceLink(uri: str, name: str, *, title: str | None = None, description: str | None = None, mime_type: str | None = None) -> Self
structured(value: object) -> Self
error(message: str) -> Self
progress(current: float, total: float | None = None, message: str | None = None) -> Self
asAssistant() -> Self
asUser() -> Self
withMeta(metadata: dict[str, object]) -> Self
withContentMeta(metadata: dict[str, object]) -> Self
withAnnotations(annotations: ContentAnnotations) -> Self
```

`ContentAnnotations` y `ToolAnnotations` describen el contenido y el comportamiento de herramientas. `Icon` identifica un recurso visual. `PromptArgument` declara un argumento de texto y `CacheHint` describe políticas de caché. Estos valores orientan al cliente. Aplica las reglas de acceso con la autenticación de la aplicación y los métodos de autorización.

## Continuación, catálogos y extensiones

`InputRequiredResult` incluye `inputRequests` y un `requestState` opcional. El cliente reintenta con las respuestas en una petición nueva. Inyecta `McpState` para sellar la continuación cuando la aplicación use un cifrador AES-GCM compatible. `Completion` contiene los valores y los metadatos opcionales `total` y `hasMore`.

```text
seal(request: McpRequest, value: object, *, ttl: int = 300) -> str
open(request: McpRequest) -> object
```

```text
ToolCatalog(*tools: type[primitives_module.Tool], search_name: str = 'search_tools', execute_name: str = 'execute_tools')
```

`ToolCatalog` agrupa clases de herramientas bajo nombres de búsqueda y ejecución con controles de acceso y límites por llamada. `McpExtension` recibe por nombre `identifier`, `capabilities`, `methods`, `decoders` y `schema_hook`. El identificador de extensión se negocia en la llamada. Consulta [flujos avanzados](advanced-workflows.md).

## Pruebas sin servidor de red

`McpTestClient` despacha mensajes codificados a través del contenedor y de la declaración indicados. Acepta una clase de servidor o una definición compilada por `compile_server()`. Usa `request()` para un intercambio finito e itera `stream()` para progreso o suscripciones. Cierra los flujos activos cuando la prueba termine de leer. Consulta [pruebas de MCP](../../../test/docs/es/mcp-testing.md).

```text
McpTestClient(app: IContainer, server: type[Server] | CompiledMcpServer, config: McpConfig | None = None)
async request(method: str, params: dict[str, object] | None = None, *, meta: dict[str, object] | None = None, request_id: str | int = 1) -> McpTestResponse
async tool(name: str, arguments: dict[str, object] | None = None) -> McpTestResponse
async stream(method: str, params: dict[str, object] | None = None, *, meta: dict[str, object] | None = None, request_id: str | int = 1) -> AsyncIterator[RpcSuccess | RpcFailure | RpcNotification]
```

```text
assertOk() -> None
assertTextContains(text: str) -> None
```

`McpTestResponse` expone el `message` final y las `notifications` recogidas. Usa `assertOk()` para exigir un resultado correcto, sin error RPC ni indicador `isError` de la herramienta. Usa `assertTextContains()` para comprobar el texto renderizado.
