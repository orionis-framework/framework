# Inertia v3 pages

## Register pages

Give the page router its own file or list of files in the application's existing routing call. Keep the other registered route files. Omitting `inertia` or passing `None` leaves the capability off. Apply configuration before `create()`.

```python
# bootstrap
app.withRouting(web="routes/web.py", inertia="routes/pages.py")
app.create()
```

Configure pages in `config/inertia.py`. If the file is missing, run `orionis bootstrap:config inertia` from the application root. The command preserves existing files. The adapter stays inactive until you register page routes.

The file reads `INERTIA_*` variables from `.env`. Match the entry to the Vite manifest. For React, for example, set `INERTIA_ENTRY="resources/js/app.tsx"`. Leave `INERTIA_VERSION` unset to derive the version from the client build. For external redirects, allow exact HTTPS origins such as `INERTIA_EXTERNAL_ORIGINS=list:["https://example.com"]`.

Use `app.withConfigInertia(...)` before `create()` for fields the file omits. Fields declared in the file take precedence, even when they retain their defaults. Read effective settings with `app.config("inertia.entry")` and `app.config("inertia.transfer_ttl")`.

```python
# routes/pages.py
from orionis.http import Response
from orionis.inertia import IInertia, defer
from orionis.schemas import Schema
from orionis.support.facades import Route


class Report(Schema):
    name: str


async def index(inertia: IInertia) -> Response:
    return await inertia.render(
        "Reports",
        {
            "title": "Reports",
            "totals": defer(lambda: {"count": 3}, group="stats"),
        },
    )


async def submit(payload: Report, inertia: IInertia) -> Response:
    return inertia.flash("notice", "Received").redirect("/reports")


Route.get("/reports", index)
Route.post("/reports", submit).pageForm(back="/reports", precognition=True)
```

Use a v3 adapter for Vue, React or Svelte and provide components for `Reports` and `Error`. The default mount ID is `app`.

## Use the Inertia facade

To omit the `inertia` parameter, import the facade from `orionis.support.facades`. In the example above, keep `Report` and the route registrations. Replace the Inertia imports and both handlers with the following code.

```python
from orionis.inertia import defer
from orionis.support.facades import Inertia


async def index() -> Response:
    return await Inertia.render(
        "Reports",
        {
            "title": "Reports",
            "totals": defer(lambda: {"count": 3}, group="stats"),
        },
    )


async def submit(payload: Report) -> Response:
    return Inertia.flash("notice", "Received").redirect("/reports")
```

The facade and the injectable `IInertia` contract share one instance per request. Middleware may share properties or redirect. Render the page once from the action after authorization. Use it only during a request to a route registered through `withRouting(inertia=...)`. Await `render`. Both `flash` and `redirect` are synchronous.

## Start a local client

From a trusted starter project with Python 3.14, uv and Node 24 with npm, run

```sh
uv run orionis serve
```

Open the application URL printed by Orionis. The React, Vue and Svelte starters use different local addresses. With Inertia routes, `APP_ENV=development` and `APP_DEBUG=True`, Orionis prepares the browser client before starting workers. It checks the project root or `INERTIA_CLIENT_PATH` for a `vite build` script and direct dependencies on `vite`, `@inertiajs/vite` and `@orionis-framework/vite-plugin`. Each must have a `package-lock.json` entry with integrity data and no local link.

On first use, Orionis runs `npm ci` with install scripts disabled if `node_modules` is missing. It only reinstalls dependencies it previously managed. A developer-managed installation must already contain Vite. The local Vite executable loads project code, including plugins. Only enable automatic builds for trusted projects. Registry settings go to npm and the build inherits public `VITE_*` values. Project code can still read local files, including `.env`. Keep credentials out of `VITE_*`.

By default, the Vite plugin writes browser assets to `storage/app/public/build/assets/` and the private manifest to `storage/inertia/client/manifest.json`. The development server serves only declared and verified files at `/build/assets/`. Application routes take priority. In `--hot` mode Vite serves the development modules directly.

