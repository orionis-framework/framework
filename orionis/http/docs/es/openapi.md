# Documentar las rutas HTTP con OpenAPI

[HTTP](README.md) · [English](../en/openapi.md)

## Activar la referencia HTTP integrada

**Orionis no registra ninguna ruta de documentación por defecto.** Omitir `docs` en `withRouting()` equivale a usar `docs=None`. La ruta de salud sigue siendo `/up` por defecto. Puedes exportar el contrato desde la CLI con la documentación HTTP desactivada.

Para activar el visor y el JSON en `/docs`, añade `docs="/docs"` a la llamada existente a `withRouting()` antes de `create()`. Conserva los demás archivos y opciones de tu aplicación.

```python
app.withRouting(api="routes/api.py", health="/up", docs="/docs")
```

Si prefieres otra URL, usa por ejemplo `docs="/reference"`. Elige una ruta fija no vacía, sin parámetros ni cadena de consulta. Usa una ruta distinta de la de salud, `/favicon.ico`, `/robots.txt` y `/sitemap.xml`. Si registras tu propio GET en esa ruta, tiene prioridad.

Tras activar, mover o desactivar la referencia, invalida o reconstruye las cachés de arranque y de rutas y reinicia todos los procesos HTTP. Repite estos pasos cuando edites las declaraciones de rutas. Cada proceso guarda su propia referencia en memoria.

Abre la ruta configurada en el navegador. El visor de solo lectura comparte los estilos y la fuente de las respuestas predeterminadas y solicita el favicon de tu sitio en `/favicon.ico` (ICO, SVG o PNG). Funciona sin CDN, sin instalar Swagger UI y sin generar archivos.

Para obtener el documento OpenAPI 3.2.1, solicita JSON en **la misma URL**. Este ejemplo usa `docs="/docs"`.

```http
GET /docs HTTP/1.1
Host: localhost
Accept: application/json
```

Orionis usa las rutas HTTP que cargó el proceso que atiende la petición. Excluye la propia referencia integrada y las rutas del sistema. No se registra una ruta independiente `/openapi.json`. Si el contrato falla la validación, el servidor responde con un 503 genérico en ambos formatos. Para consultar los diagnósticos, usa `openapi:export --report` con la audiencia correspondiente en un entorno de confianza. El informe permanece privado.

| Configuración de la aplicación | Contenido del visor y del JSON |
| --- | --- |
| `app.env` es `development` **y** `app.debug` es `True` | Inventario interno. Incluye acciones API incluso sin `.document()`. Las acciones web requieren visibilidad interna o pública explícita. |
| Cualquier otra combinación, incluidas las pruebas y el desarrollo sin depuración | Solo operaciones con `.document(visibility="public")`, con validación estricta. Sin selección pública, la referencia queda vacía. |

Las operaciones con `visibility="hidden"` nunca aparecen. El cliente HTTP no puede cambiar la audiencia. Antes de hacer pública una operación, revisa sus requisitos de acceso, descripciones, ejemplos y campos anidados. La visibilidad en la documentación no concede acceso a la API.

Mantén el servidor de desarrollo en una red de confianza. El middleware y el modo de mantenimiento se aplican a la referencia integrada. Si la referencia es privada, restringe tanto el HTML como el JSON en la misma ruta o desactívala. Evita las cachés compartidas para respuestas de desarrollo.

## Exportar un inventario privado

En la raíz de una aplicación de confianza, ejecuta el comando con la misma configuración y archivos de rutas que usa el servidor.

```sh
uv run orionis openapi:export --report
```

El comando escribe `openapi.json` y, con `--report`, un `report.json` privado en `app.path("storage_app_private") / "openapi" / "internal"`. El inventario usa OpenAPI 3.2.1. Utiliza `app.name` o `API` como título, `0.0.0` como versión local y omite `servers`. El visor integrado funciona de forma independiente de estos archivos.

La carga importa módulos y puede ejecutar proveedores, callbacks y código de anotaciones. Usa un entorno de construcción sin acceso a datos de producción. El exportador inspecciona la tabla compilada y las firmas sin llamar a las acciones, resolver servicios de una petición ni validar datos de negocio. Contrasta el resultado con `route:list` y el arranque HTTP si hay registros condicionales.

## Inferir un cuerpo y una respuesta

Guarda estas declaraciones en un módulo importable de rutas API registrado en [el arranque](routing.md).

```python
from orionis.schemas import Schema
from orionis.support.facades import Route


class PreviewIn(Schema, rename="camel", forbid_unknown_fields=True):
    display_name: str
    note: str | None


class PreviewOut(Schema, rename="camel"):
    company_id: int
    display_name: str


async def preview(company_id: int, payload: PreviewIn) -> PreviewOut:
    return PreviewOut(company_id=company_id, display_name=payload.display_name)


Route.post("/companies/{company_id:int}/preview", preview).name("companies.preview")
```

El contrato contiene `POST /companies/{company_id}/preview`, el parámetro entero obligatorio, un objeto JSON con `displayName` y `note`, el éxito JSON 200 y el error de validación API 422. `note` debe estar presente y admite `null`. Los campos usan los nombres de la representación HTTP. Se omiten valores predeterminados y docstrings del modelo. Las descripciones y ejemplos explícitos sí se publican. Revisa todos los campos anidados del modelo público.

