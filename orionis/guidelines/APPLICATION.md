# Working on an Orionis application

## Bootstrap and configuration

Read the application's `bootstrap/app.py` to find its registered route files,
providers, middleware and scheduler. Extend the registrations used by that
application. For example, a worker skeleton registers console routes, while a
web application may register both API and browser routes. Use `app.path(...)`
when a component needs an application directory that bootstrap can override.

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
`orionis/container/docs/en/providers-and-facades.md` and
`orionis/container/docs/en/scopes-and-concurrency.md` in the core checkout.

## Persistence and queued work

- Compose ORM queries synchronously and await execution. In a booted app with
  a mapped `User` model, `await User.query().where("active", True).get()`
  returns model instances. The equivalent `DB.table(...)` query returns rows.
  Use builder parameters for input values. Run operations that share a
  transaction in its owning task and on its connection. See
  `orionis/orm/docs/en/querying.md` and `orionis/database/docs/en/transactions.md`.
- Use the installed `make:database-migration` and `make:database-seeder`
  commands for new files. They generate sortable timestamps. Keep an applied
  filename stable because discovery and history use the file's name. Confirm
  backend support for DDL, rollback and seeder tracking before running data
  changes. See `orionis/database/docs/en/migrations-and-seeders.md`.
- For a queued job, store serializable arguments such as a record ID on the
  `BaseJob` and accept services as parameters of `async def handle(...)`.
  Await `Queue.dispatch(job)` to submit it. The configured driver determines
  whether it runs inline or in a worker. See `orionis/console/templates/job.stub`
  and `orionis/queues/docs/en/jobs-and-dispatch.md`.

## Verify in the consuming project

Run the application's chosen checks in its own environment. For projects using
the Orionis test runner, `orionis test` runs the configured discovery plan from
the application root. Inspect the test configuration and fixtures before
running cases that access services. The Orionis `TestCase` supports sync and
async tests and injection into test methods. An isolated test loop can still
share application services and database state. Use fixtures whose data and
cleanup the test owns. See `orionis/test/docs/en/writing-and-running-tests.md`.
