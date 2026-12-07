# MCP API reference

[Module index](README.md) · [Español](../es/api-reference.md)

## Public imports

| Names | Import from |
| --- | --- |
| `MCP_PROTOCOL_VERSION`, `McpConfig`, `Server`, `Tool`, `Resource`, `Prompt` | [`orionis.mcp`](../../__init__.py) |
| `McpContext`, `McpRequest`, `McpResponse`, `InputRequiredResult`, `Completion`, `McpState`, `ToolCatalog`, `McpExtension` | [`orionis.mcp`](../../__init__.py) |
| `CacheHint`, `ContentAnnotations`, `Icon`, `PromptArgument`, `ToolAnnotations` | [`orionis.mcp`](../../__init__.py) |
| `Mcp` | [`orionis.support.facades`](../../../support/facades/__init__.py) |
| `IMcpManager`, `IMcpEventBus` | [`orionis.mcp.contracts.manager`](../../contracts/manager.py) · [`orionis.mcp.contracts.event_bus`](../../contracts/event_bus.py) |
| `CallToolResult`, `ReadResourceResult`, `GetPromptResult` | [`orionis.mcp.protocol.results`](../../protocol/results.py) |
| `compile_server` | [`orionis.mcp.server.compiler`](../../server/compiler.py) |
| `McpTestClient`, `McpTestResponse` | [`orionis.test`](../../../test/__init__.py) |

## Registration and lifecycle

Use `Mcp` after the application providers have bound the manager. `web()` registers a fixed native HTTP POST route and returns its fluent builder. `local()` registers a name for STDIO. `servers()` returns tuples of transport, registration key, and server class.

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

The application finalizes route registration, dispatches native requests, and closes the manager through its runtime lifecycle. `startLocal()` runs the registered STDIO server. The change methods publish to subscribers of that registered server. See [HTTP and STDIO](transports-and-configuration.md) and [subscriptions](advanced-workflows.md).

## Declarations and request context

Subclass `Server` and list classes in its `tools`, `resources`, and `prompts` attributes. Declare `Tool[Input, Output]` or set its `input` and `output` class attributes. Define `handle()` to receive the validated fields or model and any annotated services. Use `shouldRegister()` for visibility and `authorize()` for access. See [typed tools](servers-and-tools.md) and [resources and prompts](resources-and-prompts.md).

`McpRequest` and its alias `McpContext` represent one call. Read the `identity` and `clientCapabilities` properties alongside `authentication`, `arguments`, `params`, `uri_variables`, `input_responses`, and `request_state`. The call's JSON values are snapshots. `native_request` exposes the underlying HTTP request on HTTP calls. Code that works on all transports can use the portable fields.

The public `McpConfig` type describes limits and allowed browser origins. Set the application `mcp` section before boot or pass a configuration to `McpTestClient` when testing limits. See [configuration and budgets](transports-and-configuration.md).

## Results and metadata

Use `McpResponse` builders for ordinary output. A tool with declared output validates its structured value against that contract. Use `error()` for a tool-level business failure. Prompt messages use the role helpers. The metadata helpers annotate the response or its items. See [content and serialization](responses-and-content.md).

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

`ContentAnnotations` and `ToolAnnotations` describe content and tool behavior. `Icon` records a display asset. `PromptArgument` declares a string argument, and `CacheHint` describes caching metadata. Treat these values as client-facing descriptions. Apply access rules through application authentication and handler hooks.

## Continuation, catalogs, and extensions

An `InputRequiredResult` carries `inputRequests` and optional `requestState`. The client retries with input responses in a new request. Use injected `McpState` for sealed continuation state when the application uses a supported AES-GCM encrypter. `Completion` carries values and optional `total` and `hasMore` metadata.

```text
seal(request: McpRequest, value: object, *, ttl: int = 300) -> str
open(request: McpRequest) -> object
```

```text
ToolCatalog(*tools: type[primitives_module.Tool], search_name: str = 'search_tools', execute_name: str = 'execute_tools')
```

`ToolCatalog` groups tool classes behind named search and execution tools with per-call access checks and bounds. `McpExtension` accepts keyword arguments `identifier`, `capabilities`, `methods`, `decoders`, and `schema_hook`. The extension identifier is negotiated on the call. See [advanced workflows](advanced-workflows.md).

## Testing without a listener

`McpTestClient` dispatches encoded protocol messages through the given container and declaration. It accepts either a server class or a compiled definition from `compile_server()`. Use `request()` for a finite exchange and iterate `stream()` for progress or subscriptions. Close live streams when the test has read enough. See [MCP testing](../../../test/docs/en/mcp-testing.md).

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

`McpTestResponse` exposes the final `message` and collected `notifications`. Use `assertOk()` to require a successful result without an RPC error or tool `isError` flag. Use `assertTextContains()` to check rendered text.
