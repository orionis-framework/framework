# Referencia de API de realtime

[Manual](README.md) · [English](../en/api-reference.md)

## Importaciones y rutas

| Importar desde | Nombres públicos y uso |
| --- | --- |
| `orionis.realtime` | `Hub`, `remote`, `HubContext`, `HubClients`, `HubGroups`, `BroadcastResult`, `ConnectionManager`, `HubProtocol`. |
| `orionis.support.facades` | `Route` registra el endpoint; `Realtime` selecciona conexiones mediante el gestor de la aplicación. |
| `orionis.realtime.config` | `RealtimeConfig`: opciones por nombre; consulta [campos y valores predeterminados](groups-and-deployment.md#presupuestos-de-ejecución). |
| `orionis.realtime.contracts` | `IConnectionManager` para inyección o un registro alternativo; `RealtimeConnectionLike` describe los objetos de transporte que registra el runtime. |
| `orionis.realtime.errors` | `RPCError`, `ClientInvocationError`, `ProtocolError`. |

`Route.hub(path, hub, *, protocol="json")` es síncrono y devuelve
`FluentRoute`. Pasa una **clase**, no una instancia. Usa `"json"` o
`"msgpack"`; una clase que no sea hub provoca `TypeError` y un códec no
admitido, `ValueError`. El proveedor registra la configuración inmutable
y un gestor singleton y fija la fachada durante el arranque. El endpoint
WebSocket controla la conexión; no abras otro lector desde el hub.

`@remote`, `@remote()` y `@remote(name="alias")` exponen un método de instancia
ordinario con su nombre o un alias. Declara los parámetros y deja que el
runtime los compile y vincule. Consulta los tipos admitidos en
[hubs y métodos](hubs-and-methods.md).

## Instancias de hub y destinatarios

`HubContext` es inmutable: `connection_id: str`, `socket: WebSocket` y
`user: IAuthenticatable | None`. Desde el hub se usan `self.context`,
`self.clients` y `self.groups`. Los hooks opcionales son
`async onConnect() -> None` y `async onDisconnect(code, reason=None) -> None`.
Fuera del hub, `Realtime.hub(MyHub) -> HubClients` selecciona la misma
clase sin llamador. `await Realtime.resolve()` obtiene el gestor registrado.

| Selector | Destinatarios |
| --- | --- |
| `clients.all` | Todas las conexiones listas de esa clase que no estén cerrándose, incluido el llamador si es elegible. |
| `clients.caller` / `clients.others` | Solo el llamador / las conexiones elegibles salvo el llamador. Ambos requieren contexto de llamador. |
| `clients.client(connection_id)` | Una conexión identificada del hub. El ID debe ser una cadena de hasta 128 caracteres, no vacía ni compuesta solo de espacios. |
| `clients.clients(connection_ids)` | Iterable de IDs sin duplicados en el resultado. Una sola cadena `str` o `bytes` no es una colección de IDs válida aquí. |
| `clients.group(name)` | Miembros elegibles de ese grupo en la misma clase de hub. |

- `await selection.send(target, *args) -> BroadcastResult`: envía un evento;
  consulta `.sent` y `.failed`. No hay resultado del cliente ni cola offline.
- `await selection.invoke(target, *args, timeout=None) -> object`: solo en
  `.caller` o `.client(id)`, **no** en `.clients([id])`. Devuelve el resultado
  del cliente, incluido `None`. El timeout usa `client_result_timeout` por
  defecto; un valor explícito debe ser finito y positivo. Ambas operaciones
  admiten hasta 64 argumentos posicionales para el destinatario y un
  identificador público de hasta 128 caracteres como nombre del método o evento.
- `await self.groups.join(group)` y `await self.groups.leave(group)` devuelven
  `None`. Solo modifican la pertenencia de esta conexión; no la autentican
  ni autorizan.

## Registro y códec

Para diagnóstico o integraciones, el [contrato del gestor](../../contracts/manager.py)
y las [firmas de la fachada](../../../support/facades/realtime.pyi) distinguen
el registro de los selectores de nivel superior:

| Operación | Resultado o efecto |
| --- | --- |
| `register(connection)` / `unregister(connection)` | Operaciones síncronas del ciclo de vida. Un ID registrado dos veces lanza `ValueError`. Solo se retira el mismo objeto registrado y sus pertenencias a grupos. |
| `get(connection_id, hub=None)` | Conexión lista que no se está cerrando, o `None`; si se indica `hub`, debe coincidir la clase. |
| `snapshot()` | Tupla de todas las conexiones registradas, incluidas las provisionales; no es una lista de destinatarios listos. |
| `connectionIds(hub)` / `groupIds(hub, group)` | Tuplas de IDs elegibles, sin orden garantizado. |
| `join(connection_id, group)` / `leave(connection_id, group)` | Síncronos en el gestor y en la fachada, a diferencia de los métodos async de `HubGroups`. Una conexión provisional registrada puede unirse antes de estar lista. |
| `await broadcast(hub, connection_ids, envelope)` | `BroadcastResult`; para eventos de aplicación prefiere `hub(MyHub).group(name).send(...)`. |

El gestor incluido expone `config`, `connectionCount` (registradas, no
necesariamente listas) y `groupCount` (pares hub/grupo no vacíos). Crear
`ConnectionManager(config)` obtiene un registro independiente; no recupera
clientes del singleton de la aplicación.

`HubProtocol(name="json", *, max_message_size=1048576)` es un códec síncrono.
`encode(message)` devuelve `str` para JSON o `bytes` para MessagePack.
`decode(message)` recibe un `WebSocketMessage` de HTTP y devuelve un mensaje
validado **de cliente a servidor**; no acepta todas las tramas que puede
producir `encode`. Consulta el [protocolo por dirección](protocol-and-streaming.md).

## Señales de fallo

| Señal | Interpretación |
| --- | --- |
| `ProtocolError(message="Invalid realtime message", close_code=1002)` | Subclase de `ValueError` para entradas de protocolo inválidas; la conexión se cierra. No es una respuesta RPC ordinaria. |
| `RPCError(code, message)` en un método remoto | La llamada falla con ese código y un mensaje genérico, no el texto de la excepción. |
| `ClientInvocationError` | Subclase de `RPCError`: el cliente respondió con error a un `invoke` del servidor. Su código público es `client_error`. |
| `TimeoutError` / `ConnectionError` al esperar al cliente | Se agotó el plazo / el cliente no está disponible o se desconectó. Se elimina la correlación pendiente. |
| `RuntimeError` en selectores o grupos | No hay llamador, se pidió resultado a varios clientes o se alcanzó el límite de llamadas pendientes o grupos. |
| Código en la respuesta | `unauthorized` / `forbidden` para excepciones de autenticación / autorización; `validation_error` para conversión o reglas; `cancelled` / `timeout` en la llamada afectada. Un fallo imprevisto del método produce `internal_error`. |

Si una invocación falla, el lector normalmente sigue disponible para otras.
Una escritura de transporte fallida es distinta: el runtime deja de usar
esa conexión. Los diagnósticos operativos se registran aparte de la
respuesta saneada.
