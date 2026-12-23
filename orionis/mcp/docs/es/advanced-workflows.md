# Progreso, continuación, suscripciones y extensiones

Usa los [constructores de respuesta](responses-and-content.md) para devolver el resultado final. Usa el flujo de progreso, las solicitudes de datos adicionales y las suscripciones cuando el cliente necesite actualizaciones durante una llamada o entre peticiones independientes.

## Informa del progreso antes del resultado final

Un generador asíncrono puede emitir actualizaciones con `McpResponse.progress()` seguidas de contenido. Incluye un `progressToken` de tipo cadena o entero en `_meta` para recibir `notifications/progress`. Si falta el token, el dispatcher omite las actualizaciones. Los valores de progreso emitidos deben ser finitos y estrictamente crecientes. Los demás valores se acumulan hasta el resultado final dentro del límite `MCP_MAX_RESPONSE_SIZE`. Libera los recursos propios en `finally` y deja que se propague la cancelación.

```python
import asyncio

from orionis.container.container import Container
from orionis.mcp import McpResponse, Server, Tool
from orionis.test import McpTestClient


class ReportTool(Tool):
    name = "report"

    async def handle(self):
        yield McpResponse.progress(0, total=2, message="Starting")
        yield McpResponse.progress(2, total=2, message="Ready")
        yield McpResponse.text("Report ready")


class Reports(Server):
    name = "Reports"
    version = "1.0.0"
    tools = (ReportTool,)


async def main():
    client = McpTestClient(Container(), Reports)
    silent = await client.tool("report")
    silent.assertTextContains("Report ready")
    assert silent.notifications == ()

    response = await client.request(
        "tools/call", {"name": "report"}, meta={"progressToken": "report-1"}
    )
    response.assertTextContains("Report ready")
    assert [item["params"]["progress"] for item in response.notifications] == [0, 2]


asyncio.run(main())
```

## Solicita datos y continúa con una nueva llamada

Las herramientas, los recursos y los prompts pueden devolver `InputRequiredResult(inputRequests=..., requestState=...)` como resultado intermedio. El cliente resuelve las solicitudes identificadas por clave y vuelve a invocar el método original con `inputResponses` y el `requestState` recibido, si lo hay. Cada llamada abre su propio ámbito. Anuncia las capacidades en el `_meta` de la petición actual bajo `io.modelcontextprotocol/clientCapabilities`.

- `elicitation/create` admite un formulario o una URL. Los formularios aceptan objetos planos con campos primitivos y listas de selección múltiple con valores de cadena enumerados. Anuncia `elicitation.form` o `elicitation.url` según corresponda.
- `sampling/createMessage` y `roots/list` siguen disponibles como métodos obsoletos de compatibilidad para los clientes que anuncien las capacidades correspondientes.
- Valida la clave, la acción y el contenido de la respuesta en el manejador. El dispatcher comprueba la forma de la respuesta. La validación de aplicación determina si cumple la decisión esperada y las reglas del dominio.

Esta herramienta pide una etiqueta y la devuelve sin ejecutar una operación externa.