The public disk keeps its own URL, usually `/static/`. Files placed on this disk may be directly accessible to browsers. In production, map `/build/assets/` to the compiled asset directory and keep the manifest and SSR renderer private. When customizing the disk or `ORIONIS_VITE_BUILD_DIRECTORY`, use the same settings at build time and at runtime.

Orionis watches client inputs alongside Python sources and reuses unchanged builds. Use `--no-reload` to prepare once. To manage builds yourself, set `INERTIA_AUTO_BUILD=False` and supply a valid manifest before startup. Use this option for custom scripts and package managers. `serve --export` only prints the command.

For hot module replacement (HMR) in Vue, React or Svelte, stop the project's existing development servers and leave `INERTIA_DEV_ORIGIN` unset. Save `APP_HOST=127.0.0.1`, `APP_PORT=8001` and `VITE_PORT=5174` on separate lines in `.env`. Run `uv run orionis serve --hot` from the application root and open `http://127.0.0.1:8001`. Press Ctrl+C to stop both processes.

In **Orionis HTTP Server**, **Vite HMR** shows the actual Vite URL. Editing a page component or the root template in `view.paths` keeps the HTTP worker running. With `view.auto_reload` enabled, refresh the full page to see changes to the root template. Watched controllers and other backend files selected by `app.compile(invalidation_paths=...)` still restart the worker. Add `--no-reload` to disable these restarts while keeping HMR.

`--host`, `--port` and `--vite-port` override those settings. Omit both `VITE_PORT` and `--vite-port` to search for a free port starting at 5173. A busy fixed port prevents startup. Use the Orionis URL shown in the terminal to keep the browser origin consistent with the [local CORS policy](../../../console/docs/en/built-in-commands.md).

If you prefer two terminals, keep `uv run orionis serve` running and start `npm run dev` in the client directory. The Orionis plugin records its loopback origin in `storage/framework/vite.hot`. Orionis checks the live Vite client before selecting it. A missing or stale marker selects the compiled release on startup. An explicit `INERTIA_DEV_ORIGIN` overrides discovery and requires a working local Vite server. Restart manually when reload is disabled.

In production, leave the development origin unset. Run `npm ci` and `npm run build` as part of deployment. Keep the manifest private, publish only the browser assets through your web server or CDN and preserve previous hashed files during rollouts. The production HTTP kernel never installs or builds packages.

The JSON marker identifies the server and its entry. Orionis ignores heartbeat
updates during reload and continues to support earlier loopback text markers.
Use the [default plugin for Jinja](../../../vite/docs/en/README.md) for ordinary
templates. Configure a single plugin mode per Vite project.

## Customize the document and layout

The Inertia starters use `resources/views/app.html`. To opt in from an existing project, create the view and set `INERTIA_ROOT_VIEW=app` in the environment consumed by `config/inertia.py`. Leave `root_view=None` to use Orionis's built-in document.

```html
<!doctype html>
<html lang="{{ locale()|replace('_', '-') }}">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    {{ inertia_head }}
</head>
<body>
    {{ inertia_app }}
</body>
</html>
```

Use each variable exactly once. The first inserts asset tags and page metadata. The second inserts the bootstrap data and mount, including rendered content when SSR succeeds. Leave those elements to Orionis. The view can extend a Jinja base. Inertia visits receive JSON and skip the template.

Use `resources/js/Layouts/AppLayout` for persistent navigation and page structure. The starter registers it in the client entry.

## Configure the native Vite plugin

The Inertia starters install `@orionis-framework/vite-plugin@0.4.0` from the archive in `vendor/npm/` and `@inertiajs/vite@3.12.0` as development dependencies. The `/inertia` export registers the official Inertia transforms once. Keep your adapter in `vite.config.ts`.

```ts
import { defineConfig } from 'vite'
import orionis from '@orionis-framework/vite-plugin/inertia'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [orionis(), vue()],
})
```

For Svelte, replace the Vue plugin with `svelte()`. React uses `[orionis({ entry: 'resources/js/app.tsx' }), react()]`. Match the entry in Orionis. When starting Vite manually, set the Vite port through `server.port` or the process variable `VITE_PORT`, and use `BACKEND_ORIGIN` to allow a custom local backend origin.

