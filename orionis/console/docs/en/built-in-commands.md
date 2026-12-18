# Built-in commands

Run `uv run orionis <signature>` from the application root. In an active
virtual environment, run `orionis <signature>` directly.
`list` reports the commands available to the loaded application, including its
own commands. Add `--help` to a signature to inspect its parsed arguments.
The built-in catalog comes from the [core registry](../../core/commands.py).
For exit codes and application bootstrap requirements, see
[programmatic execution](output-and-programmatic-execution.md).

```shell
orionis list
orionis make:console-command --help
orionis serve --help
```

## Generate application components

Every generator below takes a name. The destination follows the effective
application paths. The table lists extra options where available.

| Command | Component and extra options |
| --- | --- |
| `make:console-command` | Console command. Requires `--signature` / `-s` and accepts `--description` / `-d`. |
| `make:console-listener` | Scheduled task listener. |
| `make:contract`, `make:service` | Application contract or service. |
| `make:provider` | Service provider. Pass `--deferred` to generate a deferrable provider. |
| `make:facade` | Facade and interface. Requires `--accessor` / `-a` and accepts `--contract` for the qualified service class used to generate facade methods. |
| `make:model`, `make:factory` | ORM model or model factory. A factory accepts `--model` / `-m` to select the model below the application's model path. |
| `make:database-migration`, `make:database-seeder`, `make:database-schema` | Timestamped migration, timestamped seeder, or reusable table schema. |
| `make:http-controller` | Resource controller by default. `--invoke` produces an invokable action, and `--api` selects JSON response annotations. |
| `make:http-middleware`, `make:http-schema`, `make:http-schema-rule` | HTTP middleware, validation schema, or validation rule. |
| `make:job` | Generates a job with an `int`, `str` or `None` record ID. Enable `unique` in the [generated class](../../../queues/docs/en/jobs-and-dispatch.md) to coalesce submissions per record. |
| `make:mail` | Generates a mail notification. |
| `make:realtime-socket`, `make:realtime-hub` | Invokable WebSocket handler or Realtime hub. |
| `make:mcp-server`, `make:mcp-tool`, `make:mcp-resource`, `make:mcp-prompt` | MCP declarations. |
| `make:test` | Application test case. |

```shell
orionis make:job SendWelcomeEmail --help
orionis make:factory ProductFactory --help
```

Generators validate Python identifiers, including the final class and module
names after adding prefixes and suffixes. They create missing destination
directories and preserve existing files. Invalid names, duplicate console
signatures and existing destinations emit an error and return exit status `1`.
The generated code is a starting point. Applying migrations, registering routes
and starting workers are separate actions.
[Template implementation](../../templates/stub.py) · [Writing commands](commands-and-arguments.md)

For example, `make:realtime-socket chat` produces `ChatSocket` at
`app/realtime/sockets/chat_socket.py` and `make:realtime-hub chat` produces
`ChatHub` at `app/realtime/hubs/chat_hub.py` under the default paths. The socket
stub accepts the connection, echoes text and handles disconnects. The hub
extends `Hub` and exposes `echo(message: str) -> str` through `@remote`.
The generators use `app_realtime_sockets` and `app_realtime_hubs`, support
nested names such as `rooms/chat_hub.py` and add the suffix only once.
Register each class in your WebSocket route file, for example with
`Route.websocket("/ws/chat", ChatSocket)` or `Route.hub("/realtime/chat", ChatHub)`.
[WebSocket routes](../../../http/docs/en/websockets.md) · [Hubs and methods](../../../realtime/docs/en/hubs-and-methods.md)

## Add bootstrap resources

| Command | Effect |
| --- | --- |
| `bootstrap:api`, `bootstrap:web`, `bootstrap:websocket` | Create or reuse route files and component paths for that HTTP or WebSocket context, and register the routes in bootstrap. |
| `bootstrap:console` | Add console routes and the component paths for application commands and listeners. |
| `bootstrap:ai` | Add AI routes and the MCP component paths. |
| `bootstrap:lifespan` | Create or reuse the lifespan callback module and register it with the application. |
| `bootstrap:config [file]` | Restore missing configuration. Supply a module name such as `http_client` without `.py`, or omit it to restore all missing files. |

The route commands reconcile existing route paths with the bootstrap source.
They refuse ambiguous edits, including when a later local helper or an alias
can replace routing on the same application. In that case, register the context
where the application actually configures routing. Existing resource files
keep their contents. [Bootstrap and lifecycle](../../../foundation/docs/en/application-lifecycle.md)

