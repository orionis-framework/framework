# Observar y manejar fallos de aplicación

La observación entrega la excepción original o el resultado declarado fallido a la política de la aplicación. El manejador selecciona el registro y la presentación diferidos. El límite de ejecución conserva la responsabilidad sobre la respuesta, el código de salida, el reintento o la propagación.

## Iniciar la observación

Registra la clase del manejador con `app.withExceptionHandler(Handler)` durante el arranque, antes de `app.create()` o `app.boot()`. Una subclase de `BaseExceptionHandler` hereda ambos métodos. Una implementación de `IBaseExceptionHandler` proporciona `handleFailure(exception, context)` y `handleResult(value, context)`. La aplicación prepara un manejador compartido fuera de los ámbitos activos. Las dependencias del constructor deben estar disponibles allí y el estado de cada incidente debe permanecer en variables locales o en el plan devuelto.

HTTP y CLI activan la observación tras un inicio correcto. HTTP sin lifespan inicializa su kernel de forma diferida. El código sin kernel adquiere la propiedad del runtime con `await app.boot()` y la libera con `await app.aclose()`. `create()` configura la aplicación. La observación empieza en el límite del runtime y el código Python externo a ese límite necesita un propietario explícito. [Ciclo de vida de la aplicación](../../../foundation/application.py)

## Observar una excepción o un resultado fallido

Usa un bloque normal `with operation(app, ...):` alrededor de toda la operación lógica, incluido el consumo de flujos cuando corresponda. El bloque aporta metadatos de ejecución y deduplicación de incidentes. Captura la excepción donde el propietario pueda decidir si la propaga o se recupera. Llama a `await capture(error, ...)` con la instancia original. Para propagarla tras observarla dentro de un bloque `except`, usa `raise` sin argumento. Si el fallo se expresa en el resultado, llama a `await capture_result(value, ...)` antes de devolver el valor original o aplicar la recuperación. La llamada entrega ese valor a `handleResult()` sin fabricar una excepción ni una traza.

El ejemplo recibe una aplicación nueva, registra el manejador predeterminado y comprueba dos resultados distintos. El error esperado de validación llega a `handleFailure()` y omite el registro de errores predeterminado. El código de salida llega a `handleResult()`. En el arranque de tu aplicación, registra allí el manejador elegido y deja el inicio y el cierre bajo responsabilidad del propietario de la ejecución.

```python
from orionis.failure.base import BaseExceptionHandler
from orionis.failure.runtime import capture, capture_result, operation
from orionis.foundation.contracts.application import IApplication


async def check_failure_reporting(app: IApplication) -> None:
    app.withExceptionHandler(BaseExceptionHandler)
    await app.boot()
    try:
        with operation(app, flow="worker", operation="parse-row", isolated=True):
            try:
                int("not a number")
            except ValueError as error:
                receipt = await capture(
                    error,
                    phase="validation",
                    expected=True,
                    metadata={"row": 1},
                )
                assert receipt is not None and receipt.delivered
                assert not receipt.reported

        with operation(app, flow="worker", operation="check-exit", isolated=True):
            receipt = await capture_result(2)
            assert receipt is not None and receipt.delivered
    finally:
        await app.aclose()
```

También puedes observar una excepción sin un ámbito activo mediante un `ICatch` inyectado y `await catch.capture(error, context=FailureContext(...))`. `capture()` y ese método pueden devolver `None` cuando la observación está inactiva o la excepción es una señal de control. El recibo identifica el incidente y distingue la entrega al manejador, el registro completado, la observación duplicada y la degradación. Un resultado fallido tiene su propio recibo cuando lo entrega un runtime activo. Consulta la [referencia de API](api-reference.md).

Una operación activa deduplica las observaciones de la misma instancia de excepción. Las operaciones anidadas compatibles pueden compartir el incidente. Cuando una excepción sale de una operación anidada hacia la operación superior, el runtime puede transferir el recibo y el plan existentes. Usa `isolated=True` para un intento independiente. Reutiliza un identificador de correlación cuando esté disponible para incidentes relacionados. Incluye solo metadatos escalares seguros, como un nombre de operación o un identificador numérico de trabajo. Deja las solicitudes activas, los ámbitos, los transportes y los valores con credenciales bajo responsabilidad del propietario. [Política de contexto y redacción](policies-and-reference.md)

## Programar la observación desde un callback

