<p align="center">
  <a href="https://orionis-framework.com/">
    <img src="https://raw.githubusercontent.com/orionis-framework/.github/main/profile/assets/orionis.jpg" width="100%" alt="Orionis Framework — Cosmo reaches for a shooting star" />
  </a>
</p>

<p align="center">
  <strong>Write Python. Build the whole application.</strong><br />
  Orionis is an async Python framework for APIs, full-stack web apps and real-time services.
</p>

<p align="center">
  <a href="#installation"><strong>Get started</strong></a> &nbsp;&nbsp;
  <a href="https://docs.orionis-framework.com/en/getting-started/"><strong>Documentation</strong></a> &nbsp;&nbsp;
  <a href="https://docs.orionis-framework.com/es/getting-started/"><strong>En español</strong></a> &nbsp;&nbsp;
  <a href="https://api.orionis-framework.com/"><strong>API reference</strong></a> &nbsp;&nbsp;
  <a href="#http-benchmarks"><strong>Benchmarks</strong></a> &nbsp;&nbsp;
  <a href="https://orionis-framework.com/"><strong>Website</strong></a>
</p>

<p align="center">
  <a href="https://pypi.org/project/orionis/"><img src="https://img.shields.io/pypi/v/orionis?label=PyPI&amp;style=flat-square&amp;labelColor=152746&amp;color=007b91" alt="Latest Orionis release on PyPI" /></a>
  <a href="https://www.python.org/downloads/"><img src="https://img.shields.io/badge/Python-3.14%2B-26659a?style=flat-square&amp;labelColor=152746&amp;logo=python&amp;logoColor=white" alt="Python 3.14 or later" /></a>
  <a href="https://github.com/orionis-framework/framework/actions/workflows/test.yml"><img src="https://img.shields.io/github/actions/workflow/status/orionis-framework/framework/test.yml?branch=1.x&amp;label=Tests&amp;style=flat-square&amp;labelColor=152746" alt="Test suite on the 1.x branch" /></a>
  <a href="https://github.com/orionis-framework/framework/blob/1.x/LICENCE"><img src="https://img.shields.io/badge/License-MIT-ffce54?style=flat-square&amp;labelColor=152746" alt="MIT license" /></a>
</p>

