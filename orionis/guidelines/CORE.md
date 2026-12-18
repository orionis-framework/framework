# Contributing to the framework core

Start with [the index](INDEX.md) for the task's component references. Read the
component's `docs/llms.txt` and the applicable manual topics, then verify them
against the contract, implementation and public tests in this checkout.
Use [Application](APPLICATION.md) as well when the change affects application
code or generated files.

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
2. Install the public CI dependencies with `uv sync --locked --extra jwt` to
   run the JWT integration tests. Run `uv run --no-sync ruff check ./orionis/ --statistics`
   for the framework and `uv run --no-sync ruff check tests --select D --ignore-noqa --statistics`
   for the public test docstrings. Run the suites with
   `uv run --no-sync python -B .github/scripts/run_tests.py --continue-on-error --windows-temp`.
   The workflow runs on Linux and Windows. Its discovery intentionally prunes
   `tests/real_database/`, which is private, local and excluded from Git.
   Report actual platform and suite results. Real-backend coverage requires an
   identified test connection and verified fixtures. See
   `.github/workflows/test.yml` and `.github/scripts/run_tests.py`.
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

The [HTTP reference](../http/docs/en/openapi.md) is optional. Verify that
omitting `docs` or setting `docs=None` registers no documentation route.
For `docs="/docs"` or a custom path, check audience selection in both
formats, maintenance, application overrides, and cold and warm route caches.
Keep private CLI reports separate from HTTP responses. Changes to route metadata or HTTP behavior should run
`uv run orionis tests --start-dir=tests/http/openapi` and
`uv run orionis tests --start-dir=tests/console/commands/openapi`.
Review `tests/http/openapi/preview.json` alongside intentional changes
to the fixture. The independent validator uses pinned local schemas
and the development dependency group.

When a public API, command or convention changes, update the affected
component's English and Spanish topics and any affected instructions in its
`llms.txt`. Use these guides for reading order and cross-component decisions.
Keep technical reference material in the component manuals. Update
[the index](INDEX.md) when adding or moving a guide or component. Run the
focused checks from the checkout root using the project interpreter.

```shell
python -B -m unittest discover -s tests/docs -p test_agent_guidelines.py
```