For both browser and SSR builds, the plugin checks the application root for the `reactor` script. All three starters include it. Run `uv sync` before building so the plugin can run `python reactor vite:paths --json` to resolve the public disk and build directory. The [interactive command browser](../../../console/docs/en/built-in-commands.md) opens with `uv run orionis reactor`.

In a frontend-only checkout without the `reactor` script, the plugin builds with Node alone and writes browser assets under `storage/app/public/build/`. It cannot discover custom Orionis disk settings there.

If `INERTIA_CLIENT_PATH=frontend`, pass `appRoot: '..'` to `orionis` in `frontend/vite.config.ts`. The hot marker, private manifest and public disk belong to the application. The private renderer stays under `frontend/storage/inertia/ssr` next to its dependencies.

## Request lifecycle

A plain GET returns a document with a JSON data script and a mount. An Inertia GET with the current `X-Inertia-Version` returns the Page as JSON. The manifest and entry determine the version unless explicitly overridden. An authorized GET with a stale version gets 409 and `X-Inertia-Location`. Keep old builds during rollouts. Responses use `Vary: X-Inertia` and private, non-storable cache control.

These routes use browser sessions and CSRF. Apply the normal session authentication middleware and resource policies before loading private data. Keep runtime annotations importable for injection. Use the XSRF cookie and `X-XSRF-TOKEN` on unsafe requests. Prefer a shared store across workers. Mixed applications protect ordinary web writes too. On session conflict, reload before retrying a mutation. Never retry a non-idempotent operation automatically.

## Forms and redirects

The example validates the body with `Report`. Precognition probes require the same protection and return 204 or 422 without calling the action. A normal validation failure redirects to the configured local GET and sets `props.errors`. For application errors, return `inertia.withErrors({"name": "Required"}, bag="report").redirect("/reports")`. Default messages take precedence and respect `X-Inertia-Error-Bag`. Never flash raw request data or credentials.

`flash` delivers public messages once under `page.flash`. A redirect carrying messages or errors adds a short-lived `_orionis_visit` query key bound to the session, identity and destination. Redact this key in proxies and access logs. It is removed from the page URL. The default lifetime is 120 seconds, the transfer limit is 16 KiB and expired or repeated deliveries can return 410. `redirect` and `back(fallback="/reports")` target local paths. `fragment` retains a hash. `location` requests a full load and permits only explicitly configured external HTTPS origins.

## Properties and history

Project data to JSON primitives, lists and dictionaries. Resolve permissions before constructing props. `share` lasts one request. The optional `shared` class path identifies a provider with `props(request)`. Avoid duplicate keys and reserve `errors`. Pass zero-argument producers for expensive data. `always` includes a value in partial requests, `optional` requires selection and `defer` groups later requests. `once` accepts a stable key and expiry in Unix milliseconds. `merge`, `deepMerge` and `scroll` add client merge and pagination metadata. Client selection and reset headers confer no authority.

`max_page_bytes` defaults to 1 MiB. Project large identifiers to text or enable `preserve_big_integers` with a compatible client. Set `encrypt_history=True` in configuration when needed and pass `clear_history=True` to `render` at account boundaries. Treat browser history as client-visible data.

## Share translations

Translations are off by default. Choose dedicated public groups in `config/inertia.py` or set both environment variables. Each group must name one file without the extension. Keep server-only messages and credentials out of these files.

```dotenv
APP_LOCALE="es"
APP_FALLBACK_LOCALE="en"
INERTIA_TRANSLATIONS=True
INERTIA_TRANSLATION_GROUPS=list:["ui"]
```

Create `resources/lang/en/ui.json` and `resources/lang/es/ui.json` under the configured language directory. The English file can supply fallback lines.

```json
{"greeting":"Hello :name","reports":"One report|:count reports"}
```

The Spanish file can override just the greeting.

```json
{"greeting":"Hola :name"}
```

Use the adapter for your client inside a page or layout. This React component renders “Hola Ada” and “2 reports”.

```tsx
import { useTranslations } from '@orionis-framework/vite-plugin/i18n/react'

export default function Reports() {
    const { __, choice } = useTranslations()
    return <p>{__('ui.greeting', { name: 'Ada' })} · {choice('ui.reports', 2)}</p>
}
```

