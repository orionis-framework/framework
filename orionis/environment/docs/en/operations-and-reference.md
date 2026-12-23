# Dotenv persistence and reloads

The environment service reads and writes one UTF-8 dotenv file. Use `Env.get()` or `env()` for a process value, and `Env.all()` for a snapshot of the backing file. See the [API reference](api-reference.md) for signatures and return values.

## Select the backing file

The first successful construction of `DotEnv` fixes the resolved path for the process. The default is `.env` in the working directory at that time. An explicit `DotEnv(path)` expands `~`, resolves the path, and creates an empty file when it is missing. Its parent directory must exist. Later calls reuse the singleton and its original path. Choose an explicit path before calling the facade or starting application configuration. Run tests that need separate dotenv files in separate processes.

Any first facade call can initialize the service, including `Env.get()` and writes with `only_os=True`. The flag limits the requested write or removal to the process after initialization. [DotEnv implementation](../../core/dot_env.py)

## Load values and resolve references

Initialization and `Env.reload()` parse the file once with `python-dotenv`. For interpolation such as `${NAME}`, earlier file entries take precedence over pre-existing process variables. A reference to a later assignment can therefore resolve from the process value that existed before the file was published. The same resolved data populates the file snapshot and the process. File assignments overwrite process entries with the same name. A bare key without `=` appears as `None` in the snapshot and leaves any process entry untouched.

Set `PYTHON_DOTENV_DISABLED` in the process to `1`, `true`, `t`, `yes`, or `y`, ignoring case, to skip process publication. Initialization and reload still read and parse the file for `all()`. Explicit `set()` and `unset()` still work. Set the switch before loading the file that you want to inspect without publishing.

`Env.all()` returns a fresh mapping and parses its cached values each time, including nested mutable values. A direct edit to the file becomes visible there after reload. `Env.get()` reads the current `os.environ` and parses that value. To see how defaults and explicit type prefixes are handled, read [typed configuration](typed-configuration.md). [Persistence tests](../../../../tests/environment/test_persistence_regressions.py)

## Persist changes or update the running process

| Operation | File and snapshot | Process |
| --- | --- | --- |
| `Env.set(key, value)` | Writes the serialized value and updates its snapshot entry. | Publishes that same serialized value. |
| `Env.unset(key)` | Removes the entry and drops it from the snapshot. | Removes the matching process variable. |
| `set()` or `unset()` with `only_os=True` | Leaves both unchanged after initialization. | Sets or removes the process variable. |
| `Env.reload()` | Reads the selected file again and replaces the snapshot. | Publishes resolved assignments unless loading is disabled. Retains process keys that have been removed from the file. |

Use `Env.unset()` to remove a key in both places. A missing key is treated as successfully absent, although `python-dotenv` may warn about the missing entry. Removing an assignment in an external editor and reloading only removes it from the snapshot. Pass `only_os=True` to remove the remaining process entry. For a value containing a dotenv reference, `set()` publishes the serialized text immediately and reload evaluates the reference from the file.

Framework configuration dataclasses read `Env` during bootstrap. Reloading this module updates the process and file snapshot. Existing application configuration and services continue to use the settings they already loaded. When deploying updated settings, restart the affected processes and apply the project's bootstrap cache invalidation rules. The checkout bootstrap tracks `.env` alongside its configuration sources. Store credentials in a deployment secret store and restrict access to files that contain them. [Bootstrap caching](../../../foundation/docs/en/paths-and-caching.md) · [encryption manual](../../../encrypter/docs/en/README.md)

## Verify behavior in a disposable process

Run this example in a fresh Python process. It chooses a temporary file before the first facade call, uses sample values, and restores the original process environment when finished.

```python
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from orionis.environment import Env, env
from orionis.environment.core.dot_env import DotEnv


with (
    TemporaryDirectory() as directory,
    patch.dict(
        os.environ,
        {"ORIONIS_DOC_MODE": "process", "PYTHON_DOTENV_DISABLED": "0"},
    ),
):
    path = Path(directory) / ".env"
    path.write_text(
        "ORIONIS_DOC_MODE=file\nORIONIS_DOC_LABEL=${ORIONIS_DOC_MODE}\n",
        encoding="utf-8",
    )
    DotEnv(str(path))
    assert env("ORIONIS_DOC_MODE") == "file"
    assert Env.all()["ORIONIS_DOC_LABEL"] == "file"

    assert Env.set("ORIONIS_DOC_WORKERS", 4, "int")
    assert Env.set("ORIONIS_DOC_WORKERS", 8, "int", only_os=True)
    assert Env.get("ORIONIS_DOC_WORKERS") == 8
    assert Env.all()["ORIONIS_DOC_WORKERS"] == 4

    path.write_text("ORIONIS_DOC_WORKERS=int:4\n", encoding="utf-8")
    assert Env.reload()
    assert Env.get("ORIONIS_DOC_WORKERS") == 4
    assert Env.get("ORIONIS_DOC_MODE") == "file"
    assert "ORIONIS_DOC_MODE" not in Env.all()

    assert Env.unset("ORIONIS_DOC_WORKERS")
    assert Env.get("ORIONIS_DOC_WORKERS") is None
```

## Failure handling and concurrency

- Public lookup and mutation keys follow `[A-Z][A-Z0-9_]*`. File loading accepts dotenv names and checks that process keys are nonempty and contain neither `=` nor NUL before publication.
- `set()` rejects serialized NUL characters before mutation. On Windows, it also checks that `KEY=VALUE` fits within 32,767 UTF-16 code units, including the equals sign. Loading with process publication enabled validates every assignment before updating the process.
- `Env.reload()` refreshes the existing singleton. An unreadable or invalid UTF-8 file, or a value that cannot be published, raises `RuntimeError` from the reload operation and leaves the preceding snapshot in place. An `OSError` or `ValueError` escaping initialization or the delegated call makes the facade return `False`. Type conversion errors for stored values can surface later in `get()` or `all()`.
- A class-level lock serializes service access within one process. Persistent updates use `python-dotenv` to rewrite the file through a same-directory temporary file and replace the destination. Coordinate other processes or external editors separately. File access is synchronous, so keep persistent writes out of frequent event-loop operations.

[Module index](README.md) · [Español](../es/operations-and-reference.md)