Usa `capture_nowait()` cuando el código que llama sea síncrono y no pueda esperar a `capture()`. Pasa `app=` o `runtime=` si el callback carece del contexto de la operación de origen. En el bucle propietario, la función devuelve una tarea o un futuro de asyncio. Un hilo de trabajo nativo recibe un `concurrent.futures.Future`, que el código asíncrono puede esperar con `asyncio.wrap_future()`. La función puede devolver `None` cuando el reporte está inactivo, la excepción es una señal de control o la programación falla. Mantén activo al propietario hasta que termine el reporte.

Esta comprobación se ejecuta en el bucle propietario de una aplicación sin kernel que ya inició.

```python
import asyncio

from orionis.failure.runtime import capture_nowait, operation
from orionis.foundation.contracts.application import IApplication


async def check_callback_reporting(app: IApplication) -> None:
    with operation(app, flow="worker", operation="callback", isolated=True):
        pending = capture_nowait(ValueError("Invalid input"), expected=True)
        assert isinstance(pending, asyncio.Future)
        receipt = await pending
        assert receipt is not None and receipt.delivered
```

El runtime mantiene los callbacks admitidos bajo supervisión hasta que termina su limpieza. Su método `drain()` espera el trabajo de reporte pendiente. Dentro de una operación activa, usa `Loop.createTask()` de Orionis para una tarea que deba supervisar el runtime y espera la tarea para consumir su resultado o fallo original. Una llamada directa a `asyncio.create_task()` queda bajo la propiedad y la política de errores de quien la ejecuta. Cuando se cierra el último propietario sin kernel, la aplicación cancela y drena las tareas supervisadas y luego cierra el registro. Un propietario HTTP o CLI activo puede mantener disponibles esos recursos compartidos. La observación durante la limpieza puede continuar con `reporting_allowed=False`. Los callbacks de registro personalizados deben respetar ese indicador. [Supervisión de tareas](../../../aio/docs/es/async-execution.md)

## Presentar una respuesta HTTP o una excepción en CLI

Usa la fachada `Catch` de `orionis.support.facades` en el contenedor iniciado. Usa `orionis.failure.Catch` para construir el servicio explícitamente. `Catch.exception()` requiere un ámbito activo de la aplicación con una entrada `kernel`. Si falta el ámbito o el kernel, lanza `RuntimeError`. Un kernel HTTP solicita presentación con `flow="http"` y la solicitud o el adaptador activo. Un kernel de consola solicita `flow="cli"`. Los demás valores de kernel omiten la presentación.

La fachada puede reutilizar el plan seleccionado por una captura anterior del incidente en la misma operación, incluso si hay un reporte programado en curso. Si observa el incidente primero, obtiene el plan y completa el registro antes de solicitar la presentación. El servicio construido explícitamente también puede manejar una excepción con su propio coordinador si están definidos el ámbito y el kernel, mientras que la observación automática ordinaria requiere un runtime activo. [Implementación de Catch](../../catch.py)

Llama a esta función desde un límite HTTP iniciado que sea propietario de la respuesta. El código que la llama decide cómo aplicar el mecanismo de respaldo y envía la respuesta resultante.

```python
from orionis.http.adapters.request.contracts.transport import TransportAdapter
from orionis.http.request import Request
from orionis.http.responses import Response
from orionis.support.facades import Catch


async def present_http_failure(
    exception: BaseException,
    request: Request | TransportAdapter,
) -> Response | None:
    return await Catch.exception(exception, request)
```

El fallo principal sigue disponible si falla la política de la aplicación o el registro. El coordinador puede elegir la política de respaldo incorporada. Cuando falla el reporte, escribe diagnósticos acotados en stderr con el identificador del incidente y los tipos de excepción. Si falla la presentación o supera su tiempo límite, `Catch.exception()` lanza la excepción original. La cancelación efectiva de quien llama o una señal de control de proceso que se produzca durante el reporte siguen propagándose.

`CancelledError`, `KeyboardInterrupt`, `SystemExit` y `GeneratorExit` quedan fuera del reporte normal cuando se pasan como excepción original. Los grupos de excepciones llegan intactos al manejador. El límite de ejecución conserva el manejo de la cancelación y el control de proceso. [Política de reporte y presentación](policies-and-reference.md)

[Índice del módulo](README.md) · [English](../en/handling-exceptions.md)
