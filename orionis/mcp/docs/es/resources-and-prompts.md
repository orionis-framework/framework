# Recursos, plantillas URI y prompts

Usa `Resource` para publicar contenido en una URI de la aplicación. Usa `Prompt` para construir mensajes reutilizables con rol de usuario o asistente. Registra las clases en `Server.resources` y `Server.prompts`.

## Leer un recurso parametrizado

Declara una `uri` absoluta o una `uri_template`. Los registros de URI exactas tienen prioridad sobre las plantillas. El handler puede recibir una variable de la plantilla ya decodificada mediante un parámetro con el mismo nombre y una anotación de tipo. Un `McpRequest` inyectado también expone `uri` y `uri_variables`.

```python
import asyncio
import json

from orionis.container.container import Container
from orionis.mcp import McpRequest, McpResponse, Resource, Server
from orionis.test import McpTestClient


class CatalogItemResource(Resource):
    uri_template = "catalog://items/{item_id}"
    mime_type = "application/json"

    def handle(self, item_id: str, request: McpRequest) -> McpResponse:
        assert request.uri is not None
        assert request.uri_variables["item_id"] == item_id
        return McpResponse.resource(request.uri, {"id": item_id}, self.mime_type)


class DirectoryServer(Server):
    name = "Directory"
    resources = (CatalogItemResource,)


async def example() -> None:
    client = McpTestClient(Container(), DirectoryServer)
    listing = await client.request("resources/templates/list")
    listing.assertOk()
    template = listing.message["result"]["resourceTemplates"][0]
    assert template["uriTemplate"] == "catalog://items/{item_id}"

    uri = "catalog://items/caf%C3%A9"
    response = await client.request("resources/read", {"uri": uri})
    response.assertOk()
    item = response.message["result"]["contents"][0]
    assert item["uri"] == uri
    assert json.loads(item["text"]) == {"id": "café"}


asyncio.run(example())
```

Orionis expande las plantillas URI con `uritemplate`. Invierte automáticamente las expresiones simples, como `{item_id}`. Para una expresión que requiera una inversa explícita, implementa un método síncrono, estático o de clase, `match(uri)` que devuelva un mapping de variables o `None`. Orionis comprueba cada candidato volviendo a expandir la plantilla. Los modificadores de prefijo requieren valores escalares.

Publica los metadatos de catálogo que necesites mediante `name`, `title`, `description`, `mime_type`, `icons`, `meta`, `size`, `cache` y `annotations`. El handler decide cómo resolver la URI a contenido. Si el registro está protegido, comprueba el acceso a ese recurso decodificado antes de devolver los datos.

## Obtener un prompt y ofrecer autocompletado

Declara cada argumento de texto por nombre con `PromptArgument`. `required=True` exige que la clave esté presente. Los argumentos desconocidos y los valores que no son cadenas se rechazan. Un handler de prompt puede devolver uno o varios `McpResponse` con `asUser()` o `asAssistant()`. El cliente decide cómo usar los mensajes devueltos.

```python
import asyncio

from orionis.container.container import Container
from orionis.mcp import (
    Completion,
    McpConfig,
    McpResponse,
    Prompt,
    PromptArgument,
    Server,
)
from orionis.test import McpTestClient


class ExplainPrompt(Prompt):
    arguments = (PromptArgument(name="topic", required=True),)

    def handle(self, topic: str) -> McpResponse:
        return McpResponse.text(f"Explain {topic}.").asUser()

    def complete(self) -> Completion:
        return Completion(values=("routes", "resources"))


class SummaryPrompt(Prompt):
    def handle(self) -> McpResponse:
        return McpResponse.text("Summarize the example.").asAssistant()


class GuideServer(Server):
    name = "Guide"
    prompts = (ExplainPrompt, SummaryPrompt)


async def example() -> None:
    client = McpTestClient(Container(), GuideServer, McpConfig(default_page_size=1))
    first = await client.request("prompts/list")
    first.assertOk()
    page = first.message["result"]
    assert page["prompts"][0]["name"] == "explain"
    next_page = await client.request("prompts/list", {"cursor": page["nextCursor"]})
    next_page.assertOk()
    assert next_page.message["result"]["prompts"][0]["name"] == "summary"

    prompt = await client.request(
        "prompts/get", {"name": "explain", "arguments": {"topic": "routes"}}
    )
    prompt.assertOk()
    assert prompt.message["result"]["messages"][0]["role"] == "user"

    result = await client.request(
        "completion/complete",
        {
            "ref": {"type": "ref/prompt", "name": "explain"},
            "argument": {"name": "topic", "value": "r"},
        },
    )
    result.assertOk()
    assert result.message["result"]["completion"]["values"] == ["routes", "resources"]


asyncio.run(example())
```

Define `complete()` en un prompt o en una plantilla de recurso para ofrecer sugerencias. Puede devolver `Completion`, una lista o una tupla de hasta 100 cadenas. Identifica el prompt por su nombre y el recurso por la URI de su plantilla. El dispatcher valida los nombres de argumentos y aplica las comprobaciones de acceso de la primitiva antes de invocar `complete()`. Inyecta `McpRequest` para consultar el argumento, el prefijo y el contexto opcional en `request.params`.

## Recorrer listados paginados

Usa `tools/list`, `resources/list`, `resources/templates/list` o `prompts/list`. La opción `default_page_size` limita cada página. Continúa con el `nextCursor` devuelto hasta que deje de aparecer. El cursor pertenece a su método de listado. La visibilidad y la autorización se vuelven a comprobar en cada página y lectura. Un cambio de identidad o de política puede modificar lo que se muestra.

[Referencia de API](api-reference.md) · [Herramientas tipadas](servers-and-tools.md) · [Respuestas y contenido](responses-and-content.md) · [Índice](README.md) · [English](../en/resources-and-prompts.md)

[Declaraciones del servidor](../../server/primitives.py) · [Resolución de URI](../../server/templates.py) · [Dispatcher](../../dispatcher.py) · [Pruebas de plantillas](../../../../tests/mcp/server/test_templates.py) · [Pruebas del dispatcher](../../../../tests/mcp/test_dispatcher.py)
