# Typed configuration and runtime values

Foundation validates startup configuration, freezes the bootstrap snapshot, and exposes a mutable runtime copy through `Application.config()`. See the [API reference](api-reference.md) for signatures and the [application lifecycle](application-lifecycle.md) for when each stage runs.

## Configure startup

On a cold startup, Foundation gathers the effective fields before constructing the built-in configuration entities:

1. Bootstrap setters such as `withConfigApp(...)` and `withConfigHttpClient(...)` record keyword fields for one section. A second call to the same setter replaces that section's pending fields.
2. Foundation imports modules from the configured `config` directory. It instantiates locally declared frozen dataclasses without arguments and takes the section name from the file stem. Use one dataclass per section with a unique file stem, and keep discovery free of network calls. It uses `toDict()` when available and `dataclasses.asdict()` otherwise.
3. The file-supplied fields override the programmatic fields at the top level of each section. When both sources define a nested setting, the later value replaces it. Each core entity then validates the effective fields and supplies omitted fields from its own defaults, including factories that read the environment. An application-defined section is retained without a built-in schema.

For example, a stock `config/app.py` can supply `app.debug` from `APP_DEBUG`, overriding a pending `withConfigApp(debug=False)` value. Set options in the source that owns them. On warm startup, a valid [compiled snapshot](paths-and-caching.md) restores the effective configuration without rediscovering these modules.

Use the [core configuration registry](../../core_config.py) for the complete list of built-in sections and [configuration options](../../config/options.py) for the typed bootstrap keywords. A section can exist without a dedicated `withConfig...` setter.

| Sections | Responsibility |
| --- | --- |
| `app`, `auth`, `session`, `hashing` | Identity, environment, keys, guards, sessions, and password hashing. |
| `inertia` | Vite entry, manifest, history, SSR and optional page services. |
| `vite` | Template build directory, manifest filename, private development marker and optional Jinja proxy origin. |
| `openapi` | Contract version and public API information. See [`withConfigOpenAPI()`](../../../http/docs/en/openapi.md). |
| `http`, `http_client`, `mcp`, `realtime` | Inbound HTTP policy, outbound clients, protocol settings, and realtime limits. |
| `database`, `cache`, `queue`, `scheduler` | Persistence, cache stores, workers, and scheduled state. |
| `filesystems`, `mail`, `logging`, `view`, `testing` | Storage, delivery, logs, templates, and test execution. |

## Vite settings

Set [Vite](../../../vite/docs/en/README.md) defaults with `app.withConfigVite(...)` before `create()` or edit `config/vite.py`. The template extends `orionis.foundation.config.vite.ViteConfig`. Its fields override the corresponding programmatic settings. Use `app.config("vite")` to inspect the resolved values.

| Field | Server variable | Default |
| --- | --- | --- |
| `build_directory` | `ORIONIS_VITE_BUILD_DIRECTORY` | `build` relative to the public disk |
| `manifest_filename` | `ORIONIS_VITE_MANIFEST_FILENAME` | `.vite/manifest.json` relative to the build directory |
| `hot_file` | `ORIONIS_VITE_HOT_FILE` | `storage/framework/vite.hot` relative to the application root |
| `dev_origin` | `ORIONIS_VITE_DEV_ORIGIN` | `None` for local loopback only |

Use relative POSIX paths for the template build directory and manifest. Keep the marker private within the application, including when specifying an absolute path. For a trusted Jinja development proxy, configure its exact HTTP(S) origin without a path or trailing slash. Leave this setting unset in production. Native Inertia page settings such as the client entry and renderer remain in `config/inertia.py`.

## Read and change runtime settings

