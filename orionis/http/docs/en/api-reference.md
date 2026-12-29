# HTTP API reference

[Module index](README.md) · [Español](../es/api-reference.md)

## Imports

| Area | Public names | Import from |
| --- | --- | --- |
| Incoming request | `Request` | [`orionis.http`](../../__init__.py) |
| Response types and factory | `Response`, `HttpResponse`, `JSONResponse`, `HTMLResponse`, `PlainTextResponse`, `RedirectResponse`, `FileResponse`, `ResponseTemplate`, `StreamingResponse`, `EventStreamResponse`, `ResponseFactory`, `response` | [`orionis.http`](../../__init__.py) |
| Server-sent events | `ServerSentEvent` | [`orionis.http`](../../__init__.py) |
| WebSocket | `WebSocket`, `WebSocketDisconnected`, `WebSocketMessage`, `WebSocketMessageType`, `WebSocketState` | [`orionis.http`](../../__init__.py) |
| Middleware | `BaseMiddleware`, `NextCallable`, `WebSocketMiddleware`, `WebSocketNext` | [`orionis.http`](../../__init__.py) |
| Facades | `Route`, `Http` | [`orionis.support.facades`](../../../support/facades/__init__.py) |
| HTTP status and close codes | `HTTPStatus`, `WebSocketStatus` | [`orionis.http.enums.status`](../../enums/status.py) |
| Controller | `BaseController` | [`orionis.http.base.controller`](../../base/controller.py) |
| Forms | `FormData` | [`orionis.http.payload.form_data`](../../payload/form_data.py) |
| Uploads | `UploadedFile` | [`orionis.http.payload.uploaded_file`](../../payload/uploaded_file.py) |
| Outbound service and values | `IHttpManager`, `HttpManager`, `PendingRequest`, `ClientResponse` | [`orionis.http.client`](../../client/__init__.py) |
| Outbound errors | `HttpClientException` and subclasses | [`orionis.http.client.exceptions`](../../client/exceptions.py) |

`Route` registers server routes. `Http` builds outbound requests. The two facades resolve different services.

## Route and FluentRoute

```text
get(path: str, action: RouteAction | None = None) -> FluentRoute
post(path: str, action: RouteAction | None = None) -> FluentRoute
put(path: str, action: RouteAction | None = None) -> FluentRoute
patch(path: str, action: RouteAction | None = None) -> FluentRoute
delete(path: str, action: RouteAction | None = None) -> FluentRoute
query(path: str, action: RouteAction | None = None) -> FluentRoute
view(path: str, view: str) -> FluentRoute
websocket(path: str, action: RouteAction | None = None) -> FluentRoute
hub(path: str, hub: type[Hub], *, protocol: str = 'json') -> FluentRoute
auth(login_controller: type | None = None, register_controller: type | None = None, forgot_password_controller: type | None = None) -> None
fallback(action: RouteAction) -> None
group(*, prefix: str | None = None, middleware: MiddlewareInput | None = None, without_middleware: MiddlewareInput | None = None, routes: Sequence[FluentRoute | RouteGroup] | None = None, public: bool | None = None) -> RouteGroup
export() -> RouterExport
```

Use the `Route` facade in the application's route files. A controller action can be declared as `[Controller, "method"]`. Accept named path parameters as keyword arguments in the action. `websocket()` and `hub()` register connection routes. `fallback()` selects a handler for unmatched HTTP routes. Call `auth()` in the desired web route file to opt into the built-in authentication routes. See [Routing](routing.md) and the [router facade stub](../../../support/facades/router.pyi).

```text
action(controller: type, handler: str) -> Self
name(name: str) -> Self
pageForm(*, back: str, precognition: bool = False) -> Self
document(*, summary=None, description=None, tags=(), deprecated=None,
         operation_id=None, visibility=None, parameters=(), body=None,
         responses=None, security=None) -> Self
public(*, enabled: bool = True) -> Self
middleware(*middleware: MiddlewareInput) -> Self
withOutMiddleware(*middleware: MiddlewareInput) -> Self
```

Use `.pageForm(back="/reports")` on a form action in an [Inertia route file](../../../inertia/docs/en/README.md). The return path must resolve to a local Inertia GET page. Set `precognition=True` to allow validation requests without executing the action. This requires exactly one typed input schema.

With `app.withRouting(..., docs="/docs")`, `GET /docs` opens Swagger UI and `GET /openapi.json` returns the OpenAPI contract (3.2.1 by default or 3.1.0 via `config/openapi.py`). Omitting `docs` or setting it to `None` disables both routes. See [interactive API documentation](openapi.md).

To describe an operation, import `BodySpec`, `MediaSpec`, `ParameterSpec` and `ResponseSpec` from `orionis.http.openapi`.

Fluent modifiers apply to a route declaration. `public()` controls the framework's default browser or token layers. Global policies and explicitly attached middleware still apply. See [Middleware and security](middleware-and-security.md).

