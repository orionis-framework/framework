# Documentar y probar la API con Swagger UI

[HTTP](README.md) · [English](../en/openapi.md)

## Abrir la documentación

En `bootstrap/app.py`, añade `docs="/docs"` a la llamada existente a `withRouting()` antes de `create()`. Conserva las demás rutas y opciones de tu proyecto.

```python
app.withRouting(api="routes/api.py", health="/up", docs="/docs")
```

Inicia la aplicación con su CLI habitual desde la raíz.

```shell
uv run orionis serve --host 127.0.0.1 --port 8000
```

- [GET /docs](http://127.0.0.1:8000/docs) abre **Swagger UI 5.36.0**, la interfaz interactiva. Sus recursos se incluyen en Orionis.
- [GET /openapi.json](http://127.0.0.1:8000/openapi.json) entrega el contrato OpenAPI que carga la interfaz. El worker lo construye bajo demanda desde las rutas compiladas que usa para atender solicitudes. No hace falta generar archivos.

Para cambiar la URL de la interfaz, usa por ejemplo `docs="/referencia"`. El contrato sigue en `/openapi.json`. Si omites `docs` o usas `None`, ambas rutas quedan desactivadas. Reserva las dos rutas GET para Orionis. Si una de ellas entra en conflicto con una ruta propia, el par integrado se desactiva. La salud sigue disponible en su ruta habitual.

## Configurar la versión y los datos de la API

[`config/app.py`](../../../../config/app.py) define el título y la versión que muestra Swagger UI. `info.title` usa `app.name` (`APP_NAME`, por defecto `Orionis Application`) e `info.version` usa `app.version` (`APP_VERSION`, por defecto `1.0.0`). Ambos valores se configuran una sola vez.

[`config/openapi.py`](../../../../config/openapi.py) lee `OPENAPI_SPEC_VERSION` para seleccionar el formato del contrato. Admite [OpenAPI 3.1.0](https://spec.openapis.org/oas/v3.1.0.html) y [OpenAPI 3.2.1](https://spec.openapis.org/oas/v3.2.1.html), que es el valor predeterminado. Los demás campos de esta sección son opcionales y su valor predeterminado es `None`.

En `.env`, actualiza las variables existentes y añade las que necesites. Usa información de contacto destinada al público.

```dotenv
APP_NAME="API de Gestión Documental"
APP_VERSION="1.0.0"
OPENAPI_SPEC_VERSION="3.1.0"
OPENAPI_SUMMARY="Servicios de gestión documental."
OPENAPI_DESCRIPTION="API REST para la administración y consulta\nde documentos electrónicos.\n"
OPENAPI_TERMS_OF_SERVICE="https://ejemplo.com/terminos"
OPENAPI_CONTACT_NAME="Equipo de Desarrollo"
OPENAPI_CONTACT_URL="https://ejemplo.com/soporte"
OPENAPI_CONTACT_EMAIL="soporte@ejemplo.com"
OPENAPI_LICENSE_NAME="MIT"
OPENAPI_LICENSE_IDENTIFIER="MIT"
```

Reinicia la aplicación y revisa `openapi` e `info` en `/openapi.json`. Si usas caché de arranque, incluye `config` y `.env` entre las rutas de invalidación. Los campos opcionales sin valor se omiten. `terms_of_service` se publica como `termsOfService`. Usa enlaces HTTP(S) absolutos sin credenciales y reserva `contact.email` para un buzón público. Una licencia exige `OPENAPI_LICENSE_NAME` y admite una expresión SPDX en `OPENAPI_LICENSE_IDENTIFIER` o un enlace en `OPENAPI_LICENSE_URL`. Los dos campos se excluyen entre sí.

En 3.1.0 las rutas `QUERY` se conservan bajo la extensión `x-query` del contrato. Swagger UI no las ofrece como operaciones ejecutables en ese formato. Usa 3.2.1 para documentar `query` como método estándar.

## Configurar OpenAPI desde el arranque

Si tu aplicación define la configuración en código, llama a `withConfigOpenAPI()` antes de `create()`. La activación de las rutas se controla por separado en `withRouting()`. Añade `docs` a tu registro existente.

```python
from orionis.foundation.config.openapi import Info

app.withConfigOpenAPI(
    spec_version="3.1.0",
    info=Info(summary="Servicios de gestión documental."),
)
app.withRouting(api="routes/api.py", docs="/docs")
```

El método acepta `info` como `Info` o diccionario. Cada llamada reemplaza las opciones pendientes de la sección. Los campos declarados en `config/openapi.py` tienen prioridad, incluido el objeto `info` completo. Si usas la plantilla estándar, cambia las variables de entorno o edita el archivo. La aplicación aporta siempre el título y la versión.

Al restaurar una caché de arranque válida se reutiliza la configuración guardada. Invalídala tras modificar el arranque. El contrato usa los ajustes de autenticación y cookies que el servidor cargó al iniciar. Reinicia los procesos HTTP cuando cambies esos ajustes.

## Probar una operación

Abre un método y revisa los parámetros, el tipo de contenido y la respuesta esperada. Pulsa **Try it out**, completa los valores y pulsa **Execute**. La petición llega a la aplicación y puede modificar datos. Usa un entorno de prueba con permisos adecuados.

Con `app.env="development"` y `app.debug=True` verás las rutas API internas. En cualquier otra configuración solo aparecen las operaciones marcadas con `visibility="public"`. Una lista vacía puede ser correcta. Protege tanto la página como el JSON mediante las políticas de acceso de tu aplicación. El parámetro de consulta no permite cambiar la visibilidad.

## Inferir un cuerpo y una respuesta

Guarda estas declaraciones en un módulo importable de rutas API registrado en [el arranque](routing.md).

```python
from orionis.http import response
from orionis.http.openapi import ResponseSpec
from orionis.schemas import Schema
from orionis.support.facades import Route


class PreviewIn(Schema, rename="camel", forbid_unknown_fields=True):
    display_name: str
    note: str | None


class PreviewOut(Schema, rename="camel"):
    company_id: int
    display_name: str


async def preview(company_id: int, payload: PreviewIn) -> PreviewOut:
    result = PreviewOut(company_id=company_id, display_name=payload.display_name)
    return response.schema(
        result,
        status_code=201,
        headers={"Location": f"/companies/{company_id}/preview"},
    )


(
    Route.post("/companies/{company_id:int}/preview", preview)
    .name("companies.preview")
    .document(responses={201: ResponseSpec("Created", headers={"Location": str})})
)
```

El contrato contiene `POST /companies/{company_id}/preview`, el parámetro entero obligatorio, un objeto JSON con `displayName` y `note`, una respuesta JSON 201 con la cabecera `Location` y el error de validación API 422. `note` debe estar presente y admite `null`. Los campos usan los nombres de la representación HTTP. Se omiten valores predeterminados y docstrings del modelo. Las descripciones y ejemplos explícitos sí se publican. Revisa todos los campos anidados del modelo público.

[`response.schema()`](responses.md) fija el estado y las cabeceras que se envían al cliente. El generador lee la anotación de retorno y `.document()` sin ejecutar el controlador. Omite `content` en `ResponseSpec` para inferir el cuerpo JSON a partir de `PreviewOut`. Para un `Schema` directo, el generador usa 200 si no se declara ningún estado de éxito. Si el controlador puede responder tanto con 200 como con 201, declara ambos.

Si usas el mismo modelo para la petición y la respuesta, el generador compara los campos obligatorios en cada dirección. Por ejemplo, un cliente puede omitir un campo con valor predeterminado. Al responder, el serializador suele incluirlo, salvo que uses `omit_defaults=True` o le asignes `msgspec.UNSET` en un campo que lo admita. Cuando los requisitos difieren, el contrato genera dos esquemas y ajusta también las referencias anidadas.

La entrada se infiere solo para esquemas que inyecta el contenedor. Si hay varios esquemas, declara un único struct que cubra todos los campos codificados, tipos y requisitos de cada lector en todos los medios. Prueba la petición con ambos modelos. El contrato público se rechaza si los modelos son incompatibles. Un escalar con valor predeterminado no crea un parámetro de consulta. `QUERY` identifica un verbo independiente y puede llevar cuerpo. En GET y DELETE confirma el cuerpo mediante `body` y prueba el cliente.

Un diccionario o un `msgspec.Struct` ordinario devuelto directamente se convierte en JSON 200. Solo un `Schema` directo activa la revalidación de salida. Declara explícitamente los estados de `JSONResponse`, las redirecciones web y los errores de una política personalizada.

## Completar lo que lee la acción

```python
from typing import TypedDict
from orionis.http import JSONResponse, Request, response
from orionis.http.openapi import MediaSpec, ParameterSpec, ResponseSpec
from orionis.support.facades import Route


class TagsResult(TypedDict):
    tags: list[str]


async def search(request: Request) -> JSONResponse:
    return response.json({"tags": list(request.queryParams.getAll("tag"))})


Route.get("/search", search).name("search.tags").document(
    summary="Buscar por etiqueta",
    visibility="public",
    security=(),
    parameters=(ParameterSpec("query", "tag", list[str], required=False),),
    responses={
        200: ResponseSpec(
            "Etiquetas recibidas",
            content={
                "application/json": MediaSpec(
                    TagsResult,
                    examples={"sample": {"tags": ["python", "api"]}},
                )
            },
        ),
    },
)
```

Prueba `/search?tag=python&tag=api`. La operación documenta la lista con `style: form` y `explode: true`. La lectura sigue en el controlador. Llama una sola vez a `.document()`. Acepta también `description`, `tags`, `deprecated` y `operation_id`. Para clases y tipos complejos usa definiciones importables a nivel de módulo.

| Dato | Declaración |
| --- | --- |
| Consulta, cookie, cabecera o parámetro existente | `ParameterSpec("header", "X-Code", str, required=True)`. El convertidor de ruta prevalece. |
| Cuerpo leído con `request.json()` | `BodySpec(content={"application/json": MediaSpec(list[PreviewIn])}, required=True)`. Importa `BodySpec` de `orionis.http.openapi`. Para formularios declara el medio que realmente acepta la acción. |
| 204 sin cuerpo | `ResponseSpec("Eliminado", content={})`. Usa un mapa vacío también en 1xx, 205 y 304. |
| JSON nulo | `ResponseSpec("Vacío", content={"application/json": MediaSpec(type(None))})`. |
| Redirección o stream | `ResponseSpec("Destino", content={}, headers={"Location": str})` o `ResponseSpec("Eventos", content={"text/event-stream": MediaSpec()})`. |

Un error con cuerpo negociado puede omitir `content`. En el contrato público, un éxito debe declarar la representación o su ausencia. Las rutas web y las políticas personalizadas deben precisar las variantes reales de validación. El generador no abre streams ni comprueba automáticamente que un controlador devuelva los estados declarados. Cubre esas respuestas con pruebas HTTP.

Para mostrar un selector de archivo, declara los campos que la acción lee con `await request.form()`. Pasa `body=attachment_body` a `.document()`. Este ejemplo requiere `attachment` y acepta varias etiquetas opcionales.

```python
from typing import NotRequired, TypedDict
from orionis.http.openapi import BodySpec, MediaSpec
from orionis.http.payload.uploaded_file import UploadedFile


class AttachmentForm(TypedDict):
    attachment: UploadedFile
    label: NotRequired[list[str]]


attachment_body = BodySpec(
    content={"multipart/form-data": MediaSpec(AttachmentForm)},
)
```

## Autenticación y visibilidad

El inventario interno incluye las acciones API, salvo `visibility="hidden"`. Las acciones web requieren `visibility="internal"` o `"public"`. La salida pública solo incluye la selección pública y sus modelos. Se excluyen vistas, autenticación web incorporada, salud, recursos del sistema, MCP, WebSocket y hubs. No se añaden operaciones sintéticas de fallback, HEAD, OPTIONS ni CORS.

`.public()` controla las capas automáticas del servidor. La visibilidad documental se decide por separado. Un guard puede resolver invitados. Para exigir identidad usa el middleware de [autenticación](../../../auth/docs/es/README.md). Revisa `security=()` solo para acceso anónimo. Para una alternativa usa `security=({"token": ()},)`. Los nombres admitidos son `token`, `jwt` habilitado y `session` con el nombre real de la cookie. Los mapas distintos son alternativas y las claves de un mapa deben cumplirse juntas. Elige entre `token` y `jwt` como alternativas porque ambos requieren la cabecera `Authorization`. Los permisos, roles y requisitos CSRF se comprueban en la aplicación. La declaración no modifica esos controles.

Para probar autenticación Bearer, pulsa **Authorize** e introduce un token de prueba válido para la aplicación. Swagger UI no conserva la autorización al recargar la página. Para sesiones, inicia sesión en el mismo origen desde el navegador. El navegador gestiona las cookies. Una acción protegida por CSRF sigue necesitando el valor que la aplicación espera. No incluyas credenciales, claves ni datos reales en ejemplos o descripciones.

La interfaz restringe las peticiones al mismo origen y desactiva el validador remoto. Las operaciones conservan el middleware, los permisos y las políticas de la aplicación. Los navegadores limitan algunos métodos, las cabeceras restringidas, las cookies y los cuerpos de GET. Para estos casos comprueba el contrato con un cliente HTTP adecuado.

## Comprobar el resultado

Con el ejemplo anterior, envía a `/companies/7/preview` el JSON `{"displayName":"Ana","note":null}`. Comprueba el estado 200 y el identificador de empresa. Omite `note` para comprobar el 422 del perfil API predeterminado. Usa **Schemas** para inspeccionar las referencias a modelos.

Si el contrato devuelve 503, revisa IDs de operación repetidos, rutas equivalentes, modelos que no se puedan importar, metadatos incompatibles, ejemplos sensibles y requisitos de seguridad ambiguos. El JSON de error omite los detalles privados. Reinicia los workers después de cambiar rutas o metadatos y actualiza las cachés compiladas si tu despliegue las utiliza.