## Installation

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and [Git](https://git-scm.com/install/), then create a Python 3.14 project from the [Slim API template](https://github.com/orionis-framework/skeleton/tree/slim_api_1.x). The installer sets up the environment and dependencies for you.

```bash
uvx --python 3.14 --from orionis-installer orionis new my-api --stack slim_api --no-interaction
cd my-api
uv run orionis serve
```

Open `http://127.0.0.1:8000/api/example` and check that the JSON response reports a `healthy` status.

For a web app, worker, real-time service or MCP server, run `uvx --python 3.14 --from orionis-installer orionis new` from the parent directory to open the template picker.

[Installation guide](https://docs.orionis-framework.com/en/getting-started/installation/) · [Guía de instalación](https://docs.orionis-framework.com/es/getting-started/installation/)

## Your first route

Append this handler to `routes/api.py`. The template already imports `Route`.

```python
async def show_star(star_id: int) -> dict[str, int]:
    return {"id": star_id}


Route.get("/api/stars/{star_id:int}", show_star)
```

Visit `/api/stars/42` to get `{"id":42}`. The `:int` constraint converts the path segment to a Python integer. A request to `/api/stars/abc` returns `404` before the handler runs.

Open `/docs` to try the route in Swagger UI. In `/openapi.json`, Orionis now lists `star_id` as a required integer.

[OpenAPI guide](https://docs.orionis-framework.com/en/openapi/) · [OpenAPI en español](https://docs.orionis-framework.com/es/openapi/)

## Vue, React and Svelte with Inertia

Use the same path parameter to display a page. Orionis sends HTML on the first visit and JSON on subsequent Inertia visits. Python handles routing, sessions and authorization.

First [configure an Inertia client](https://docs.orionis-framework.com/en/inertia/) and create a `Star` page component. In `bootstrap/app.py`, add `inertia="routes/pages.py"` to the existing `app.withRouting(...)` call. Put this handler in `routes/pages.py`.

```python
from orionis.http import Response
from orionis.inertia import IInertia
from orionis.support.facades import Route


async def star_page(star_id: int, inertia: IInertia) -> Response:
    return await inertia.render("Star", {"id": star_id})


Route.get("/stars/{star_id:int}", star_page)
```

At `/stars/42`, Orionis injects `IInertia` for the current request. The page receives `id` as the number `42`, whether the component is `Star.vue`, `Star.tsx` or `Star.svelte`.

[Client setup and SSR](https://docs.orionis-framework.com/en/inertia/rendering/) · [Forms and validation](https://docs.orionis-framework.com/en/inertia/forms/) · [Inertia en español](https://docs.orionis-framework.com/es/inertia/)

## Commands with Reactor

In a second terminal, open Reactor from `my-api` to search built-in and project commands.

```bash
uv run orionis reactor
```

Type `make:`, select `make:http-controller` and press `Enter`. Set the name to `Star` and use `Tab` and `Space` to enable `--api`. Press `Enter` to generate the controller or `Esc` to leave the preview without creating a file.

<p align="center">
  <picture>
    <source media="(max-width: 767px)" srcset="https://raw.githubusercontent.com/orionis-framework/framework/1.x/.github/assets/reactor-compact.png" />
    <img src="https://raw.githubusercontent.com/orionis-framework/framework/1.x/.github/assets/reactor.png" width="100%" alt="Reactor showing the command catalog and a preview of make:http-controller Star --api" />
  </picture>
</p>

Press `F1` for help. Start Reactor with `--lang es` for Spanish or `--plain` for numbered prompts.

You can also run commands directly. Use `uv run orionis list` to see the catalog and `uv run orionis tests` to run your application tests.

[Reactor guide](https://docs.orionis-framework.com/en/console/reactor/) · [Guía de Reactor](https://docs.orionis-framework.com/es/console/reactor/) · [Command reference](https://docs.orionis-framework.com/en/console/built-in-commands/)

## Learning Orionis

| Build with Orionis | Guides |
| :--- | :--- |
| **HTTP** · Group routes and apply middleware to ASGI and RSGI requests. | [English](https://docs.orionis-framework.com/en/http/routing/ "Routing") · [Español](https://docs.orionis-framework.com/es/http/routing/ "Rutas") |
| **Service container** · Inject a request-scoped service into a controller. | [English](https://docs.orionis-framework.com/en/application/container/ "Service container") · [Español](https://docs.orionis-framework.com/es/application/container/ "Contenedor de servicios") |
| **Validation** · Check request data against typed schemas. | [English](https://docs.orionis-framework.com/en/validation/ "Validation") · [Español](https://docs.orionis-framework.com/es/validation/ "Validación") |
| **Async ORM** · Filter queries, load related models and save changes. | [English](https://docs.orionis-framework.com/en/orm/ "Async ORM") · [Español](https://docs.orionis-framework.com/es/orm/ "ORM asíncrono") |
| **Authentication** · Protect routes with sessions or API tokens. | [English](https://docs.orionis-framework.com/en/authentication/ "Authentication") · [Español](https://docs.orionis-framework.com/es/authentication/ "Autenticación") |
| **Queues** · Dispatch background jobs to workers and retry failures. | [English](https://docs.orionis-framework.com/en/queues/jobs-and-dispatch/ "Queues") · [Español](https://docs.orionis-framework.com/es/queues/jobs-and-dispatch/ "Colas") |
| **Realtime** · Push updates through WebSockets or server-sent events. | [English](https://docs.orionis-framework.com/en/realtime/ "Realtime") · [Español](https://docs.orionis-framework.com/es/realtime/ "Tiempo real") |
| **MCP** · Expose tools, resources and prompts over HTTP or stdio. | [English](https://docs.orionis-framework.com/en/mcp/ "Model Context Protocol") · [Español](https://docs.orionis-framework.com/es/mcp/ "Model Context Protocol") |
| **Testing** · Write async tests that use the application's own services. | [English](https://docs.orionis-framework.com/en/testing/ "Testing") · [Español](https://docs.orionis-framework.com/es/testing/ "Pruebas") |

Explore [Jinja views](https://docs.orionis-framework.com/en/views/), [migrations](https://docs.orionis-framework.com/en/database/migrations/), [task scheduling](https://docs.orionis-framework.com/en/console/task-scheduling/), [storage](https://docs.orionis-framework.com/en/storage/), [caching](https://docs.orionis-framework.com/en/cache/) and [mail](https://docs.orionis-framework.com/en/mail/) in the documentation.

### Search the installed documentation

Orionis ships with a bilingual manual and a [source map](https://github.com/orionis-framework/framework/blob/1.x/orionis/guidelines/INDEX.md) for developers and coding assistants. Search your installed version for `unique_id` without booting the app.

```bash
uv run --no-sync python -I -B -m orionis.guidelines --find unique_id --module queues
```

Add `--lang es` to search in Spanish or omit `--module queues` to search across modules. To open a match, replace the search arguments with its document path and `--lines FIRST:LAST`. In a framework checkout, omit `-I` to read the current branch.

## HTTP Benchmarks

The [HTTP comparison suite](https://github.com/orionis-framework/framework/blob/1.x/benchmarks/http_compare/README.md) sends `GET /` over 100 connections to each server on the same Ubuntu runner. Each handler returns an 11-byte `Hello World` response.

Orionis runs on Granian with RSGI or ASGI and receives a two-second warm-up. FastAPI, Litestar and Starlette run on Uvicorn without a warm-up.

The charts show the median number of HTTP 200 responses per second across three 10-second runs. Select a chart to enlarge it.

<table>
  <tr>
    <td width="50%" align="center">
      <strong>1 Worker</strong><br />
      <a href="https://raw.githubusercontent.com/orionis-framework/framework/benchmark-results/http-compare/throughput-1-workers.svg">
        <img src="https://raw.githubusercontent.com/orionis-framework/framework/benchmark-results/http-compare/throughput-1-workers.svg" alt="Median HTTP 200 responses per second with 1 worker" width="100%" />
      </a>
    </td>
    <td width="50%" align="center">
      <strong>2 Workers</strong><br />
      <a href="https://raw.githubusercontent.com/orionis-framework/framework/benchmark-results/http-compare/throughput-2-workers.svg">
        <img src="https://raw.githubusercontent.com/orionis-framework/framework/benchmark-results/http-compare/throughput-2-workers.svg" alt="Median HTTP 200 responses per second with 2 workers" width="100%" />
      </a>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <strong>3 Workers</strong><br />
      <a href="https://raw.githubusercontent.com/orionis-framework/framework/benchmark-results/http-compare/throughput-3-workers.svg">
        <img src="https://raw.githubusercontent.com/orionis-framework/framework/benchmark-results/http-compare/throughput-3-workers.svg" alt="Median HTTP 200 responses per second with 3 workers" width="100%" />
      </a>
    </td>
    <td width="50%" align="center">
      <strong>4 Workers</strong><br />
      <a href="https://raw.githubusercontent.com/orionis-framework/framework/benchmark-results/http-compare/throughput-4-workers.svg">
        <img src="https://raw.githubusercontent.com/orionis-framework/framework/benchmark-results/http-compare/throughput-4-workers.svg" alt="Median HTTP 200 responses per second with 4 workers" width="100%" />
      </a>
    </td>
  </tr>
</table>

Successful runs on `1.x` refresh these charts. This benchmark measures routing and response handling on GitHub-hosted hardware. Measure your own workload to account for database queries, authentication and other application costs.

[Throughput and latency](https://github.com/orionis-framework/framework/blob/benchmark-results/http-compare/summary.md) · [Environment](https://github.com/orionis-framework/framework/blob/benchmark-results/http-compare/environment.json) · [Workflow runs](https://github.com/orionis-framework/framework/actions/workflows/compare-http.yml)

## Repositories

- **Core and starters** · [Framework](https://github.com/orionis-framework/framework) · [Installer](https://github.com/orionis-framework/installer) · [Application templates](https://github.com/orionis-framework/skeleton)
- **Client tools** · [Vite plugin](https://github.com/orionis-framework/plugin-vite) · [Realtime client](https://github.com/orionis-framework/realtime-client) · [MCP Inspector](https://github.com/orionis-framework/mcp-inspector)
- **Documentation and web** · [Guides](https://github.com/orionis-framework/docs) · [Website](https://github.com/orionis-framework/web)

## Contributing

From the framework checkout, run a focused suite in a temporary application.

```bash
uv sync --locked --extra jwt --extra oracle --extra redshift --group docs --group benchmark
uv run --no-sync orionis tests --start-dir=tests/orm
```

Run `uv run --no-sync orionis tests` for the full public Python suite. See the [core checks](https://github.com/orionis-framework/framework/blob/1.x/orionis/guidelines/CORE.md#checks-from-the-checkout-root) and [browser tests](https://github.com/orionis-framework/framework/blob/1.x/tests/inertia/browser/README.md) for the CI setup.

<a href="https://orionis-framework.com/en/cosmo/"><img align="right" width="78" src="https://raw.githubusercontent.com/orionis-framework/.github/main/profile/assets/cosmo-wave.webp" alt="Meet Cosmo, the Orionis mascot" /></a>

Share an idea in [Discussions](https://github.com/orgs/orionis-framework/discussions) or [report a bug](https://github.com/orionis-framework/framework/issues) with a minimal reproduction and your Python and Orionis versions.

**Security** · Report vulnerabilities [privately by email](mailto:raulmauriciounate@gmail.com).

[Contribution guide](https://docs.orionis-framework.com/en/contribute/guide/) · [Guía de contribución](https://docs.orionis-framework.com/es/contribute/guide/) · [Sponsor Orionis](https://github.com/sponsors/rmunate)

---

<p align="center">
  Created and maintained by <a href="https://github.com/rmunate">Raúl Mauricio Uñate Castro</a><br />
  Released under the <a href="https://github.com/orionis-framework/framework/blob/1.x/LICENCE">MIT license</a>.
</p>
