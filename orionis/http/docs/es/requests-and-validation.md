# Leer peticiones y validar entradas

El [contrato OpenAPI](openapi.md) detecta esquemas inyectados. Declara los parámetros leídos manualmente con `ParameterSpec`.

Anota un parámetro con `Request` para recibir la petición actual en un manejador de ruta. Propiedades como `method`, `path`, `scheme`, `url`, `baseUrl`, `headers`, `queryParams`, `cookies`, `ip`, `port` y `state` son síncronas. Usa `routeParam(name)` para consultar un parámetro de la ruta que coincidió. Los nombres de las cabeceras se comparan sin distinguir mayúsculas. `headers.getAll(name)` y `queryParams.getAll(name)` conservan los valores repetidos en orden. El guard de la aplicación debe verificar la cabecera de autorización o el valor de `bearerToken`. [Autenticación](../../../auth/docs/es/README.md)

## Elegir cómo leer el cuerpo

| Método | Entrada y resultado |
|---|---|
| `await request.body()`, `await request.raw()` | Cuerpo completo en bytes. |
| `await request.text()` | Cuerpo completo decodificado como UTF-8, sea cual sea el tipo de medio declarado. |
| `await request.json()` | Acepta `application/json` y subtipos `+json`. Conserva cualquier valor JSON válido, incluidos arreglos, escalares y `null`. Un cuerpo JSON vacío o malformado lanza `ValueError`. |
| `await request.xml()`, `await request.msgpack()` | Decodificadores explícitos que omiten el tipo de medio declarado. El decodificador de XML rechaza las declaraciones de entidades. |
| `await request.formUrlEncoded()` | Acepta `application/x-www-form-urlencoded` y conserva el último valor de cada campo, incluidos los valores vacíos. |
| `await request.form()` | Acepta `multipart/form-data` con un delimitador y devuelve un `FormData` con los textos y archivos. |
| `await request.payload()` | Selecciona un decodificador del registro por MIME normalizado, lee multipart de forma incremental en un `FormData` o devuelve bytes si no hay decodificador. |
| `await request.data()` | Devuelve un diccionario para los MIME exactos `application/json`, `application/msgpack`, `application/x-www-form-urlencoded` o `multipart/form-data`. JSON y MessagePack exigen un objeto clave-valor de nivel superior. En formularios, un valor único queda como escalar y los nombres repetidos forman listas. |
| `async for chunk in request.stream()` | Entrega fragmentos del cuerpo a medida que llegan. |

Los métodos que requieren un tipo MIME concreto lanzan `UnsupportedMediaTypeException` ante una entrada incompatible. `data()` lanza `TypeError` si un JSON o MessagePack válido no contiene un objeto clave-valor en el nivel superior. Usa `json()` para un subtipo JSON de proveedor o un arreglo de nivel superior. Consulta el [manejo de formularios y archivos](forms-and-uploads.md) para los límites multipart y el ciclo de vida de los archivos.

## Validar entradas en un manejador

```python
from orionis.http import Request, response
from orionis.schemas import Schema
from orionis.schemas.validator import Schema as Validator


class Preferences(Schema):
    theme: str
    compact: bool = False


async def save_preferences(request: Request):
    preferences = await Validator.validate(await request.data(), Preferences)
    return response.json({"theme": preferences.theme, "compact": preferences.compact})
```

El contenedor también puede inyectar un parámetro anotado con la clase del esquema. Lee `request.data()` y valida el contenido antes de llamar al manejador. Usa la inyección o la validación explícita del ejemplo. Instanciar `Preferences(...)` directamente da por válidos los valores recibidos. Consulta [esquemas](../../../schemas/docs/es/README.md).

`wantsJson()`, `wantsHtml()`, `wantsXml()` y `accepts(mime)` consultan `Accept` sin ordenar por valores de calidad. `isAjax()` comprueba `X-Requested-With: XMLHttpRequest`. Usa estos métodos para elegir una representación y verifica los permisos por separado.

De forma predeterminada, el kernel devuelve JSON con estado 422 cuando falla la validación del esquema en una ruta API o en una petición web que solicita JSON o está marcada como AJAX. Para otras peticiones web, redirige con los errores de validación y los datos anteriores filtrados cuando hay una sesión disponible. El destino se elige a partir del historial de sesión, una referencia local o del mismo origen permitida, o la URL de la petición actual. Los errores de decodificación y de lectura del cuerpo siguen su propio manejo y pueden devolver otro estado. Evita registrar el cuerpo completo si puede contener credenciales. Consulta [validación HTTP](../../validation.py) y [sesiones](../../../session/docs/es/README.md).

## Leer una vez y definir límites

Usa un solo consumidor del cuerpo a la vez. Después de una lectura completa y exitosa con búfer, los lectores posteriores pueden usar los bytes conservados. Recorrer el flujo lo consume sin crear ese búfer, y una lectura posterior o concurrente sobre un cuerpo sin guardar puede lanzar `RuntimeError`.

| Ajuste en `config/http.py` | Valor inicial | Alcance |
|---|---:|---|
| `HTTP_MAX_BODY_SIZE` | 16 MiB | Total recibido del cuerpo, incluidos los delimitadores y cabeceras multipart. |
| `HTTP_MAX_BUFFER_SIZE` | 2 MiB | Materialización completa con `body()` y decodificadores que leen todos los bytes. |
| `HTTP_MAX_CONCURRENT_REQUESTS` | 128 | Peticiones HTTP activas por kernel de la aplicación, incluida la entrega y la limpieza. |

Un cuerpo puede caber en el límite total y exceder el del búfer. Para cuerpos grandes, consume fragmentos o configura ambos límites deliberadamente. El kernel devuelve 400 ante un encuadre inválido de Content-Length antes de llamar al manejador y aplica el límite total a medida que llegan los fragmentos. Superar un límite de tamaño suele devolver 413. Consulta [la configuración de límites](../../../../config/http.py).

## Ampliar los tipos de medio

```python
from orionis.http.payload.media_types import DEFAULT_MEDIA_TYPES

registry = DEFAULT_MEDIA_TYPES.extend(
    {"application/vnd.example.label": lambda raw: raw.decode("utf-8")}
)
parser = registry.get("application/vnd.example.label")
assert parser is not None and parser(b"ready") == "ready"
assert DEFAULT_MEDIA_TYPES.get("application/vnd.example.label") is None
```

Pasa `registry=` al construir un `Request` desde tu integración. `extend()` crea un registro independiente y `register()` modifica el registro que recibe la llamada. El kernel usa el registro predeterminado y `data()` tiene su propia selección fija de tipos.

Consulta la [referencia de la API HTTP](api-reference.md), [Request](../../request.py) y [BodyStream](../../payload/body.py). Las pruebas cubren [los lectores](../../../../tests/http/test_request.py), [los límites](../../../../tests/http/test_request_limits.py) y [la validación](../../../../tests/http/test_validation.py).
