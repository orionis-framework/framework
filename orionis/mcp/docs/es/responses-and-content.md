# Resultados, contenido y metadatos de MCP

Usa [`McpResponse`](api-reference.md) para construir contenido de una herramienta, un recurso o un prompt. Los constructores son independientes del transporte. `withMeta()`, `withContentMeta()`, `withAnnotations()`, `asUser()` y `asAssistant()` devuelven una nueva respuesta. Trata los valores internos como datos de solo lectura al compartir o reutilizar una respuesta.

## Devuelve resultados tipados de herramientas

Usa `McpResponse.structured(value)` cuando el cliente deba recibir un valor JSON como `structuredContent`. El constructor también genera un bloque de texto JSON. Una herramienta puede devolver varios bloques de contenido con un máximo de un valor estructurado. Si la herramienta declara un tipo de salida, el dispatcher valida y normaliza la salida estructurada exitosa antes de codificar el resultado.

Esta prueba usa el dispatcher en memoria. El esquema de salida permite de forma explícita la conversión del recuento. El texto JSON generado refleja la conversión y conserva sus anotaciones y metadatos. El texto escrito por la aplicación se mantiene intacto.

```python
import asyncio

import msgspec

from orionis.container.container import Container
from orionis.mcp import ContentAnnotations, McpResponse, Server, Tool
from orionis.schemas import Schema
from orionis.schemas.fields import Field
from orionis.schemas.metadata import Coerce
from orionis.test import McpTestClient


class CountOutput(Schema):
    count: Field[int, Coerce()]


class CountTool(Tool[object, CountOutput]):
    name = "count"

    def handle(self) -> tuple[McpResponse, McpResponse]:
        return (
            McpResponse.text("Inventory count"),
            McpResponse.structured({"count": "7"})
            .withMeta({"example.org/source": "inventory"})
            .withContentMeta({"example.org/unit": "items"})
            .withAnnotations(ContentAnnotations(audience=("assistant",), priority=0.8)),
        )


class CountServer(Server):
    name = "Inventory"
    version = "1.0.0"
    tools = (CountTool,)


async def main():
    result = await McpTestClient(Container(), CountServer).tool("count")
    result.assertOk()
    wire = result.message["result"]
    assert wire["structuredContent"] == {"count": 7}
    assert wire["content"][0]["text"] == "Inventory count"
    assert msgspec.json.decode(wire["content"][1]["text"]) == {"count": 7}
    assert wire["content"][1]["_meta"]["example.org/unit"] == "items"


asyncio.run(main())
```

Los constructores JSON normalizan esquemas de Orionis, valores `msgspec.Struct`, dataclasses, enumeraciones, fechas, UUID y decimales mediante msgspec. Usa cadenas como claves de objetos y números finitos. Los datos binarios anidados requieren una representación explícita. Si construyes un `CallToolResult` de bajo nivel, un resultado exitoso sigue sujeto a la validación del tipo de salida declarado y los bloques de texto quedan a cargo de la aplicación.

## Codifica recursos embebidos

```python
import base64

import msgspec

from orionis.mcp import McpResponse

value = {"ready": True, "count": 2}
json_result = McpResponse.resource("demo://status", value, "application/json")
packed = McpResponse.resource("demo://status", value, "application/msgpack")
assert msgspec.json.decode(json_result.content[0].resource.text) == value
assert (
    msgspec.msgpack.decode(base64.b64decode(packed.content[0].resource.blob)) == value
)
```

| MIME declarado | Representación embebida |
| --- | --- |
| `application/json` o un subtipo `application/*+json` | Texto JSON. Una cadena suministrada se conserva como texto. |
| `application/msgpack`, `application/x-msgpack`, `application/vnd.msgpack` o un subtipo `application/*+msgpack` | Bloque Base64 con MessagePack. Una cadena suministrada se codifica como un valor de cadena en MessagePack. |
| Otros tipos MIME | Suministra el contenido codificado como texto o búfer binario. |
| Omitido | Los datos estructurados usan JSON. El texto y los búferes binarios conservan su representación. |

La selección por MIME ignora mayúsculas, minúsculas y parámetros, y conserva la declaración explícita. Un búfer binario se codifica en Base64 como blob, sin serialización adicional a JSON o MessagePack. El MIME del recurso describe el contenido embebido. Ambos transportes usan JSON-RPC sobre JSON para envolver el mensaje.

Cuando un `Resource` devuelve `text()` o `structured()`, `resources/read` aplica el `mime_type` declarado. Para MessagePack, codifica el valor estructurado original cuando está disponible. Un resultado construido con `resource()` conserva su URI, MIME y contenido. La lectura de recursos acepta texto y bloques de recursos embebidos. Consulta la [guía de recursos](resources-and-prompts.md) para declarar sus manejadores.

## Selecciona bloques de contenido y errores

Usa `text()` para texto plano e `image()` o `audio()` para bytes con un MIME explícito. Los constructores binarios codifican los bytes en Base64. `resourceLink()` publica una URI y un nombre que el cliente puede seguir. Usa `resource()` para incluir los datos en el resultado. En un prompt, `asUser()` y `asAssistant()` seleccionan el rol de sus bloques.

Usa `error(message)` para un fallo de negocio esperado en una herramienta. La respuesta JSON-RPC incluye un resultado de herramienta con `isError` en true. Los parámetros inválidos, el acceso denegado y otros fallos de protocolo pasan por la ruta de errores del dispatcher. Mantén los detalles internos fuera del texto visible para el usuario.

## Establece metadatos y sugerencias de caché

- `withMeta()` añade `_meta` al resultado. `withContentMeta()` añade metadatos a cada bloque. Si combinas respuestas, usa valores coherentes para las claves de metadatos de resultado que se repitan.
- Usa metadatos de aplicación con espacio de nombres, como `example.org/source`. Los metadatos deben ser JSON finito y tener claves válidas. El dispatcher gestiona los metadatos reservados del protocolo. `MCP_MAX_METADATA_SIZE` limita los metadatos de petición y resultado. El límite de respuesta final también cuenta el contenido codificado.
- `ContentAnnotations` permite indicar audiencia, prioridad entre 0 y 1 inclusive y fecha de última modificación. `Icon` acepta una URI HTTPS o de datos, que Orionis deja a cargo del cliente.
- `CacheHint(ttl_ms=..., scope="private")` describe la caché del cliente. El TTL es un entero no negativo en milisegundos. Usa `public` solo para contenido que se pueda compartir entre identidades. Para lecturas con datos o estado de continuación, el dispatcher aplica TTL cero y ámbito privado.

Fuentes y pruebas [Constructores](../../responses.py) · [Normalización](../../normalization.py) · [Metadatos del protocolo](../../protocol/metavalidation.py) · [Pruebas de respuestas](../../../../tests/mcp/test_responses.py) · [Pruebas de límites](../../../../tests/mcp/test_audit_edges.py).

[Índice del módulo](README.md) · [English](../en/responses-and-content.md)
