# Orionis source map

- **Building an app** — Start with [Application](APPLICATION.md), the project's
  `bootstrap/app.py` and a relevant test. Use the installed package.
- **Changing Orionis** — Use [Core](CORE.md) and the checkout's public tests.
  **Omit `-I`** in the commands below to read the current branch.
- **Configuring an assistant** — See [Agent setup](AGENT_SETUP.md) for Codex,
  Claude Code, GitHub Copilot and clients without shell access.

## Verify before generating code

Run a focused lookup from the project root. If the project uses another
environment manager, replace `uv run --no-sync python` with its interpreter.

Use `--operation Class.method` for an exact facade declaration. Add `--lang es`
for Spanish. The header identifies the interpreter's package. The card names
the import, source revision, overloads and manual. Some cards include scope,
usage and tests. Paths starting with `tests/` refer to the matching source
checkout. Other paths start at the package. A declaration alone cannot prove
how a dynamically bound service behaves. When sources disagree, describe
the mismatch and check the implementation before proposing a call.

```sh
uv run --no-sync python -I -B -m orionis.guidelines --operation Queue.dispatch
uv run --no-sync python -I -B -m orionis.guidelines --operation Application.withRouting --lang es
uv run --no-sync python -I -B -m orionis.guidelines --find Route.get --module support
uv run --no-sync python -I -B -m orionis.guidelines --find unique_id --module queues --lang es
uv run --no-sync python -I -B -m orionis.guidelines queues/docs/es/jobs-and-dispatch.md --lines 175:204
```

`Application.withRouting` shows the bootstrap instance and the facade separately.
Qualify the import to choose one. `Schema.validate` identifies the validator,
distinct from the schema base and the database facade. A missing declaration
leaves dynamic behavior open. Fall back to `--find` and inspect a caller.
If the packaged index is stale the reader reports it and parses the source.

1. Check the release and path in the header against the intended project.
   Read `MODULE/docs/llms.txt` for vocabulary and links. Search manuals with
   `--find TERM` (English by default, `--lang es` for Spanish). Use
   `--find=--hot` for a flag. Omit `--module` to discover relevant components.
   Historical plans and audits remain readable by path outside search results.
2. Follow a package-relative result with `--lines FIRST:LAST`. Numbers start
   at one and both ends count toward the 80-line limit. Read the surrounding
   prerequisites and failure behavior before reusing an example.
3. With `--module`, check case-sensitive Python locations too. For `Class.method`
   look for a signature beside the source path. The reader shows up to three
   direct declarations from Python files and typing stubs. A trailing `…`
   marks a shortened signature. Confirm the public import,
   parameters, whether the result needs awaiting and the active scope against
   the implementation and a test or caller. Search hits may be mere mentions.
4. If a name is missing, shorten the query, check spelling, exports, base
   classes and the bound service. Use sources for the exact release if the
   reader or document is missing. Report conflicting or unsupported behavior.
   Never fill gaps with conventions from another framework.

## Find a starting file

Each module links to its summary. Source and topic paths below are relative to
that module. Read `docs/en/TOPIC.md` or `docs/es/TOPIC.md` as needed. Public
exports live in `__init__.py`, facade signatures in `support/facades/*.pyi`.
For example, `Route.get` maps to `support/facades/router.pyi`.

| Task | Module | Source | Topic |
| --- | --- | --- | --- |
| Bootstrap, paths, config | [foundation](../foundation/docs/llms.txt) | `application.py` | `configuration` |
| Environment values | [environment](../environment/docs/llms.txt) | `facade.py` | `typed-configuration` |
| Framework version | [metadata](../metadata/docs/llms.txt) | `framework.py` | `runtime-and-release` |
| Dependency injection | [container](../container/docs/llms.txt) | `container.py` | `bindings-and-invocation` |
| Reflection | [introspection](../introspection/docs/llms.txt) | `reflection.py` | `dependencies-and-discovery` |
| Facades and utilities | [support](../support/docs/llms.txt) | `facades/` | `facades-and-runtime-utilities` |
| Routes and groups | [http](../http/docs/llms.txt) | `routes/router.py` | `routing` |
| Request injection, payloads | [http](../http/docs/llms.txt) | `request.py` | `requests-and-validation` |
| WebSockets | [http](../http/docs/llms.txt) | `websocket.py` | `websockets` |
| Swagger UI, /openapi.json | [http](../http/docs/llms.txt) | `openapi/` | `openapi` |
| Outbound HTTP | [http](../http/docs/llms.txt) | `client/` | `http-client` |
| Schemas, validation | [schemas](../schemas/docs/llms.txt) | `validator.py` | `validation-and-errors` |
| Inertia pages, forms, SSR (React, Vue, Svelte) | [inertia](../inertia/docs/llms.txt) | `inertia.py` | `README` |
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
| `uv run orionis reactor` | [console](../console/docs/llms.txt) | `interactive/` | `built-in-commands` |
| `Reactor.call` in a running app | [console](../console/docs/llms.txt) | `core/reactor.py` | `output-and-programmatic-execution` |
| Hubs and streams | [realtime](../realtime/docs/llms.txt) | `hub.py` | `hubs-and-methods` |
| MCP servers and tools | [mcp](../mcp/docs/llms.txt) | `dispatcher.py` | `servers-and-tools` |
| Mail | [mail](../mail/docs/llms.txt) | `manager.py` | `sending-and-results` |
| Translation | [localization](../localization/docs/llms.txt) | `translator.py` | `translating-content` |
| Logs | [logging](../logging/docs/llms.txt) | `logger.py` | `writing-logs` |
| Exception policy | [failure](../failure/docs/llms.txt) | `runtime.py` | `handling-exceptions` |
| Test discovery | [test](../test/docs/llms.txt) | `core/engine.py` | `writing-and-running-tests` |

## Cross-component lookups

| Question | First check | Follow through |
| --- | --- | --- |
| How do I register a route? | `Route.get` in `support` | `Route.get` in `http`, then the project's registered route file |
| Where is a form validated? | `pageForm` in `inertia` or `http` | `Schema.validate` in `schemas` resolves to `orionis.schemas.validator.Schema`. Declare payload types with `orionis.schemas.Schema`. |
| Where does configuration get its type? | `Env.get` in `environment` | The actual `config/` file and `foundation/core_config.py` |
| When is a job submitted? | `Queue.dispatch` in `support` | `PendingDispatch` in `queues` and the configured driver |
| How does a page action respond? | `Inertia.render` in `support` | Check `IInertia` in `inertia`. Await rendering. Call `flash` and `redirect` synchronously. |
| Is this an interactive command? | `orionis reactor` in `console` | Inspect `Reactor.call` in `support` for programmatic dispatch |
