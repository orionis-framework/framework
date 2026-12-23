# Create and start an application

Use `Application` to set up configuration, paths, providers, and routes for an application. Its constructor establishes the container and project root. `create()` loads the bootstrap and registers services. The HTTP server, console command, or headless worker then owns startup for its runtime.

## Try the bootstrap in isolation

Run this example as a standalone program. It selects a fresh dotenv file before loading application configuration, uses an ephemeral encryption key, and restores the process environment at the end.

```python
import os
from base64 import b64encode
from pathlib import Path
from secrets import token_bytes
from tempfile import TemporaryDirectory
from unittest.mock import patch

from orionis import Application
from orionis.environment.core.dot_env import DotEnv


key = "base64:" + b64encode(token_bytes(32)).decode("ascii")

with (
    TemporaryDirectory() as directory,
    patch.dict(os.environ, {"APP_KEY": key, "APP_CIPHER": "AES-256-GCM"}),
):
    root = Path(directory)
    DotEnv(str(root / ".env"))

    app = Application(base_path=root)
    app.withConfigApp(name="Docs", env="testing", debug=False, key=key)
    app.withConfigPaths(storage="var")
    app.withRouting(health="/ready")
    app.create()

    assert Application.current() is app
    assert app.isCreated and app.isBooted
    assert app.routeHealthCheck == "/ready"
    assert app.path("storage") == (root / "var").resolve()
    assert app.config("app.name") == "Docs"

    app.config("app.name", "Runtime Docs")
    assert app.config("app.name") == "Runtime Docs"
    app.resetRuntimeConfig()
    assert app.config("app.name") == "Docs"
```

The fluent configuration calls prepare the bootstrap. `config(key, value)` changes the live configuration after creation. Resetting it restores the bootstrap values. A project's own configuration dataclasses can override the values supplied by `withConfig…`. See [configuration](configuration.md) and [paths and caching](paths-and-caching.md).

## Use the project bootstrap

From the project's root, read `bootstrap/app.py` before changing its registrations. Create `Application(base_path=...)` with the project's root, register its required routes, middleware, providers, and hooks, then export the instance as `app`. Call `create()` during bootstrap. The [application lifecycle](application-lifecycle.md) describes callback registration and startup.

| Bootstrap registration | What the execution entry point uses |
| --- | --- |
| `withRouting(web=…, api=…)` | Route files for HTTP endpoints. |
| `withRouting(inertia=…)` | Dedicated files for [Inertia pages and form actions](../../../inertia/docs/en/README.md). |
| `withRouting(websocket=…)` | WebSocket and Hub route files. |
| `withRouting(console=…)` | Console route files. |
| `withRouting(ai=…)` | MCP declarations loaded by the eager MCP provider. |
| `withRouting(health=…)` | Health-check path, with `/up` as the default. |
| `withRouting(docs=…)` | Path of the [HTTP reference](../../../http/docs/en/openapi.md). Disabled by default (`docs=None`). Set `docs="/docs"` or a custom path to enable it. |

Each route-file argument accepts one path, a list of paths, or `None`. Put relative paths under the application root. Nonempty files must import from `orionis.support.facades`. Files intended for an ordinary startup must exist. Replacing a routing registration replaces the stored configuration for all contexts. Keep related file choices in one call. See [HTTP routing](../../../http/docs/en/routing.md), [console](../../../console/docs/en/README.md), and [MCP transports](../../../mcp/docs/en/transports-and-configuration.md).

Use `uv run orionis tests` from the application root to run tests through its console lifecycle. For selective test execution, see the [testing guide](../../../test/docs/en/writing-and-running-tests.md).

See [installation](installation.md) to prepare an environment, [application lifecycle](application-lifecycle.md) to choose a runtime entry point, and [deployment](deployment-and-reference.md) for server configuration.

[API reference](api-reference.md) · [Module index](README.md) · [Español](../es/getting-started.md)
