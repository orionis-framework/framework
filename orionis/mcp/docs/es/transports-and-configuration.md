# HTTP, STDIO y configuración

## Registrar los endpoints antes del arranque

Coloca las declaraciones en un archivo de rutas de IA como `routes/ai.py` y selecciónalo en el arranque con `app.withRouting(ai="routes/ai.py")`. El proveedor carga esos archivos al iniciar la aplicación. Este ejemplo registra una herramienta de saludo a través de una ruta API y un identificador local explícito.

```python
from orionis.mcp import McpResponse, Server, Tool
from orionis.schemas import Schema
from orionis.support.facades import Mcp


class GreetInput(Schema):
    name: str


class GreetTool(Tool[GreetInput, str]):
    name = "greet"
    description = "Return a greeting."

    def handle(self, payload: GreetInput) -> McpResponse:
        return McpResponse.structured(f"Hello, {payload.name}!")


class ApplicationServer(Server):
    name = "Application"
    version = "1.0.0"
    tools = (GreetTool,)


Mcp.web("/mcp/application", ApplicationServer)
Mcp.local("application", ApplicationServer)
```

`Mcp.web(path, server)` devuelve el constructor de una ruta POST nativa. Usa una ruta fija y mantén también fijos sus prefijos. `Mcp.local(name, server)` registra un identificador para STDIO. El identificador comienza con una letra ASCII o un dígito, tiene hasta 128 caracteres y admite letras ASCII, dígitos, puntos, guiones y guiones bajos. Inicia un identificador registrado por proceso STDIO. Consulta [servidores y herramientas](servers-and-tools.md) y la [referencia de API](api-reference.md).

## Enviar una petición HTTP

Este checkout admite la revisión MCP `2026-07-28`. Usa el método sin estado `server/discover` para consultar los metadatos y las capacidades del servidor. Cada petición incluye su versión y las capacidades que declara el cliente.

| Entrada | Requisito |
| --- | --- |
| Método | `POST` para los mensajes MCP. |
| `Content-Type` | Una única cabecera con el tipo de medio `application/json`. |
| `Accept` | Incluye explícitamente `application/json` y `text/event-stream` con calidad positiva. |
| `MCP-Protocol-Version` y `MCP-Method` | Coinciden con `params._meta["io.modelcontextprotocol/protocolVersion"]` y el `method` de JSON-RPC. |
| `MCP-Name` | Coincide con `params.name` para `tools/call` o `prompts/get`, o con `params.uri` para `resources/read`. |
| `MCP-Param-<name>` | Coincide con los argumentos presentes que tengan la anotación `x-mcp-header` en el esquema de entrada compilado. La anotación se aplica a propiedades primitivas alcanzables estáticamente. |

Ejecuta esta comprobación con `await` en una prueba con la aplicación registrada y su ciclo de vida ASGI activo. El transporte ASGI de HTTPX llama a la aplicación dentro del mismo proceso y no abre un puerto. El argumento `json=` establece `Content-Type: application/json`.

```python
from httpx import ASGITransport, AsyncClient

from orionis import Application


async def check_http(app: Application) -> None:
    version = "2026-07-28"
    headers = {
        "Accept": "application/json, text/event-stream",
        "MCP-Protocol-Version": version,
        "MCP-Method": "tools/call",
        "MCP-Name": "greet",
    }
    body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "greet",
            "arguments": {"name": "Ada"},
            "_meta": {
                "io.modelcontextprotocol/protocolVersion": version,
                "io.modelcontextprotocol/clientCapabilities": {},
            },
        },
    }
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://127.0.0.1",
    ) as client:
        response = await client.post("/mcp/application", headers=headers, json=body)
    assert response.status_code == 200
    assert response.json()["result"]["structuredContent"] == "Hello, Ada!"
```

Las respuestas finitas usan JSON. Las llamadas con streaming y las suscripciones usan SSE. Las notificaciones HTTP sin identificador de petición reciben un `202` vacío tras validar HTTP y el sobre JSON-RPC. Las cabeceras reflejadas se exigen en peticiones con identificador. El tipo MIME del contenido de un recurso permanece dentro del resultado JSON-RPC. Consulta [respuestas y contenido](responses-and-content.md) y [streaming y suscripciones](advanced-workflows.md).

## Proteger el endpoint HTTP

Configura `mcp.allowed_origins` con los orígenes serializados de tus clientes de navegador de confianza. Si la petición incluye `Origin`, debe contener una única coincidencia exacta. Las entradas constan de esquema, host y puerto opcional. Usa `[]` para rechazar todas las peticiones que lleven la cabecera Origin. El control de origen admite las peticiones sin esa cabecera. Aplica por separado la lista de hosts permitidos, la política CORS y la autenticación HTTP de la aplicación. Añade middleware de autenticación API al constructor de rutas cuando el endpoint exija credenciales y aplica los hooks de autorización para restringir operaciones individuales.

