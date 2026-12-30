# Contributing to the framework core

## Trace a change in this checkout

Read the checkout's `AGENTS.md` and inspect the working tree. Preserve local
edits. Use the affected implementation and its public tests on this branch.
For changes in a consuming project, follow [Application](APPLICATION.md).
Use [the source map](INDEX.md) if you need a starting module.

From the checkout root, use the locked development environment and omit
`-I` so the reader sees this branch. Choose one language per lookup.

```sh
uv run --no-sync python -B -m orionis.guidelines --operation Application.withRouting
uv run --no-sync python -B -m orionis.guidelines --find unique_id --module queues --lang en
uv run --no-sync python -B -m orionis.guidelines --find unique_id --module queues --lang es
```

Check that the header points into this checkout. Search results are bounded.
Follow the symbol through its public entry point, contract, implementation
and a test that exercises the behavior. For example, compare
`orionis/support/facades/queue.pyi`, `orionis/queues/contracts/manager.py`
and `orionis/queues/manager.py`. The synchronous `dispatch()` returns a
`PendingDispatch`. Follow its `__await__` in `orionis/queues/pending.py`
and the repeated-await cases in `tests/queues/test_pending.py`.

If a manual or stub disagrees with runtime behavior, reproduce the discrepancy
with a focused test. Identify the intended contract before changing behavior.
Report unresolved differences with paths and symbols. Keep generated API
pages, unrelated applications and credentials out of this investigation.

## Repository layout

| Location | Responsibility |
| --- | --- |
| `orionis/<component>/` | Framework implementation, public exports and the component's English and Spanish manuals under `docs/`. |
| `config/` | Editable application defaults. The build uses these files to generate configuration stubs. |
| `tests/<component>/` | Public tests and their fixtures. Shared fixtures live in `tests/fixtures/`. Keep cross-component checks at the test root. |
| `benchmarks/<suite>/` | Performance measurements. Each suite has a `run.py` entry point and a README. Keep correctness tests in `tests/benchmarks/<suite>/`. |
| `tools/pydoctor/` | API documentation builder, validator and templates. The generated site lives in the root `docs/` directory. |
| `.github/` | Workflows, the public suite runner in `scripts/` and repository assets. |

Run `uv run --no-sync python -B -m benchmarks.openapi.run` for route and schema
measurements. For HTTP comparisons, follow `benchmarks/http_compare/METHODOLOGY.md`.
Run `uv run --no-sync orionis tests --start-dir=tests/benchmarks` to check both
suites without running a load comparison.

## Public interfaces and runtime behavior

- Locate the implementation, its contract, public imports and tests before
  changing a signature. In packages with lazy exports, update `__all__`, the
  export map and the type-checking imports together. Resolving a name must
  return the original object and cache it in the package namespace. Follow
  `orionis/__init__.py`, `orionis/_exports.py` and the identity assertions in
  `tests/orm/test_package.py`.
- Preserve runtime annotations that the container resolves for injection.
  Keep these imports visible outside `TYPE_CHECKING`. When changing a facade,
  check its accessor, service binding and underlying method against the stub.
  `tests/test_backend_lazy_imports.py` checks fresh-interpreter imports and
  runtime constructor annotations. `tests/typing/fluent_api.py` records
  expected inferred types for fluent calls.
- Keep optional driver imports on their existing selection paths. For example,
  resolving the database manager and importing every driver have different
  startup costs. The manager's lazy-engine test in
  `tests/test_backend_lazy_imports.py` exercises that distinction.
- For configuration changes, trace the built-in registry in
  `orionis/foundation/core_config.py`, the matching stock template in `config/`,
  and resolution in `orionis/foundation/application.py`. Test fresh bootstrap
  and reuse of the compiled snapshot. Consumers of the application clock should
  use the existing `DateTime` facade. For changes in how SQL temporal values
  are bound, check `orionis/orm/temporal.py` and `tests/orm/test_temporal.py`.

## Naming, documentation and component tests

