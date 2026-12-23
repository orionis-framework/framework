# Probar herramientas MCP dentro del proceso

[Manual](README.md) · [English](../en/mcp-testing.md)

El cliente MCP envía JSON-RPC codificado al dispatcher real y abre un scope nuevo por llamada. Es una prueba de integración del protocolo y del contenedor, sin sockets. No sustituye una prueba de un proxy HTTP, origen autorizado o transporte stdio. La declaración del servidor siguiente pertenece al módulo de prueba y se ejecuta bajo el runner de Orionis.

`assertOk()` exige un resultado de tipo objeto y rechaza resultados ausentes o malformados, errores JSON-RPC y resultados de herramientas con `isError=True`. `assertTextContains()` busca únicamente en bloques de contenido de tipo `text` cuyo texto sea una cadena; el contenido ajeno o malformado no puede satisfacer la aserción.

## API del cliente

Importa `McpTestClient`, `McpTestResponse` y `TestCase` desde `orionis.test`.
`await self.mcp(server, config=None, *, app=None)` usa la aplicación actual
salvo que se le pase otro contenedor. También puedes construir el cliente
de forma síncrona con `McpTestClient(app, server, config=None)`. Pasa la
**clase** de servidor o un `CompiledMcpServer`; si ya está compilado se
reutiliza. Omitir `config` crea `McpConfig()`, no una copia de la
configuración del servidor en ejecución.

| Llamada | Resultado |
| --- | --- |
| `await client.tool(name, arguments=None)` | `McpTestResponse` para `tools/call`. Si se omiten los argumentos, envía `{}`. |
| `await client.request(method, params=None, *, meta=None, request_id=1)` | Consume el intercambio finito. `message` es el último objeto que no sea una notificación, o `{}` si no hubo ninguno; `notifications` es una tupla en orden de llegada de mensajes con clave `method`. |
| `client.stream(method, params=None, *, meta=None, request_id=1)` | Iterador async de mensajes JSON-RPC decodificados. Usa `async for` o `anext`, **no** `await client.stream(...)`. |

`request_id` admite un entero o una cadena. Las dos llamadas de menor nivel
envían la versión de protocolo MCP y capacidades de cliente vacías en
`params._meta`; puedes sobrescribirlas con `meta` en pruebas del protocolo.
Envía valores codificables como JSON. Un error de protocolo puede **venir
en `message`** sin que `request` lance una excepción. `assertOk()` exige
éxito; usa `assertTextContains(text)` por separado porque comprueba contenido,
no éxito. Ambas devuelven `None` o lanzan `AssertionError`; no las encadenes.

### Ejercitar una herramienta MCP real

```python
from orionis.mcp import McpResponse, Server, Tool
from orionis.schemas import Schema
from orionis.test import TestCase


class GreetingInput(Schema):
    name: str


class HelloTool(Tool[GreetingInput]):
    name = "hello"

    def handle(self, payload: GreetingInput) -> McpResponse:
        return McpResponse.text(f"Hello, {payload.name}")


class GreetingServer(Server):
    name = "greetings"
    tools = (HelloTool,)
    list_changed = True


class TestGreetingServer(TestCase):
    async def testHello(self) -> None:
        client = await self.mcp(GreetingServer)
        response = await client.tool("hello", {"name": "Ada"})
        response.assertOk()
        response.assertTextContains("Hello, Ada")
        self.assertEqual(response.notifications, ())
```

### Cerrar una suscripción después de la primera notificación

En el mismo módulo de pruebas, fija un plazo y cierra el generador al salir
antes de consumirlo por completo. El ámbito de petición se mantiene activo
entre mensajes hasta que el iterador se agota o se cierra. Reutiliza un
cliente si las operaciones deben compartir el bus de eventos en memoria;
dos clientes no comparten suscripciones.

```python
import asyncio
from contextlib import aclosing
from orionis.mcp.protocol.constants import SUBSCRIPTION_ID


class TestGreetingSubscription(TestCase):
    async def testSubscriptionId(self) -> None:
        client = await self.mcp(GreetingServer)
        async with (
            asyncio.timeout(5),
            aclosing(
                client.stream(
                    "subscriptions/listen",
                    {"notifications": {"toolsListChanged": True}},
                    request_id="watch-tools",
                )
            ) as messages,
        ):
            first = await anext(messages)
            self.assertEqual(first["params"]["_meta"][SUBSCRIPTION_ID], "watch-tools")
```

Una prueba de las aserciones de respuesta no necesita una aplicación:

```python
from orionis.test import McpTestResponse

response = McpTestResponse({"jsonrpc": "2.0", "id": 1, "result": {}})
response.assertOk()
assert response.notifications == ()
```

## Fuentes y siguientes pasos

[mcp.py](../../clients/mcp.py) · [case.py](../../cases/case.py)

[Volver al índice del módulo](README.md).