## Request, forms, and uploads

The kernel supplies `Request` to handlers. Common metadata properties include `method`, `path`, `url`, `headers`, `queryParams`, `cookies`, and `state`. Read route parameters separately from form and query values.

```text
routeParam(key: str) -> object
routeParams() -> dict[str, Any]
wantsJson() -> bool
accepts(mime: str) -> bool
async body() -> bytes
async raw() -> bytes
async text() -> str
async json() -> object
async xml() -> XMLElement
async msgpack() -> object
async formUrlEncoded() -> dict[str, str]
async form() -> FormData
async payload() -> object
async data() -> dict[str, Any]
async stream() -> AsyncGenerator[bytes]
```

`raw()` is the same read path as `body()`. `stream()` consumes incoming chunks or replays a complete body already buffered. `form()` parses multipart input. `formUrlEncoded()` returns a single-value dictionary for URL-encoded input. `payload()` dispatches via the media-type registry, and `data()` provides a structured mapping for the kernel's schema injection path. See [Requests and validation](requests-and-validation.md) for body ownership and parser selection.

`FormData` preserves repeated values. `UploadedFile` may hold temporary data in memory or on disk.

```text
getAll(key: str) -> list[str | UploadedFile]
multiItems() -> list[tuple[str, str | UploadedFile]]
close() -> None
```

```text
read() -> bytes
save(path: str | Path) -> None
close() -> None
```

Use an application-selected path if you need to retain a copy. The request owns its temporary uploads. See [Forms and uploads](forms-and-uploads.md).

## Responses and response factory

These constructors return response instances for use by the HTTP adapters.

```text
Response(content: Any | None = None, status_code: HTTPStatus | int = 200, headers: Mapping[str, str] | None = None, media_type: str | None = None, background: BackgroundTask | None = None)
HTMLResponse(content: str | bytes = '', status_code: HTTPStatus | int = 200, headers: Mapping[str, str] | None = None, background: BackgroundTask | None = None)
PlainTextResponse(content: str | bytes = '', status_code: HTTPStatus | int = 200, headers: Mapping[str, str] | None = None, background: BackgroundTask | None = None)
JSONResponse(content: Any, status_code: HTTPStatus | int = 200, headers: Mapping[str, str] | None = None, background: BackgroundTask | None = None, *, indent: int | None = None, ensure_ascii: bool = False, separators: tuple[str, str] | None = None, default: Any | None = None)
RedirectResponse(url: str, status_code: HTTPStatus | int = 302, headers: Mapping[str, str] | None = None, background: BackgroundTask | None = None)
FileResponse(path: str | Path, status_code: int = 200, headers: Mapping[str, str] | None = None, media_type: str | None = None, filename: str | None = None, chunk_size: int = 64 * 1024, background: BackgroundTask | None = None)
ResponseTemplate(content: bytes | str = b'', status_code: int = 200, headers: Mapping[str, str] | None = None, media_type: str | None = None)
StreamingResponse(content: AsyncIterable[bytes] | Iterable[bytes], status_code: HTTPStatus | int = 200, headers: Mapping[str, str] | None = None, media_type: str | None = None, background: BackgroundTask | None = None)
EventStreamResponse(content: AsyncIterable[ServerSentEvent | str] | Iterable[ServerSentEvent | str], status_code: HTTPStatus | int = 200, headers: Mapping[str, str] | None = None, background: BackgroundTask | None = None)
```

`ResponseTemplate.make()` creates a fresh response from a reusable body and headers. Treat streaming and file responses as request-owned. See [Responses](responses.md) and [Streaming and SSE](streaming-and-sse.md).

```text
withStatusCode(status_code: HTTPStatus | int) -> Self
withHeaders(headers: Mapping[str, str]) -> Self
withBackground(background: BackgroundTask | None) -> Self
setCookie(key: str, value: str = '', *, max_age: int | None = None, expires: datetime | str | int | None = None, path: str | None = '/', domain: str | None = None, secure: bool = False, http_only: bool = False, same_site: Literal['lax', 'strict', 'none'] | None = 'lax', partitioned: bool = False) -> None
withCookie(key: str, value: str = '', *, max_age: int | None = None, expires: datetime | str | int | None = None, path: str | None = '/', domain: str | None = None, secure: bool = False, http_only: bool = False, same_site: Literal['lax', 'strict', 'none'] | None = 'lax', partitioned: bool = False) -> Self
getHeader(key: str) -> list[str] | None
getRawHeaders() -> list[tuple[bytes, bytes]]
getBody() -> bytes | None
```

`setCookie()` mutates the instance. The fluent `withCookie()`, `withHeaders()`, `withStatusCode()`, and `withBackground()` methods return adapted responses. Use the returned object. `response` is a shared factory instance with methods including `json()`, `html()`, `text()`, `redirect()`, `file()`, `stream()`, and `eventStream()`. The factory also exposes `schema()`, `view()`, `download()`, and `noContent()`.

