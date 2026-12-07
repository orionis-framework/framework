# Referencia de la API de logging

[Índice del módulo](README.md) · [English](../en/api-reference.md)

## Importaciones públicas

| Nombres | Importar desde |
| --- | --- |
| `Logger` | [`orionis.logging`](../../__init__.py) |
| `ILogger` | [`orionis.logging.contracts`](../../contracts/__init__.py) |
| `Log` | [`orionis.support.facades`](../../../support/facades/__init__.py) |
| `Logging`, `Channels`, `Stack`, `Hourly`, `Daily`, `Weekly`, `Monthly`, `Chunked`, `Level` | [`orionis.foundation.config.logging`](../../../foundation/config/logging/__init__.py) |
| `SuffixResolver` | [`orionis.logging.contracts.suffix_resolver`](../../contracts/suffix_resolver.py) |
| `AdvancedRotatingFileHandler` | [`orionis.logging.handlers.advanced_rotating_file_handler`](../../handlers/advanced_rotating_file_handler.py) |
| `RotatingHandlerFactory` | [`orionis.logging.handlers.rotating_handler_factory`](../../handlers/rotating_handler_factory.py) |
| `LoggingDeliveryError` | [`orionis.logging.handlers.queued`](../../handlers/queued.py) |

## Logger de aplicación

Inyecta `ILogger` en el código de aplicación o usa `Log` tras el arranque. Ambos apuntan al mismo servicio configurado. Usa `Logger(app)` como componente independiente cuando controles la configuración y el cierre del logger del proceso.

```text
Logger(app: IApplication)
debug(message: str) -> None
info(message: str) -> None
warning(message: str) -> None
error(message: str) -> None
critical(message: str) -> None
getLogger() -> logging.Logger
getAvailableChannels() -> list[str]
getActiveChannels() -> list[str]
getActiveChannel() -> str | None
switchChannel(channel_name: str) -> bool
reloadConfiguration() -> None
close() -> None
async aclose() -> None
```

Los cinco métodos de registro aceptan una sola cadena. `getLogger()` devuelve el `logging.Logger` estándar e inicializa el canal si hace falta. Lee `name` como una cadena en `Logger`, en la instancia del servicio o en `Log`. El nombre estándar es `__orionis__`. Consulta [registro de eventos](writing-logs.md).

```text
async resolve(*args: object, **kwargs: object) -> ILogger
```

`await Log.resolve()` devuelve el `ILogger` configurado. La fachada ofrece los métodos del servicio que aparecen arriba, salvo el constructor de la clase concreta. Consulta el [stub de la fachada](../../../support/facades/logger.pyi).

`getAvailableChannels()` lee la configuración retenida. Antes de inicializar un canal, `getActiveChannel()` devuelve `None` y `getActiveChannels()` devuelve `[]`. `switchChannel()` cambia el manejador compartido en ejecución. `reloadConfiguration()` lee la configuración `logging` actual de la aplicación, reconstruye el logger y restablece el canal predeterminado. Consulta [entrega y cierre](delivery-and-shutdown.md).

## Configuración

Configura `default`, `channels` o `queue_capacity` mediante `app.withConfigLogging(...)` antes del arranque. El canal inicial habitual es `stack` y la capacidad de la cola es `0` por defecto. La configuración usa los tipos `Logging` y `Channels` del framework. Consulta [canales y rotación](rotation-and-lifecycle.md) y [las opciones tipadas](../../../foundation/config/options.py).

## Extensiones de rotación

```text
getSuffix(dt: datetime | None = None) -> str
getNextRotationTime(current_time: datetime) -> datetime
```

Implementa `SuffixResolver` para proporcionar el sufijo de archivo y calcular un límite de periodo para un manejador personalizado. Los resolutores de calendario integrados usan la zona horaria de la aplicación. El manejador cambia de periodo cuando cambia el sufijo del registro. Usa el constructor público para crear manejadores desde código y cierra los que estén a tu cargo.

```text
AdvancedRotatingFileHandler(path_template: str, suffix_resolver: SuffixResolver, max_bytes: int | None = None, backup_count: int = 5, encoding: str = 'utf-8', *, delay: bool = True, compress_rotated: bool = False, app_root: str = '.')
emit(record: LogRecord) -> None
close() -> None
```

```text
createHandler(channel_name: str, channel_config: dict, app_root: str) -> Handler | None
```

`RotatingHandlerFactory.createHandler()` selecciona un manejador integrado a partir de la configuración de un canal. Devuelve `None` si el nombre no está admitido y usa `storage/logs/default.log` si falta `path`. Crea el manejador de archivos y deja a `Logger` la configuración del formato y de la cola. Consulta [rotación y retención](rotation-and-lifecycle.md).

## Errores de entrega y ciclo de vida

- `queue.Full` indica que la cola de pendientes está llena y el registro fue rechazado. `LoggingDeliveryError` informa de fallos retenidos del destino en cola y también puede propagarse si falla la entrega directa al registrar un error. Consulta [modos y fallos de entrega](delivery-and-shutdown.md).
- `switchChannel()` devuelve `False` si el canal no está disponible o se produce un fallo recuperado de inicialización o cierre. Puede haber retirado ya el manejador anterior. Comprueba el canal activo tras un fallo.
- `reloadConfiguration()` envuelve los fallos en `RuntimeError`. `close()` intenta cerrar todos los manejadores y puede propagar un error de entrega en cola u otro error retenido tras la limpieza. Usa `await aclose()` para el cierre asíncrono de un logger independiente.
