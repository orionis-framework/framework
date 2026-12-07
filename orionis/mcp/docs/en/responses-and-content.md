# MCP results, content, and metadata

Use [`McpResponse`](api-reference.md) to build content for a tool, resource, or prompt. Builders are independent of the transport. `withMeta()`, `withContentMeta()`, `withAnnotations()`, `asUser()`, and `asAssistant()` return a new response. Treat the values inside a response as read-only when sharing or reusing it.

## Return typed tool output

Use `McpResponse.structured(value)` for a JSON value that should be available to the client as `structuredContent`. The builder also generates a JSON text block. A tool may return several content blocks, with at most one structured value. For a tool with a declared output type, the dispatcher validates and normalizes successful structured output before encoding the result.

This test uses the in-memory dispatcher. The output schema explicitly allows conversion of the count. The generated JSON text reflects that conversion and preserves its annotations and metadata. The application-authored text stays unchanged.

```python
import asyncio

import msgspec

from orionis.container.container import Container
from orionis.mcp import ContentAnnotations, McpResponse, Server, Tool
from orionis.schemas import Schema
from orionis.schemas.fields import Field
from orionis.schemas.metadata import Coerce
from orionis.test import McpTestClient


class CountOutput(Schema):
    count: Field[int, Coerce()]


class CountTool(Tool[object, CountOutput]):
    name = "count"

    def handle(self) -> tuple[McpResponse, McpResponse]:
        return (
            McpResponse.text("Inventory count"),
            McpResponse.structured({"count": "7"})
            .withMeta({"example.org/source": "inventory"})
            .withContentMeta({"example.org/unit": "items"})
            .withAnnotations(ContentAnnotations(audience=("assistant",), priority=0.8)),
        )


class CountServer(Server):
    name = "Inventory"
    version = "1.0.0"
    tools = (CountTool,)


async def main():
    result = await McpTestClient(Container(), CountServer).tool("count")
    result.assertOk()
    wire = result.message["result"]
    assert wire["structuredContent"] == {"count": 7}
    assert wire["content"][0]["text"] == "Inventory count"
    assert msgspec.json.decode(wire["content"][1]["text"]) == {"count": 7}
    assert wire["content"][1]["_meta"]["example.org/unit"] == "items"


asyncio.run(main())
```

The JSON builders normalize framework schemas, `msgspec.Struct` values, dataclasses, enums, dates, UUIDs, and decimals through msgspec. Use string object keys and finite numbers. Nested raw binary data needs an explicit representation. If you construct a low-level `CallToolResult`, declared output validation still applies to a successful result, and its text blocks remain application-owned.

## Encode embedded resources

```python
import base64

import msgspec

from orionis.mcp import McpResponse

value = {"ready": True, "count": 2}
json_result = McpResponse.resource("demo://status", value, "application/json")
packed = McpResponse.resource("demo://status", value, "application/msgpack")
assert msgspec.json.decode(json_result.content[0].resource.text) == value
assert (
    msgspec.msgpack.decode(base64.b64decode(packed.content[0].resource.blob)) == value
)
```

| Declared MIME | Embedded representation |
| --- | --- |
| `application/json` or an `application/*+json` subtype | JSON text. A supplied string is retained as text. |
| `application/msgpack`, `application/x-msgpack`, `application/vnd.msgpack`, or an `application/*+msgpack` subtype | Base64 blob containing MessagePack. A supplied string is encoded as a MessagePack string value. |
| Other MIME types | Supply the encoded content as text or a binary buffer. |
| Omitted | Structured values use JSON. Existing text or binary buffers keep their representation. |

MIME matching ignores case and parameters, and an explicit declaration is preserved. A binary buffer is Base64-encoded as a blob without additional JSON or MessagePack serialization. The resource MIME describes the embedded content. Both transports use JSON-RPC JSON for the surrounding message.

When a `Resource` returns `text()` or `structured()`, `resources/read` applies the declaration's `mime_type`. For MessagePack, it encodes the native structured value when one is present. An explicit `resource()` result keeps its own URI, MIME, and payload. A resource read accepts text and embedded resource blocks. Use the [resource guide](resources-and-prompts.md) to declare read handlers.

## Choose content blocks and errors

Use `text()` for plain text and `image()` or `audio()` for raw bytes with an explicit MIME type. The binary builders Base64-encode their bytes. `resourceLink()` publishes a URI and name for a client to follow. Use `resource()` to include the payload in the result itself. A prompt's `asUser()` and `asAssistant()` select the role of its content blocks.

Use `error(message)` for an expected business failure in a tool. The JSON-RPC response contains a tool result with `isError` set to true. Invalid parameters, denied access, and other protocol failures use the dispatcher's error path. Keep user-facing error text free of internal details.

## Set metadata and caching hints

- `withMeta()` adds result-level `_meta`. `withContentMeta()` adds metadata to each content block. When combining response builders, use consistent values for any repeated result metadata key.
- Use namespaced application metadata such as `example.org/source`. Metadata must be finite JSON with valid keys. Reserved protocol metadata belongs to the dispatcher. `MCP_MAX_METADATA_SIZE` bounds request and result metadata. The final response budget also accounts for encoded content.
- `ContentAnnotations` supplies audience, priority between 0 and 1 inclusive, and last-modified hints. `Icon` takes an HTTPS or data URI reference, which Orionis leaves for the client to interpret.
- `CacheHint(ttl_ms=..., scope="private")` describes client caching. A TTL is a nonnegative integer in milliseconds. Use `public` only for content safe to share across principals. For resource reads with continuation input or state, the dispatcher uses zero TTL and private scope.

Sources and checks [Response builders](../../responses.py) · [Normalization](../../normalization.py) · [Protocol metadata](../../protocol/metavalidation.py) · [Response tests](../../../../tests/mcp/test_responses.py) · [Budget tests](../../../../tests/mcp/test_audit_edges.py).

[Module index](README.md) · [Español](../es/responses-and-content.md)