`bootstrap:config` needs access to the official skeleton's `master` branch.
It validates the tree and checks the size and Git blob hash of official files
before creating them. Configuration modules included in the installed release
supplement the official tree when it lacks those modules. Source installations
use the framework checkout's matching templates. An unknown module name reports
the available options. [Configuration recovery source](../../commands/bootstrap/_config.py)

```shell
orionis bootstrap:config --help
```

## Inspect and change application data

The commands in this table take `--database` / `-d` to select a configured
connection. With the flag omitted they use the application default.

| Command | Effect and additional options |
| --- | --- |
| `migrate`, `migrate:status` | Apply pending migrations or report their status. `migrate --seed` also runs seeders on the selected connection. |
| `migrate:rollback`, `migrate:reset` | Revert migration batches or all applied migrations. Rollback's `--step` / `-s` counts batches and defaults to one. |
| `migrate:refresh`, `migrate:fresh` | Revert and reapply migrations. Refresh accepts `--step` / `-s` to limit the initial rollback. Fresh rebuilds migration history and removes seeder history. |
| `seed`, `db:seed` | Run pending seeders. |
| `db:show`, `db:table` | Inspect the database or a named table. Show accepts `--counts` for row counts and `--views` to include views. Table requires a positional table name. |
| `db:wipe` | Drop user schema objects on the selected connection. Requires terminal confirmation, or `--force` to proceed without a prompt. |

Rollback, reset, refresh, fresh and wipe can remove data. Select the
connection and review the actual migration rollback methods before running
them. Large row counts can make `db:show --counts` expensive.
[Migrations and seeders](../../../database/docs/en/migrations-and-seeders.md)

```shell
orionis migrate:status --help
orionis db:show --help
orionis db:table --help
```

### Prepare framework-owned storage

| Command | Storage created |
| --- | --- |
| `auth:migrate` | Authorization, PAT and password reset tables on the default connection; enabled JWT issuers also prepare two refresh tables on their configured connection. Requires enforced uniqueness. |
| `cache:migrate` | Entry and lock tables for the configured database cache store, including when another store is the default. |
| `queue:migrate` | Creates job and uniqueness tables (`<table>_unique`) for each configured SQL queue connection and prepares failed-job storage. |
| `schedule:migrate` | Task table for the configured database scheduler store. |
| `session:migrate` | The configured session table on the session connection. |

