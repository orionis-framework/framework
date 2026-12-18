# Checking Swagger UI and the OpenAPI contract

The [English guide](../../orionis/http/docs/en/openapi.md) and [guía en español](../../orionis/http/docs/es/openapi.md) explain how to enable the two HTTP routes. Applications only need their normal server. The following checks are for maintainers.

## Contract tests

Run the public suite from the framework root with the locked development dependencies and JWT extra.

```sh
uv run --no-sync orionis tests --start-dir=tests/http/openapi
uv run --no-sync orionis tests --start-dir=tests/http/routes
uv run --no-sync orionis tests --start-dir=tests/schemas
uv run --no-sync orionis tests --start-dir=tests/mcp
```

The tests validate the [preview fixture](../../tests/http/openapi/preview.json) and live documents with the [pinned offline schema](../../tests/http/openapi/official/README.md). They check the ASGI and RSGI responses, authentication, optional registration, visibility and restored route caches. Review changes to required fields, statuses, media, security and IDs before updating fixtures.

## Browser check

To include `testSwaggerBrowser`, set `ORIONIS_PLAYWRIGHT_CORE` to the absolute directory of an installed `playwright-core` with its Chromium browser. Run the OpenAPI tests above. The test uses actual Orionis HTML, headers, JSON and assets, serves them on an intercepted test origin and checks that Swagger UI fetches the document. Only the test's Execute request is answered by a simulated API response. The test rejects unexpected origins. Without this optional tooling, HTTP and schema tests still run.

The static assets under [swagger-ui](../../orionis/http/default/assets/swagger-ui/) come from [swagger-ui-dist 5.36.0](https://github.com/swagger-api/swagger-ui/releases/tag/v5.36.0). Keep the unmodified bundle, CSS, bundled license notices, upstream LICENSE and NOTICE together. Only the bundle and CSS are served. On updates verify the upstream artifact, review the notices, check OpenAPI compatibility and rerun the browser check.

## Performance

Run `uv run --no-sync python -B -m tools.openapi.benchmark` on an idle machine. It measures compilation, restored route lookup, document generation and peak allocations for 10, 100 and 1,000 routes. It compares cold and restored contracts without dispatching a handler.
