# Native MCP servers

Declare typed tools, resources, and prompts as Python classes. Orionis compiles the registered declarations, validates each call, and resolves handlers in a container scope. Native HTTP and STDIO share the dispatcher with `McpTestClient`.

| Goal | Guide |
| --- | --- |
| Build a server and test its tools and access rules | [Servers and tools](servers-and-tools.md) |
| Publish a resource or prompt and list a catalog | [Resources and prompts](resources-and-prompts.md) |
| Return content, structured values, or metadata | [Responses and content](responses-and-content.md) |
| Register endpoints, select a transport, and configure limits | [Transports and configuration](transports-and-configuration.md) |
| Report progress, resume a call, subscribe, or add an extension | [Advanced workflows](advanced-workflows.md) |
| Look up public imports, signatures, and lifecycle methods | [API reference](api-reference.md) |

## Requirements

Orionis requires Python 3.14 or later. This checkout supports protocol revision `2026-07-28`. Use the application boot sequence for HTTP or STDIO registration. For testing a declaration, use `McpTestClient` with a container that supplies its dependencies.

See the [HTTP manual](../../../http/docs/en/README.md) for endpoint middleware, the [auth manual](../../../auth/docs/en/README.md) for access rules, and [MCP testing](../../../test/docs/en/mcp-testing.md) for in-process tests.

[Module index](../README.md) · [Español](../es/README.md) · [llms.txt](../llms.txt)