For Vue or Svelte, import `useTranslations` from `@orionis-framework/vite-plugin/i18n/vue` or `@orionis-framework/vite-plugin/i18n/svelte`. The helpers read the shared `page.props.i18n` object. Its `locale` follows the active Orionis translator, `locales` lists languages with public groups and `messages` maps flat keys such as `ui.login.title` to strings. The browser receives the selected messages with fallback already applied.

Select the functions you need inside the component.

```ts
const { __, trans, choice, locale, locales } = useTranslations()
```

`trans` is an alias for `__`. Missing keys return the key itself or the fallback in `__('ui.title', {}, 'Home')`. Call `locale()` to read the active language and `locales()` to list public languages. To update labels on visits, translate during rendering, inside a Vue `computed` or in a Svelte `$derived` expression. Render translations as text.

With `uv run orionis serve --hot`, saving a public `ui.json` catalog makes Vite reload the document while the HTTP worker keeps running. If you change `APP_LANGUAGE_PATH` to another application-relative directory, set the Vite plugin's `languagePath` option to watch the same directory.

Reserve `i18n` and its child paths when translations are enabled. HTML, SSR and partial visits use the same catalog, which counts toward `max_page_bytes`. A restricted `Error` page can include this public catalog even before authorization. It omits the catalog on failure and skips application shared props. Root files such as `es.json` stay private even when a key matches a selected group.

Local debug mode checks for file changes on each visit. In production, refresh the [translation cache](../../../localization/docs/en/catalogs.md) in each worker after deployment. Keep `Lang.setLocale()` out of request handlers because it changes the language for the entire worker.

## Optional services

For optional SSR, generate the server bundle with `npm run build:ssr` in the client directory after building the browser client. Run the renderer in the foreground from the application root. Configure your process manager to stop the entire process tree so a forced shutdown also terminates Node.

```sh
uv run orionis inertia:start-ssr
```

The launcher uses the client's `storage/inertia/ssr/server.mjs` with Node in production mode and V8's `--optimize-for-size`. In another terminal, `uv run orionis inertia:status` checks the local supervisor lock (exit 0 when running, 1 when stopped). Check HTTP readiness separately. `uv run orionis inertia:stop-ssr` requests a local shutdown. A remote renderer requires its own supervisor.

For SSR, configure the renderer and allow its origin in the HTTP client.

```dotenv
INERTIA_SSR_URL="http://127.0.0.1:13714"
INERTIA_SSR_REQUIRED=False
HTTP_CLIENT_ALLOWED_ORIGINS=list:["http://127.0.0.1:13714"]
```

If your configuration files omit those fields, you can also set them at startup.

```python
origin = "http://127.0.0.1:13714"
app.withConfigHttpClient(allowed_origins=(origin,))
app.withConfigInertia(ssr_url=origin, ssr_required=False)
```

Include any other allowed outbound origins in the same configuration. Use a trusted renderer on loopback or a private IP with TLS. The plugin uses a separate renderer at `/render`. To change the default port, set `SSR_PORT` when running `npm run build:ssr` and update both origins above. Automatic Vite discovery only selects browser assets. For a custom development server providing `/__inertia_ssr`, explicitly set the same local origin for `INERTIA_DEV_ORIGIN` and `INERTIA_SSR_URL`. A failed optional render falls back to client rendering. Required SSR returns 503 on failure. Test hydration after asset changes.

With `live=True`, `live` declares listener metadata. `orionis.inertia.properties.listeners.event_payload` prepares public event data. The application still provides transport, recipient authorization and subscription cleanup. `devtools=True` requires `APP_ENV=development`, debugging and loopback access. Diagnostics keep names up to 128 characters long from the first 128 properties of a visit. Entries are worker-local and session-bound.

## Test and remove

Use `from orionis.inertia.testing import assert_page` and `page = assert_page(response, component="Reports")` on a document or JSON visit. Test redirects, missing CSRF, invalid versions and denied sessions separately. For rollback, drain writers, restore compatible session storage, remove the page registration and restore the previous assets and route cache together. See [session concurrency](../../../session/docs/en/stores-and-concurrency.md).
