# Respuestas, cookies y descargas

Describe el estado, el medio y las cabeceras de respuestas construidas con [ResponseSpec](openapi.md).

Importa `response` desde `orionis.http`. Devuelve el resultado desde un controlador y deja que el adaptador ASGI o RSGI se encargue de la entrega.

## Elegir una respuesta

```python
import json
from orionis.http import response

result = response.json({"id": 7, "status": "created"}, status_code=201)
result.setHeader("X-Request-ID", "docs-example")
assert result.getStatusCode() == 201
assert json.loads(result.getBody()) == {"id": 7, "status": "created"}
assert result.getHeader("x-request-id") == ["docs-example"]
```

Usa `html()` o `text()` para texto o bytes. Escapa los datos no confiables antes de incorporarlos a HTML sin procesar o pásalos como variables de plantilla con el escape activado. `json()` serializa valores y admite opciones como `indent`, `ensure_ascii`, `separators` y `default`. `make()` crea una respuesta genérica con un tipo de medio opcional. `noContent()` usa 204 de forma predeterminada.

ASGI y RSGI usan el estado final al enviar la respuesta, incluidos los cambios
con `withStatusCode()`. Para 1xx, 204, 205 y 304 omiten el cuerpo, ignoran los
rangos y cierran los flujos sin leerlos. La tarea en segundo plano se ejecuta
una vez tras completar correctamente el envío y el cierre.

Una respuesta `HEAD` ordinaria puede indicar la longitud conocida del contenido
de `GET`. Para 1xx y 204 los adaptadores omiten `Content-Length`. Para 205 envían
cero. Para 304 conservan una única longitud válida si se proporcionó. Usa solo
la longitud de la representación que devolvería la respuesta 200.

## Devolver un esquema validado

Al devolver un `Schema` directamente, el controlador responde con JSON y estado 200. Para cambiar el estado, añadir cabeceras o programar una tarea `BackgroundTask`, usa `response.schema()` dentro del controlador HTTP. Conserva la anotación de retorno con el tipo concreto.

```python
from orionis.http import response
from orionis.schemas import Schema


class PreviewInput(Schema):
    title: str


class PreviewResult(Schema):
    document_id: int
    heading: str


async def preview(document_id: int, payload: PreviewInput) -> PreviewResult:
    result = PreviewResult(document_id=document_id, heading=payload.title.strip())
    return response.schema(
        result,
        status_code=201,
        headers={"Location": f"/documents/{document_id}"},
    )
```

`response.schema()` es síncrono y requiere una petición HTTP activa. Devuelve la misma instancia sin modificarla. Las opciones solo se aplican cuando el controlador devuelve esa instancia directamente. El kernel la valida antes de serializar el JSON. Si la validación falla, el servidor responde con 500 sin aplicar las cabeceras personalizadas ni ejecutar la tarea opcional `background`. Envolver el resultado en `response.json()` omite la validación automática de salida.

Usa un estado del 200 al 599, excepto 204, 205 y 304. Para una respuesta vacía usa `response.noContent()`. Declara el estado y las cabeceras por separado en [OpenAPI](openapi.md).

`response.schema()` copia las cabeceras al llamarlo. Rechaza valores inválidos, nombres duplicados aunque cambien las mayúsculas y cabeceras explícitas `Content-Length` o `Transfer-Encoding`. Si defines `Content-Type`, usa `application/json` y, si indicas la codificación, especifica UTF-8.

## Renderizar plantillas

`response.view()` devuelve un `PendingView`. Usa `await` para obtener el `HTMLResponse` renderizado. La fábrica y `View.make()` reciben `status_code`, `headers` y `background` como opciones HTTP que se pasan por nombre. Con una plantilla `errors/401.html` existente, un manejador puede fijar el estado y la política de caché de esta forma. [Vistas](../../../view/docs/es/README.md)

```python
from orionis.http import response


async def unauthorized(ip: str):
    return await response.view(
        "errors.401",
        status_code=401,
        headers={"Cache-Control": "no-store"},
        ip=ip,
    )
```