Si usas el mismo modelo para la petición y la respuesta, el exportador compara los campos obligatorios en cada dirección. Por ejemplo, un cliente puede omitir un campo con valor predeterminado. Al responder, el serializador suele incluirlo, salvo que uses `omit_defaults=True` o le asignes `msgspec.UNSET` en un campo que lo admita. Cuando los requisitos difieren, el contrato genera dos esquemas y ajusta también las referencias anidadas.

La entrada se infiere solo para esquemas que inyecta el contenedor. Si hay varios esquemas, declara un único struct que cubra todos los campos codificados, tipos y requisitos de cada lector en todos los medios. Prueba la petición con ambos modelos. Una combinación sin cobertura demostrable produce OAS003. Un escalar con valor predeterminado no crea un parámetro de consulta. `QUERY` identifica un verbo independiente y puede llevar cuerpo. En GET y DELETE confirma el cuerpo mediante `body` y prueba el cliente. La firma de retorno orienta la inferencia. Un diccionario o struct directo se convierte en JSON 200. Solo un `Schema` directo activa revalidación de salida. No se infieren estados de `JSONResponse`, redirecciones web ni errores de una política personalizada.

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
            content={"application/json": MediaSpec(
                TagsResult, examples={"sample": {"tags": ["python", "api"]}},
            )},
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

Un error con cuerpo negociado puede omitir `content`. Un éxito en modo estricto debe declarar la representación o su ausencia. Las rutas web y las políticas personalizadas deben precisar las variantes reales de validación. El exportador no abre streams ni comprueba automáticamente que un controlador devuelva los estados declarados. Cubre esas respuestas con pruebas HTTP.

## Revisar acceso y publicar el contrato

El inventario interno incluye las acciones API, salvo `visibility="hidden"`. Las acciones web requieren `visibility="internal"` o `"public"`. La salida pública solo incluye la selección pública y sus modelos. Se excluyen vistas, autenticación web incorporada, salud, recursos del sistema, MCP, WebSocket y hubs. No se añaden operaciones sintéticas de fallback, HEAD, OPTIONS ni CORS.

`.public()` controla las capas automáticas del servidor. La visibilidad documental se decide por separado. Un guard puede resolver invitados. Para exigir identidad usa el middleware de [autenticación](../../../auth/docs/es/README.md). Revisa `security=()` solo para acceso anónimo. Para una alternativa usa `security=({"token": ()},)`. Los nombres admitidos son `token`, `jwt` habilitado y `session` con el nombre real de la cookie. Los mapas distintos son alternativas y las claves de un mapa deben cumplirse juntas. Los permisos, roles y requisitos CSRF se comprueban en la aplicación. La declaración no modifica esos controles.

```sh
uv run orionis openapi:export --audience public --title Catalog --api-version 1.0.0 --output contracts/openapi.json
uv run orionis openapi:export --audience public --title Catalog --api-version 1.0.0 --output contracts/openapi.json --check
```

La exportación pública desde la CLI exige versión explícita de la API y activa `--strict`. Puedes añadir `--strict` al inventario interno. Con `--server /v1` o una URL HTTP(S) sin credenciales ni consulta declara únicamente el prefijo externo. `--output` admite una ruta relativa a la raíz o una absoluta. Separa los destinos por audiencia y escribe fuera de los directorios de los sitios generados. `--check` compara bytes sin reemplazar el contrato ni el sitio. Revisa cambios semánticos por separado antes de aprobar el archivo.

| Código | Qué revisar |
| --- | --- |
| OAS001, OAS002 | Colisiones de plantillas o identificadores, convertidores, argumentos y parámetros repetidos. |
| OAS003, OAS004 | Fuente del cuerpo y estados, medios o modelos de éxito desconocidos. |
| OAS005, OAS006 | Tipos no importables, nombres duplicados de modelos o acceso ambiguo. |
| OAS007, OAS008 | Datos sensibles, referencias o ejemplos inválidos, selección vacía o archivo desactualizado. |

La salida del proceso es 0 si tiene éxito, 1 para errores del contrato o diferencias, 2 para opciones inválidas y 3 para errores controlados de carga o escritura. Un inventario vacío da aviso y falla en modo estricto. Conserva el informe y las cachés en privado. El análisis automático de credenciales no sustituye la revisión humana.

## Servir un sitio estático independiente con Swagger UI y revertir cambios

Añade `--ui-assets node_modules/swagger-ui-dist` con una copia local de `swagger-ui-dist@5.36.0`. El comando verifica las huellas y prepara `openapi-site/` junto a `openapi.json`. Es incompatible con `--check`. Sirve el directorio completo por HTTP desde un alojamiento estático, con idéntico control de acceso para el HTML, el JSON y los recursos. No se publica automáticamente ni se habilita el envío de solicitudes. Si usas rutas propias, protege cada GET, limita los archivos a una lista cerrada, marca cada ruta como `hidden` y evita `/_orionis/assets/`.

Actualiza todos los procesos de Orionis antes de introducir `.document()`. Reconstruye las cachés de arranque, comandos y rutas en un directorio por versión. Compara una exportación limpia con otra en caliente. Para volver atrás restaura el sitio aprobado y revierte las declaraciones junto con el framework, reconstruye las cachés compatibles y reinicia los procesos.
