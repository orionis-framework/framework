# MCP in Orionis

`orionis.mcp` lets an Orionis application publish tools, resources, and prompts as typed Python declarations. The runtime compiles each registered server, dispatches independent calls through the container, and shares the server contract across native HTTP, STDIO, and the in-process test client.

This checkout accepts MCP protocol revision `2026-07-28`. Register servers through `Mcp` during application startup and apply access checks to the relevant operations.

| Topic | English | Español |
| --- | --- | --- |
| Module overview | [English manual](en/README.md) | [Manual en español](es/README.md) |
| Declare a server and test a typed tool | [Servers and tools](en/servers-and-tools.md) | [Servidores y herramientas](es/servers-and-tools.md) |
| Publish resources and prompts | [Resources and prompts](en/resources-and-prompts.md) | [Recursos y prompts](es/resources-and-prompts.md) |
| Return content, metadata, and structured output | [Responses and content](en/responses-and-content.md) | [Respuestas y contenido](es/responses-and-content.md) |
| Configure native HTTP and STDIO | [Transports and configuration](en/transports-and-configuration.md) | [Transportes y configuración](es/transports-and-configuration.md) |
| Report progress and handle continuation or subscriptions | [Advanced workflows](en/advanced-workflows.md) | [Flujos avanzados](es/advanced-workflows.md) |
| Find an import or signature | [API reference](en/api-reference.md) | [Referencia de API](es/api-reference.md) |

[llms.txt](llms.txt) gives coding agents the public entry points, protocol boundaries, and runnable examples.