La política del endpoint MCP comprueba el origen antes del manejador HTTP y también se aplica al preflight. Convierte los errores HTTP ordinarios a JSON de protocolo y conserva cabeceras como `Allow` o `WWW-Authenticate` cuando corresponda. Con un origen permitido y una política CORS compatible, la capa HTTP puede responder al preflight. Consulta la [guía de seguridad HTTP](../../../http/docs/es/middleware-and-security.md) y la [guía de autenticación](../../../auth/docs/es/README.md) para configurar las políticas compartidas.

## Usar STDIO

Desde la raíz de la aplicación configurada, lista los identificadores disponibles o inicia el identificador explícito `application`. Los generadores son `make:mcp-server`, `make:mcp-tool`, `make:mcp-resource` y `make:mcp-prompt`.

```shell
orionis mcp:list
orionis mcp:start application
```

El cliente escribe un mensaje JSON-RPC UTF-8 por línea en stdin. Por ejemplo, envía esta petición de descubrimiento seguida de un salto de línea.

```json
{"jsonrpc":"2.0","id":1,"method":"server/discover","params":{"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientCapabilities":{}}}}
```

Reserva stdout para los mensajes del protocolo y envía los diagnósticos a stderr. Mantén ambos flujos separados al lanzar el proceso. Al invocar el CLI desde Python, proporciona un stdout con un búfer binario. El transporte informa de un error de arranque si stdout solo admite texto o comparte su objeto de búfer con stderr.

STDIO admite notificaciones de cancelación para peticiones activas y comparte el dispatcher con HTTP. La respuesta se escribe y se vacía como una línea completa, incluso cuando el flujo de salida solo admite escrituras parciales. El transporte informa de un fallo si la salida deja de aceptar bytes.

## Configurar los límites de trabajo

Pasa los ajustes con `app.withConfigMcp(...)` antes del arranque o edita la [configuración de la aplicación de ejemplo](../../../../config/mcp.py). El `McpConfig` del núcleo lee sus propios valores predeterminados. La aplicación de ejemplo usa las mismas variables de entorno y proporciona el origen de Orionis MCP Inspector si `CORS_ALLOW_ORIGINS` no está definido. La lista de orígenes se copia. El proveedor acepta un `McpConfig`, un mapa con la configuración o `None` para los valores predeterminados. Los demás tipos fallan en la validación aunque su valor sea falsy.

| Campo | Variable de entorno | Valor predeterminado |
| --- | --- | --- |
| `max_request_size` | `MCP_MAX_REQUEST_SIZE` | `HTTP_MAX_BODY_SIZE` o 1 MiB |
| `max_concurrent_requests` | `MCP_MAX_CONCURRENT_REQUESTS` | `HTTP_MAX_CONCURRENT_REQUESTS` o 32 |
| `default_page_size` | `MCP_DEFAULT_PAGE_SIZE` | 50 |
| `max_page_size` | `MCP_MAX_PAGE_SIZE` | 100 |
| `max_response_size` | `MCP_MAX_RESPONSE_SIZE` | 4 MiB |
| `max_metadata_size` | `MCP_MAX_METADATA_SIZE` | 64 KiB |
| `subscription_buffer_size` | `MCP_SUBSCRIPTION_BUFFER_SIZE` | 64 |
| `max_subscriptions` | `MCP_MAX_SUBSCRIPTIONS` | 1024 |
| `max_resource_subscriptions` | `MCP_MAX_RESOURCE_SUBSCRIPTIONS` | 64 |
| `subscription_keepalive` | `MCP_SUBSCRIPTION_KEEPALIVE` | 15 segundos |
| `tool_search_max_results` | `MCP_TOOL_SEARCH_MAX_RESULTS` | 20 |
| `tool_search_max_calls` | `MCP_TOOL_SEARCH_MAX_CALLS` | 5 |
| `tool_search_max_output_bytes` | `MCP_TOOL_SEARCH_MAX_OUTPUT_BYTES` | 256 KiB |
| `allowed_origins` | `CORS_ALLOW_ORIGINS` | `[]` en el núcleo. La aplicación de ejemplo usa el origen del Inspector. |

Los límites numéricos deben ser positivos, el intervalo de keepalive debe ser finito y el tamaño de página predeterminado debe caber en el máximo. El límite de concurrencia del endpoint HTTP incluye los flujos de respuesta activos hasta su cierre. La capa HTTP mantiene sus propios límites de peticiones y concurrencia. MCP responde con `413` cuando la petición excede el tamaño permitido y con `503` cuando se agota la capacidad. Los ciclos de cierre de HTTP y CLI ejecutan el hook de apagado registrado por el gestor.

La implementación y las pruebas incluyen el [gestor](../../manager.py), el [transporte HTTP](../../transport/http.py), la [validación de cabeceras](../../transport/headers.py), el [transporte STDIO](../../transport/stdio.py), las [pruebas de política HTTP](../../../../tests/mcp/transport/test_kernel_policy.py) y las [pruebas de STDIO](../../../../tests/mcp/transport/test_stdio.py).

[Índice del módulo](README.md) · [English](../en/transports-and-configuration.md)