```python
import asyncio
from collections.abc import Mapping

from orionis.container.container import Container
from orionis.mcp import InputRequiredResult, McpRequest, McpResponse, Server, Tool
from orionis.mcp.protocol.constants import CLIENT_CAPABILITIES
from orionis.test import McpTestClient


class LabelTool(Tool):
    name = "label"

    def handle(self, request: McpRequest):
        if request.input_responses:
            response = request.input_responses.get("choice")
            if not isinstance(response, Mapping) or response.get("action") != "accept":
                return McpResponse.text("No label selected")
            content = response.get("content")
            label = content.get("label") if isinstance(content, Mapping) else None
            if not isinstance(label, str) or not label.strip() or len(label) > 32:
                return McpResponse.error("Choose a label between 1 and 32 characters")
            return McpResponse.text(f"Label: {label.strip()}")

        return InputRequiredResult(
            inputRequests={
                "choice": {
                    "method": "elicitation/create",
                    "params": {
                        "message": "Choose a label",
                        "requestedSchema": {
                            "type": "object",
                            "properties": {
                                "label": {"type": "string", "maxLength": 32}
                            },
                            "required": ["label"],
                        },
                    },
                }
            }
        )


class Labels(Server):
    name = "Labels"
    version = "1.0.0"
    tools = (LabelTool,)


async def main():
    client = McpTestClient(Container(), Labels)
    capabilities = {CLIENT_CAPABILITIES: {"elicitation": {"form": {}}}}
    first = await client.request("tools/call", {"name": "label"}, meta=capabilities)
    assert first.message["result"]["resultType"] == "input_required"
    second = await client.request(
        "tools/call",
        {
            "name": "label",
            "inputResponses": {
                "choice": {"action": "accept", "content": {"label": "Draft"}}
            },
        },
        meta=capabilities,
        request_id=2,
    )
    second.assertTextContains("Label: Draft")


asyncio.run(main())
```

Inyecta `McpState` para proteger datos de continuación confiables. Usa `seal(request, value, ttl=300)` y devuelve el token como `requestState`. Al continuar, usa `open(request)` antes de leer los valores protegidos. Configura `app.cipher` con AES-128-GCM o AES-256-GCM. Los workers que puedan recibir la misma continuación necesitan compartir la clave y el cifrado de aplicación. El token vincula los datos al vencimiento, a la identidad, al servidor de confianza, al método, al destino y a los argumentos. Aplica idempotencia en la aplicación cuando el efecto sea persistente.

## Suscríbete a cambios

Activa `Server.list_changed` para los cambios de catálogo y `Server.resource_subscriptions` para las actualizaciones de recursos. El cliente invoca `subscriptions/listen` con los filtros deseados en `notifications`. El flujo comienza con `notifications/subscriptions/acknowledged` y los filtros aceptados. El identificador de suscripción corresponde al de la petición original.

| Filtro de la petición | Evento publicado |
| --- | --- |
| `toolsListChanged: true` | `notifications/tools/list_changed` |
| `promptsListChanged: true` | `notifications/prompts/list_changed` |
| `resourcesListChanged: true` | `notifications/resources/list_changed` |
| `resourceSubscriptions: ["demo://status"]` | `notifications/resources/updated` para las URI aceptadas |

Para un servidor registrado, ejecuta `await Mcp.toolsChanged(ServerClass)`, `promptsChanged()`, `resourcesChanged()` o `resourceUpdated(ServerClass, uri)` tras el cambio correspondiente. Las suscripciones a recursos comprueban el acceso al admitir la URI y en cada actualización. Las actualizaciones denegadas se omiten y los demás filtros siguen activos.

HTTP entrega las notificaciones por SSE con mensajes para mantener la conexión. STDIO las entrega como mensajes JSON separados por saltos de línea. Las suscripciones predeterminadas son locales al proceso y cada listener nuevo empieza con un búfer vacío. El bus agrupa los cambios pendientes duplicados y cierra un listener si llega un cambio distinto cuando el búfer está lleno. En pruebas locales, usa `McpTestClient.stream(...)` y cierra el flujo cuando termines. El ámbito de la petición sigue activo hasta que el flujo termine o se cierre.

## Busca y ejecuta herramientas de un catálogo

Usa `Server.tools = (ToolCatalog(ToolA, ToolB),)` para publicar un catálogo buscable en lugar de entradas individuales. Los nombres iniciales son `search_tools` y `execute_tools`. Usa `search_name` y `execute_name` para elegir otros. La búsqueda acepta una consulta y un límite de resultados. Aplica las reglas de acceso de la petición y devuelve metadatos y esquemas de las coincidencias.