Use camelCase for methods and snake_case for standalone functions, including
async definitions. Keep Python protocol names and required external hooks.
`tests/test_naming_conventions.py` checks both source and type stubs. Use
NumPy-style docstrings and the repository's Ruff configuration in `ruff.toml`.
For new or revised docstrings, put the opening `"""` on its own line and
start the next line with a concise imperative summary (D401). Document
parameters, returns, yielded values and raised exceptions where applicable.
Omit the Examples section. Apply the same conventions to test helpers.
Keep any necessary lint exceptions narrow and explain the reason.

Read the tests in the component you are editing. Some enforce additional
rules. For example, ORM modules are paired with mirror test files in
`tests/orm/test_package.py`. Under `tests/http/`, use the framework TestCase,
the suite's test doubles and annotated test helpers. Its checks for these
conventions live in `tests/http/test_conventions.py`.

| When changing | Trace the change through |
| --- | --- |
| Console generators | Check the command's signature, registration in `orionis/console/core/commands.py`, stock stub under `orionis/console/templates/` and generation and discovery cases in `tests/console/commands/make/test_make_commands.py`. |
| Database or ORM behavior | The query builder, `orionis/database/compiler.py` and the target driver. Exercise bindings and dialect behavior. The compiler suite is `tests/database/test_compiler.py`. |
| Shared HTTP behavior | The ASGI and RSGI paths and their shared kernel. Check both backend paths for any affected request or response behavior. Start with `tests/http/test_kernel.py`. |

## Checks from the checkout root

Use the prepared environment for a focused test and lint check. For example,
`uv run --no-sync orionis tests --start-dir=tests/queues/test_pending.py`
runs the dispatch cases. Exercise success, invalid inputs and boundaries.
Run `uv run --no-sync ruff check` with the changed Python paths.
`uv run --no-sync orionis tests` runs the public suite.

Both test commands start a temporary application via `tests/framework_cli.py`.
Keep fixtures with their tests and writes in test-owned temporary directories.
The suite must run without the ignored local `app/`, `bootstrap/`, `database/`,
`resources/`, `routes/` and `storage/` directories. For redirected UTF-8 reports
on Windows, use `python -X utf8 -B -m orionis.console.cli tests` with the
selected interpreter.

### Reproduce public CI

`.github/workflows/test.yml` checks Linux and Windows on pull requests to
`1.x` and `master`. A push to `1.x` opens or updates the synchronization
pull request to `master`. Its pull request checks cover the pushed revision.
The separate `.github/workflows/test-macos.yml` runs on pull requests
only when the Actions variable `ORIONIS_TEST_MACOS` is `true`.
Its Apple Silicon, Intel and browser checks are optional. Both workflows
use `.github/workflows/test-platforms.yml` for the shared test steps.

Run the following in a development environment prepared for full CI checks.
`uv sync` changes the environment.

```sh
uv sync --locked --extra jwt --extra pgsql --extra oracle --extra redshift --extra debugger --group docs --group benchmark
node --test .github/scripts/*.test.cjs
uv run --no-sync ruff check orionis tests benchmarks tools .github/scripts setup.py --statistics
uv run --no-sync ruff check --select COM812 --statistics .
uv run --no-sync ruff format --check .
uv run --no-sync ruff check orionis tests benchmarks tools --select D --ignore-noqa --statistics
uv run --no-sync python -B .github/scripts/run_tests.py --list
uv run --no-sync python -B .github/scripts/run_tests.py --continue-on-error --windows-temp
```

The runner excludes private `tests/real_database/` before traversal.
`--continue-on-error` runs remaining suites and preserves the first failing
exit code. The quality job checks `tests/typing/` with Pyright and validates
workflows with actionlint.

- For the distributed job use disposable Redis instances for
  `ORIONIS_QUEUE_REDIS_HOST` and `ORIONIS_HTTP_REDIS_HOST` with matching
  `_PORT` settings. `python -B -m tests.queues.test_integration redis`
  exercises the worker CLI and retries against Redis.
