# Crear un hub con operaciones tipadas

[Índice de realtime](README.md) · [English](../en/hubs-and-methods.md)

Usa un Hub para agrupar operaciones que comparten audiencia y protocolo. Solo métodos de instancia ordinarios marcados con `@remote` son invocables. Un método público sin ese decorador permanece fuera de la superficie remota.

## Generar un hub

```shell
python -B reactor make:realtime-hub chat
```

Crea `app/realtime/hubs/chat_hub.py` con `ChatHub(Hub)` y un método asíncrono `echo(message: str) -> str` marcado con `@remote`. Regístralo explícitamente en tus rutas WebSocket:

```python
from app.realtime.hubs.chat_hub import ChatHub
from orionis.support.facades import Route

Route.hub("/realtime/chat", ChatHub)
```

El generador respeta `app_realtime_hubs`, admite subcarpetas y no sobrescribe archivos existentes. El sufijo `Hub` se añade una sola vez. Para conexiones de texto sin RPC usa `make:realtime-socket`, descrito en [WebSocket](../../../http/docs/es/websockets.md).

## Operaciones tipadas

```python
from orionis.realtime import Hub, remote


class MathHub(Hub):
    @remote(name="sum")
    async def add(self, first: int, second: int = 2) -> int:
        return first + second
```

Declara la clase en un módulo importable de la aplicación. En el archivo de
rutas WebSocket registrado usa `Route.hub("/realtime/math", MathHub)`, con
`Route` de `orionis.support.facades`. El cliente llama a `sum`, **no** a `add`.
Con `args: [3]` obtiene `5`; con `[2, 3]` también obtiene `5`. Consulta el
[intercambio completo](protocol-and-streaming.md). `protocol="msgpack"` fija
tramas binarias para toda la ruta; el valor predeterminado es JSON en texto.

## Datos y servicios

Anota cada parámetro después de `self`. Escalares, enumeraciones, `Literal`,
colecciones admitidas, uniones de datos y `msgspec.Struct` son datos del
cliente. Una clase de servicio se resuelve en el contenedor: los argumentos
posicionales la saltan y el cliente no puede suministrarla por nombre. Una
unión mixta de servicio y datos es ambigua y se rechaza (un servicio opcional
se resuelve como servicio). Se admiten valores predeterminados y parámetros
exclusivos por nombre. Argumentos ausentes, duplicados o desconocidos producen
`invalid_arguments`; una conversión o regla de esquema fallida produce
`validation_error`. Los esquemas Orionis anidados en colecciones o structs
ordinarios ejecutan sus reglas síncronas o async antes de llamar al método.

La conversión sigue siendo estricta salvo que una anotación utilice `Coerce` explícitamente. La preparación compartida de schemas aplica ese marcador a schemas opcionales, colecciones, wrappers Struct y escalares marcados sin modificar los datos del llamador. Las instancias Struct existentes se expanden y revalidan, sin omitir tipos de campo ni constraints nativos.

Para un servicio de aplicación importable `Calculator`, un método puede declarar `async def add(self, first: int, calculator: Calculator, second: int = 2) -> int`. Registra/resuelve Calculator normalmente en el contenedor. Mantén el import disponible en runtime cuando la reflexión lo requiera; no escondas todas las anotaciones de inyección en `TYPE_CHECKING` sin una estrategia de resolución.

La compilación rechaza nombres privados, aliases duplicados, classmethods/staticmethods, posicionales exclusivos, variádicos y anotaciones ambiguas. Un alias debe ser identificador público Python de hasta 128 caracteres. Un fallo en registro es preferible a exponer una firma cuya propiedad de datos no está clara.

El router comprueba la clase del hub y el códec al declarar la ruta; el
kernel compila los métodos remotos al prepararla. El decorador conserva la
función Python original. Sobrescribir un método remoto heredado sin decorar
el nuevo método retira su exposición.

## Contexto y ciclo de vida

Cada invocación recibe una instancia fresca con `context`, `clients` y `groups`. `context.connection_id` identifica conexión, `.socket` da acceso a WebSocket y `.user` contiene la identidad establecida por el pipeline. No uses atributos de la instancia para conservar estado entre invocaciones. Usa servicios de dominio o el registro adecuado.

`onConnect()` corre tras registrar conexión y antes de anunciar disponibilidad; puede unirse a grupos o rechazar preparación. `onDisconnect(code, reason)` corre después de cancelar trabajo propio y retirar el registro. Libera recursos de aplicación de forma idempotente. El decorador controla exposición, no permisos; comprueba autorización de operaciones además de proteger handshake cuando corresponda.

El runtime acepta el socket si el hook de conexión no lo ha cerrado ni
aceptado antes. No esperes entregas a `.caller` antes de `ready`. Cada
invocación recibe su propio ámbito de DI y una copia del contexto de
autenticación. Los parámetros de ruta convertidos se leen en
`self.context.socket.routeParams()`, no se añaden a los argumentos RPC.
La desconexión usa otra instancia del hub y un timeout de cinco segundos;
no dependas de atributos guardados en la instancia de `onConnect()`.

## Fallos deliberados

Para una condición de negocio visible al cliente importa `RPCError` desde
`orionis.realtime.errors` y lanza `RPCError("conflict", "Operation is no longer available")`.
**Solo se transmite el código**: el cliente recibe
`{"code":"conflict","message":"Invocation failed"}`. Usa códigos estables
sin datos sensibles, no el texto de una excepción. Una excepción inesperada
produce `internal_error` con `"Internal server error"`. Consulta la [referencia de API](api-reference.md).

Evidencia: [Hub](../../hub.py), [decorador](../../decorators.py), [compilación](../../metadata.py), [runtime](../../runtime.py). Pruebas: [metadata](../../../../tests/realtime/test_metadata.py), [kernel](../../../../tests/realtime/test_kernel.py), [runtime](../../../../tests/realtime/test_runtime.py). Continúa con [protocolo](protocol-and-streaming.md).
