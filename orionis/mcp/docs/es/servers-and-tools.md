# Servidores y herramientas tipadas

Define una subclase de `Server` y coloca las clases `Tool`, `Resource` o `Prompt` en las tuplas de declaraciones. El gestor compila las declaraciones y las firmas antes de atender llamadas. El dispatcher construye los handlers en el ámbito activo de cada petición. Mantén los datos de cada llamada en el handler o en servicios vinculados a ese ámbito.

## Invocar una herramienta sin abrir un socket

El ejemplo usa un payload tipado, una petición inyectada y una política de acceso de la aplicación. `McpTestClient` comprueba en memoria la serialización JSON-RPC y el dispatcher nativo.

```python
import asyncio

from orionis.container.container import Container
from orionis.mcp import McpRequest, McpResponse, Server, Tool, ToolAnnotations
from orionis.schemas import Schema
from orionis.test import McpTestClient


class GreetingInput(Schema):
    name: str


class GreetingPolicy:
    def __init__(self, allowed: bool) -> None:
        self.allowed = allowed


class GreetingTool(Tool[GreetingInput, str]):
    name = "greet"
    description = "Return a greeting."
    annotations = ToolAnnotations(read_only=True, destructive=False)

    def authorize(self, policy: GreetingPolicy) -> bool:
        return policy.allowed

    def handle(self, payload: GreetingInput, request: McpRequest) -> McpResponse:
        assert request.method == "tools/call"
        return McpResponse.structured(f"Hello, {payload.name}!")


class DemoServer(Server):
    name = "Demo"
    tools = (GreetingTool,)


async def example() -> None:
    app = Container()
    policy = GreetingPolicy(allowed=True)
    app.instance(GreetingPolicy, policy)
    client = McpTestClient(app, DemoServer)
    result = await client.tool("greet", {"name": "Ada"})
    result.assertOk()
    result.assertTextContains("Hello, Ada!")

    policy.allowed = False
    listing = await client.request("tools/list")
    listing.assertOk()
    assert listing.message["result"]["tools"] == []
    denied = await client.tool("greet", {"name": "Ada"})
    assert "error" in denied.message


asyncio.run(example())
```

Fija `name` explícitamente cuando los clientes dependan de ese nombre. Por defecto, Orionis quita el sufijo de la primitiva y convierte el nombre de la clase a kebab-case. Los nombres explícitos admiten entre 1 y 128 letras ASCII, dígitos, puntos, guiones bajos o guiones. El compilador valida los metadatos y rechaza los nombres duplicados de herramientas.

## Entrada, salida e inyección

- Declara los tipos mediante `Tool[Input, Output]` o con los atributos de clase `input` y `output`. La entrada declarada describe un objeto. Si la herramienta carece de una declaración de entrada, envía argumentos vacíos.
- Anota en `handle()` el payload y las dependencias inyectables que necesites. El plan de invocación admite un único payload tipado. Resuelve `McpRequest`, `IAuthenticationContext` y las dependencias del contenedor por separado de los argumentos del cliente. Un `Request` HTTP nativo o `IRequest` requiere una llamada HTTP.
- Los handlers pueden ser síncronos o asíncronos. El validador aplica las reglas de los esquemas y los marcadores explícitos `Coerce`, también en tipos anulables, colecciones y estructuras nativas `msgspec.Struct`. Mantén resolubles en ejecución las anotaciones de los servicios requeridos.
- Devuelve `McpResponse` para contenido y `McpResponse.structured(value)` para datos tipados. Declara un tipo de salida compatible con el valor estructurado. El dispatcher nativo también admite listas o tuplas de respuestas de contenido y valida los resultados explícitos del protocolo. Consulta [respuestas y contenido](responses-and-content.md).

Un payload de herramienta inválido produce un resultado con `isError=true`. Usa `McpResponse.error(message)` para un fallo de aplicación esperado. Las excepciones inesperadas de ejecución se comunican con un mensaje saneado.

## Visibilidad y autorización

Define `shouldRegister()` cuando la disponibilidad dependa de la petición. Define `authorize()` para comprobar permisos. Ambos métodos pueden recibir contexto y servicios inyectados. El dispatcher aplica esas comprobaciones al filtrar listados y las vuelve a ejecutar en las llamadas directas. Las comprobaciones de acceso ocurren antes de convertir el payload y ejecutar el handler.

Para datos protegidos, basa la autorización en la política de la aplicación y en `request.authentication` o `request.identity`. Los mappings de entrada son copias de solo lectura. `request.clientCapabilities` contiene las declaraciones de la llamada actual. `ToolAnnotations` anuncia el comportamiento a los clientes. La política de la aplicación controla el acceso.

## Registrar el servidor de la aplicación

Importa `Mcp` desde `orionis.support.facades`. Registra `Mcp.local("demo", DemoServer)` o `Mcp.web("/mcp/demo", DemoServer)` en un archivo de rutas AI configurado mediante `app.withRouting(ai=...)`. Puedes reutilizar la declaración del servidor en ambos transportes. Consulta [transportes y configuración](transports-and-configuration.md) para el arranque y las políticas del endpoint.

[Referencia de API](api-reference.md) · [Recursos y prompts](resources-and-prompts.md) · [Índice](README.md) · [English](../en/servers-and-tools.md)

[Declaraciones del servidor](../../server/primitives.py) · [Compilador](../../server/compiler.py) · [Invocador](../../invoker.py) · [Dispatcher](../../dispatcher.py) · [Pruebas del dispatcher](../../../../tests/mcp/test_dispatcher.py)