- For session process tests, install the `pgsql` extra and set
  `ORIONIS_SESSION_TEST_DOCKER=1` to start isolated PostgreSQL, Redis and
  Memcached containers. Without the flag, local file and SQLite races still run.
- Follow `tests/inertia/browser/README.md` for the locked clients and Playwright.
  For the Swagger UI test, set `ORIONIS_PLAYWRIGHT_CORE` to the absolute path
  of `tests/inertia/browser/node_modules/playwright-core`.

### Check distribution resources

Run `tests/metadata/test_distribution.py` through the framework runner.
Build with `uv build --no-sources` and a temporary `--out-dir`. Compare the
guides, component `docs/llms.txt` files and EN/ES topics in both archives
against the checkout. See `pyproject.toml`, `MANIFEST.in` and `setup.py` for
package discovery, included resources and config-template generation.

Install the wheel in a disposable environment. From outside the checkout,
use its interpreter with `-I -B -m orionis.guidelines` to open the index,
a component summary and a localized topic. Verify the printed version and
the package path inside that environment. Report the checks run, failures,
skipped platforms and services. Keep pushes, workflow dispatches and
publication separate from local verification unless requested.

### Build and validate the API reference

Rebuild when the task includes the generated reference. The builder uses
the extension and templates under `tools/pydoctor/`, reads the project version
and selects a Git revision for source links. It validates a temporary build
before replacing `docs/` and preserves the existing `docs/CNAME`.

```shell
uv sync --locked --group docs
uv run --no-sync python -m tools.pydoctor.build
uv run --no-sync python -m tools.pydoctor.validate --published docs
```

The default public URL is `https://api.orionis-framework.com/`. Pass
`--site-url` to the builder to use another HTTPS origin or subdirectory in
`robots.txt` and `sitemap.xml`. Set `SOURCE_DATE_EPOCH` to a Unix timestamp
to repeat the build date. Pydoctor uses the external Python intersphinx
inventory configured in `pyproject.toml`. The validator checks pages, links, anchors,
documentation fields and required publication artifacts. Maintainers with
the local `orionis.sh` wrapper can run its `--docs` option to invoke the same
builder. `master` is the default branch. Push current releases to `1.x`.
GitHub Actions opens a pull request from `1.x` to `master` or updates the
existing one. Use a merge commit to retain their shared history.

The GitHub Pages workflow starts on `master` on Mondays at 06:00 in Bogotá
(11:00 UTC) and rebuilds the API reference from `1.x`. Manual runs on
`master` and `1.x` also build the current release line. Pushes that
change `docs/` on `1.x` use the checked-in site. In every case
`.github/workflows/pages.yml` validates the site before deploying it.

The [HTTP reference](../http/docs/en/openapi.md) is optional. Check
`docs=None`, the configured Swagger UI path and `/openapi.json` together.
Test visibility, middleware, maintenance, application overrides and warm
route caches. Run `uv run --no-sync orionis tests --start-dir=tests/http/openapi`.
Use disposable data to check rendered operations and requests in a browser.
The contract tests use pinned OpenAPI schemas from the development fixtures.

### Keep the bundled manuals in sync

Write relative Markdown links to files in this checkout. Keep links within
the package relative so they work offline. During packaging, `setup.py` turns
links to repository files such as tests and configuration into GitHub links
for the distribution tag. Leave release numbers out of source links.
Show application-specific paths as inline code.

When a public API, command or convention changes, update the affected
component's English and Spanish topics and any affected instructions in its
`llms.txt`. Use these guides for reading order and cross-component decisions.
Keep technical reference material in the component manuals. Update
[the index](INDEX.md) when adding or moving a guide or component. Run the
focused checks from the checkout root using the project interpreter.

```shell
uv run --no-sync python -B -m unittest discover -s tests/docs -p test_agent_guidelines.py
uv run --no-sync orionis tests --start-dir=tests/docs/test_component_links.py
uv run --no-sync orionis tests --start-dir=tests/metadata/test_distribution.py
```
