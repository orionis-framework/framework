# Testing MCP tools in process

[Manual](README.md) · [Español](../es/mcp-testing.md)

The MCP client sends encoded JSON-RPC through the real dispatcher and opens a new scope for each call. It integrates the protocol and container without sockets. It does not replace testing an HTTP proxy, allowed origin, or stdio transport. The following server declaration belongs in the test module and runs through the Orionis runner.

`assertOk()` requires an object result and rejects missing or malformed results, JSON-RPC errors, and tool results with `isError=True`. `assertTextContains()` matches only content blocks whose type is `text` and whose text value is a string; unrelated or malformed content cannot satisfy the assertion.

## Client API

Import `McpTestClient`, `McpTestResponse` and `TestCase` from `orionis.test`.
`await self.mcp(server, config=None, *, app=None)` uses the current application
unless given a container. Alternatively, `McpTestClient(app, server, config=None)`
constructs the client synchronously. Pass a server **class** or a
`CompiledMcpServer`; an already compiled server is reused. Omitting `config`
creates `McpConfig()`, not a copy of the running server's configuration.

| Call | Result |
| --- | --- |
| `await client.tool(name, arguments=None)` | `McpTestResponse` for `tools/call`. Omitted arguments become `{}`. |
| `await client.request(method, params=None, *, meta=None, request_id=1)` | Consume the finite exchange. `message` is the last non-notification object, or `{}` if none; `notifications` is an ordered tuple of messages with a `method` key. |
| `client.stream(method, params=None, *, meta=None, request_id=1)` | Async iterator of individual decoded JSON-RPC messages. Use `async for` or `anext`, **not** `await client.stream(...)`. |

`request_id` accepts an integer or string. Both lower-level calls supply the
MCP protocol version and empty client capabilities in `params._meta`;
`meta` can override them for protocol tests. Send JSON-encodable values.
Protocol errors may be **returned in `message`**, not raised by `request`.
Call `assertOk()` to require success; use `assertTextContains(text)`
separately because it checks content, not success. Both return `None` or
raise `AssertionError`; do not chain them.

### Exercise a real MCP tool

```python
from orionis.mcp import McpResponse, Server, Tool
from orionis.schemas import Schema
from orionis.test import TestCase


class GreetingInput(Schema):
    name: str


class HelloTool(Tool[GreetingInput]):
    name = "hello"

    def handle(self, payload: GreetingInput) -> McpResponse:
        return McpResponse.text(f"Hello, {payload.name}")


class GreetingServer(Server):
    name = "greetings"
    tools = (HelloTool,)
    list_changed = True


class TestGreetingServer(TestCase):
    async def testHello(self) -> None:
        client = await self.mcp(GreetingServer)
        response = await client.tool("hello", {"name": "Ada"})
        response.assertOk()
        response.assertTextContains("Hello, Ada")
        self.assertEqual(response.notifications, ())
```

### Close a subscription after the first notification

In the same test module, use a finite deadline and close the generator on
early exit. The request scope stays active across yields until the iterator
is exhausted or closed. Reuse one client for interactions that must share
its in-memory event bus; separate clients do not share subscriptions.

```python
import asyncio
from contextlib import aclosing
from orionis.mcp.protocol.constants import SUBSCRIPTION_ID


class TestGreetingSubscription(TestCase):
    async def testSubscriptionId(self) -> None:
        client = await self.mcp(GreetingServer)
        async with (
            asyncio.timeout(5),
            aclosing(
                client.stream(
                    "subscriptions/listen",
                    {"notifications": {"toolsListChanged": True}},
                    request_id="watch-tools",
                )
            ) as messages,
        ):
            first = await anext(messages)
            self.assertEqual(first["params"]["_meta"][SUBSCRIPTION_ID], "watch-tools")
```

For a pure assertion test no application is needed:

```python
from orionis.test import McpTestResponse

response = McpTestResponse({"jsonrpc": "2.0", "id": 1, "result": {}})
response.assertOk()
assert response.notifications == ()
```

## Evidence and next steps

[mcp.py](../../clients/mcp.py) · [case.py](../../cases/case.py)

[Return to the module index](README.md).
