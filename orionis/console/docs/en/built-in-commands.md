# Built-in commands

Run `uv run orionis <signature>` from the application root. In an active
virtual environment, run `orionis <signature>` directly.
`list` reports the commands available to the loaded application, including its
own commands. Add `--help` to a signature to inspect its parsed arguments.
The built-in catalog comes from the [core registry](../../core/commands.py).
For exit codes and application bootstrap requirements, see
[programmatic execution](output-and-programmatic-execution.md).

When the application enables [compiled bootstrap](../../../foundation/docs/en/paths-and-caching.md),
the built-in `list` reads names and descriptions from the command cache.
On a cache miss, Orionis discovers commands first. Application providers and
startup hooks still run. Use `await Reactor.info()` when you need the command
classes and argument parsers as well.

```shell
orionis list
orionis make:console-command --help
orionis serve --help
```

## Reactor

Run `uv run orionis reactor` from the application root to browse and run
commands in one terminal session. The Explorer shows the active registration
for each signature, including project classes and console routes.

```shell
uv run orionis reactor --help
uv run orionis reactor --compact --lang en
uv run orionis reactor --plain
```

`--help` prints the session options and exits. Reactor uses English by default
regardless of `app.locale`. Choose `--lang es` for Spanish or `--lang en` for
English. Command descriptions always appear in their original language.

The Explorer uses two panes when the terminal has at least 120 columns and
30 rows. Use `--compact` for a single pane. On a terminal, `--plain` gives you a list
and a text prompt. If input or output is redirected, Reactor prints the
list once and exits.

Type `make:http`, select `make:http-controller` with the arrow keys and
press **Enter** to review its arguments. Enter `Order` for `name`, move
to `--api` with **Tab** and toggle it with **Space**. Check the preview.
Press **Enter** again to create the controller or **Esc** to go back.
You can also type `make:http-controller Order --api` directly in the Explorer.

| Key or action | Effect |
| --- | --- |
| **Tab** / **Shift+Tab** | Cycle through filters or move between fields. |
| **F1** / `:help` | Show command options and keyboard shortcuts. |
| **F2** / `:view` | Toggle compact mode. |
| **F4** / `:favorites` | Pin or unpin the selection with **F4**. Type `:favorites` to show pinned commands. |
| **F5** / `:reload` | Restart the application to discover changed commands. |
| **F6** / `:history` | Select a recent signature to prepare it again. |
| **F7** while editing / `:isolated <signature>` | Request a separate CLI process for this run. |
| `:run <signature>` | Prepare an exact name. Use `:run reactor` if your project defines that command. |
| **Ctrl+D** / `:exit` | Leave the session. |

Reactor asks for review on the first run of a project command and for
high-impact operations such as `db:wipe`. **Enter** initially cancels.
Choose **Tab** then **Enter**, or press **F8**, to proceed. The command's
own checks still apply. Session history keeps up to 100 signatures with
exit codes and durations. It omits argument values and command output.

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
| `serve` | Launch Granian for development. Options are `--interface` / `-i` (`asgi` or `rsgi`), `--host`, `--port` / `-p`, `--hot`, `--vite-port`, `--log`, `--no-reload`, `--debugger`, `--debug-port`, `--debug-wait` and `--export`. |
| `route:list` | Show registered HTTP and WebSocket routes, including route names, actions and middleware. Exit status `1` means no routes were found. |
| `test` (alias `tests`) | Run the Orionis test engine. An application command registered as `tests` takes precedence over the alias. Select tests with `--start-dir` / `-s`, `--file-pattern` and `--method-pattern`. Control output with `--verbosity` / `-v` (`0`, `1`, `2`), `--panel` or `--no-panel`. Use `--fail-fast` / `-f` with `1` to stop on a failure or `0` to continue. |

Set `APP_HOST` and `APP_PORT` in the application’s `.env` to choose the
`serve` address. Override them with `--host` and `--port` for a single run.
The interface defaults to RSGI, and `--log` enables Granian's
info-level logging. Development reload watches
existing bootstrap invalidation paths when available and falls back to the
application root. The launcher passes project, watch and public disk paths as
separate arguments, so they can contain spaces. Production mode,
`--no-reload` and `--debugger` disable reload. On Windows, `--no-reload`
allows in-process serving when a debugger is attached. `--export` prints
the resolved command for PowerShell on Windows or a POSIX shell elsewhere,
without starting the server. [HTTP lifecycle](../../../http/docs/en/README.md)

For [Python breakpoints](debugging.md), install `debugpy` with
`uv add --dev debugpy` and run `uv run orionis serve --debugger` with
`APP_ENV=development` and `APP_DEBUG=True`. Attach the editor to
`127.0.0.1:5678`. Add `--debug-wait` to wait for the editor before serving
requests or `--debug-port=5679` to change the port. Both options require
`--debugger`, which is incompatible with `--export`.

To start Orionis and Vite together, use a trusted [native Inertia](../../../inertia/docs/en/README.md)
or [Jinja](../../../vite/docs/en/README.md) project with `APP_ENV=development`
and `APP_DEBUG=True`. Stop any Vite instance serving the project first.
Save these optional settings in the project’s `.env` and run the command
from its root.

```dotenv
APP_HOST=127.0.0.1
APP_PORT=8001
VITE_PORT=5174
```

```sh
uv run orionis serve --hot
```

The **Orionis HTTP Server** panel shows the application URL and the actual
Vite URL under **Vite HMR**. Open the application URL. With `--hot`,
frontend edits and templates in `view.paths` leave the HTTP worker running.
Changes to watched controllers and other backend files restart the worker.
Use `app.compile(invalidation_paths=...)` to select the paths to watch.
Use `--no-reload` or `--debugger` to disable worker restarts while Vite
continues to handle HMR.

For these settings, open `http://127.0.0.1:8001`. Vite uses port 5174.
CORS also allows `localhost` and `127.0.0.1` as aliases on the same HTTP
port. Other loopback addresses require the exact host.

`serve` reads `VITE_PORT` only with `--hot`. Choose a free port from 1 to
65535, distinct from the application port. A busy fixed port stops startup.
Omit both `VITE_PORT` and `--vite-port` to search from 5173. For a temporary
override, run `uv run orionis serve --port=8080 --hot --vite-port=5175`.
`--vite-port` requires `--hot`, which is incompatible with `--export` and
production. Press Ctrl+C to stop both servers. Restart the command after
changing the ports in `.env`.

On Windows the launcher normally starts a separate worker. Application code can
load native extensions such as NumPy during startup or on the first request that
uses them. The launcher closes its control pipe to request a graceful worker
shutdown on reload or exit.

`test` returns `1` when discovery selects zero tests or a collected result fails
or errors. Use the test output to confirm the actual selection.
[Writing and running tests](../../../test/docs/en/writing-and-running-tests.md)

## Inspect Vite paths for Jinja

`uv run orionis vite:paths --json` prints the application root, public disk,
development marker and manifest locations used by the [Jinja integration](../../../vite/docs/en/README.md).
The default npm plugin requests these values automatically. The native
Inertia export computes its build paths without invoking Python.

## Supervise an optional Inertia renderer

With [Inertia](../../../inertia/docs/en/README.md) routes, `serve` prepares trusted clients using the Orionis Vite plugin and an npm lockfile in local debug mode. SSR is optional. Run `inertia:start-ssr` in the foreground after building the server bundle. Use `inertia:status` to check the local process lock and `inertia:stop-ssr` to request shutdown of that renderer. Check the renderer's private HTTP health endpoint separately.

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
