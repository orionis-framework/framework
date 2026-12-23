# Configurar canales y rotación de archivos

Usa la configuración de logging de la aplicación para elegir un canal de archivo y definir su nivel, ruta y retención. Para cambios de canal, recargas y cierre en ejecución, consulta [entrega y cierre](delivery-and-shutdown.md).

## Configurar un canal de archivos

La [configuración de logging](../../../../config/logging.py) incluida con la aplicación construye entidades de canal inmutables a partir del entorno. Puedes personalizarla en `config/logging.py` o pasar juntos `default`, `channels` y `queue_capacity` a `app.withConfigLogging()` durante el arranque. Cada llamada reemplaza el conjunto anterior de ajustes de logging.

| Ajuste | Variable de entorno | Valor inicial y alcance |
| --- | --- | --- |
| Canal predeterminado | `LOG_CHANNEL` | `stack` |
| Niveles de los handlers | `LOG_LEVEL` | `INFO` para los seis canales |
| Ruta de archivo | `LOG_PATH` | Depende del canal y queda bajo `storage/logs/` por defecto. Sobrescribe solo el canal seleccionado. |
| Retención de canales temporales | `LOG_RETENTION` | Sobrescribe solo el canal temporal seleccionado. Los valores iniciales aparecen abajo. |
| Límite del resolver diario | `LOG_ROTATION_TIME` | `00:00:00` |
| Tamaño del fragmento | `LOG_MB_SIZE` | 10 MiB |
| Archivos de respaldo por tamaño | `LOG_FILES` | 5 archivos |
| Capacidad de cola por handler | `LOG_QUEUE_CAPACITY` | 0, con escritura síncrona |

| Canal | Nombre de archivo inicial | Sufijo o condición de rotación | Campo de retención |
| --- | --- | --- | --- |
| `stack` | `stack.log` | Un archivo sin rotación | — |
| `hourly` | `hourly_{suffix}.log` | `YYYY-MM-DD_HH` | `retention_hours=24` (1–168) |
| `daily` | `daily_{suffix}.log` | `YYYY-MM-DD` | `retention_days=7` (1–90) |
| `weekly` | `weekly_{suffix}.log` | `YYYY-weekWW` con el año ISO de la semana | `retention_weeks=4` (1–12) |
| `monthly` | `monthly_{suffix}.log` | `YYYY-MM` | `retention_months=4` (1–12) |
| `chunked` | `chunked_{suffix}.log` | Límite de tamaño. El sufijo combina una fecha y hora local `YYYYMMDD_HHMMSS` y un contador. | `files=5` (al menos 1) |

Las rutas relativas se resuelven desde la raíz de la aplicación. El handler usa las rutas absolutas tal como se configuran. Las rutas validadas terminan en `.log`, y todos los canales con rotación requieren `{suffix}`. Coloca el marcador en el nombre de archivo para conservar los periodos dentro de un directorio. `mb_size` admite enteros de 1 a 1000 y usa unidades de (1024²) bytes. El nivel admite un miembro de `Level`, un nombre estándar como `WARNING` o su valor numérico. Una configuración inválida puede producir `TypeError` o `ValueError` durante la validación. Consulta [las entidades de configuración](../../../foundation/config/logging/__init__.py) y [sus pruebas](../../../../tests/foundation/config/test_logging.py).

Este ejemplo construye una configuración tipada. Puedes usar sus campos en la configuración de arranque.

```python
from orionis.foundation.config.logging import Daily, Logging


policy = Logging(
    default="daily",
    channels={
        "daily": Daily(
            path="storage/logs/audit_{suffix}.log",
            level="WARNING",
            retention_days=14,
        ),
    },
)

settings = policy.toDict()
assert settings["default"] == "daily"
assert settings["channels"]["daily"]["level"] == 30
assert settings["channels"]["daily"]["retention_days"] == 14
```

## Periodos y registros tardíos

El formateador y los handlers de tipo temporal usan el instante de creación del registro en la zona horaria vigente de la aplicación, incluso si la cola lo entrega más tarde. Un cambio posterior en la configuración de zona se aplica a los handlers incluidos. Para crear un archivo nuevo hace falta un registro con un sufijo distinto al del archivo activo. Los periodos sin actividad quedan sin archivo. Si una hora local se repite, la segunda ocurrencia incluye el desplazamiento UTC, por ejemplo `2024-11-03_01_-0500`.

Puedes asignar a `tz` de un resolver incluido una instancia de `datetime.tzinfo` y restablecerla a `None` para seguir la zona de la aplicación. El resolver convierte los instantes con zona a esa zona horaria e interpreta los valores sin zona como hora local. `getNextRotationTime()` calcula un límite futuro. Con una hora personalizada puede devolver una hora posterior del mismo día, lunes o primer día del mes. `daily.at` y `LOG_ROTATION_TIME` configuran ese cálculo. La escritura del canal diario cambia con el sufijo de fecha, aunque la hora configurada sea posterior a medianoche.

Un registro tardío puede reabrir el archivo de un periodo anterior. Este ejemplo usa instantes fijos para verificar que las dos ocurrencias de la 01:00 quedan separadas y que el registro tardío llega al primer archivo.

