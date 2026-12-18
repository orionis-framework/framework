# Verifying the OpenAPI exporter

## Upgrade notes for the next release

Applications can generate a private inventory with `orionis openapi:export --report` before editing any routes. Public exports require both opt-in visibility and reviewed access. The HTTP reference is disabled by default. Omitting `docs` from `withRouting()` or using `docs=None` registers no documentation route. Health still defaults to `/up`. With `docs="/docs"`, `GET /docs` serves the read-only viewer without a CDN or an export. It uses the same font and styles as the default responses and loads the site's favicon from `/favicon.ico` (ICO, SVG or PNG). `Accept: application/json` on that same path returns OpenAPI 3.2.1. The optional `--ui-assets` export builds a separate static Swagger UI site. See the [application guide](../../orionis/http/docs/en/openapi.md) or the [guía en español](../../orionis/http/docs/es/openapi.md) for examples.

Review both representations before deployment. The built-in route uses the HTTP process's loaded routes and caches its reference in memory. Only `app.env=development` with `app.debug=True` shows an internal inventory. Other environments and development without debug use strict public visibility, with an empty reference when nothing is selected. HTTP cannot switch audiences or retrieve the private report. Verify middleware and maintenance behavior. A custom GET takes precedence. Use `docs="/reference"` for a custom path. After enabling, moving or disabling the reference, rebuild bootstrap and route caches and restart all HTTP processes.

The route cache format changes from 4 to 5. Use a fresh cache directory per release and rebuild the application, command and route caches. Upgrade the application environment before introducing `.document()`. To roll back, restore the previous route declarations and framework together, rebuild their caches, restart the workers and restore the approved JSON and viewer.

## Contract tests

From the framework root, use the locked development environment with the JWT extra.

```sh
uv run --no-sync orionis tests --start-dir=tests/http/openapi
uv run --no-sync orionis tests --start-dir=tests/console/commands/openapi
uv run --no-sync orionis tests --start-dir=tests/http/routes
uv run --no-sync orionis tests --start-dir=tests/schemas
uv run --no-sync orionis tests --start-dir=tests/mcp
```

The HTTP tests validate [the reviewed fixture](../../tests/http/openapi/preview.json) against [pinned offline references](../../tests/http/openapi/official/README.md). They also compare actual ASGI and RSGI responses before and after adding metadata. The console tests exercise startup in separate processes, cache reuse, signature changes and removal of a public operation. Review differences in required fields, statuses, media, security and identifiers before changing the fixture.

## Optional browser test

Use a disposable directory outside the checkout for the tested Node dependencies. The installer needs network access. The browser test serves the generated files from a simulated origin and fails on unexpected requests.

```sh
npm install --ignore-scripts --no-save swagger-ui-dist@5.36.0 playwright-core@1.64.1
node node_modules/playwright-core/cli.js install chromium
```

Point `ORIONIS_SWAGGER_UI_DIST` and `ORIONIS_PLAYWRIGHT_CORE` at the absolute paths of the corresponding directories under `node_modules`. Run the console suite again from the framework root and confirm that `testOfflineBrowser` ran. Without the paths it is skipped. When updating the UI, review the distribution, licenses and asset digests in [site.py](../../orionis/http/openapi/site.py) and rerun the browser test.

## Performance comparison

Run `uv run --no-sync python -B -m tools.openapi.benchmark` on an idle machine. It prints one JSON object each for 10, 100 and 1,000 routes that share an action. Compare several runs with the same interpreter and hardware. The script also works against the previous checkout when executed with that checkout as the import root.

`compile_ms` measures route compilation and `cached_lookup_us` measures repeated lookup in a restored resolver. These figures exclude network and controller time. `export_ms` measures document construction after route loading. `peak_kib` measures additional Python allocations during one export. The benchmark also checks equality between cold and restored inventories.
