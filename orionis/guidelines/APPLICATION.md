# Working on an Orionis application

## Identify the installed API

Start at the application's root. Follow its instructions, dependency lock and
existing tests. With a prepared uv environment, choose one language per lookup.

```sh
uv run --no-sync python -I -B -m orionis.guidelines --operation Application.withRouting
uv run --no-sync python -I -B -m orionis.guidelines --find withRouting --module foundation --lang en
uv run --no-sync python -I -B -m orionis.guidelines --find withRouting --module foundation --lang es
```

Check the version and package path in the header against the project's Orionis
dependency. `-I` excludes the working directory and `PYTHONPATH` from this
lookup. For a framework checkout follow [Core](CORE.md). If the reader or a
flag is missing, inspect the installed package or the exact release's source.
Avoid upgrading a dependency just to read its documentation.

1. Find the project's registration, the active configuration and a nearby test.
   Identify which runtime executes the code, such as HTTP, console or a worker.
2. Use [the source map](INDEX.md) for the relevant module. Check the public
   import, its implementation and any facade stub under `support/facades/`.
   Verify arguments, return type, when to await, exceptions and required scope.
3. Treat examples as conditional on their imports and setup. A search miss
   can mean a different spelling, language or release. Check the export and
   implementation before proposing a name. If evidence conflicts, report the
   version, files and unresolved behavior. Avoid guessing a familiar API from
   another framework.

## Bootstrap and configuration

Inspect `bootstrap/app.py` or the project's actual entry point. Check its
providers, middleware, drivers and scheduler. Extend the existing
`withRouting()` call before `create()`. A new call replaces earlier route
registrations. After creation, `app.routingPaths()` reports configured routes
and `app.path("config")` resolves the config directory. See
[Application lifecycle](../foundation/docs/en/application-lifecycle.md)
and [Configuration](../foundation/docs/en/configuration.md).

The slim worker registers `app.withScheduler(Scheduler)` and calls
`app.create()` without a console route file. Import `BaseCommand` from
`orionis.console.base`. The loader discovers its subclasses defined under
`app.path("app_console_commands")`.
Use `withRouting(console=...)` for
[fluent command registrations](../console/docs/en/commands-and-arguments.md).

In `config/`, import `Env` from `orionis.environment` and follow the project's
typed settings. Reads such as `Env.get("APP_TIMEZONE", "UTC")` perform
[native conversion](../environment/docs/en/typed-configuration.md).
An absent key uses the default. Empty strings and explicit null markers can
produce `None`. Avoid `typing.cast` in application config. Use checked-in
defaults and fixtures, keeping secrets out of prompts and logs.

In a booted application, import `DateTime` from `orionis.support.facades`.
`DateTime.now()` uses the zone configured through `app.config("app.timezone")`.
Preserve offsets on incoming instants. Keep calendar dates and elapsed
durations separate from timezone conversion.

## Routes, validation and injection

- Import `Route` from `orionis.support.facades`. In a registered HTTP file,
  `Route.get("/health", [HomeController, "health"])` requires an imported
  application controller with that action. Match route parameter names to
  handler arguments. Check the [routing rules](../http/docs/en/routing.md)
  and the project's middleware before exposing a handler.
- Keep injected types importable at runtime. An action can receive `Request`
  from `orionis.http` and a body annotated with an application subclass of
  `orionis.schemas.Schema`. The container validates the body before invocation.
  For [explicit validation](../http/docs/en/requests-and-validation.md),
  use `from orionis.schemas.validator import Schema as Validator` and
  `await Validator.validate(payload, MySchema)`. A direct struct constructor
  trusts input. Check [validation errors](../schemas/docs/en/validation-and-errors.md)
  and test malformed input as well as successful requests.
- For [Inertia](../inertia/docs/en/README.md), verify `withRouting(inertia=...)`
  and the project's Vue, React or Svelte component resolver. In a page action,
  inject `inertia: IInertia` from `orionis.inertia` and use
  `await inertia.render(...)`, or import `Inertia` from `orionis.support.facades`
  and use `await Inertia.render(...)`. Both share one request-scoped instance.
  After authorization, render once with a component the client can resolve.
  Calls to `flash()` and `redirect()` are synchronous.
- [Swagger UI](../http/docs/en/openapi.md) is opt-in. Setting `docs="/docs"`
  in `withRouting()` enables the page and `/openapi.json`. Review access to
  both routes. Interactive requests can modify application data.
- In a [service provider](../container/docs/en/providers-and-facades.md),
  declare bindings in synchronous `register()` and initialize after registration
  in asynchronous `boot()`. Resolve request-scoped services in the
  [active scope](../container/docs/en/scopes-and-concurrency.md). Keep them
  out of process-wide singletons.

## Persistence and queued work

- Compose [queries](../orm/docs/en/querying.md) synchronously. Given a mapped
  `User` model with an `active` column, `await User.query().where("active", True).get()`
  returns a collection of models. For a table named `users`, import `DB` from
  `orionis.support.facades`. The call
  `await DB.table("users").where("active", True).get()` returns a collection
  of dictionaries. Bind input values. Keep a
  [transaction](../database/docs/en/transactions.md) on its owning task and
  connection.
- Check `make:database-migration` and `make:database-seeder` for generating
  timestamped files. Keep applied filenames stable. Confirm the target
  database, history and rollback support before applying
  [migrations or seeders](../database/docs/en/migrations-and-seeders.md).
- For a [queued job](../queues/docs/en/jobs-and-dispatch.md), subclass
  `BaseJob` from `orionis.queues`. Store serializable arguments such as IDs
  and inject services into `async def handle(...)`. Import `Queue` from
  `orionis.support.facades`. `Queue.dispatch(job)` builds a pending dispatch.
  Await it to submit. Check whether the driver runs inline or in a worker.
  Use a persistent connection for durable work and keep effects idempotent.
- `await Queue.dispatch(job, unique_id=record_id)` returns the active job ID
  on duplicate submission. Connection, queue, job class and ID type matter.
  To release the key on first reservation, use
  `await Queue.dispatch(job).uniqueUntilProcessing(record_id)`. Check worker
  compatibility before enabling unique jobs. `queue:migrate` prepares tables
  across configured database queues and failed-job storage. Verify all targets
  before running it.

## Verify in the consuming project

Check [command names and options](../console/docs/en/built-in-commands.md)
with `uv run --no-sync orionis list` and a specific command's `--help` in
a safe environment. Application startup hooks can run. Use
`uv run orionis reactor` for interactive browsing. Keep schema changes,
queue operations, cache clearing and deployment within the requested scope.

Run [application tests](../test/docs/en/writing-and-running-tests.md)
through `uv run --no-sync orionis tests` from the project root. Use
`--start-dir` with an existing test file or directory to focus the run.
If the application owns `tests`, use `uv run --no-sync orionis test` for the
built-in runner. An isolated event loop can still share services and data.
Use test-owned fixtures and cleanup. Report checks run, outcomes and any
untested integrations or assumptions.
