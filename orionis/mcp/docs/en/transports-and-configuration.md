# HTTP, STDIO, and configuration

## Register endpoints before startup

Put declarations in an AI route file, such as `routes/ai.py`, and select it at bootstrap with `app.withRouting(ai="routes/ai.py")`. The provider loads those files while booting the application. This example registers a greeting tool through an API route and an explicit local handle.

```python
from orionis.mcp import McpResponse, Server, Tool
from orionis.schemas import Schema
from orionis.support.facades import Mcp


class GreetInput(Schema):
    name: str


class GreetTool(Tool[GreetInput, str]):
    name = "greet"
    description = "Return a greeting."

    def handle(self, payload: GreetInput) -> McpResponse:
        return McpResponse.structured(f"Hello, {payload.name}!")


class ApplicationServer(Server):
    name = "Application"
    version = "1.0.0"
    tools = (GreetTool,)


Mcp.web("/mcp/application", ApplicationServer)
Mcp.local("application", ApplicationServer)
```

`Mcp.web(path, server)` returns a native POST route builder. Give it a fixed path and keep any route prefixes fixed. `Mcp.local(name, server)` registers a STDIO handle. A handle starts with an ASCII letter or digit, contains at most 128 characters, and allows ASCII letters, digits, periods, hyphens, and underscores. Run one registered handle per STDIO process. See [servers and tools](servers-and-tools.md) and the [API reference](api-reference.md).

## Send an HTTP request

This checkout supports MCP revision `2026-07-28`. Use the stateless `server/discover` method to get server metadata and capabilities. Each request includes its version and declared client capabilities.

| Input | Requirement |
| --- | --- |
| Method | `POST` for MCP messages. |
| `Content-Type` | Exactly one header with the media type `application/json`. |
| `Accept` | Explicitly include both `application/json` and `text/event-stream` with positive quality. |
| `MCP-Protocol-Version` and `MCP-Method` | Match `params._meta["io.modelcontextprotocol/protocolVersion"]` and the JSON-RPC `method`. |
| `MCP-Name` | Match `params.name` for `tools/call` or `prompts/get`, or `params.uri` for `resources/read`. |
| `MCP-Param-<name>` | Match present tool arguments annotated with `x-mcp-header` in the compiled input schema. These annotations apply to statically reachable primitive properties. |

Await this check in a test with the registered application running under its ASGI lifecycle. HTTPX's ASGI transport calls the application in process; it opens no listener. The `json=` argument supplies `Content-Type: application/json`.

```python
from httpx import ASGITransport, AsyncClient

from orionis import Application


async def check_http(app: Application) -> None:
    version = "2026-07-28"
    headers = {
        "Accept": "application/json, text/event-stream",
        "MCP-Protocol-Version": version,
        "MCP-Method": "tools/call",
        "MCP-Name": "greet",
    }
    body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "greet",
            "arguments": {"name": "Ada"},
            "_meta": {
                "io.modelcontextprotocol/protocolVersion": version,
                "io.modelcontextprotocol/clientCapabilities": {},
            },
        },
    }
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://127.0.0.1",
    ) as client:
        response = await client.post("/mcp/application", headers=headers, json=body)
    assert response.status_code == 200
    assert response.json()["result"]["structuredContent"] == "Hello, Ada!"
```

Finite replies use JSON. Streaming calls and subscriptions use SSE. HTTP notifications without a request ID receive an empty `202` after HTTP and envelope validation. The mirrored headers are required for requests with an ID. A resource's content MIME type remains within the JSON-RPC result. See [responses and content](responses-and-content.md) and [streaming and subscriptions](advanced-workflows.md).

## Protect the HTTP endpoint

Set `mcp.allowed_origins` to the serialized origins of your trusted browser clients. If a request supplies `Origin`, it must contain one exact match. Entries consist of scheme, host, and optional port. Use `[]` to reject all requests bearing an Origin header. Requests without that header are accepted by the Origin check. Apply the application's HTTP Host allowlist, CORS settings, and authentication independently. Attach API authentication middleware to the route builder for endpoints that require credentials, and use primitive authorization hooks to restrict individual operations.

