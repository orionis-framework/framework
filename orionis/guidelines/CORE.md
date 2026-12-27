# Contributing to the framework core

Start in the affected implementation and its public tests. If the location
is unclear, use [the source map](INDEX.md) or the reader's `--find` option.
Verify a signature in the contract and implementation. Use the relevant
section below for conventions and checks. See [Application](APPLICATION.md)
for consumer patterns when a change affects generated code or application APIs.

## Public interfaces and runtime behavior

- Locate the implementation, its contract, public imports and tests before
  changing a signature. In packages with lazy exports, update `__all__`, the
  export map and the type-checking imports together. Resolving a name must
  return the original object and cache it in the package namespace. Follow
  `orionis/__init__.py`, `orionis/_exports.py` and the identity assertions in
  `tests/orm/test_package.py`.
- Preserve runtime annotations that the container resolves for injection.
  Check the corresponding facade stub when changing a facade's public methods.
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
Document test modules, classes, methods and helpers with a concise imperative
summary. Describe parameters, returns, yielded values and raised exceptions
where applicable. Omit the Examples section in tests.

Read the tests in the component you are editing. Some enforce additional
rules. For example, ORM modules are paired with mirror test files in
`tests/orm/test_package.py`. Under `tests/http/`, use the framework TestCase,
the suite's test doubles and annotated test helpers. Its checks for these
conventions live in `tests/http/test_conventions.py`.

| When changing | Trace the change through |
| --- | --- |
| Generated files | The command and its stock stub under `orionis/console/templates/`, then the generation and discovery cases in `tests/console/commands/make/test_make_commands.py`. |
| Database or ORM behavior | The query builder, `orionis/database/compiler.py` and the target driver. Exercise bindings and dialect behavior. The compiler suite is `tests/database/test_compiler.py`. |
| Shared HTTP behavior | The ASGI and RSGI paths and their shared kernel. Check both backend paths for any affected request or response behavior. Start with `tests/http/test_kernel.py`. |

## Checks from the checkout root

1. Use the locked core development environment. Run the relevant module first.
   For example, `uv run orionis tests --start-dir=tests/orm` selects ORM
   tests. Run `uv run orionis tests` for the entire public suite. Both start
   a temporary application. To redirect a UTF-8 report on Windows with a
   selected interpreter, use `python -X utf8 -B -m orionis.console.cli tests`.
   Keep fixtures with their tests and place writable files in a test-owned
   temporary directory. The root `app/`, `bootstrap/`, `database/`,
   `resources/`, `routes/` and `storage/` directories belong to the local
   application and are ignored by Git. The public suite must pass with all six
   absent.
2. Use `.github/workflows/test.yml` to reproduce public CI on Linux, Windows
   and macOS. Pushes and weekly runs target `1.x`. For a release candidate,
   manually dispatch `test.yml` on a `ci/` branch. Both the public suites and
   the minimal installation run on Apple Silicon and Intel Macs in addition
   to Linux and Windows. To run the complete Python inventory locally,
   install the locked test dependencies and start the shared runner.

   ```sh
   uv sync --locked --extra jwt --extra oracle --extra redshift --group docs --group benchmark
   uv run --no-sync ruff check orionis tests benchmarks .github/scripts --statistics
   uv run --no-sync ruff check --select COM812 --statistics .
   uv run --no-sync ruff format --check .
   uv run --no-sync ruff check orionis tests benchmarks --select D --ignore-noqa --statistics
   uv run --no-sync python -B .github/scripts/run_tests.py --list
   uv run --no-sync python -B .github/scripts/run_tests.py --continue-on-error --windows-temp
   ```

   The runner discovers each public module and each root test file. It
   excludes the private `tests/real_database/` tree before traversal.
   `--continue-on-error` runs the remaining suites and preserves the first
   failing exit code. GitHub shows each suite in the job summary.
   The quality job checks the type assertions in `tests/typing/` with Pyright
   and validates all workflow files with actionlint.

   Use disposable Redis instances for `ORIONIS_QUEUE_REDIS_HOST` and
   `ORIONIS_HTTP_REDIS_HOST`, with their matching `_PORT` settings. The
   distributed job also runs `python -B -m tests.queues.test_integration redis`
   against its temporary Redis service to verify the worker CLI and retries.
   For the session process tests, install the `pgsql` extra and set
   `ORIONIS_SESSION_TEST_DOCKER=1` to start isolated PostgreSQL, Redis and
   Memcached containers. Without that flag, local file and SQLite races
   still run. The browser jobs use the locked clients and Playwright under
   `tests/inertia/browser/`. Set `ORIONIS_PLAYWRIGHT_CORE` to the absolute
   path of its `node_modules/playwright-core` directory for the Swagger UI
   test. See `tests/inertia/browser/README.md` for browser setup.
3. For distribution resource changes, run `uv build` and check both the source
   distribution and the wheel for the guides, component `docs/llms.txt` files
   and all Markdown topics in both languages under each module's `docs/`
   directory. Compare their paths and contents with the checkout.
   `pyproject.toml`, `MANIFEST.in` and `setup.py` define package discovery,
   resource inclusion and config-template generation. Install the wheel into
   a disposable environment and use the reader from outside the checkout to
   open the index, a component summary and a localized topic. Check the
   printed version and confirm that the origin belongs to the wheel installed
   in that environment.

### Build and validate the API reference

Run these commands from the checkout root. The builder uses the Pydoctor
extension and templates under `tools/pydoctor/`, reads the project version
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
builder. The GitHub Pages workflow validates the checked-in site before
deploying it from the `1.x` branch. See `.github/workflows/pages.yml`.

The [HTTP reference](../http/docs/en/openapi.md) is optional. Check
`docs=None`, the configured Swagger UI path and `/openapi.json` together.
Test visibility, middleware, maintenance, application overrides and warm
route caches. Run `uv run orionis tests --start-dir=tests/http/openapi`.
Check rendered operations and requests in a browser. The contract tests
use pinned OpenAPI schemas from the development test fixtures.

When a public API, command or convention changes, update the affected
component's English and Spanish topics and any affected instructions in its
`llms.txt`. Use these guides for reading order and cross-component decisions.
Keep technical reference material in the component manuals. Update
[the index](INDEX.md) when adding or moving a guide or component. Run the
focused checks from the checkout root using the project interpreter.

```shell
python -B -m unittest discover -s tests/docs -p test_agent_guidelines.py
```
