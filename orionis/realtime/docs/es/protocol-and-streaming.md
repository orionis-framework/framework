# Protocolo, streams y resultados bidireccionales

[Índice de realtime](README.md) · [English](../en/protocol-and-streaming.md)

El protocolo v1 utiliza envelopes con campo `type`. El cliente debe esperar `ready`, correlacionar IDs y distinguir respuestas normales de streams y eventos. JSON usa texto WebSocket; MessagePack usa bytes. Enviar el tipo de frame equivocado es un error de protocolo.

## Una llamada y una cancelación

No hay un mensaje de negociación que deba iniciar el cliente. Tras aceptar
el WebSocket y completar el hook de conexión, el **servidor** envía (ID de ejemplo):

```json
{"type":"ready","version":1,"connection_id":"example-connection"}
```

El **cliente** ya puede invocar el alias `sum` de `MathHub`:

```json
{"type":"invoke","id":"call-1","target":"sum","args":[2,3],"kwargs":{}}
```

El **servidor** devuelve un `completion` con el ID de la llamada, no el
de la conexión:

```json
{"type":"completion","id":"call-1","result":5}
```

Para cancelar una llamada que *sigue activa*, envía:

```json
{"type":"cancel","id":"call-1"}
```

Los IDs de invocación requieren entre 1 y 128 caracteres ASCII imprimibles,
sin espacios. `args` y `kwargs` admiten hasta 64 entradas cada uno.
Un resultado `null` explícito es válido y distinto de un resultado ausente.

| Dirección | Mensaje y campos admitidos |
| --- | --- |
| Cliente → servidor | `invoke`: requiere `id`, `target`; `args` vale `[]`, `kwargs` vale `{}` y `timeout` vale `null` (segundos) si se omiten. Las claves de `kwargs` deben tener entre 1 y 128 caracteres. |
| Cliente → servidor | `cancel` con `id` solicita una cancelación cooperativa; un ID desconocido no tiene efecto. `ping` y `pong` no tienen más campos. `ping` recibe `pong`. |
| Servidor → cliente | `ready` una vez por conexión; `send` con `target` y `args` es un evento y **no** requiere respuesta. |
| Servidor → cliente | `invoke` con `id` generado por el servidor, `target` y `args` espera un `completion` del cliente. |
| Ambas | `completion` con `id` y exactamente uno de `result` o `error`. Un `error` enviado por el cliente requiere `code` (1–64 caracteres) y `message` (hasta 1024 caracteres). |
| Servidor → cliente | `stream_item` con `id` e `item`; `stream_complete` con `id` y opcionalmente `error`, nunca una lista con todos los elementos. |

Los tipos de entrada desconocidos y los campos adicionales son errores de
protocolo. Repetir el ID de una **invocación activa** cierra la conexión;
una respuesta válida a una llamada del servidor desconocida o ya terminada
se ignora. En cambio, un destino inexistente, argumentos inválidos o falta
de capacidad generan un error solo para esa llamada (`method_not_found`,
`invalid_arguments`, `busy`).

## Producir una secuencia

```python
from collections.abc import AsyncIterator
from orionis.realtime import Hub, remote


class FeedHub(Hub):
    @remote
    async def updates(self, count: int) -> AsyncIterator[int]:
        for value in range(count):
            yield value
```

Invocar `updates` con `[2]` produce los elementos `0`, `1` y después
`stream_complete`, todos con el mismo ID. Cada escritura termina antes de
avanzar. Usa `try/finally` en generadores que abran recursos. El runtime
espera `aclose()` cuando el iterador lo ofrece; solo anuncia éxito después
de cerrar el iterador y el ámbito de invocación. Un error después de varios
elementos termina el stream con error. Los rechazos previos al inicio del
stream usan un `completion` ordinario.

Las llamadas ordinarias usan `invocation_timeout` por defecto. Los streams
declarados no tienen un límite temporal predeterminado; si el método tiene
un retorno genérico, se aplica el límite ordinario hasta reconocer el
iterable async. Un timeout explícito debe ser finito y positivo y **no
puede exceder** `invocation_timeout`, tampoco para streams. Superar ese
máximo produce `invalid_arguments` solo para la llamada; un timeout no
positivo en la trama es un error de protocolo.

## Pedir un resultado al cliente

Dentro del hub, `await self.clients.caller.invoke("confirm", payload, timeout=5.0)` envía una invocación y espera su completion correlacionada; `payload` debe ser un valor serializable preparado por tu método. También funciona sobre `clients.client(id)`. Un target múltiple no admite `invoke`: no hay un único resultado a correlacionar. Para eventos sin espera utiliza `send`.

El lector de conexión sigue disponible mientras espera resultados, por lo que las respuestas pueden llegar fuera de orden. Las invocaciones pendientes tienen capacidad y plazo acotados. Un error del cliente produce `ClientInvocationError` saneado; no incorpora texto arbitrario del peer en diagnósticos internos.

Por ejemplo, el servidor envía `{"type":"invoke","id":"s1","target":"confirm","args":[42]}`;
el cliente puede responder `{"type":"completion","id":"s1","result":true}`.
Devuelve el ID recibido, no generes otro. El timeout incluye la escritura
y la espera de la respuesta. Un timeout o la cancelación del llamador
elimina el resultado pendiente; no cancela efectos ya producidos en el cliente.

## Cierre y compatibilidad

El runtime selecciona `1002` para un mensaje inválido, `1003` para un
tipo de trama incorrecto y `1009` al exceder el límite de bytes entrantes
(JSON cuenta bytes UTF-8). No son códigos garantizados para el cliente:
si el adaptador no admite detalles de cierre (RSGI), el runtime solicita
un cierre simple con `1000`. No bases la lógica de negocio en el motivo
de cierre. Ping/pong no es un heartbeat automático. Libera callbacks
pendientes al desconectar y reconcilia el estado al reconectar; no hay replay.

Evidencia: [protocolo](../../protocol.py), [conexión](../../connection.py), [runtime](../../runtime.py). Pruebas: [wire](../../../../tests/realtime/test_protocol.py), [correlación](../../../../tests/realtime/test_connection.py), [streams](../../../../tests/realtime/test_runtime.py). Continúa con [grupos y despliegue](groups-and-deployment.md).
