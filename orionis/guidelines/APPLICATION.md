# Working on an Orionis application

## Establish context before editing

1. Read the project's instructions, dependency manifest and lockfile, then
   confirm the selected interpreter and Orionis release. Use the reader in
   [the index](INDEX.md) to open the relevant `llms.txt` and the task-specific
   topic or API reference. Use the examples and public imports from that same
   release. Use this application's bootstrap and tests to verify that the
   relevant features are enabled.
2. Trace the feature from its registered entry point through the affected
   configuration, services and tests. Check whether it runs in an HTTP request,
   a command, a scheduler, a worker or another runtime. Read only the component
   guides on that path. For injected request bodies, see
   [Requests and validation](../http/docs/en/requests-and-validation.md) and
   [Validation and errors](../schemas/docs/en/validation-and-errors.md).
   For transactional model writes, see [Querying](../orm/docs/en/querying.md)
   and [Transactions](../database/docs/en/transactions.md).
3. Check the documented signature, whether to await it, its return and error
   behavior, and the scope or configuration it requires. Use the project's
   established public imports and patterns where they agree with the selected
   release. State any unresolved mismatch rather than inventing an API.

## Bootstrap and configuration

Read the application's `bootstrap/app.py` to find its registered route files,
providers, middleware and scheduler. Extend the registrations used by that
application. For example, a worker skeleton registers console routes, while a
web application may register both API and browser routes. Use `app.path(...)`
when a component needs an application directory that bootstrap can override.
Use checked-in config and fixtures to understand the application's defaults.
Verify driver, route and provider availability in the project. See
[Application lifecycle](../foundation/docs/en/application-lifecycle.md) and
[Configuration](../foundation/docs/en/configuration.md).

Use the application's typed configuration for service options. The stock
`config/app.py` resolves the IANA timezone into `app.timezone`. In booted
application code, `from orionis.support.facades import DateTime` and
`DateTime.now()` use that zone. Preserve offsets on incoming instants and let
the framework convert them. A calendar date or a timeout has its own meaning
independent of the local timezone. The bootstrap and temporal examples in the
core are `tests/foundation/test_application_config.py` and
`tests/support/facades/test_datetime.py`.

## Routes, validation and service injection

In a registered HTTP route file, a controller action can be declared as
`Route.get("/health", [HomeController, "health"])`. Inside a request, the
kernel can inject a typed payload and the current `Request` into an action.
Keep injectable annotations available at runtime. For explicit validation,
import `Schema as Validator` from `orionis.schemas.validator` and call
`await Validator.validate(payload, MySchema)`, where `MySchema` is the
application's schema class. Constructing a struct directly trusts its inputs.
The core examples are `routes/api.py`, `app/http/controllers/auth/register_controller.py`
and `tests/schemas/test_validator.py`.

Use a service provider's synchronous `register()` to declare bindings and its
asynchronous `boot()` for initialization after registration. Choose the lifetime
for the data the service owns. Resolve request-scoped services in the active
scope and keep them out of process-wide singletons. See
[Providers and facades](../container/docs/en/providers-and-facades.md) and
[Scopes and concurrency](../container/docs/en/scopes-and-concurrency.md).

## Persistence and queued work

- Compose ORM queries synchronously and await execution. In a booted app with
  a mapped `User` model, `await User.query().where("active", True).get()`
  returns model instances. The equivalent `DB.table(...)` query returns rows.
  Use builder parameters for input values. Run operations that share a
  transaction in its owning task and on its connection.
- Use the installed `make:database-migration` and `make:database-seeder`
  commands for new files. They generate sortable timestamps. Keep an applied
  filename stable because discovery and history use the file's name. Confirm
  backend support for DDL, rollback and seeder tracking before running data
  changes. See [Migrations and seeders](../database/docs/en/migrations-and-seeders.md).
- For a queued job, store serializable arguments such as a record ID on the
  `BaseJob` and accept services as parameters of `async def handle(...)`.
  Await `Queue.dispatch(job)` to submit it. The configured driver determines
  whether it runs inline or in a worker. Use a persistent queue connection
  for work that must survive a process restart. To keep one active job per
  record, use `await Queue.dispatch(job, unique_id=record_id)`. A duplicate
  returns the active ID. Strings and integers are distinct and the scope
  includes the connection, queue and job class. Use
  `.uniqueUntilProcessing(record_id)` to release on first reservation.
  Upgrade consumers before sending unique jobs and prepare SQL tables with
  `orionis queue:migrate`. Keep job effects idempotent. See
  [Jobs and dispatch](../queues/docs/en/jobs-and-dispatch.md) and the core
  generator stub `orionis/console/templates/job.stub`.

The [HTTP reference](../http/docs/en/openapi.md) is disabled by default.
Enable it with `docs="/docs"` or a custom static path in `withRouting()`.
Check access to HTML and JSON. Development with debug enabled shows an internal
inventory. Other configurations show only explicitly public operations.
Omit `docs` or use `docs=None` to disable it. Rebuild bootstrap and route
caches and restart HTTP processes after changing this setting.

For a private contract review, run
`uv run orionis openapi:export --report` against trusted application code.
Review actions, transport tests and access before marking any operation
public. Rebuild route and command caches after changing the application.
Keep the private report out of the published artifact.

## Verify in the consuming project

Run the affected checks in the project's own environment. Run application-aware
`orionis.test.TestCase` cases through `uv run orionis tests` from the project
root so the runner starts the application. If the application registered its
own `tests` command, use `uv run orionis test` for the built-in runner. Inspect the test
configuration and fixtures before running cases that access services. An
isolated test loop can still share application services and database state.
Use fixtures whose data and cleanup the test owns.
See [Writing and running tests](../test/docs/en/writing-and-running-tests.md).
Report the checks you ran and any integrations or behavior left unverified.
