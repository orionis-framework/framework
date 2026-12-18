# Orionis HTTP

`orionis.http` handles incoming HTTP and WebSocket traffic over ASGI and RSGI and provides an application-managed client for outgoing HTTP requests.

On the server, the application loads routes, the kernel applies request policies and opens a scope, and adapters normalize input and write responses. The outbound client builds independent requests and applies configured origin, resource, and timeout policies before using a connection pool.

| Topic | English | Español |
| --- | --- | --- |
| Module overview | [English manual](en/README.md) | [Manual en español](es/README.md) |
| Request lifecycle | [Lifecycle and controllers](en/request-lifecycle.md) | [Ciclo de petición y controladores](es/request-lifecycle.md) |
| Route declaration | [Routes and groups](en/routing.md) | [Rutas y grupos](es/routing.md) |
| OpenAPI 3.2.1 | [Enable `/docs` and export contracts](en/openapi.md) | [Activar `/docs` y exportar contratos](es/openapi.md) |
| Input and validation | [Request input](en/requests-and-validation.md) | [Entrada y validación](es/requests-and-validation.md) |
| Multipart and temporary files | [Forms and uploads](en/forms-and-uploads.md) | [Formularios y archivos](es/forms-and-uploads.md) |
| Response bodies and headers | [Responses](en/responses.md) | [Respuestas](es/responses.md) |
| Progressive responses | [Streaming and SSE](en/streaming-and-sse.md) | [Streaming y SSE](es/streaming-and-sse.md) |
| Bidirectional connections | [WebSockets](en/websockets.md) | [WebSocket](es/websockets.md) |
| Request policies | [Middleware and security](en/middleware-and-security.md) | [Middleware y seguridad](es/middleware-and-security.md) |
| Framework endpoints | [Default routes and responses](en/default-responses.md) | [Rutas y respuestas predeterminadas](es/default-responses.md) |
| External integrations | [Outbound client](en/http-client.md) | [Cliente HTTP saliente](es/http-client.md) |
| Imports and signatures | [API reference](en/api-reference.md) | [Referencia de API](es/api-reference.md) |

[llms.txt](llms.txt) gives coding agents the entry points, protocol boundaries, and runnable examples.