`withStatusCode()`, `withHeaders()` y `withBackground()` encolan cambios que se aplican en el orden de llamada después de las opciones iniciales, con validación al usar `await`. Estos métodos validan de inmediato en una respuesta ya construida. `withBackground(None)` elimina la tarea adjunta. Usa `context={...}` para pasar una variable de plantilla llamada `status_code`, `headers`, `background` o `context`. Las demás variables pasadas por nombre tienen prioridad sobre las claves coincidentes de ese mapa. La respuesta renderizada incluye `X-Orionis-Render: SSR` salvo que las cabeceras proporcionadas la reemplacen, sin distinguir mayúsculas.

## Redirigir con el estado del formulario

```python
from orionis.http import response

result = (
    response.redirect("/settings", status_code=303)
    .withFlash("notice", "Preferences saved")
    .withInput({"theme": "dark"})
)
assert result.getStatusCode() == 303
assert result.getHeader("location") == ["/settings"]
```

`withFlash()`, `withInput()` y `withErrors()` adjuntan valores para que el middleware de sesión web los guarde. `withInput()` filtra los datos anteriores antes de guardarlos como datos temporales y `withErrors()` acepta un mapa o una excepción que se pueda normalizar. La aplicación conserva estos datos tras la redirección si usa el middleware de sesión. Usa un destino confiable o valida las URL recibidas antes de pasarlas a `redirect()`. [Sesiones](../../../session/docs/es/README.md)

## Definir cabeceras y cookies

`setHeader()` reemplaza los valores de una cabecera, `addHeader()` agrega un valor y `withHeaders(mapping)` reemplaza las cabeceras indicadas sin alterar las demás. Los nombres se comparan sin distinguir mayúsculas. `getHeader()` devuelve una lista de valores o `None`. Cambia los valores mediante los métodos de cabecera. Los nombres inválidos y los caracteres de control inseguros se rechazan, incluso si se modifica una lista devuelta y luego el adaptador la envía. Las cabeceras explícitas pueden reemplazar metadatos predeterminados como la ubicación de una redirección o el tipo de contenido de un archivo.

```python
from orionis.http import response

result = response.text("saved").withCookie(
    "theme",
    "dark",
    secure=True,
    http_only=True,
    same_site="lax",
    max_age=3600,
)
result.deleteCookie("obsolete", path="/")
assert len(result.getHeader("set-cookie")) == 2
```

`withCookie()` devuelve la respuesta y `setCookie()` devuelve `None`. Un `datetime` sin zona horaria pasado como `expires` usa la zona horaria de la aplicación y la caducidad se serializa en GMT. Usa el mismo `path` y `domain` para eliminar una cookie. `secure`, `http_only`, `same_site` y `partitioned` controlan los atributos que se envían y el cliente aplica sus reglas de aceptación.

## Servir archivos y reutilizar respuestas

`response.file(path, media_type=..., filename=...)` comprueba que la ruta apunta a un archivo regular y lo prepara para la entrega. `response.download(path, filename=...)` agrega la disposición de adjunto. Resuelve las rutas a partir de identificadores autorizados. El archivo puede desaparecer entre la construcción de la respuesta y la entrega. Ambos adaptadores devuelven 206 para un único rango de bytes válido. Un rango inválido, imposible de satisfacer o múltiple devuelve la respuesta completa, y los adaptadores no evalúan automáticamente las cabeceras de petición condicional.

`ResponseTemplate` almacena el contenido codificado y las cabeceras base y crea respuestas independientes con `make()`. Construye una respuesta nueva o usa una plantilla para cada petición. Las tareas `BackgroundTask` adjuntas se esperan después de entregar la respuesta al transporte y cerrar su flujo. Usa un sistema de trabajos persistente si el trabajo debe sobrevivir a un reinicio del proceso. [Tareas en segundo plano](../../../background/docs/es/README.md)

```python
from orionis.http import ResponseTemplate

template = ResponseTemplate(
    "ready",
    headers={"X-Service": "catalog"},
    media_type="text/plain",
)
first = template.make()
second = template.make()
first.setHeader("X-Request-ID", "one")
assert not second.hasHeader("X-Request-ID")
assert first.getBody() == second.getBody() == b"ready"
```

Consulta la [referencia de la API HTTP](api-reference.md), [respuestas](../../responses.py), [fábrica](../../factory.py), [selección de rangos](../../adapters/response/ranges.py) y [streaming y SSE](streaming-and-sse.md). Las pruebas cubren [las respuestas](../../../../tests/http/test_response.py), [el transporte](../../../../tests/http/adapters/test_response_transport.py) y [la reutilización](../../../../tests/http/test_response_performance.py).