```text
schema[T: Schema](content: T, *, status_code: HTTPStatus | int = 200, headers: Mapping[str, str] | None = None, background: BackgroundTask | None = None) -> T
view(template: str, *, status_code: HTTPStatus | int = 200, headers: Mapping[str, str] | None = None, background: BackgroundTask | None = None, context: Mapping[str, Any] | None = None, **variables: Any) -> PendingView
download(path: str | Path, filename: str | None = None, headers: Mapping[str, str] | None = None, media_type: str | None = None, background: BackgroundTask | None = None) -> FileResponse
noContent(status_code: HTTPStatus | int = 204, headers: Mapping[str, str] | None = None, background: BackgroundTask | None = None) -> Response
```

During an HTTP request, `response.schema()` returns the same `orionis.schemas.Schema` instance. Return it directly to preserve output validation and apply the requested HTTP options. See [Responses](responses.md).

A pending view can be resolved by the kernel or explicitly awaited in application code with the view service configured. See the [factory implementation](../../factory.py).

## SSE, WebSocket, and middleware

```text
ServerSentEvent(*, data: str | None = None, event: str | None = None, id: str | None = None, retry: int | None = None, comment: str | None = None)
encode() -> bytes
```

`EventStreamResponse` accepts an iterable or async iterable of `ServerSentEvent` or strings. The response writes SSE framing. See [Streaming and SSE](streaming-and-sse.md).

```text
routeParams() -> dict[str, object]
async accept(*, subprotocol: str | None = None, headers: Mapping[str, str] | None = None) -> None
async receive() -> WebSocketMessage
async receiveText() -> str
async receiveBytes() -> bytes
async receiveJson() -> object
async send(data: str | bytes) -> None
async sendText(data: str) -> None
async sendBytes(data: bytes) -> None
async sendJson(data: object) -> None
async reject(status_code: int = 403) -> None
async close(code: WebSocketStatus | int = WebSocketStatus.NORMAL_CLOSURE, reason: str = '') -> None
```

A `WebSocketMessage` can represent text, bytes, or disconnect. The convenience receive methods raise `WebSocketDisconnected` when the connection ends. Check `supportsCloseDetails` when sending a close code or reason. See [WebSockets](websockets.md).

```text
async BaseMiddleware.handle(request: Request, call_next: NextCallable) -> Response
async WebSocketMiddleware.handle(socket: WebSocket, call_next: WebSocketNext) -> None
```

Both continuations take no arguments. Await `NextCallable` to obtain the HTTP response. Await `WebSocketNext` to advance the connection middleware, which returns `None`.

## Outbound HTTP

After provider startup, these `Http` facade methods are synchronous builders or context factories. Await request execution. Inject `IHttpManager` for the configured service.

```text
client(name: str) -> PendingRequest
baseUrl(origin: str) -> PendingRequest
fake(fixtures: Fixtures) -> AbstractAsyncContextManager[FakeContext]
response(body: object = b'', *, status: int = 200, headers: HeaderInput = ()) -> FakeResponse
```

```text
acceptJson() -> PendingRequest
asForm() -> PendingRequest
withHeaders(mapping: Mapping[str, str]) -> PendingRequest
withToken(token: str) -> PendingRequest
withBasicAuth(user: str, password: str) -> PendingRequest
timeout(seconds: float) -> PendingRequest
connectTimeout(seconds: float) -> PendingRequest
maxResponseBytes(limit: int) -> PendingRequest
deadline(seconds: float) -> PendingRequest
async send(method: str, url: str, **options: Unpack[RequestOptions]) -> ClientResponse
async get(url: str, **options: Unpack[RequestOptions]) -> ClientResponse
async query(url: str, **options: Unpack[RequestOptions]) -> ClientResponse
```

The other verb methods `head()`, `options()`, `post()`, `put()`, `patch()`, and `delete()` take the same options as `get()`. `RequestOptions` describes `params`, `headers`, `json`, `data`, and `content`. Configure allowed origins before sending, including in fake tests. See [Outbound HTTP client](http-client.md) and the [facade stub](../../../support/facades/http.pyi).

```text
status() -> int
ok() -> bool
successful() -> bool
clientError() -> bool
serverError() -> bool
failed() -> bool
throw() -> Self
header(name: str, default: str | None = None) -> str | None
headers() -> tuple[tuple[str, str], ...]
headerValues(name: str) -> tuple[str, ...]
body() -> bytes
text() -> str
json(path: str | None = None, *, default: object = MISSING) -> object
```

`MISSING` distinguishes an omitted JSON default from an explicit `None`. A default applies to a missing path in valid JSON. `throw()` raises `HttpStatusException` for 4xx and 5xx responses and otherwise returns the response. Size, capacity, timeout, transport, and decoding failures have separate exception types.
