# Grupos, broadcasts y despliegue

[Índice de realtime](README.md) · [English](../en/groups-and-deployment.md)

Los grupos seleccionan conexiones de un Hub, por ejemplo participantes de una sala. No son roles de seguridad: comprueba que la identidad pueda acceder a la sala antes de incorporarla. Las membresías se eliminan al desconectar y no constituyen una suscripción durable.

```python
from orionis.realtime import Hub, remote
from orionis.realtime.errors import RPCError


class RoomHub(Hub):
    @remote
    async def join(self, room: str) -> None:
        if self.context.user is None:
            raise RPCError("unauthenticated", "Sign in first")
        if room != "lobby":
            raise RPCError("forbidden", "Only the shared lobby is available")
        await self.groups.join(room)
        await self.clients.group(room).send("joined", self.context.connection_id)
```

El ejemplo admite a usuarios autenticados en una única sala compartida.
Para salas privadas, comprueba los permisos del usuario para esa sala
**antes** de `join`. `await self.groups.leave(name)` retira la pertenencia.
Unirse dos veces es idempotente; salir de un grupo al que no se pertenece
no tiene efecto. Los nombres deben ser cadenas no vacías ni compuestas solo
de espacios, de hasta 256 caracteres. No se recortan ni normalizan.
El mismo nombre de grupo en dos clases de hub identifica dos grupos distintos.

## Seleccionar destinatarios

`clients.all`, `.caller` y `.others` son propiedades; `.client(id)`, `.clients(ids)` y `.group(name)` son métodos. Todos los targets permiten `await target.send(event, *args)`. `.caller` y `.others` requieren una invocación con llamador. Para un evento desde un controlador o job usa `Realtime.hub(RoomHub).all.send(...)`, importando Realtime de `orionis.support.facades`; esa selección no tiene caller.

```python
import asyncio
from orionis.realtime import ConnectionManager
from orionis.realtime.config import RealtimeConfig
from orionis.realtime import Hub


class EmptyHub(Hub):
    pass


async def example():
    manager = ConnectionManager(RealtimeConfig())
    result = await manager.hub(EmptyHub).all.send("refresh", {"version": 1})
    assert (result.sent, result.failed) == (0, 0)


asyncio.run(example())
```

`BroadcastResult.sent` cuenta escrituras de transporte exitosas, no
ejecuciones en el cliente. `failed` cuenta destinatarios desaparecidos
o cuya escritura falló. Una selección vacía devuelve `(sent=0, failed=0)`;
un ID explícito no disponible cuenta como un fallo. Un error de
serialización **lanza una excepción antes de entregar a nadie**, no se
suma a `failed`.

El gestor local selecciona las conexiones listas al iniciar cada envío.
Si una conexión se cierra o una nueva toma su ID antes de la entrega,
la escritura cuenta como un fallo. La nueva conexión puede recibir los
envíos posteriores.

## Presupuestos de ejecución

| Campo de `RealtimeConfig` | Variable de entorno | Valor predeterminado y alcance |
| --- | --- | --- |
| `max_message_size` | `REALTIME_MAX_MESSAGE_SIZE` | 1.048.576 bytes por trama entrante del hub; no limita el codificador de salida. |
| `max_concurrent_invocations` | `REALTIME_MAX_CONCURRENT_INVOCATIONS` | 16 por conexión, incluidas las tareas que terminan de escribir su respuesta final. |
| `max_pending_client_invocations` | `REALTIME_MAX_PENDING_CLIENT_INVOCATIONS` | 32 llamadas del servidor pendientes de respuesta por conexión. |
| `invocation_timeout` | `REALTIME_INVOCATION_TIMEOUT` | 30 segundos para llamadas ordinarias; máximo timeout explícito que puede pedir el cliente. |
| `client_result_timeout` | `REALTIME_CLIENT_RESULT_TIMEOUT` | 30 segundos por defecto para un `invoke` a un solo cliente. |
| `broadcast_concurrency` | `REALTIME_BROADCAST_CONCURRENCY` | Hasta 32 entregas simultáneas **por broadcast**; no es un límite global del worker. |
| `max_groups_per_connection` | `REALTIME_MAX_GROUPS_PER_CONNECTION` | 64 grupos distintos por conexión. |

Los límites son enteros positivos y los timeouts finitos positivos. `config/realtime.py` construye `RealtimeConfig`; el provider lo registra como configuración inmutable. Combínalos con límites WebSocket HTTP de mensajes y conexiones. No asumas que elevar el límite Realtime eleva automáticamente el del transporte.

Una configuración ausente (`None`) o un diccionario vacío construye los
valores predeterminados; un diccionario parcial sustituye los campos que
proporciona. Valores de sección inválidos como `False`, `0` o `[]` fallan
antes de registrar servicios. Importa `RealtimeConfig` desde
`orionis.realtime.config` u `orionis.foundation.config.realtime`.

## Workers, orden y extensiones

`ConnectionManager` y grupos son locales al worker. Dos procesos no ven conexiones del otro; reiniciar pierde registro/membresías. Para difusión entre workers necesitas un backplane propio y una implementación compatible de `IConnectionManager`. No se entrega Redis pub/sub o almacenamiento offline automáticamente por configurar Redis en otro módulo.

Cada conexión serializa escrituras mediante lock y aplica backpressure; una escritura fallida cierra conexión y cancela su owner para evitar adelantamientos posteriores. El broadcast acota fan-out y codifica una vez por codec. Accede al manager en el event loop de la aplicación; no está diseñado como registry thread-safe global.

Si el event loop rechaza crear una tarea, se cierra la coroutine no agendada y la admisión de escritura libera su lock. El rechazo no deja una invocación activa ficticia ni bloquea permanentemente escrituras posteriores.

La reflexión remota se cachea para hasta 1024 clases Hub. Instancias y scopes se mantienen por invocación. No retengas recursos scoped en tareas que sobrevivan a la conexión; controla cancelación, join y cierre de cualquier tarea propia.

Evidencia: [clients](../../clients.py), [groups](../../groups.py), [manager](../../manager.py), [contrato](../../contracts/manager.py), [config](../../../../config/realtime.py). Pruebas: [manager](../../../../tests/realtime/test_manager.py), [conexiones](../../../../tests/realtime/test_connection.py), [metadata](../../../../tests/realtime/test_metadata.py). Revisa [WebSocket](../../../http/docs/es/websockets.md) para límites del handshake.