- `app.config("section.field")` reads a dot-separated key. Missing keys and non-dictionary parents return `None`. Use the API after configuration has been committed by `create()` or a valid compiled restore.
- `app.config()` and reads of nested containers expose the live runtime mapping. Direct changes are visible to subsequent reads. A keyed assignment such as `app.config("section.field", None)` stores the supplied value and returns it. Writing under a scalar replaces that parent with a dictionary.
- `app.resetRuntimeConfig()` replaces the live mapping with a fresh copy of the bootstrap values and returns `True`. References to the previous mapping still point to the previous values.
- Runtime changes are local to the process. Settings already captured by providers, connection managers, or other services can require a restart. `isProduction()` and `isDebug()` reflect creation-time values. The production flag tests whether `app.env` contains `prod`, and the debug flag requires `True`. Code that reads `app.debug` directly can observe a runtime edit.

## Add an application section

Save this complete file as `config/payments.py` in the application's configuration directory. Every field needs a default so discovery can construct it without arguments.

```python
from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class Payments:
    currency: str = "USD"
    receipt_limit: int = 100
```

In a fresh Python process from that application's root, with the project and Orionis importable, create the application and inspect the section. Use a disposable application with its own test key when trying the example.

```python
from pathlib import Path

from orionis import Application


app = Application(base_path=Path.cwd()).create()
assert app.config("payments.currency") == "USD"
assert app.config("payments.receipt_limit", 25) == 25
assert app.config("payments.receipt_limit") == 25
assert app.config("payments.optional_note", None) is None
assert app.resetRuntimeConfig()
assert app.config("payments.receipt_limit") == 100
```

## Application environment, time, and credentials

- `APP_ENV` normalizes to `development`, `testing`, or `production` through the native `App` entity. `APP_DEBUG` supplies a separate boolean, which defaults to `True`. See the stock [application configuration](../../../../config/app.py) and [App entity](../../config/app/entities/app.py).
- `APP_VERSION` sets the public application version and defaults to `"1.0.0"`. Use a nonempty string such as `APP_VERSION="2.1.0-rc.1"`. To keep a numeric-looking version as text, use `APP_VERSION="str:2.1"`. OpenAPI always uses `app.name` and `app.version` for its title and version. `OPENAPI_SPEC_VERSION` selects the specification version (default `3.2.1`).
- `app.timezone` accepts a valid IANA zone and defaults to `UTC`. Foundation applies it to `DateTime` and the process before initial provider registration. At startup, `app.locale` configures the date locale, `LC_ALL`, and `LANG`. A keyed timezone update takes effect immediately and an invalid value raises `ValueError` before storing it. When a caller edits the live mapping directly, `DateTime` picks up the zone on its next access. Reset reapplies the bootstrap timezone.
- The native application entity accepts `AES-256-GCM` by default and `AES-128-GCM` as an alternative. The normalized key is exactly 32 or 16 bytes respectively. A missing key generates and persists a new `APP_KEY`. CBC is rejected before key generation. Coordinate key or cipher changes with migration of existing ciphertext. See [encryption configuration](../../../encrypter/docs/en/README.md).
- Argon2 configuration bounds memory and time costs at `2**32 - 1`, parallelism at `2**24 - 1`, and requires at least 8 KiB per lane. These checks validate inputs only. See [hashing](../../../hashing/docs/en/README.md).
- [`SecretKey.random(length=32)`](../../config/session/helpers/secret_key.py) returns a hexadecimal string. The length counts bytes, so the default result has 64 characters. The helper leaves storage and configuration to the caller.

## Inertia v3

Register page routes with `app.withRouting(inertia="routes/pages.py")`. Configure pages in `config/inertia.py` or use `app.withConfigInertia(...)` before `create()`. Fields in the file take precedence. Read the section with `app.config("inertia")`. See the [page guide](../../../inertia/docs/en/README.md).

Before `create()`, call `app.withRouting(docs="/docs", inertia="routes/pages.py")` on an instance of the `Application` imported from `orionis`. The instance returns itself synchronously. The same-named facade in `orionis.support.facades` declares an awaitable result. Both options are keyword-only.

[Module index](README.md) · [Español](../es/configuration.md)
