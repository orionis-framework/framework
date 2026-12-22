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
from orionis.inertia import Inertia, defer
from orionis.schemas import Schema
from orionis.support.facades import Route


class Report(Schema):
    name: str


async def index(inertia: Inertia) -> Response:
    return await inertia.render("Reports", {
        "title": "Reports",
        "totals": defer(lambda: {"count": 3}, group="stats"),
    })


async def submit(payload: Report, inertia: Inertia) -> Response:
    return inertia.flash("notice", "Received").redirect("/reports")


Route.get("/reports", index)
Route.post("/reports", submit).pageForm(back="/reports", precognition=True)
```

Use a v3 client adapter for Vue, React or Svelte. Resolve `Reports` and `Error` to real components. Vite must build a manifest at `public/build/.vite/manifest.json` containing the client entry. Serve the built files under `/build`. The default root is `app`. In local debug only, `dev_origin` can point to a loopback Vite server. Use the normal `orionis serve` command. A client-rendered deployment needs the built files and no running Node process.

## Request lifecycle

A plain GET returns a document with a JSON data script and a mount. An Inertia GET with the current `X-Inertia-Version` returns the Page as JSON. The manifest and entry determine the version unless explicitly overridden. An authorized GET with a stale version gets 409 and `X-Inertia-Location`. Keep old builds during rollouts. Responses use `Vary: X-Inertia` and private, non-storable cache control.

These routes use browser sessions and CSRF. Apply the normal session authentication middleware and resource policies before loading private data. Keep runtime annotations importable for injection. Use the XSRF cookie and `X-XSRF-TOKEN` on unsafe requests. Prefer a shared store across workers. Mixed applications protect ordinary web writes too. On session conflict, reload before retrying a mutation. Never retry a non-idempotent operation automatically.

## Forms and redirects

The example validates the body with `Report`. Precognition probes require the same protection and return 204 or 422 without calling the action. A normal validation failure redirects to the configured local GET and sets `props.errors`. For application errors, return `inertia.withErrors({"name": "Required"}, bag="report").redirect("/reports")`. Default messages take precedence and respect `X-Inertia-Error-Bag`. Never flash raw request data or credentials.

`flash` delivers public messages once under `page.flash`. A redirect carrying messages or errors adds a short-lived `_orionis_visit` query key bound to the session, identity and destination. Redact this key in proxies and access logs. It is removed from the page URL. The default lifetime is 120 seconds, the transfer limit is 16 KiB and expired or repeated deliveries can return 410. `redirect` and `back(fallback="/reports")` target local paths. `fragment` retains a hash. `location` requests a full load and permits only explicitly configured external HTTPS origins.

## Properties and history

Project data to JSON primitives, lists and dictionaries. Resolve permissions before constructing props. `share` lasts one request. The optional `shared` class path identifies a provider with `props(request)`. Avoid duplicate keys and reserve `errors`. Pass zero-argument producers for expensive data. `always` includes a value in partial requests, `optional` requires selection and `defer` groups later requests. `once` accepts a stable key and expiry in Unix milliseconds. `merge`, `deepMerge` and `scroll` add client merge and pagination metadata. Client selection and reset headers confer no authority.

`max_page_bytes` defaults to 1 MiB. Project large identifiers to text or enable `preserve_big_integers` with a compatible client. Set `encrypt_history=True` in configuration when needed and pass `clear_history=True` to `render` at account boundaries. Treat browser history as client-visible data.

## Optional services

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

Include any other allowed outbound origins in the same configuration. Use a trusted renderer on loopback or a private IP with TLS. The client posts an authorized Page to `/render`, or `/__inertia_ssr` on the shared development origin. A failed optional render falls back to client rendering. Required SSR returns 503 on failure. Test hydration after asset changes.

With `live=True`, `live` declares listener metadata. `orionis.inertia.listeners.event_payload` prepares public event data. The application still provides transport, recipient authorization and subscription cleanup. `devtools=True` requires local debug outside production and loopback access. Entries are worker-local and session-bound.

## Test and remove

Use `from orionis.inertia.testing import assert_page` and `page = assert_page(response, component="Reports")` on a document or JSON visit. `assertPage` is an alias. Test redirects, missing CSRF, invalid versions and denied sessions separately. For rollback, drain writers, restore compatible session storage, remove the page registration and restore the previous assets and route cache together. See [session concurrency](../../../session/docs/en/stores-and-concurrency.md).
