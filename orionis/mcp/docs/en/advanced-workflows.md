# Progress, continuation, subscriptions, and extensions

Use the [response builders](responses-and-content.md) for a final result. Use streamed progress, additional-input results, and subscriptions when the client needs updates during or between independent requests.

## Report progress before the final result

An asynchronous generator can yield `McpResponse.progress()` updates followed by content. Put a string or integer `progressToken` in the request's `_meta` to receive `notifications/progress`. Without a token the dispatcher suppresses those updates. Emitted progress values must be finite and strictly increasing. Other yielded values are buffered for the final result within `MCP_MAX_RESPONSE_SIZE`. Release owned resources in `finally` and let cancellation propagate.

```python
import asyncio

from orionis.container.container import Container
from orionis.mcp import McpResponse, Server, Tool
from orionis.test import McpTestClient


class ReportTool(Tool):
    name = "report"

    async def handle(self):
        yield McpResponse.progress(0, total=2, message="Starting")
        yield McpResponse.progress(2, total=2, message="Ready")
        yield McpResponse.text("Report ready")


class Reports(Server):
    name = "Reports"
    version = "1.0.0"
    tools = (ReportTool,)


async def main():
    client = McpTestClient(Container(), Reports)
    silent = await client.tool("report")
    silent.assertTextContains("Report ready")
    assert silent.notifications == ()

    response = await client.request(
        "tools/call", {"name": "report"}, meta={"progressToken": "report-1"}
    )
    response.assertTextContains("Report ready")
    assert [item["params"]["progress"] for item in response.notifications] == [0, 2]


asyncio.run(main())
```

## Request input and continue on a new call

Tools, resources, and prompts can return `InputRequiredResult(inputRequests=..., requestState=...)` as an interim result. The client resolves the named requests and calls the original method again using `inputResponses` and any returned `requestState`. Each call starts with its own scope. Announce capabilities in the current request's `_meta` using `io.modelcontextprotocol/clientCapabilities`.

- `elicitation/create` supports a form or a URL. Forms accept flat objects with primitive fields and string-enum multiselect arrays. Advertise `elicitation.form` or `elicitation.url` as appropriate.
- `sampling/createMessage` and `roots/list` remain available as deprecated compatibility methods for clients advertising the corresponding capabilities.
- Validate the input response key, action, and contents in the handler. The dispatcher checks response shapes. Application validation establishes whether a response satisfies the expected decision and application rules.

The following tool asks for a label and returns it without performing an external operation.

```python
import asyncio
from collections.abc import Mapping

from orionis.container.container import Container
from orionis.mcp import InputRequiredResult, McpRequest, McpResponse, Server, Tool
from orionis.mcp.protocol.constants import CLIENT_CAPABILITIES
from orionis.test import McpTestClient


class LabelTool(Tool):
    name = "label"

    def handle(self, request: McpRequest):
        if request.input_responses:
            response = request.input_responses.get("choice")
            if not isinstance(response, Mapping) or response.get("action") != "accept":
                return McpResponse.text("No label selected")
            content = response.get("content")
            label = content.get("label") if isinstance(content, Mapping) else None
            if not isinstance(label, str) or not label.strip() or len(label) > 32:
                return McpResponse.error("Choose a label between 1 and 32 characters")
            return McpResponse.text(f"Label: {label.strip()}")

        return InputRequiredResult(
            inputRequests={
                "choice": {
                    "method": "elicitation/create",
                    "params": {
                        "message": "Choose a label",
                        "requestedSchema": {
                            "type": "object",
                            "properties": {
                                "label": {"type": "string", "maxLength": 32}
                            },
                            "required": ["label"],
                        },
                    },
                }
            }
        )


class Labels(Server):
    name = "Labels"
    version = "1.0.0"
    tools = (LabelTool,)


async def main():
    client = McpTestClient(Container(), Labels)
    capabilities = {CLIENT_CAPABILITIES: {"elicitation": {"form": {}}}}
    first = await client.request("tools/call", {"name": "label"}, meta=capabilities)
    assert first.message["result"]["resultType"] == "input_required"
    second = await client.request(
        "tools/call",
        {
            "name": "label",
            "inputResponses": {
                "choice": {"action": "accept", "content": {"label": "Draft"}}
            },
        },
        meta=capabilities,
        request_id=2,
    )
    second.assertTextContains("Label: Draft")


asyncio.run(main())
```

Inject `McpState` to protect trusted continuation data. Use `seal(request, value, ttl=300)` and return the token in `requestState`. On retry use `open(request)` before reading protected values. Set `app.cipher` to AES-128-GCM or AES-256-GCM. Workers that can handle the same retry need matching app keys and ciphers. The token binds the data to its expiry, principal, trusted server, method, target, and arguments. Use application-level idempotency for durable effects.

## Subscribe to changes

Enable `Server.list_changed` for catalog changes and `Server.resource_subscriptions` for resource updates. The client calls `subscriptions/listen` with `notifications` containing the desired filters. The stream first sends `notifications/subscriptions/acknowledged` with the accepted filters. The subscription ID correlates with the original request ID.