```python
import asyncio

from orionis.container.container import Container
from orionis.mcp import McpResponse, Server, Tool, ToolCatalog
from orionis.test import McpTestClient


class UnitsTool(Tool):
    name = "units"
    description = "Describe inventory measurement units."

    def handle(self):
        return McpResponse.text("Inventory is counted in items.")


class Inventory(Server):
    name = "Inventory"
    version = "1.0.0"
    tools = (ToolCatalog(UnitsTool),)


async def main():
    client = McpTestClient(Container(), Inventory)
    found = await client.tool("search_tools", {"query": "inventory", "limit": 1})
    found.assertOk()
    assert found.message["result"]["structuredContent"]["tools"][0]["name"] == "units"

    batch = await client.tool("execute_tools", {"calls": [{"name": "units"}]})
    batch.assertOk()
    results = batch.message["result"]["structuredContent"]["results"]
    assert (
        results[0]["result"]["content"][0]["text"] == "Inventory is counted in items."
    )


asyncio.run(main())
```

Envía las llamadas de catálogo mediante `execute_tools`. Las llamadas se ejecutan en orden y se detienen en el primer error de herramienta. El catálogo consume las notificaciones intermedias de las herramientas internas que devuelven un flujo. Orionis limita el lote y su salida. Si una herramienta requiere datos adicionales, continúa mediante `execute_tools` con una sola entrada en `calls`. Considera que las operaciones anteriores de un lote fallido ya se intentaron.

## Añade un método de protocolo negociado

Declara un `McpExtension` en `Server.extensions` con un identificador con espacio de nombres, un mapa de manejadores y un `msgspec.json.Decoder` tipado por método. El servidor anuncia las capacidades de la extensión mediante discovery. El cliente incluye el identificador en `extensions` dentro de las capacidades de la petición. Deriva los structs de petición y resultado de `RequestParams` y `CompleteResult` para incluir los campos comunes del protocolo.

```python
import asyncio

import msgspec

from orionis.container.container import Container
from orionis.mcp import McpExtension, McpRequest, Server
from orionis.mcp.protocol.constants import CLIENT_CAPABILITIES
from orionis.mcp.protocol.requests import RequestParams
from orionis.mcp.protocol.results import CompleteResult
from orionis.test import McpTestClient


class CountParams(RequestParams, frozen=True, kw_only=True):
    count: int


class CountResult(CompleteResult, frozen=True, kw_only=True):
    doubled: int


def double_count(request: McpRequest, params: CountParams) -> CountResult:
    return CountResult(doubled=2 * params.count)


class Counter(Server):
    name = "Counter"
    version = "1.0.0"
    extensions = (
        McpExtension(
            identifier="example.org/counting",
            methods={"example.org/double": double_count},
            decoders={"example.org/double": msgspec.json.Decoder(CountParams)},
        ),
    )


async def main():
    client = McpTestClient(Container(), Counter)
    response = await client.request(
        "example.org/double",
        {"count": 4},
        meta={CLIENT_CAPABILITIES: {"extensions": {"example.org/counting": {}}}},
    )
    response.assertOk()
    assert response.message["result"]["doubled"] == 8


asyncio.run(main())
```

Un hook de esquema puede añadir metadatos de extensión. Mantén los nombres, campos estándar, esquemas, MIME y claves reservadas bajo el contrato compilado del protocolo. Aplica la autorización de aplicación necesaria dentro del manejador de extensión.

Fuentes y pruebas [Dispatcher](../../dispatcher.py) · [Validación de la continuación](../../protocol/mrtr.py) · [Estado sellado](../../state.py) · [Bus de eventos](../../subscriptions/event_bus.py) · [Catálogo](../../server/catalog.py) · [Extensiones](../../server/extension.py) · [Pruebas de despacho](../../../../tests/mcp/test_dispatcher.py) · [Pruebas de eventos](../../../../tests/mcp/test_event_bus.py).

[Referencia de API](api-reference.md) · [Transportes y límites](transports-and-configuration.md) · [Índice del módulo](README.md) · [English](../en/advanced-workflows.md)
