# HTTP server and client

Orionis exposes one application-facing HTTP API over ASGI and RSGI. The kernel resolves routes and middleware in a request scope. A handler can read the normalized `Request` and return an ordinary response, a file, a stream, or server-sent events. WebSocket routes receive a `WebSocket` connection. Use `Http` for outbound calls.

## Where to start

| Goal | Guide |
| --- | --- |
| Follow a request through the kernel, container, and controller | [Request lifecycle](request-lifecycle.md) |
| Register HTTP or WebSocket routes, parameters, and groups | [Routing](routing.md) |
| Enable `/docs`, review visibility and export an HTTP contract | [OpenAPI](openapi.md) |
| Read metadata and body formats or validate incoming input | [Requests and validation](requests-and-validation.md) |
| Process forms, repeated fields, and temporary uploads | [Forms and uploads](forms-and-uploads.md) |
| Build responses, redirects, files, headers, and cookies | [Responses](responses.md) |
| Stream bytes or send server-sent events | [Streaming and SSE](streaming-and-sse.md) |
| Manage a WebSocket handshake, messages, and close | [WebSockets](websockets.md) |
| Configure middleware, host checks, CORS, CSRF, and limits | [Middleware and security](middleware-and-security.md) |
| Use health, error, or optional authentication routes | [Default responses](default-responses.md) |
| Configure an outbound profile, make a call, or test it with a fake | [Outbound HTTP client](http-client.md) |
| Look up a public import or signature | [API reference](api-reference.md) |

## Components and prerequisites

- `Route` registers HTTP and WebSocket endpoints. The kernel handles admission, policy, scoping, routing, dispatch, and cleanup.
- `Request`, the response classes, and `WebSocket` present application-level interfaces over the underlying transport. Some streaming and handshake capabilities depend on the adapter.
- `Http` and `IHttpManager` expose the outbound client. Configure it under `http_client`. Server policy belongs under `http`.

Orionis requires Python 3.14 or later. Use an initialized application for facades and container services. Standalone response and codec examples identify their own prerequisites.

Related manuals [Foundation](../../../foundation/docs/en/README.md) · [Sessions](../../../session/docs/en/README.md) · [Authentication](../../../auth/docs/en/README.md) · [Schemas](../../../schemas/docs/en/README.md) · [Views](../../../view/docs/en/README.md) · [Realtime](../../../realtime/docs/en/README.md).

[Module index](../README.md) · [Español](../es/README.md) · [llms.txt](../llms.txt)
