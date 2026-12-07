# Configuring, extending, and diagnosing views

[View index](README.md) · [Español](../es/configuration-and-extensions.md)

## Configure loading and caching

Paths are searched in order: a template in the first directory shadows the same name in later directories. The `__orionis__/default/` prefix is reserved for packaged pages and resolves before application paths. Relative search and cache paths resolve against `app.basePath`.

Jinja's template cache differs from bytecode caching: `cache_size` bounds compiled objects in memory; `cache_path` persists bytecode on disk. Setting `cache_path=None` disables only the latter. With `auto_reload` disabled, restart or rebuild the environment when deploying changes: editing a template does not force a warm process to update. Neither cache stores complete HTML responses or controls cache headers.

`Undefined` is permissive: a missing variable can render empty text. This helps optional views but can hide naming mistakes. Prepare explicit context and verify pages with populated data, empty data, and guests. Templates are trusted application code: this environment is not a sandbox for arbitrary user templates.

## Register filters, tests, and globals

A custom provider must run after View services have been registered. Add its class to the application provider registry according to Foundation configuration. This example shows the extension body; it does not automatically register the class:

```python
from orionis.container.providers.service_provider import ServiceProvider
from orionis.view.contracts.environment import IViewEnvironment


class ViewHelpersProvider(ServiceProvider):
    async def boot(self) -> None:
        environment: IViewEnvironment = await self.app.make(IViewEnvironment)
        environment.addFilter("money", lambda value: f"${value:,.2f}")
        environment.addTest("positive", lambda value: value > 0)
        environment.addGlobal("support_email", "help@example.com")
```

Use them with `{{ total | money }}`, `{% if total is positive %}`, and `{{ support_email }}`. `addGlobal`/`addFilter`/`addTest` replace existing names; avoid accidentally overriding fundamental helpers. `addExtension` accepts Jinja extensions and wraps registration failures in `ViewException`.

For an alternative engine, implement async `IViewEngine.render(template, context) -> str` and replace that binding before resolving `IViewFactory`. The factory and engine are singletons: changing a binding after resolution does not automatically rebuild existing references. Customize the environment during boot and treat it as shared read-only state during requests. Never store a user or tenant in a mutable global.


## Configuration

| Field / environment variable | Default | Meaning |
| --- | --- | --- |
| `paths` / `VIEW_PATHS` | `["resources/views"]` | Ordered template search directories. |
| `cache_size` / `VIEW_CACHE_SIZE` | `400` | Compiled-template memory cache; `0` disables, `-1` is unlimited. |
| `cache_path` / `VIEW_CACHE_PATH` | `storage/framework/views` | Disk bytecode-cache directory; `None` disables it. A configured directory is created when the environment is constructed. |
| `auto_reload` / `APP_DEBUG` | `True` | Check loaded template freshness. |
| `autoescape` / `VIEW_AUTOESCAPE` | `True` | Escape application templates. Names under `__orionis__/default/` always enable autoescaping. |

The [stock configuration](../../../../config/view.py) reads environment values
when the config is constructed. `paths` requires a nonempty list or tuple of
nonblank strings; `cache_path` must be `None` or nonblank text. `cache_size`
is an integer ≥ -1 (not a boolean); both switches require booleans. Invalid
settings raise `TypeError` or `ValueError`, before template rendering.



### Validate configuration

```python
from orionis.foundation.config.view import View as ViewConfig

config = ViewConfig(
    paths=["resources/views", "packages/admin/views"],
    cache_size=400,
    cache_path="storage/framework/views",
    auto_reload=False,
    autoescape=True,
)

assert config.paths[0] == "resources/views"
assert config.autoescape is True
```

## Performance and concurrency

Cold top-level loads, compilation and reload checks use a dedicated pool
(two workers and up to 64 additional pending jobs). With auto-reload off,
a hot template can be taken directly from Jinja's in-memory cache. Rendering
and async globals remain on the caller's loop. Nested Jinja `include`,
`extends` and imports can still perform synchronous loader I/O there.

`await engine.warmup("reports.index", "layouts/base", "partials/navigation")`
loads the listed names sequentially without evaluating globals. List known
dependencies yourself: warmup does not recursively render the graph or
guarantee residency after eviction. In `Jinja2Engine`, warmup calls the
loader directly and can propagate native Jinja exceptions, unlike `render`.
Both can raise `WorkQueueFullError` on pool saturation.

The environment, engine, and factory are singletons. Jinja keeps up to `cache_size` compiled templates in memory and optionally persists bytecode to disk. Cache filenames combine a readable flattened template name with an eight-character SHA-1 digest to distinguish names that flatten to the same stem. Windows-reserved characters and device names are sanitized so each generated name remains inside the configured directory. The truncated digest does not guarantee collision freedom.

Template-name normalization uses a cache capped at 1,024 entries, with insertion and eviction protected by a lock. It evicts the oldest inserted name (FIFO); cache hits do not change that order. Named-route interpolation plans use a separate LRU cache capped at 1,024 entries. Racing threads may compile the same missing plan more than once while the cache remains coherent; each plan is a pure function of its route template. Rendering is async, while the shared environment is mutated only during application boot. Register custom globals, filters, tests, and extensions during provider boot rather than during concurrent requests.



## Compatibility

The module requires Python 3.14+ and Jinja2 async rendering. Templates use Jinja2 syntax, not Python format strings. `PendingView` returns Orionis's native `HTMLResponse`, so response headers, cookies, background work, and downstream transports follow the HTTP module's contracts.

`orionis.view` has no root re-exports; use `orionis.support.facades.View` for application code or import concrete classes from their defining modules for extensions and isolated tests.

## Inspect bytecode names

`OrionisBytecodeCache` uses readable names plus an eight-character digest to distinguish paths and extensions. This is a regenerable compiled cache; do not use it as business-data storage. Inspect a key without opening files:

```python
from orionis.view.cache import OrionisBytecodeCache

cache = OrionisBytecodeCache("storage/framework/views")
key = cache.getCacheKey("users/profile.html")
assert key.startswith("users.profile.")
assert len(key.rsplit(".", 1)[-1]) == 8
assert key != cache.getCacheKey("users/profile.j2")
```

## Implementation reference for extensions

| Path | Responsibility |
| --- | --- |
| `cache.py` | Portable, readable Jinja2 bytecode names with a disambiguating digest. |
| `contracts/` | Environment, engine, and factory interfaces. |
| `engine.py` | Async Jinja2 rendering and template-name normalization. |
| `environment.py` | Loader, escaping, in-memory cache, and disk-cache setup. |
| `exceptions.py` | View exception hierarchy. |
| `extensions/csrf.py` | `{% csrf %}` Jinja statement. |
| `factory.py` | Public factory that creates pending renders. |
| `filters/` | `json` and `markdown` filters. |
| `globals/` | Application-aware template helpers. |
| `pending.py` | Awaitable render, flash queue, and response mutation queue. |
| `provider.py` | Container bindings and built-in registrations. |

---

[Index](README.md) · [foundation](../../../foundation/docs/en/README.md) · [container](../../../container/docs/en/README.md) · [failure](../../../failure/docs/en/README.md)
