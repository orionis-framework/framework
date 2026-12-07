# Servers and typed tools

Define a `Server` subclass and put `Tool`, `Resource`, or `Prompt` classes in its declaration tuples. The manager compiles the declarations and handler signatures before serving calls. The dispatcher builds handlers in the active request scope. Keep per-call data in the handler or scoped services.

## Call a tool without opening a socket

The example uses a typed payload, an injected request, and an application-owned access policy. `McpTestClient` exercises JSON-RPC serialization and the native dispatcher in memory.

```python
import asyncio

from orionis.container.container import Container
from orionis.mcp import McpRequest, McpResponse, Server, Tool, ToolAnnotations
from orionis.schemas import Schema
from orionis.test import McpTestClient


class GreetingInput(Schema):
    name: str


class GreetingPolicy:
    def __init__(self, allowed: bool) -> None:
        self.allowed = allowed


class GreetingTool(Tool[GreetingInput, str]):
    name = "greet"
    description = "Return a greeting."
    annotations = ToolAnnotations(read_only=True, destructive=False)

    def authorize(self, policy: GreetingPolicy) -> bool:
        return policy.allowed

    def handle(self, payload: GreetingInput, request: McpRequest) -> McpResponse:
        assert request.method == "tools/call"
        return McpResponse.structured(f"Hello, {payload.name}!")


class DemoServer(Server):
    name = "Demo"
    tools = (GreetingTool,)


async def example() -> None:
    app = Container()
    policy = GreetingPolicy(allowed=True)
    app.instance(GreetingPolicy, policy)
    client = McpTestClient(app, DemoServer)
    result = await client.tool("greet", {"name": "Ada"})
    result.assertOk()
    result.assertTextContains("Hello, Ada!")

    policy.allowed = False
    listing = await client.request("tools/list")
    listing.assertOk()
    assert listing.message["result"]["tools"] == []
    denied = await client.tool("greet", {"name": "Ada"})
    assert "error" in denied.message


asyncio.run(example())
```

Use an explicit `name` when clients depend on it. Inferred names remove the primitive suffix and convert the class name to kebab case. Explicit names accept 1 to 128 ASCII letters, digits, periods, underscores, or hyphens. The compiler validates metadata and rejects duplicate tool names.

## Input, output, and injection

- Declare types with `Tool[Input, Output]` or with the class attributes `input` and `output`. A declared input describes an object. When the tool has no input declaration, send empty arguments.
- Give `handle()` a runtime annotation for its payload and any required injectable dependencies. The invocation plan binds at most one typed payload. It binds `McpRequest`, `IAuthenticationContext`, and container dependencies separately from client arguments. A native HTTP `Request` or `IRequest` requires an HTTP call.
- Synchronous and asynchronous handlers are supported. The validator applies schema rules and explicit `Coerce` markers, including within nullable types, collections, and native `msgspec.Struct` wrappers. Keep required service annotations resolvable at runtime.
- Return `McpResponse` for content and `McpResponse.structured(value)` for typed data. Declare an output type that matches the structured value. The native dispatcher also accepts a list or tuple of content responses and validates explicit protocol results. See [responses and content](responses-and-content.md).

An invalid tool payload yields a tool result with `isError=true`. Use `McpResponse.error(message)` for an expected application failure. Unexpected execution failures use a sanitized message.

## Visibility and authorization

Define `shouldRegister()` when a declaration's availability varies with the request. Define `authorize()` to check permission. Both hooks can receive injected context and services. The dispatcher filters listings through those hooks and runs them again for direct calls. Access checks precede payload conversion and handler execution.

For protected data, make the authorization decision from trusted application policy and `request.authentication` or `request.identity`. Request input mappings are detached, read-only snapshots. `request.clientCapabilities` contains the current call's declarations. `ToolAnnotations` advertises behavior to clients. Application policy still controls access.

## Register the application server

Import `Mcp` from `orionis.support.facades`. Register `Mcp.local("demo", DemoServer)` or `Mcp.web("/mcp/demo", DemoServer)` in an AI route file configured through `app.withRouting(ai=...)`. The same server declaration can be reused for each transport. See [transports and configuration](transports-and-configuration.md) for startup and endpoint policy.

[API reference](api-reference.md) · [Resources and prompts](resources-and-prompts.md) · [Index](README.md) · [Español](../es/servers-and-tools.md)

[Server declarations](../../server/primitives.py) · [Compiler](../../server/compiler.py) · [Invoker](../../invoker.py) · [Dispatcher](../../dispatcher.py) · [Dispatcher tests](../../../../tests/mcp/test_dispatcher.py)