```python
import logging
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

from orionis.logging.handlers.advanced_rotating_file_handler import (
    AdvancedRotatingFileHandler,
)
from orionis.logging.handlers.hourly_suffix_resolver import HourlySuffixResolver


resolver = HourlySuffixResolver()
resolver.tz = ZoneInfo("America/New_York")

with TemporaryDirectory() as directory:
    root = Path(directory)
    handler = AdvancedRotatingFileHandler(
        "hour_{suffix}.log", resolver, app_root=str(root)
    )
    try:
        entries = (
            (5, 30, "first occurrence"),
            (6, 30, "second occurrence"),
            (5, 45, "late record"),
        )
        for hour, minute, message in entries:
            record = logging.makeLogRecord({"msg": message})
            record.created = datetime(2024, 11, 3, hour, minute, tzinfo=UTC).timestamp()
            handler.handle(record)
    finally:
        handler.close()

    assert (root / "hour_2024-11-03_01.log").read_text(encoding="utf-8") == (
        "first occurrence\nlate record\n"
    )
    assert (root / "hour_2024-11-03_01_-0500.log").read_text(encoding="utf-8") == (
        "second occurrence\n"
    )
```

## Rotación por tamaño y retención

El canal `chunked` comprueba cuántos bytes lleva escritos antes de añadir el siguiente registro. Una línea puede hacer que el archivo activo supere el límite. El siguiente registro abre un fragmento nuevo. Los fragmentos anteriores se comprimen con gzip. El archivo activo permanece sin comprimir hasta otra rotación. El ejemplo usa un límite de cinco bytes en la API del handler para probar la rotación con mensajes cortos.

```python
import gzip
import logging
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from orionis.logging.handlers.advanced_rotating_file_handler import (
    AdvancedRotatingFileHandler,
)
from orionis.logging.handlers.chunked_suffix_resolver import ChunkedSuffixResolver


resolver = ChunkedSuffixResolver()
resolver.tz = UTC
created = datetime(2025, 4, 9, 14, 30, tzinfo=UTC).timestamp()

with TemporaryDirectory() as directory:
    root = Path(directory)
    handler = AdvancedRotatingFileHandler(
        "chunk_{suffix}.log",
        resolver,
        max_bytes=5,
        compress_rotated=True,
        app_root=str(root),
    )
    initial = root / "chunk_20250409_143000_0001.log"
    try:
        for message in ("abc", "é", "next"):
            record = logging.makeLogRecord({"msg": message, "created": created})
            handler.handle(record)
            if message == "é":
                assert initial.stat().st_size == 7
                assert list(root.glob("*.gz")) == []
    finally:
        handler.close()

    with gzip.open(
        root / "chunk_20250409_143000_0001.log.gz", "rt", encoding="utf-8"
    ) as file:
        assert file.read() == "abc\né\n"
    assert (root / "chunk_20250409_143000_0002.log").read_text(
        encoding="utf-8"
    ) == "next\n"
```

Al rotar, el handler busca en el directorio del archivo saliente los nombres que coinciden con su plantilla. Conserva los más recientes según la fecha de modificación, hasta el límite de respaldos, antes de abrir el siguiente archivo. El nuevo archivo activo puede añadir una entrada después de la limpieza. Un archivo plano y su archivo gzip cuentan por separado. Campos como `retention_days` limitan el número de archivos conservados al rotar. La hora exacta de eliminación depende de cuándo se ejecute esa limpieza. Un handler construido directamente puede usar `backup_count=0` para eliminar archivos coincidentes al limpiar. La configuración estándar requiere un límite positivo.

La compresión publica el archivo completo antes de eliminar el archivo plano. Si falla antes de publicarlo, el archivo comprimido anterior y el archivo plano quedan disponibles. Si un handler temporal tiene la compresión activada, puede restaurar un periodo archivado al llegar un registro tardío. Los errores de compresión y limpieza llegan al sistema de gestión de fallos. Consulta [las pruebas de rotación](../../../../tests/logging/test_rotation_regressions.py) y [las pruebas de handlers](../../../../tests/logging/test_handler_regressions.py).

## Añadir un handler personalizado

`RotatingHandlerFactory.createHandler()` construye handlers para los seis canales de esta guía y devuelve `None` para los nombres incompatibles. Su handler `stack` abre el archivo con el primer registro. Cuando `stack` es el canal predeterminado, `Logger` abre el archivo durante la inicialización diferida. Para personalizar la rotación, construye un `AdvancedRotatingFileHandler` y proporciona un `SuffixResolver` con `getSuffix()` y `getNextRotationTime()`. Coordina la propiedad de cualquier handler añadido a través de `getLogger()` porque un cambio de canal, una recarga o el cierre pueden retirarlo. Consulta [la referencia de API](api-reference.md) y [la guía para registrar eventos](writing-logs.md).

Cada proceso tiene sus propios bloqueos. Asigna rutas de rotación separadas a los workers o usa agregación externa para evitar que varios workers roten y eliminen los mismos archivos. Un valor positivo de `queue_capacity` traslada la escritura y la rotación a un hilo consumidor. Consulta [entrega y cierre](delivery-and-shutdown.md) para los límites de la cola y cómo se vacía.

[Índice del módulo](README.md) · [English](../en/rotation-and-lifecycle.md)
