# Browser contract for native Inertia pages

These tests launch a disposable Orionis application with Granian ASGI, one
worker and memory sessions. Each profile owns its lockfile and uses a
single official Inertia 3.12.0 adapter. No application skeleton or external
login is needed. Nothing runs unless explicitly launched from this directory.

## Run locally

Use Python 3.14 with uv, Node 24 and npm. Sync the framework environment
from the repository root first. From `tests/inertia/browser` run

```sh
npm ci
npm run clients
npx playwright install --with-deps chromium firefox webkit
npm run check
npm run build
npm run build:ssr
npm run test:renderer
npm test
npm run test:ssr
npm run test:dev
```

On Windows omit `--with-deps`. Add `--only-shell` if you plan to skip the
DevTools extension check. Leave loopback ports 18745 (Orionis),
5173 (Vite) and 13714 (private renderer) free. Modes run sequentially and
do not reuse listeners. The client build is required before the production
browser tests and the SSR bundle before the renderer and hydration tests.
Rebuild both after changing a client. For a targeted check, set the
`ADAPTER` environment variable to `vue`, `react` or `svelte` and use
`node run.mjs csr -g "version mismatch"`. The other modes are `ssr`,
`dev` and `renderer`.

Select a single engine with the Playwright project filter. For example,
from this directory, with `ADAPTER` unset, the following checks all three
adapters in the WebKit build pinned by Playwright.

```sh
node run.mjs csr --project="*-csr-webkit"
node run.mjs ssr --project="*-ssr-webkit"
node run.mjs dev --project="*-dev-webkit"
```

Both SSR modes start the selected adapter through `npm run ssr`. Node
preloads `ssr-production.mjs` before importing the Vite bundle so external
dependencies see `NODE_ENV=production`. The SSR application checks the
renderer through the Orionis HTTP client at startup. This initializes the
transport before the first timed render and fails startup if the renderer
is unavailable. Vite development mode runs separately.
The Node 24 renderer uses V8's `--optimize-for-size` option to favor lower
memory use. To compare with V8 defaults under a separate supervisor,
run `node --import ../ssr-production.mjs storage/inertia/ssr/server.mjs`
from the adapter directory. Stop that process before running Playwright.

## What is exercised

- Chromium, Firefox and WebKit mount or hydrate the actual adapter, follow links,
  navigate history and request deferred props. A separate page has scripting
  disabled to distinguish SSR content from a client-rendered shell.
- Native validation covers Precognition, invalid submissions, redirects,
  flash delivery, isolated tabs and multipart uploads. Separate requests
  exercise CSRF denial, the session guard and version mismatch recovery.
- The Activity page consumes server-sent events, merges paginated data by
  identity and resets the collection. The public stream attempts to update
  an unsubscribed property. The session-specific stream rechecks access on
  each request, emits a sender echo and supports revocation.
- DevTools discovery and detail reads require a local development session.
  Another API client has its own cookie jar. Production does not expose
  these routes.
- The standalone renderer contract verifies one root and one safe copy of
  mixed Unicode and HTML-like data. Browser tests also reject hydration
  warnings, React lifecycle calls to `flushSync`, uncaught page errors and
  contacts outside the configured origins. React completes its initial client
  mount before deferred responses can reach Inertia. Server-rendered pages
  still use `hydrateRoot`.

The three adapters share `fixture-build.mjs` and build independently of
the Orionis npm plugin. Granian mounts only `storage/app/public/build/assets/`
at `/build/assets/` for production tests. Vite writes the client manifest
to `storage/inertia/client/manifest.json` and the renderer to
`storage/inertia/ssr/`. Both stay private.

Tests disable Playwright traces, videos and screenshots because a trace
could contain one-time redirects, headers or session data. Keep logs
containing private values out of CI.

## Additional browser checks

On pushes to `1.x`, `.github/workflows/test.yml` runs each adapter's browser
suite on Linux and Windows. The Linux web integration job checks Swagger UI,
Live and the DevTools extension separately.

Set the repository Actions variable `ORIONIS_TEST_MACOS` to `true` to include
all three adapters in the independent `test-macos.yml` run on subsequent
pushes to `1.x`. Leaving it unset skips macOS. Both workflows use the same
browser steps in `test-platforms.yml`.

To reproduce the Vue job, set `ADAPTER` to `vue` in your shell and run the
following commands from this directory. Replace `vue` with `react` or
`svelte` in the variable and commands to test another adapter.

```sh
npm ci
npx playwright install --with-deps --only-shell chromium firefox webkit
npm --prefix vue ci
npm --prefix vue run check
npm --prefix vue run build
npm --prefix vue run build:ssr
npm run test:renderer
npm test
npm run test:ssr
npm run test:dev
```

For the [distributed Live test](specs/live.spec.mjs), start an isolated,
empty Redis server on loopback and set `LIVE_REDIS_PORT` to its port.
Run `npm run test:live` after building the Vue client. Two Granian processes
listen on ports 18845 and 18846. The test checks reconnection, revocation
and event coalescing across workers. The fixture disables previous-URL
tracking and uses a 60-second session renewal interval. Concurrent requests
for the favicon and the event stream can then read the same session without
competing to renew it. Membership changes and revocation remain guarded.
Dispose of the Redis instance afterward.

The [DevTools test](devtools/run.py) needs the full Chromium build.
Run `npx playwright install chromium` and then
`uv run --no-sync python -B devtools/run.py`. The runner checks the digest
of the official extension before loading it into a temporary profile.
It verifies visit grouping, redaction and session isolation with Vue.
