# Referencia de API HTTP

[Índice del manual](README.md) · [English](../en/api-reference.md)

## Importaciones

| Área | Nombres públicos | Importación |
| --- | --- | --- |
| Petición entrante | `Request` | [`orionis.http`](../../__init__.py) |
| Tipos de respuesta y factoría | `Response`, `HttpResponse`, `JSONResponse`, `HTMLResponse`, `PlainTextResponse`, `RedirectResponse`, `FileResponse`, `ResponseTemplate`, `StreamingResponse`, `EventStreamResponse`, `ResponseFactory`, `response` | [`orionis.http`](../../__init__.py) |
| Eventos SSE | `ServerSentEvent` | [`orionis.http`](../../__init__.py) |
| WebSocket | `WebSocket`, `WebSocketDisconnected`, `WebSocketMessage`, `WebSocketMessageType`, `WebSocketState` | [`orionis.http`](../../__init__.py) |
| Middleware | `BaseMiddleware`, `NextCallable`, `WebSocketMiddleware`, `WebSocketNext` | [`orionis.http`](../../__init__.py) |
| Fachadas | `Route`, `Http` | [`orionis.support.facades`](../../../support/facades/__init__.py) |
| Estados HTTP y códigos de cierre | `HTTPStatus`, `WebSocketStatus` | [`orionis.http.enums.status`](../../enums/status.py) |
| Controlador | `BaseController` | [`orionis.http.base.controller`](../../base/controller.py) |
| Formularios | `FormData` | [`orionis.http.payload.form_data`](../../payload/form_data.py) |
| Cargas | `UploadedFile` | [`orionis.http.payload.uploaded_file`](../../payload/uploaded_file.py) |
| Servicio y valores salientes | `IHttpManager`, `HttpManager`, `PendingRequest`, `ClientResponse` | [`orionis.http.client`](../../client/__init__.py) |
| Errores del cliente saliente | `HttpClientException` y subclases | [`orionis.http.client.exceptions`](../../client/exceptions.py) |

`Route` registra rutas del servidor. `Http` construye peticiones salientes. Las dos fachadas resuelven servicios distintos.

## Route y FluentRoute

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

Usa la fachada `Route` en los archivos de rutas de la aplicación. Una acción de controlador puede declararse como `[Controller, "method"]`. La acción debe aceptar los parámetros de ruta por nombre. `websocket()` y `hub()` registran rutas de conexión. `fallback()` selecciona un handler para rutas HTTP sin coincidencia. Llama a `auth()` en el archivo web adecuado para registrar las rutas de autenticación incluidas. Consulta [Enrutamiento](routing.md) y el [stub de la fachada](../../../support/facades/router.pyi).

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

Usa `.pageForm(back="/reports")` en una acción de formulario de un [archivo de rutas de Inertia](../../../inertia/docs/es/README.md). La ruta de retorno debe apuntar a una página GET local de Inertia. Activa `precognition=True` para permitir solicitudes de validación sin ejecutar la acción. Esta opción requiere exactamente un esquema de entrada tipado.

Con `app.withRouting(..., docs="/docs")`, `GET /docs` abre Swagger UI y `GET /openapi.json` devuelve el contrato OpenAPI (3.2.1 por defecto o 3.1.0 según `config/openapi.py`). Si omites `docs` o usas `None`, las dos rutas quedan desactivadas. Consulta [documentación interactiva](openapi.md).

Para describir una operación, importa `BodySpec`, `MediaSpec`, `ParameterSpec` y `ResponseSpec` desde `orionis.http.openapi`.

Los modificadores fluidos se aplican a una declaración de ruta. `public()` controla las capas de navegador o token que agrega el framework. Las políticas globales y el middleware agregado explícitamente siguen vigentes. Consulta [Middleware y seguridad](middleware-and-security.md).

## Request, formularios y cargas

El kernel proporciona `Request` a los handlers. Entre sus propiedades de metadatos están `method`, `path`, `url`, `headers`, `queryParams`, `cookies` y `state`. Lee los parámetros de ruta por separado de los valores de formulario o de consulta.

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

`raw()` usa la misma vía de lectura que `body()`. `stream()` consume los fragmentos entrantes o reproduce un cuerpo completo que ya está almacenado en memoria. `form()` interpreta multipart. `formUrlEncoded()` devuelve un diccionario de un solo valor por clave para entradas URL-encoded. `payload()` elige un parser según el registro de formatos, y `data()` devuelve un mapeo estructurado para la inyección de esquemas del kernel. Consulta [Peticiones y validación](requests-and-validation.md) para elegir el parser y gestionar el consumo del cuerpo.