These preparation commands create missing tables and keep existing rows. Their
definitions and connection settings belong to each service. They run without
starting workers or using application migrations in `database/`.
[Framework storage commands](../../../database/docs/en/migrations-and-seeders.md#prepare-framework-storage-tables)

## Serve, inspect and test

| Command | Behavior |
| --- | --- |
| `serve` | Launch Granian for development. Options are `--interface` / `-i` (`asgi` or `rsgi`), `--host`, `--port` / `-p`, `--log`, `--no-reload` and `--export`. |
| `route:list` | Show registered HTTP and WebSocket routes, including route names, actions and middleware. Exit status `1` means no routes were found. |
| `openapi:export` | Generate a local OpenAPI 3.2.1 contract from compiled HTTP routes. Use `--check` to compare against an approved file. |
| `test` (alias `tests`) | Run the Orionis test engine. An application command registered as `tests` takes precedence over the alias. Select tests with `--start-dir` / `-s`, `--file-pattern` and `--method-pattern`. Control output with `--verbosity` / `-v` (`0`, `1`, `2`), `--panel` or `--no-panel`. Use `--fail-fast` / `-f` with `1` to stop on a failure or `0` to continue. |

`serve` uses application settings for host and port unless explicitly
overridden. Its interface defaults to RSGI, and `--log` enables Granian's
info-level logging. Development reload watches
existing bootstrap invalidation paths when available and falls back to the
application root. The launcher passes project, watch and public disk paths as
separate arguments, so they can contain spaces. Production mode and
`--no-reload` disable reload. On Windows, `--no-reload` allows in-process
serving when a debugger is attached. `--export` prints the resolved command
for PowerShell on Windows or a POSIX shell elsewhere, without starting the
server. [HTTP lifecycle](../../../http/docs/en/README.md)

On Windows the launcher normally starts a separate worker. Application code can
load native extensions such as NumPy during startup or on the first request that
uses them. The launcher closes its control pipe to request a graceful worker
shutdown on reload or exit.

`test` returns `1` when discovery selects zero tests or a collected result fails
or errors. Use the test output to confirm the actual selection.
[Writing and running tests](../../../test/docs/en/writing-and-running-tests.md)

## Export an HTTP contract

Use trusted application code and build-time settings. Startup imports
application modules. The exporter inspects the compiled routes without
calling handlers. Exports work independently of the optional HTTP reference.
The reference is disabled by default. To enable it, set `docs="/docs"` or a
custom path in the existing `withRouting()` call.

```shell
uv run orionis openapi:export --report
uv run orionis openapi:export --audience public --title Empresas --api-version 1.0.0 --output contracts/openapi.json
uv run orionis openapi:export --audience public --title Empresas --api-version 1.0.0 --output contracts/openapi.json --check
```

The first command writes `openapi.json` and `report.json` under
`storage_app_private/openapi/internal/`. The report contains private
diagnostics. Keep it out of the published directory even when using a custom
`--output`. Relative paths start at the application root. `--server` accepts
an HTTP(S) base URL or an origin-relative prefix such as `/v1`.

Public exports require `.document(visibility="public", ...)` and an explicit
API version. They always enable `--strict`, which rejects empty selections
and incomplete contracts. `--check` compares the bytes without replacing
the contract. Exit codes are `0` for success, `1` for contract errors or
differences, `2` for invalid options and `3` for loading or filesystem errors.

For a local viewer, use `--ui-assets node_modules/swagger-ui-dist` with the
verified files from `swagger-ui-dist@5.36.0` in a separate build step without
`--check`. The example output path produces `contracts/openapi-site/` alongside
the JSON. The command never uploads these files. See
[OpenAPI generation and publication](../../../http/docs/en/openapi.md).

## Operate scheduled jobs, queues and MCP

| Command | Behavior |
| --- | --- |
| `schedule:list`, `schedule:work` | List scheduled jobs or run the application's scheduler. |
| `queue:work [connection]` | Start a queue worker. Options include `--queue`, `--concurrency`, `--max-jobs` and `--stop-when-empty`. |
| `queue:failed`, `queue:retry id`, `queue:forget id` | List failure records, redispatch one through its original connection, or delete its failure record. |
| `queue:clear [connection]` | Remove pending jobs from a logical queue. `--queue` defaults to `default`. |
| `mcp:list`, `mcp:start name` | List declared servers, or start a registered local server with the supplied handle over STDIO. |

Keep `schedule:work` and `queue:work` under the supervision appropriate for
long-running processes. `queue:clear` discards pending work. MCP STDIO reserves
stdout for protocol messages. An unknown local handle is reported on stderr
with status `1`.
[Scheduling](task-scheduling.md) · [Queue workers and failures](../../../queues/docs/en/workers-and-failures.md) · [MCP transports](../../../mcp/docs/en/transports-and-configuration.md)

## Inspect and maintain the application

| Command | Behavior |
| --- | --- |
| `about`, `env` | Show framework metadata or the current application environment. |
| `optimize` | Validate application Python files by compiling them in memory. Reports invalid sources and returns `1` on traversal or validation errors. |
| `optimize:clear` | Remove application bytecode, top-level build artifacts and compiled configuration, command and route caches. The application rebuilds its compiled metadata during normal loading when compilation is enabled. |
| `down`, `up` | Write the maintenance state under framework storage. HTTP workers observe the state through their normal polling. |
| `key:generate` | Generate the application encryption key, or use `--force` to replace the existing one. Coordinate replacement with readers of already encrypted data. |
| `clear:cache` | Clear the configured cache store, or select a built-in store with `--store`. Clearing is store-wide. |
| `clear:views`, `clear:logs`, `clear:testing` | Remove compiled templates, framework log files, or cached test results respectively. |

[Compilation and cache paths](../../../foundation/docs/en/paths-and-caching.md) · [Encryption](../../../encrypter/docs/en/README.md) · [Stores and locks](../../../cache/docs/en/stores-and-locks.md)

## Inspect or install optional packages

`packages` reads a catalog of extras and dependency groups. `--list` displays
the catalog without installing anything. Pass option names such as `s3`,
`redshift` or `group:dev` to install explicitly. Installation requires `uv` on
`PATH` and targets the Python interpreter running Orionis. `--yes` / `-y`
provides confirmation, including when the command runs without an interactive
terminal.

```shell
orionis packages --list
```

The catalog uses the bundled `orionis/pyproject.toml`, the source checkout's
framework manifest, or the application's manifest as the final fallback.
Descriptions come from `[tool.orionis.packages]` with keys such as `extra:s3`
and `group:dev`. Requirements keep their environment markers and are
deduplicated. Installation leaves the application's manifest and lockfile
intact. [Package command source](../../commands/support/install.py)

[Index](README.md) · [API reference](api-reference.md)
