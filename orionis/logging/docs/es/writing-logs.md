# Registrar eventos de aplicación

Usa `Log` desde `orionis.support.facades` en una aplicación Orionis iniciada o inyecta `ILogger` desde `orionis.logging.contracts` en un controlador, comando o servicio. El proveedor registra el `Logger` compartido y vincula la fachada con esa instancia. Orionis requiere Python 3.14 o posterior y una ruta de escritura para el canal de archivos configurado.

## Registrar un evento

`info()`, `warning()`, `error()`, `debug()` y `critical()` reciben una cadena de forma síncrona. En una aplicación, la siguiente función puede recibir su logger del contenedor.

```python
from orionis.logging.contracts import ILogger
from orionis.support.facades import Log


def record_invoice(invoice_id: int, logger: ILogger) -> None:
    logger.info(f"event=invoice_sent invoice_id={invoice_id}")


Log.info("event=worker_ready")
```

Usa un nombre de evento estable e incluye el identificador de la operación o entidad pertinente. Excluye credenciales y otros datos sensibles antes de construir el mensaje. Normaliza los saltos de línea de valores no confiables para que cada evento se lea como un registro. Elige el umbral de severidad según el uso del canal. Consulta la [configuración de canales](rotation-and-lifecycle.md).

## Usar el logger estándar de Python

`getLogger()` devuelve el logger de Python inicializado para funciones estándar como los mensajes parametrizados, `extra` y las trazas de excepciones. Adjunta una traza cuando su alcance y contenido sean apropiados para el registro.

```python
from orionis.support.facades import Log

native = Log.getLogger()
native.warning("event=retry_pending attempt=%d", 2, extra={"job_id": 17})

try:
    int("invalid")
except ValueError:
    native.exception("event=quantity_parse_failed")
```

El registro puede llevar `job_id` en `extra`. El formato de archivo de Orionis emite la marca de tiempo, el nivel y el mensaje, por lo que un campo adicional solo aparece si el formateador lo incluye. Incorpora al mensaje los identificadores que deban aparecer en el formato estándar. Las marcas de tiempo usan la zona horaria de la aplicación.

Orionis usa el nombre `__orionis__` en el registro de loggers de Python de todo el proceso. El logger tiene nivel `DEBUG` y el manejador activo aplica el umbral de severidad del canal. La propagación al logger raíz está desactivada. Inicializar otro `Logger` de Orionis puede reemplazar los manejadores del mismo logger estándar. Usa el servicio del framework en la aplicación y reserva la construcción directa para scripts o pruebas aisladas.

## Inspeccionar canales antes de la primera escritura

`getAvailableChannels()` enumera los nombres de la configuración retenida sin crear un manejador. Antes de la inicialización, `getActiveChannel()` devuelve `None` y `getActiveChannels()` devuelve una lista vacía. La primera llamada de severidad o a `getLogger()` inicializa el canal predeterminado. Una llamada de severidad puede inicializar el manejador aunque su registro quede por debajo del umbral.

El siguiente ejemplo independiente utiliza un doble mínimo de aplicación y se encarga de su logger y sus archivos.

```python
from pathlib import Path
from tempfile import TemporaryDirectory

from orionis.logging import Logger


class FixtureApp:
    def __init__(self, root: Path) -> None:
        self.root = root

    def config(self, name: str) -> dict:
        assert name == "logging"
        return {
            "default": "stack",
            "channels": {"stack": {"path": "events.log", "level": "INFO"}},
        }

    def path(self, name: str) -> str:
        assert name == "root"
        return str(self.root)


with TemporaryDirectory() as directory:
    root = Path(directory)
    logger = Logger(FixtureApp(root))
    try:
        assert logger.getAvailableChannels() == ["stack"]
        assert logger.getActiveChannels() == []
        assert logger.getActiveChannel() is None
        assert not (root / "events.log").exists()
        assert not logger.switchChannel("unknown")
        assert logger.getActiveChannel() is None

        logger.debug("event=diagnostic")
        logger.info("event=service_ready")
        assert logger.getActiveChannel() == "stack"
    finally:
        logger.close()

    lines = (root / "events.log").read_text(encoding="utf-8")
    assert "event=service_ready" in lines
    assert "event=diagnostic" not in lines
```

## Elegir el canal del servicio en ejecución

Define el canal inicial en la configuración `logging`, habitualmente mediante `config/logging.py` o la variable de entorno `LOG_CHANNEL`. `switchChannel(channel_name)` cambia el manejador activo para todo el servicio. Un nombre desconocido devuelve `False` sin inicializarlo. Comprueba el resultado porque la apertura o el cierre del manejador también pueden fallar. Un cambio exitoso permanece hasta el siguiente cambio, reinicio del logger o recarga de la configuración. Define el canal predeterminado en la configuración cuando la elección deba persistir tras esas operaciones.

Los controladores HTTP y los comandos pueden inyectar el mismo servicio para registrar eventos de aplicación. Reactor registra resultados de comandos y el manejador de fallos registra errores del framework. El kernel HTTP tiene su propio componente para mostrar las peticiones en modo de depuración. Usa el ciclo de vida del framework para liberar el logger de la aplicación y cierra cualquier logger construido directamente cuando termine su propietario. Consulta [entrega y cierre](delivery-and-shutdown.md), la [referencia de API](api-reference.md) y el [manejo de fallos](../../../failure/docs/es/README.md).

[Implementación de Logger](../../logger.py) · [Proveedor](../../provider.py) · [Pruebas de Logger](../../../../tests/logging/test_logger.py) · [Índice del módulo](README.md) · [English](../en/writing-logs.md)