`FormData` conserva los valores repetidos. `UploadedFile` puede guardar datos temporales en memoria o en disco.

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

Si necesitas conservar una copia, usa una ruta elegida por la aplicación. La petición es propietaria de sus cargas temporales. Consulta [Formularios y archivos](forms-and-uploads.md).

## Respuestas y factoría

Estos constructores devuelven instancias de respuesta para los adaptadores HTTP.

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

`ResponseTemplate.make()` crea una respuesta nueva a partir de un cuerpo y cabeceras reutilizables. Gestiona cada respuesta de streaming o archivo dentro de su petición. Consulta [Respuestas](responses.md) y [Streaming y SSE](streaming-and-sse.md).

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

`setCookie()` modifica la instancia. Los métodos fluidos `withCookie()`, `withHeaders()`, `withStatusCode()` y `withBackground()` devuelven respuestas adaptadas. Usa el objeto devuelto. `response` es una instancia compartida de la factoría con métodos como `json()`, `html()`, `text()`, `redirect()`, `file()`, `stream()` y `eventStream()`. La factoría también ofrece `schema()`, `view()`, `download()` y `noContent()`.

```text
schema[T: Schema](content: T, *, status_code: HTTPStatus | int = 200, headers: Mapping[str, str] | None = None, background: BackgroundTask | None = None) -> T
view(template: str, *, status_code: HTTPStatus | int = 200, headers: Mapping[str, str] | None = None, background: BackgroundTask | None = None, context: Mapping[str, Any] | None = None, **variables: Any) -> PendingView
download(path: str | Path, filename: str | None = None, headers: Mapping[str, str] | None = None, media_type: str | None = None, background: BackgroundTask | None = None) -> FileResponse
noContent(status_code: HTTPStatus | int = 204, headers: Mapping[str, str] | None = None, background: BackgroundTask | None = None) -> Response
```

Durante una petición HTTP, `response.schema()` devuelve la misma instancia de `orionis.schemas.Schema`. Devuélvela directamente para conservar la validación de salida y aplicar las opciones HTTP indicadas. Consulta [Respuestas](responses.md).

El kernel puede resolver una vista pendiente. El código de aplicación también puede esperarla explícitamente si el servicio de vistas está configurado. Consulta la [implementación de la factoría](../../factory.py).

## SSE, WebSocket y middleware

```text
ServerSentEvent(*, data: str | None = None, event: str | None = None, id: str | None = None, retry: int | None = None, comment: str | None = None)
encode() -> bytes
```

`EventStreamResponse` acepta un iterable normal o asíncrono de `ServerSentEvent` o cadenas. La respuesta escribe el formato de SSE. Consulta [Streaming y SSE](streaming-and-sse.md).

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

Un `WebSocketMessage` puede representar texto, bytes o una desconexión. Los métodos especializados de recepción lanzan `WebSocketDisconnected` cuando termina la conexión. Comprueba `supportsCloseDetails` cuando envíes un código o un motivo de cierre. Consulta [WebSocket](websockets.md).

```text
async BaseMiddleware.handle(request: Request, call_next: NextCallable) -> Response
async WebSocketMiddleware.handle(socket: WebSocket, call_next: WebSocketNext) -> None
```

Ambas continuaciones se llaman sin argumentos. Espera `NextCallable` para obtener la respuesta HTTP. Espera `WebSocketNext` para avanzar en el middleware de la conexión, que devuelve `None`.

## HTTP saliente

Tras el arranque del proveedor, estos métodos de la fachada `Http` son constructores o factorías de contexto síncronos. Espera la ejecución de la petición con `await`. Inyecta `IHttpManager` para acceder al servicio configurado.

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

Los demás métodos por verbo, `head()`, `options()`, `post()`, `put()`, `patch()` y `delete()`, reciben las mismas opciones que `get()`. `RequestOptions` describe `params`, `headers`, `json`, `data` y `content`. Configura los orígenes autorizados antes de enviar, también al usar el fake. Consulta [Cliente HTTP saliente](http-client.md) y el [stub de la fachada](../../../support/facades/http.pyi).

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

`MISSING` distingue un valor predeterminado JSON omitido de un `None` explícito. El valor predeterminado solo se usa cuando falta la ruta en un JSON válido. `throw()` lanza `HttpStatusException` con respuestas 4xx y 5xx y devuelve la respuesta en los demás casos. Los fallos de tamaño, capacidad, tiempo, transporte y decodificación tienen excepciones propias.
