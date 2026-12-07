# Application paths and compiled bootstrap

Use the application's path registry to resolve project directories. Enable compiled bootstrap when you want later processes to reuse validated startup metadata. See the [API reference](api-reference.md) for signatures.

## Resolve application directories

`Application(base_path=...)` establishes the absolute application root, exposed as `app.basePath`. When omitted, the default root is the working directory captured when Foundation imports the application module. Pass the project root explicitly in a bootstrap file.

| Override passed to `withConfigPaths(...)` | Resolution |
| --- | --- |
| Relative string | Relative to `app.basePath`. |
| Absolute string | The supplied absolute path. |
| `Path` | Resolved with `Path.resolve()`. A relative object uses the current working directory. |
| `None` or omitted known key | Default entry from the registry. |

Call `withConfigPaths()` before creation with all the overrides you want to keep. A successful call recomputes the mapping from the defaults and supplied overrides. The values for known keys must be strings, `Path` objects, or `None`. Invalid values raise `TypeError` and preserve the previous mapping. Unknown keys are ignored. The `root` entry stays bound to `basePath`. The [core path registry](../../core_paths.py) lists the defaults.

After `create()` or a valid compiled restore, `app.path("config")` returns one resolved `Path`, `app.path("unknown")` returns `None`, and `app.path()` returns a read-only mapping. `Directory(app)` copies that mapping and exposes named methods such as `storageLogs()`. Use `app.routingPaths()` for configured route files. Those results are mutable copies. [Directory source](../../directory.py) · [Application lifecycle](application-lifecycle.md)

## Enable and check compiled bootstrap

`app.compile(path=None, invalidation_paths=None)` is synchronous and returns `None`. Invoke it before bootstrap setters and `create()`. It sets up the storage directory and restores any valid snapshot. Its default directory is `<basePath>/storage/framework/cache`. The checkout's bootstrap explicitly selects `storage/framework/bootstrap` and registers its own inputs. [Checkout bootstrap](../../../../bootstrap/app.py)

- `app.compiled` indicates that compilation is enabled, including on a cache miss. `app.compiledPath` identifies the directory. The two `compiledInvalidationPaths...` properties return lists of the explicitly registered inputs.
- On a cache miss, `create()` assembles the bootstrap data and writes the `config` artifact. On a hit, `compile()` commits the restored bootstrap snapshot and bootstrap setters retain the cached settings. Lifecycle callbacks registered with `app.on(...)` are registered again on each process.
- Command and route loaders use their own `commands` and `routes` artifacts where applicable. Provider instances, registered runtime hooks, and live `config()` edits remain process-local. Python bytecode optimization is a separate command.

Run this example in a fresh process from a disposable project's root, with Orionis importable, an existing `config` directory and `.env` file, and a test application key. Running it again in a fresh process reuses the cache while monitored sources stay unchanged.

```python
from pathlib import Path

from orionis import Application
from orionis.foundation.directory import Directory


project = Path.cwd()
app = Application(base_path=project)
app.compile(
    path="storage/framework/bootstrap",
    invalidation_paths=["config", ".env"],
)
app.withConfigPaths(storage_logs="var/logs")
app.create()

assert app.compiled
assert app.compiledPath == project / "storage/framework/bootstrap"
assert app.path("storage_logs") == project / "var/logs"
assert Directory(app).storageLogs() == app.path("storage_logs")
```

## Invalidate or remove compiled files

- Input paths are resolved relative to `basePath` and registered only if they already exist as directories or files. A watched directory contributes its recursive `*.py` files. List non-Python files such as `.env` explicitly. Missing inputs are skipped when calling `compile()`.
- The bootstrap cache always monitors `core_paths.py`, `core_config.py`, and `core_providers.py`. It checks the cache format and the recorded source fingerprint, which uses each monitored file's resolved path, modification time, and size. It also checks that the snapshot contains the built-in configuration sections and provider descriptors. [File-based cache](../../../cache/file_based_cache.py)
- A change to process environment alone has no file fingerprint. Remove the old artifact when deploying settings from variables whose sources are outside the monitored paths. A malformed artifact can also fail during decoding. Start a new process after invalidating a snapshot.
- `orionis optimize:clear` removes compiled `config`, `commands`, and `routes` files and also cleans Python bytecode and build artifacts. When clearing just the compiled data, target the actual `app.compiledPath` from the application's bootstrap. [Reactor commands](../../../console/docs/en/built-in-commands.md)
- `orionis bootstrap:config [file]` restores missing configuration from the official skeleton and installed release templates. The optional name omits `.py`. A successful bootstrap command invalidates existing compiled artifacts when it creates or updates resources. During bootstrap recovery, Foundation skips reading and writing the compiled snapshot. [Configuration command](../../../console/commands/bootstrap/config.py)

The `config` snapshot contains serialized settings, which can include encryption keys and other credentials. Keep it private and out of version control, and create it separately for each environment. Consult [runtime configuration](configuration.md) for precedence and the lifetime of live changes.

[Module index](README.md) · [Español](../es/paths-and-caching.md)
