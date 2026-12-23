# Vite assets in Orionis

[Español](../es/README.md) · [Agent index](../llms.txt) · [Views](../../../view/docs/en/README.md)

Orionis supplies the Jinja global and the Python services. The npm
package `@orionis-framework/vite-plugin` builds the browser files. Use its
default export for Jinja. For native Inertia pages, go to
[Native Inertia](#native-inertia).

## Load a Jinja entry

Install Vite and the plugin in the frontend project. For a Jinja application,
place `vite.config.js` alongside `reactor` and create `resources/js/app.js`.

```sh
npm install --save-dev vite @orionis-framework/vite-plugin
```

```js
import { defineConfig } from 'vite'
import orionis from '@orionis-framework/vite-plugin'

export default defineConfig({
  plugins: [
    orionis({
      input: 'resources/js/app.js',
      assets: ['resources/images/**'],
      refresh: true,
    }),
  ],
})
```

Place a public logo at `resources/images/logo.svg` and add the following
to a layout rendered by Orionis. The `assets` patterns publish matching
files, so limit them to content intended for browsers.

```jinja
<head>
  {{ vite('resources/js/app.js') }}
</head>
<body>
  <img src="{{ vite.asset('resources/images/logo.svg') }}" alt="Orionis">
  {% block content %}{% endblock %}
</body>
```

In a trusted application with `APP_ENV=development` and `APP_DEBUG=True`,
run `uv run orionis serve --hot` from the root containing `reactor` and
`package.json`. Keep `ORIONIS_VITE_DEV_ORIGIN` unset for local discovery.
Use `APP_HOST`, `APP_PORT` and `VITE_PORT` in `.env` to save the local
address, application port and Vite port. The corresponding `--host`,
`--port` and `--vite-port` options take precedence. With no Vite port set,
Orionis searches from 5173. See [serve options](../../../console/docs/en/built-in-commands.md).

Orionis checks `package.json` and, when present, `package-lock.json`
before running frontend tools. Keep each file below 32 MiB and avoid
duplicate JSON keys. The compiled Vite manifest is limited to 8 MiB.

Open the application URL in the **Orionis HTTP Server** panel. The
**Vite HMR** line shows the actual Vite URL. Editing templates in
`view.paths` leaves the HTTP worker running. With `view.auto_reload`
enabled, refresh the page to see the changes. Use `refresh: true` in the
plugin to reload the page automatically for matching templates.
Ctrl+C stops both processes.
To run the servers separately, start `npx vite` and `uv run orionis serve`
in separate terminals without `--hot`.

## Select entries and assets

| Jinja expression | Behavior |
| --- | --- |
| `{{ vite() }}` | Select the only entry. Specify paths when the build has multiple entries. |
| `{{ vite('resources/css/app.css', 'resources/js/app.js') }}` | Select both paths after declaring them in `input`. One flat list of paths also works. |
| `{{ vite([]) }}` | Emit nothing and skip the asset lookup. |
| `{{ vite.asset('resources/images/logo.svg') }}` | Resolve a source URL in development or a manifest key or unique emitted source in a build. |
| `{{ vite.react_refresh() }}` | Insert the React Refresh preamble before React scripts when using a live development server. This emits nothing for a build. |

Choose paths in trusted templates. Keep autoescaping enabled. The helper
returns safe markup for tags and a plain string for an asset URL. One tag
call deduplicates entries, styles and static imports. Declare standalone
files using `assets` if the JavaScript graph does not emit them.

For Python code, import `IVite` from `orionis.vite`. Inject `vite: IVite`
in a controller action or resolve `vite = await app.make(IVite)` within
the request. Jinja uses that same instance. Await `vite.tags(...)`,
`vite.asset(path)` and `vite.reactRefresh()`. The first lookup loads a
snapshot shared by that request. `await vite.version()` returns a SHA-256
digest of the compiled manifest or `None` for live development. Keep the
service within the request. `ViteError` reports invalid paths, missing
manifests, unknown entries and ambiguous assets.

## Configure paths and development access

Run `uv run orionis bootstrap:config vite` to create a missing
`config/vite.py`. The file extends `ViteConfig`. It takes precedence over
fields passed to `app.withConfigVite(...)` before `app.create()`.
Inspect the effective settings with `app.config("vite")`. The default
npm export invokes `python reactor vite:paths --json` with the selected
Python interpreter, so the application must be available during builds.

| Setting | Server variable | Default |
| --- | --- | --- |
| `build_directory` | `ORIONIS_VITE_BUILD_DIRECTORY` | `build` inside the public disk |
| `manifest_filename` | `ORIONIS_VITE_MANIFEST_FILENAME` | `.vite/manifest.json` inside the build |
| `hot_file` | `ORIONIS_VITE_HOT_FILE` | `storage/framework/vite.hot` inside the application |
| `dev_origin` | `ORIONIS_VITE_DEV_ORIGIN` | Unset, allowing only `localhost`, `127.0.0.1` or `[::1]` with an explicit port |

Use relative POSIX paths for the build and manifest. Keep the public disk
inside the application and the private marker outside that disk. An absolute
marker path within the application is valid. Exclude it from deployments.
The build must contain regular files with no symbolic or hard links.

With `APP_ENV=development` and `APP_DEBUG=True`, Orionis reads the plugin's
JSON marker for up to 20 seconds after each heartbeat. Plain text addresses
are ignored. Automatic discovery falls back to the build for missing or
invalid markers. With `serve --hot`, Jinja requires a fresh marker matching
the listener started by the supervisor. Other environments use the build.

For a trusted development proxy, set `server.origin` in Vite and
`ORIONIS_VITE_DEV_ORIGIN` in Orionis to the same exact origin, such as
`https://assets.dev.example.test`. Omit credentials, paths, trailing slashes,
queries and fragments. Restrict `server.cors.origin` to the application
origin. Clear the override in production and keep secrets out of `VITE_*`
variables.

## Native Inertia

Choose `@orionis-framework/vite-plugin/inertia` with the client adapter's
plugin. Match `entry` to `INERTIA_ENTRY` and use the
[Inertia root view](../../../inertia/docs/en/README.md) to insert browser
assets once. Inertia writes browser files to the configured public disk,
under `storage/app/public/build/assets/` by default. The application reads
the private manifest at `storage/inertia/client/manifest.json`. Keep that
file and the optional SSR renderer outside the public disk.
Use one integration per Vite project to avoid conflicting markers.

## Verify the integration

1. Use the built-in provider. Select `IVite` for dependency injection.
   Import `ViteConfig`, `VitePaths`, `Vite` and `ViteError` from `orionis.vite`
   when configuring or testing the concrete implementation.
2. Restart Orionis and Vite. Check `python reactor vite:paths --json`
   against the configured public disk and URL. In development, inspect
   the browser's network panel for `@vite/client` and the entry module.
3. Stop both servers, run `npx vite build`, then start `uv run orionis serve`
   and reload the page. The default Jinja output is
   `storage/app/public/build`. Serve the public disk at its configured URL.
   Verify that browser files load from the build, the logo resolves and no
   development scripts remain. Deny direct access to the manifest.
4. In the framework checkout, run
   `uv run orionis tests --start-dir=tests/vite` and
   `uv run orionis tests --start-dir=tests/foundation/config/test_vite.py`
   to exercise the native service and configuration contracts.
