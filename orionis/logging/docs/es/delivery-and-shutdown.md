# Entrega y cierre del registro

`logging.queue_capacity` determina cómo escribe los registros el canal configurado. Cero es el valor predeterminado y ejecuta el destino en el hilo que llama. Un entero positivo activa una cola acotada en memoria por cada manejador configurado. Define el valor con `LOG_QUEUE_CAPACITY`, la entidad de configuración de logging o `app.withConfigLogging(queue_capacity=1024)` antes del arranque. El límite cuenta los registros en espera. El registro que se está escribiendo queda fuera de ese límite. Consulta la [configuración de fábrica](../../../../config/logging.py).

## Admisión y entrega

| Etapa | Entrega directa | Entrega en cola |
| --- | --- | --- |
| Aplicar el nivel y preparar el registro | En el hilo que llama | En el hilo que llama |
| Escribir, rotar, comprimir y aplicar la retención cuando corresponda | En el hilo que llama | En el hilo del consumidor del manejador |
| Retorno de la llamada de logging | Tras procesar el registro en el manejador | Tras poner el registro en la cola |

El productor de la cola formatea el mensaje y realiza una copia superficial del registro. Mantén estables los valores enviados en `extra` de `logging` hasta la entrega. Cuando una llamada encola un registro, el consumidor lo acepta para procesarlo. Las colas son locales al proceso y una terminación abrupta puede perder registros pendientes. Si varios procesos escriben con el mismo patrón de archivos, comparten esos archivos y requieren una estrategia operativa para la rotación. Consulta [rotación y retención](rotation-and-lifecycle.md).

Cuando la cola se llena, `queue.Full` llega al código que llamó para cualquier registro que pase el filtro, incluidos los críticos. Maneja la saturación en el punto donde la aplicación puede contar los registros rechazados o aplicar su propia política. Informar de una cola llena mediante el mismo logger puede volver a encontrarla saturada.

## Observar fallos del destino

Importa `LoggingDeliveryError` desde `orionis.logging.handlers.queued`. Si falla un destino en cola, el consumidor conserva el primer error, comunica los fallos al runtime de fallos y sigue intentando entregar los registros ya aceptados. Las emisiones posteriores que pasen el filtro, `flush()` del manejador y `close()` o `aclose()` del logger pueden comunicar el error de entrega. En entrega directa, el framework observa los errores del destino que llegan a `handleError()` y por lo general delega en el comportamiento habitual del manejador. Si el destino falla mientras se informa de otro error de la aplicación, se lanza `LoggingDeliveryError` para evitar informes recursivos. Consulta la [guía de fallos](../../../failure/docs/es/README.md) y la [implementación de entrega](../../handlers/queued.py).

## Cerrar el recurso desde su propietario

- Los runtimes HTTP y CLI intentan cerrar el logger después de sus callbacks de apagado, incluso si uno falla. Cuando varios runtimes comparten el destino, el último propietario lo cierra.
- Para el ciclo de vida que inicia `await app.boot()`, llama a `await app.aclose()` en `finally`. Estas llamadas gestionan ese ciclo de vida de forma independiente de los hooks HTTP y CLI.
- Si construyes un `Logger` independiente, ciérralo explícitamente. `logger.close()` bloquea mientras drena y cierra los manejadores. En código asíncrono, `await logger.aclose()` ejecuta ese cierre en un hilo de trabajo y espera a que termine antes de propagar la cancelación.

Detén los productores antes de cerrar el logger o cambiar su configuración. El cierre de un conjunto de manejadores libera sus recursos. Una llamada posterior al mismo `Logger` puede reabrir bajo demanda el canal predeterminado configurado. El logger intenta cerrar todos los manejadores a su cargo y puede propagar un error tras la limpieza. Un destino bloqueado puede retrasar el cierre. Recargar la configuración y cambiar de canal también cierra los manejadores anteriores y puede esperar a que se procesen los registros aceptados. Consulta [el ciclo de vida de la aplicación](../../../foundation/docs/es/application-lifecycle.md) y [la configuración de canales](rotation-and-lifecycle.md).

## Comprobar los registros aceptados tras el cierre

Ejecuta este script en un proceso separado. Usa un archivo temporal y una cola pequeña. El número de rechazos depende de la velocidad del consumidor. El script comprueba el orden de los registros aceptados después del cierre de la aplicación.

```python
import asyncio
from pathlib import Path
from queue import Full
from tempfile import TemporaryDirectory

from orionis import Application
from orionis.logging.contracts import ILogger


async def main(root: Path) -> None:
    log_path = root / "events.log"
    app = Application(base_path=root)
    app.withConfigApp(key=b"x" * 32)
    app.withConfigLogging(
        default="stack",
        queue_capacity=4,
        channels={"stack": {"path": str(log_path), "level": "INFO"}},
    )
    await app.boot()

    accepted = []
    rejected = 0
    try:
        logger = await app.make(ILogger)
        for index in range(20):
            message = f"batch item {index:02d}"
            try:
                logger.info(message)
            except Full:
                rejected += 1
            else:
                accepted.append(message)
    finally:
        await app.aclose()

    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert accepted and len(accepted) + rejected == 20
    assert [line.split(" [INFO]: ", 1)[1] for line in lines] == accepted


with TemporaryDirectory() as directory:
    asyncio.run(main(Path(directory)))
```

Consulta la [API del logger](api-reference.md), la [guía de registro de eventos](writing-logs.md) y las [pruebas de cola y apagado](../../../../tests/logging/test_queued.py).

[Índice del módulo](README.md) · [English](../en/delivery-and-shutdown.md)