The MCP endpoint policy checks Origin before the normal HTTP handler and applies it to preflight as well. It turns ordinary HTTP errors into protocol JSON and preserves headers such as `Allow` or `WWW-Authenticate` where applicable. With an allowed Origin and a matching HTTP CORS policy, the HTTP layer can answer preflight. Use the [HTTP security guide](../../../http/docs/en/middleware-and-security.md) and [authentication guide](../../../auth/docs/en/README.md) for the shared policies.

## Use STDIO

From the configured application root, list available handles or start the explicit `application` handle. The generators are `make:mcp-server`, `make:mcp-tool`, `make:mcp-resource`, and `make:mcp-prompt`.

```shell
orionis mcp:list
orionis mcp:start application
```

A client writes one UTF-8 JSON-RPC message per line to stdin. For example, send this discovery request followed by a newline.

```json
{"jsonrpc":"2.0","id":1,"method":"server/discover","params":{"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientCapabilities":{}}}}
```

Use stdout exclusively for protocol frames and stderr for diagnostics. Keep the two streams separate when launching the process. When calling the CLI inside Python, supply a stdout with a binary buffer. The transport reports a startup error if stdout is text-only or shares its buffer object with stderr.

STDIO supports cancellation notifications for active requests and shares the dispatcher with HTTP. A response is written and flushed as a complete line, including when the output stream writes only part of a line at a time. The transport reports an output that stops accepting bytes.

## Configure admission and limits

Pass overrides before bootstrap with `app.withConfigMcp(...)`, or edit [the stock app config](../../../../config/mcp.py). Core `McpConfig` reads its own defaults; the stock app uses the same environment variables and supplies the Orionis MCP Inspector origin when `CORS_ALLOW_ORIGINS` is unset. A supplied origin list is copied. The provider accepts a `McpConfig`, a configuration mapping, or `None` for defaults. Other types fail validation even if their value is falsy.

| Field | Environment variable | Default |
| --- | --- | --- |
| `max_request_size` | `MCP_MAX_REQUEST_SIZE` | `HTTP_MAX_BODY_SIZE` or 1 MiB |
| `max_concurrent_requests` | `MCP_MAX_CONCURRENT_REQUESTS` | `HTTP_MAX_CONCURRENT_REQUESTS` or 32 |
| `default_page_size` | `MCP_DEFAULT_PAGE_SIZE` | 50 |
| `max_page_size` | `MCP_MAX_PAGE_SIZE` | 100 |
| `max_response_size` | `MCP_MAX_RESPONSE_SIZE` | 4 MiB |
| `max_metadata_size` | `MCP_MAX_METADATA_SIZE` | 64 KiB |
| `subscription_buffer_size` | `MCP_SUBSCRIPTION_BUFFER_SIZE` | 64 |
| `max_subscriptions` | `MCP_MAX_SUBSCRIPTIONS` | 1024 |
| `max_resource_subscriptions` | `MCP_MAX_RESOURCE_SUBSCRIPTIONS` | 64 |
| `subscription_keepalive` | `MCP_SUBSCRIPTION_KEEPALIVE` | 15 seconds |
| `tool_search_max_results` | `MCP_TOOL_SEARCH_MAX_RESULTS` | 20 |
| `tool_search_max_calls` | `MCP_TOOL_SEARCH_MAX_CALLS` | 5 |
| `tool_search_max_output_bytes` | `MCP_TOOL_SEARCH_MAX_OUTPUT_BYTES` | 256 KiB |
| `allowed_origins` | `CORS_ALLOW_ORIGINS` | `[]` in core. The stock app supplies the Inspector origin. |

Numeric budgets must be positive, keepalive must be finite, and the default page size must fit the maximum. The HTTP endpoint's concurrency budget includes active response streams until they close. The HTTP layer still enforces its own request and concurrency limits. MCP returns `413` for an oversized request and `503` at capacity. The HTTP and CLI shutdown lifecycles run the manager's registered shutdown hook.

Implementation and tests include the [manager](../../manager.py), [HTTP transport](../../transport/http.py), [header validation](../../transport/headers.py), [STDIO transport](../../transport/stdio.py), [HTTP endpoint policy tests](../../../../tests/mcp/transport/test_kernel_policy.py), and [STDIO tests](../../../../tests/mcp/transport/test_stdio.py).

[Module index](README.md) · [Español](../es/transports-and-configuration.md)
