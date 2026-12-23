# Configure logging channels and file rotation

Use the application logging configuration to select a file channel and set its level, path, and retention. For runtime switches, reloads, and shutdown sequencing, see [delivery and shutdown](delivery-and-shutdown.md).

## Configure a file channel

The stock [logging configuration](../../../../config/logging.py) builds frozen channel settings from the environment. Customize it in `config/logging.py` or pass fields such as `default`, `channels`, and `queue_capacity` together to `app.withConfigLogging()` during bootstrap. Each call replaces the previous set of logging overrides.

| Setting | Environment | Stock default and scope |
| --- | --- | --- |
| Default channel | `LOG_CHANNEL` | `stack` |
| Handler levels | `LOG_LEVEL` | `INFO` for all six channels |
| File path | `LOG_PATH` | Channel-specific path under `storage/logs/`. Overrides only the selected channel. |
| Time-channel retention | `LOG_RETENTION` | Overrides only the selected time channel. See the defaults below. |
| Daily resolver's boundary | `LOG_ROTATION_TIME` | `00:00:00` |
| Chunk size | `LOG_MB_SIZE` | 10 MiB |
| Chunk backup count | `LOG_FILES` | 5 files |
| Queue capacity per handler | `LOG_QUEUE_CAPACITY` | 0, which writes synchronously |

| Channel | Default filename | Rotation suffix or trigger | Retention field |
| --- | --- | --- | --- |
| `stack` | `stack.log` | One unrotated file | — |
| `hourly` | `hourly_{suffix}.log` | `YYYY-MM-DD_HH` | `retention_hours=24` (1–168) |
| `daily` | `daily_{suffix}.log` | `YYYY-MM-DD` | `retention_days=7` (1–90) |
| `weekly` | `weekly_{suffix}.log` | `YYYY-weekWW` using the ISO week-year | `retention_weeks=4` (1–12) |
| `monthly` | `monthly_{suffix}.log` | `YYYY-MM` | `retention_months=4` (1–12) |
| `chunked` | `chunked_{suffix}.log` | Size threshold. The suffix combines a local `YYYYMMDD_HHMMSS` timestamp and a counter. | `files=5` (at least 1) |

A relative path is resolved from the application root. The handler uses absolute paths as supplied. Validated paths end in `.log`, and all rotating channels require `{suffix}`. Keep the placeholder in the filename to retain periods within one directory. `mb_size` accepts integers from 1 to 1000 and uses units of (1024²) bytes. Levels accept a `Level` member, a standard level name such as `WARNING`, or its numeric value. Invalid configuration can raise `TypeError` or `ValueError` during validation. See the [configuration entities](../../../foundation/config/logging/__init__.py) and their [tests](../../../../tests/foundation/config/test_logging.py).

This example builds a typed configuration. Use its fields in your bootstrap configuration.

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

## Time windows and late records

The formatter and time-based handlers use the record's creation timestamp in the current application timezone, including records delivered later by a queue. A later timezone configuration change applies to existing built-in handlers. Creating a new time file requires a record whose suffix differs from the active file. Idle periods create no files. In a repeated local hour, the second occurrence includes the UTC offset, such as `2024-11-03_01_-0500`.

Custom code can set a built-in resolver's `tz` to a `datetime.tzinfo` instance and reset it to `None` to follow the application zone. Resolvers convert aware instants to that zone and interpret naive datetimes as local wall time. `getNextRotationTime()` computes a future boundary. With a custom boundary time, it can return a later time on the same day, Monday, or first day of the month. `daily.at` and `LOG_ROTATION_TIME` configure this calculation. Actual daily emission switches on the date suffix, even when the configured boundary is later than midnight.

A late record can reopen a previous time file. The example uses fixed creation times to verify that the two occurrences of 01:00 stay separate and that a late record reaches the first file.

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

## Size rotation and retention

The `chunked` channel checks the number of bytes already written before it appends the next record. A line can put the current file over the threshold. The following record starts a new chunk. Earlier chunks are gzip-compressed. The current file stays plain until another rotation. The example uses a five-byte threshold through the handler API to exercise rotation with short messages.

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

On rotation, the handler scans the outgoing file's directory for names matching the template basename. It keeps the newest matching files by modification time, up to the configured backup count, before opening the next file. The new active file can add one more entry after cleanup. A plain file and its gzip archive count separately. Counts such as `retention_days` bound the number of files kept at rotation. They provide no exact expiry time for a file. A hand-built handler can accept `backup_count=0` to remove matching files during cleanup. The standard application channel settings require a positive count.

Compression publishes the complete archive before deleting the plain file. If compression fails before archive publication, the existing archive and plain file remain available. A time-based handler configured with compression can restore an archived window when a late record arrives. Compression and cleanup failures reach the failure runtime. See [rotation regression tests](../../../../tests/logging/test_rotation_regressions.py) and [handler regression tests](../../../../tests/logging/test_handler_regressions.py).

## Add a custom handler

`RotatingHandlerFactory.createHandler()` builds handlers for the six channels above and returns `None` for unsupported names. Its `stack` handler opens the file on its first emission. When `stack` is the configured default, `Logger` opens its file during lazy initialization instead. For a custom rotation policy, construct an `AdvancedRotatingFileHandler` and provide a `SuffixResolver` with `getSuffix()` and `getNextRotationTime()`. Coordinate ownership of any handler attached through `getLogger()`, since channel switches, reloads, and shutdown can detach it. See the [API reference](api-reference.md) and the [guide to writing logs](writing-logs.md).

Each process has its own handler locks. Assign separate rotating paths to workers or use external aggregation to avoid workers competing to rotate and remove the same files. A positive `queue_capacity` moves emission and rotation to a listener thread. See [delivery and shutdown](delivery-and-shutdown.md) for queue limits and drain behavior.

[Module index](README.md) · [Español](../es/rotation-and-lifecycle.md)
