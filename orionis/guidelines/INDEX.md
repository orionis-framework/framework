# Orionis source map

Start with a literal API, setting or phrase. Use one language per lookup.
In a consuming app run the following from its root. In the framework checkout
omit `-I` to use the current branch. Use the selected interpreter directly
if the project does not use uv.

```sh
uv run --no-sync python -I -B -m orionis.guidelines --find unique_id --module queues --lang es
```

The header identifies the release and root. Hits give package-relative files
and one-based lines. Drop `--module queues` to search all manuals. With a module,
also check the listed case-sensitive Python matches. For flags use `--find=--hot`.
The default language is English. Use a short term if a phrase misses.

If needed, select a range around a match (up to 80 lines, inclusive).

```sh
uv run --no-sync python -I -B -m orionis.guidelines queues/docs/es/jobs-and-dispatch.md --lines 175:204
```

## Find a starting file

Each module links to its summary. Source and topic paths below are relative to
that module. Read `docs/en/TOPIC.md` or `docs/es/TOPIC.md` as needed. Public
exports live in `__init__.py`, facade signatures in `support/facades/*.pyi`.
For example, `Route.get` maps to `support/facades/router.pyi`.

| Task | Module | Source | Topic |
| --- | --- | --- | --- |
| Bootstrap, paths, config | [foundation](../foundation/docs/llms.txt) | `application.py` | `configuration` |
| Environment values | [environment](../environment/docs/llms.txt) | `functions.py` | `typed-configuration` |
| Framework version | [metadata](../metadata/docs/llms.txt) | `framework.py` | `runtime-and-release` |
| Dependency injection | [container](../container/docs/llms.txt) | `container.py` | `bindings-and-invocation` |
| Reflection | [introspection](../introspection/docs/llms.txt) | `reflection.py` | `dependencies-and-discovery` |
| Facades and utilities | [support](../support/docs/llms.txt) | `facades/` | `facades-and-runtime-utilities` |
| Routes, requests, WebSockets | [http](../http/docs/llms.txt) | `routes/router.py` | `routing` |
| Swagger UI, /openapi.json | [http](../http/docs/llms.txt) | `openapi/` | `openapi` |
| Outbound HTTP | [http](../http/docs/llms.txt) | `client/` | `http-client` |
| Schemas, validation | [schemas](../schemas/docs/llms.txt) | `validator.py` | `validation-and-errors` |
| Inertia pages, forms, SSR | [inertia](../inertia/docs/llms.txt) | `inertia.py` | `README` |
| Vite, HMR, manifests | [vite](../vite/docs/llms.txt) | `vite.py` | `README` |
| Jinja templates | [view](../view/docs/llms.txt) | `engine.py` | `rendering-templates` |
| Auth, guards, tokens | [auth](../auth/docs/llms.txt) | `manager.py` | `authorization` |
| Sessions, flash data | [session](../session/docs/llms.txt) | `manager.py` | `state-and-flash` |
| Passwords | [hashing](../hashing/docs/llms.txt) | `hash_manager.py` | `password-storage` |
| Reversible secrets | [encrypter](../encrypter/docs/llms.txt) | `encrypter.py` | `encrypting-values` |
| Models and queries | [orm](../orm/docs/llms.txt) | `query_builder.py` | `querying` |
| Drivers and migrations | [database](../database/docs/llms.txt) | `connection_manager.py` | `migrations-and-seeders` |
| Caching and locks | [cache](../cache/docs/llms.txt) | `cache_manager.py` | `stores-and-locks` |
| Storage, uploads | [storage](../storage/docs/llms.txt) | `manager.py` | `streaming-and-uploads` |
| Jobs, dispatch, workers | [queues](../queues/docs/llms.txt) | `manager.py` | `jobs-and-dispatch` |
| After-response tasks | [background](../background/docs/llms.txt) | `tasks.py` | `response-tasks` |
| Event loops | [aio](../aio/docs/llms.txt) | `loop.py` | `async-execution` |
| Commands, generators | [console](../console/docs/llms.txt) | `cli.py` | `built-in-commands` |
| Hubs and streams | [realtime](../realtime/docs/llms.txt) | `hub.py` | `hubs-and-methods` |
| MCP servers and tools | [mcp](../mcp/docs/llms.txt) | `dispatcher.py` | `servers-and-tools` |
| Mail | [mail](../mail/docs/llms.txt) | `manager.py` | `sending-and-results` |
| Translation | [localization](../localization/docs/llms.txt) | `translator.py` | `translating-content` |
| Logs | [logging](../logging/docs/llms.txt) | `logger.py` | `writing-logs` |
| Exception policy | [failure](../failure/docs/llms.txt) | `runtime.py` | `handling-exceptions` |
| Test discovery | [test](../test/docs/llms.txt) | `core/engine.py` | `writing-and-running-tests` |

## Check context only where needed

- [Application](APPLICATION.md) covers consumer conventions. Confirm registrations
  in the project's `bootstrap/app.py` and compare the installed release with
  the relevant dependency entry. Never silently switch to a global interpreter.
- [Core](CORE.md) covers contributions, tests and distribution checks.
  Inspect the corresponding `tests/<module>/` in the checkout.
- If the installed reader predates search, pass the document path alone.
  If a document or the reader is missing, use sources for that exact release
  and report anything unverified. Keep `CLAUDE.md` pointing to `@AGENTS.md`.
