# Resources, URI templates, and prompts

Use `Resource` to publish content at an application URI. Use `Prompt` to build reusable messages with user or assistant roles. Register those classes on `Server.resources` and `Server.prompts`.

## Read a parameterized resource

Declare one absolute `uri` or one `uri_template`. Exact URI registrations take precedence over templates. The handler can receive a decoded template variable through a parameter with the same name and a type annotation. An injected `McpRequest` also exposes `uri` and `uri_variables`.

```python
import asyncio
import json

from orionis.container.container import Container
from orionis.mcp import McpRequest, McpResponse, Resource, Server
from orionis.test import McpTestClient


class CatalogItemResource(Resource):
    uri_template = "catalog://items/{item_id}"
    mime_type = "application/json"

    def handle(self, item_id: str, request: McpRequest) -> McpResponse:
        assert request.uri is not None
        assert request.uri_variables["item_id"] == item_id
        return McpResponse.resource(request.uri, {"id": item_id}, self.mime_type)


class DirectoryServer(Server):
    name = "Directory"
    resources = (CatalogItemResource,)


async def example() -> None:
    client = McpTestClient(Container(), DirectoryServer)
    listing = await client.request("resources/templates/list")
    listing.assertOk()
    template = listing.message["result"]["resourceTemplates"][0]
    assert template["uriTemplate"] == "catalog://items/{item_id}"

    uri = "catalog://items/caf%C3%A9"
    response = await client.request("resources/read", {"uri": uri})
    response.assertOk()
    item = response.message["result"]["contents"][0]
    assert item["uri"] == uri
    assert json.loads(item["text"]) == {"id": "café"}


asyncio.run(example())
```

Orionis expands URI templates with `uritemplate`. It can invert simple variable expressions such as `{item_id}` automatically. For an expression that needs an explicit inverse, implement a synchronous static or class method `match(uri)` that returns a mapping of variables or `None`. Orionis verifies each candidate by expanding the template again. Prefix modifiers require scalar values.

Publish catalog metadata with `name`, `title`, `description`, `mime_type`, `icons`, `meta`, `size`, `cache`, and `annotations` as needed. The handler decides how to resolve the URI into content. For protected records, check the caller's access to the decoded resource before returning data.

## Get a prompt and offer completions

Declare each named string argument with `PromptArgument`. `required=True` requires the key to be present. Unknown arguments and non-string values are rejected. A prompt handler can return one or more `McpResponse` values with `asUser()` or `asAssistant()`. The client decides how to use the returned messages.

```python
import asyncio

from orionis.container.container import Container
from orionis.mcp import (
    Completion,
    McpConfig,
    McpResponse,
    Prompt,
    PromptArgument,
    Server,
)
from orionis.test import McpTestClient


class ExplainPrompt(Prompt):
    arguments = (PromptArgument(name="topic", required=True),)

    def handle(self, topic: str) -> McpResponse:
        return McpResponse.text(f"Explain {topic}.").asUser()

    def complete(self) -> Completion:
        return Completion(values=("routes", "resources"))


class SummaryPrompt(Prompt):
    def handle(self) -> McpResponse:
        return McpResponse.text("Summarize the example.").asAssistant()


class GuideServer(Server):
    name = "Guide"
    prompts = (ExplainPrompt, SummaryPrompt)


async def example() -> None:
    client = McpTestClient(Container(), GuideServer, McpConfig(default_page_size=1))
    first = await client.request("prompts/list")
    first.assertOk()
    page = first.message["result"]
    assert page["prompts"][0]["name"] == "explain"
    next_page = await client.request("prompts/list", {"cursor": page["nextCursor"]})
    next_page.assertOk()
    assert next_page.message["result"]["prompts"][0]["name"] == "summary"

    prompt = await client.request(
        "prompts/get", {"name": "explain", "arguments": {"topic": "routes"}}
    )
    prompt.assertOk()
    assert prompt.message["result"]["messages"][0]["role"] == "user"

    result = await client.request(
        "completion/complete",
        {
            "ref": {"type": "ref/prompt", "name": "explain"},
            "argument": {"name": "topic", "value": "r"},
        },
    )
    result.assertOk()
    assert result.message["result"]["completion"]["values"] == ["routes", "resources"]


asyncio.run(example())
```

Define `complete()` on a prompt or resource template to supply suggestions. It can return `Completion`, a list of strings, or a tuple of strings with up to 100 values. Reference a prompt by name or a resource by its template URI. The dispatcher validates the argument names and applies the primitive's access hooks before invoking `complete()`. Inject `McpRequest` to read the requested argument, prefix, and optional context in `request.params`.

## Follow paginated listings

Use `tools/list`, `resources/list`, `resources/templates/list`, or `prompts/list`. The configured `default_page_size` bounds each page. Continue with the returned `nextCursor` until it is absent. Each cursor belongs to its listing method. Catalog visibility and authorization are evaluated again for each page and read, so changing the caller or the underlying policy can change what is visible.

[API reference](api-reference.md) · [Tool declarations](servers-and-tools.md) · [Responses and content](responses-and-content.md) · [Index](README.md) · [Español](../es/resources-and-prompts.md)

[Server declarations](../../server/primitives.py) · [URI matcher](../../server/templates.py) · [Dispatcher](../../dispatcher.py) · [Template tests](../../../../tests/mcp/server/test_templates.py) · [Dispatcher tests](../../../../tests/mcp/test_dispatcher.py)