| Request filter | Published event |
| --- | --- |
| `toolsListChanged: true` | `notifications/tools/list_changed` |
| `promptsListChanged: true` | `notifications/prompts/list_changed` |
| `resourcesListChanged: true` | `notifications/resources/list_changed` |
| `resourceSubscriptions: ["demo://status"]` | `notifications/resources/updated` for accepted URIs |

For a registered server, call `await Mcp.toolsChanged(ServerClass)`, `promptsChanged()`, `resourcesChanged()`, or `resourceUpdated(ServerClass, uri)` after the corresponding change. Resource subscriptions check access at admission and again on each update. A denied update is omitted while other filters remain active.

HTTP delivers subscription notifications over SSE with keepalives. STDIO delivers newline-delimited JSON messages. Default subscriptions are process-local and each new listener starts with an empty buffer. The event bus coalesces duplicate pending changes and closes an overloaded listener when a distinct change arrives at capacity. Use `McpTestClient.stream(...)` in local tests, then close the stream when finished. The request scope stays active until the stream ends or closes.

## Search and call a tool catalog

Use `Server.tools = (ToolCatalog(ToolA, ToolB),)` to publish a searchable catalog in place of individual tool entries. The default names are `search_tools` and `execute_tools`; choose other names with `search_name` and `execute_name`. Search accepts a query and a result limit. It applies request access rules and returns metadata and schemas for the matches.

```python
import asyncio

from orionis.container.container import Container
from orionis.mcp import McpResponse, Server, Tool, ToolCatalog
from orionis.test import McpTestClient


class UnitsTool(Tool):
    name = "units"
    description = "Describe inventory measurement units."

    def handle(self):
        return McpResponse.text("Inventory is counted in items.")


class Inventory(Server):
    name = "Inventory"
    version = "1.0.0"
    tools = (ToolCatalog(UnitsTool),)


async def main():
    client = McpTestClient(Container(), Inventory)
    found = await client.tool("search_tools", {"query": "inventory", "limit": 1})
    found.assertOk()
    assert found.message["result"]["structuredContent"]["tools"][0]["name"] == "units"

    batch = await client.tool("execute_tools", {"calls": [{"name": "units"}]})
    batch.assertOk()
    results = batch.message["result"]["structuredContent"]["results"]
    assert (
        results[0]["result"]["content"][0]["text"] == "Inventory is counted in items."
    )


asyncio.run(main())
```

Send catalog calls through `execute_tools`. Calls run sequentially and stop at the first tool error. Intermediate notifications from nested streamed tools are consumed by the catalog. Orionis bounds the batch and its output. If the tool requires additional input, use a single-entry `calls` list through `execute_tools` for the continuation. Treat earlier operations in a failed batch as already attempted.

## Add a negotiated protocol method

Declare a `McpExtension` in `Server.extensions` with a namespaced identifier, handler mapping, and one typed `msgspec.json.Decoder` for each method. The server advertises the extension's capabilities through discovery. The client lists the identifier under `extensions` in its request capabilities. Give custom request and result structs the common protocol fields by deriving from `RequestParams` and `CompleteResult`.

```python
import asyncio

import msgspec

from orionis.container.container import Container
from orionis.mcp import McpExtension, McpRequest, Server
from orionis.mcp.protocol.constants import CLIENT_CAPABILITIES
from orionis.mcp.protocol.requests import RequestParams
from orionis.mcp.protocol.results import CompleteResult
from orionis.test import McpTestClient


class CountParams(RequestParams, frozen=True, kw_only=True):
    count: int


class CountResult(CompleteResult, frozen=True, kw_only=True):
    doubled: int


def double_count(request: McpRequest, params: CountParams) -> CountResult:
    return CountResult(doubled=2 * params.count)


class Counter(Server):
    name = "Counter"
    version = "1.0.0"
    extensions = (
        McpExtension(
            identifier="example.org/counting",
            methods={"example.org/double": double_count},
            decoders={"example.org/double": msgspec.json.Decoder(CountParams)},
        ),
    )


async def main():
    client = McpTestClient(Container(), Counter)
    response = await client.request(
        "example.org/double",
        {"count": 4},
        meta={CLIENT_CAPABILITIES: {"extensions": {"example.org/counting": {}}}},
    )
    response.assertOk()
    assert response.message["result"]["doubled"] == 8


asyncio.run(main())
```

A schema hook may add extension metadata. Keep names, standard fields, schemas, MIME declarations, and reserved keys under the compiled protocol contract. Apply required application authorization inside an extension handler.

Sources and checks [Dispatcher](../../dispatcher.py) · [Continuation validation](../../protocol/mrtr.py) · [Sealed state](../../state.py) · [Event bus](../../subscriptions/event_bus.py) · [Catalog](../../server/catalog.py) · [Extensions](../../server/extension.py) · [Dispatcher tests](../../../../tests/mcp/test_dispatcher.py) · [Event tests](../../../../tests/mcp/test_event_bus.py).

[API reference](api-reference.md) · [Transports and limits](transports-and-configuration.md) · [Module index](README.md) · [Español](../es/advanced-workflows.md)
