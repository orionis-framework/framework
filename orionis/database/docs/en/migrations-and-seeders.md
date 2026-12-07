# Migrations and seeders

Migrations apply and reverse schema changes. Seeders insert application data and track which files have run. For service imports and signatures, see the [API reference](api-reference.md).

## Generate files and preserve their names

Run the generators from the application root.

```shell
python -B reactor make:database-migration create_flags
python -B reactor make:database-seeder default_flags
```

By default they write to `database/migrations` and `database/seeders`. The resolved application paths are `database_migrations` and `database_seeders`. The generators prefix filenames with `m` or `s` and a timestamp from the application's timezone. The seeder generator also adds the `_seeder` filename suffix. [Console generators](../../../console/docs/en/built-in-commands.md)

Each runner recursively discovers importable Python modules below its configured path and executes steps in lexicographic order by **filename stem**. Define one local subclass per file. Discovery skips package initializers and imported classes, accepts aliases for the same class, and rejects distinct classes that share a stem, even across subdirectories. An absent directory yields no steps. Import and filesystem traversal errors propagate. Both runners cache discovered classes for the lifetime of the service instance. Start a new run in a fresh process to pick up new modules.

History keys use only the filename stem. Keep deployed stems unique and stable. Changing the class name leaves the history key unchanged. Renaming an applied migration file can break rollback, and renaming an executed seeder makes the new stem eligible to run.

## Write a reversible migration

Replace the generated migration with this implementation. For schema definitions shared with models, import a versioned definition so future model changes do not affect replay. [Table schema guide](schema.md)

```python
from orionis.database import Migration
from orionis.support.facades import Schema


class CreateFlags(Migration):
    async def up(self) -> None:
        async with Schema.create("flags") as table:
            table.id()
            table.string("name", 80)
            table.unique("name")

    async def down(self) -> None:
        await Schema.drop("flags")
```

The application container builds each class and can inject constructor dependencies. The migrator runs `up()` or `down()` and the corresponding history change in one transaction per migration. Unqualified `Schema` and `DB` operations inherit the selected connection during the step, including construction. Explicit connection selection can route work elsewhere. Keep operations that need to share the transaction in its owning task. Child tasks can inherit the connection selection while the step runs. The binding expires at the end of the step. [Transactions and task ownership](transactions.md)

DDL rollback depends on the backend. Completed steps can stay committed when a later one fails. Run migrations serially on each database connection. The migrator reads pending files before it runs them and has no pre-execution claim for an individual migration.

## Apply, inspect, and reverse

After adding the migration and seeder shown here, run the following from the application root. These commands use the configured default connection. To select a named connection, pass `--database NAME` or `-d NAME`. That option applies to the migration commands and `seed` and `db:seed`.

```shell
python -B reactor migrate:status
python -B reactor migrate --seed
```

| Command | Behavior |
| --- | --- |
| `migrate` | Runs pending migrations in filename order, grouping that run into one batch. |
| `migrate --seed` | Runs pending seeders on the same connection after successful migration, including when no migration was pending. The default is to skip seeding. |
| `migrate:status` | Ensures the history table exists and shows the state of discovered files. |
| `migrate:rollback --step N` | Reverses the latest N batches using `down()`, newest applied migration first. `--step` or `-s` defaults to one batch. |
| `migrate:reset` | Reverses all applied migrations using `down()`. |
| `migrate:refresh` | Reverses all applied migrations by default, then applies pending files. Use `--step N` or `-s N` to limit the reversal to N batches. |
| `migrate:fresh` | Reverses recorded migrations using `down()`, removes both history tables, and reapplies the files as the first batch. Unrelated tables remain unless a migration removes them. |
| `seed`, `db:seed` | Run pending seeders on the selected connection. |

`migrations` keeps the migration stem, batch number, and timestamp on the selected connection. The service method `status()` returns dictionaries with `migration`, `ran`, and `batch` (`None` for pending). It lists discovered files, so a missing file may still be in history. Before running any selected `down()`, the migrator checks that all selected historical files are available. A missing migration raises `MigrationNotFoundException`.

A reversal that removes the last applied migration also drops `seeders` on that connection. A partial reversal retains its seeder history. A reset with no history entries has no steps to reverse. Use `fresh` to remove both history tables even when there are no migration rows. After a full rebuild, run `seed` separately to repopulate data. Review the effects of `down()` and verify recovery before reversing a database whose data must survive.

## Add tracked initial data

Replace the generated seeder with the following implementation. Run it after the table exists.

```python
from orionis.database import Seeder
from orionis.support.facades import DB


class DefaultFlagsSeeder(Seeder):
    async def run(self) -> None:
        await DB.table("flags").insert({"name": "enabled"})
```

`SeederRunner.seed()` returns the stems this call actually completed. Its `seeders` table keeps each seeder stem, batch number, and completion timestamp. The runner claims the stem with an enforced unique key and commits the claim and same-connection data changes together, one transaction per seeder. If the claim fails, a recovery read checks whether another runner committed it. If the read fails, the original claim error and its cause are preserved and the read failure is reported centrally. A failed step can be retried after its cause is fixed. Earlier committed steps stay recorded.

The runner requires enforced unique constraints and rejects Redshift before accessing the database. To extend initial data, add a new seeder file. `seed` and `db:seed` select all pending files and offer no class selector or `--force` option. External API calls or email do not roll back with the transaction. Keep such effects outside tracked steps or make them idempotent. [ORM factories](../../../orm/docs/en/factories-and-testing.md) generate test models and do not manage seeder history or wrap batches in a transaction.

## Report progress from Python

Use `Migrator` and `SeederRunner` from `orionis.database` in a booted application. Their constructors take the application and its connection manager. Await the methods and pass the connection name as `connection=` when targeting a named connection. For progress, pass `events=` with `MigrationEvents` from `orionis.database.migrations.events` or `SeederEvents` from `orionis.database`. Omitting events leaves progress callbacks unset.

The callbacks are synchronous. `on_start(name)` reports the filename stem. `on_success(name, elapsed)` and `on_error(name, elapsed)` also receive elapsed seconds. A success callback runs after the transaction commits. If an error callback raises while reporting an execution failure, that exception is reported centrally and the execution failure still propagates.

## Prepare framework storage tables

These commands create missing tables from framework-owned definitions. They use configured storage settings without discovering application files or writing migration history.

| Command | Configured tables | SQL connection |
| --- | --- | --- |
| `auth:migrate` | `AUTH_TOKEN_TABLE`, `AUTH_PASSWORD_RESET_TABLE`, and the five authorization tables. | Application default. |
| `cache:migrate` | `DB_CACHE_TABLE` and `DB_CACHE_LOCK_TABLE`. | `DB_CACHE_CONNECTION`. |
| `queue:migrate` | Each SQL queue's `QUEUE_TABLE` and the shared `QUEUE_FAILED_TABLE`. | `QUEUE_DB_CONNECTION` and `QUEUE_FAILED_DB_CONNECTION`. Additional configured SQL queues use their own named connections. |
| `schedule:migrate` | `DB_TASK_TABLE`. | `DB_TASK_CONNECTION`. |
| `session:migrate` | `SESSION_DB_TABLE`. | `SESSION_DB_CONNECTION`. |

These commands work even when a memory, file, or synchronous driver is active. Cache and scheduler require their `database` store configuration. Authentication, cache, queues, and sessions honor connection prefixes. The scheduler uses the APScheduler job store's native table and indexes without starting tasks.

The framework commands have no `--database` option. Repeated runs preserve existing data. They create missing tables and leave changes to existing layouts to application migrations. A successful operation returns exit code 0 and a reported connection or schema creation error returns 1. Backend constraints still apply.

`auth:migrate` creates `permissions`, `roles`, `model_has_permissions`, `model_has_roles`, and `role_has_permissions`, plus the configured token and password reset tables. The credential tables need distinct names from each other and from the authorization tables, ignoring case. Manage identity tables, roles, permissions, assignments, policies, and administrator data in the application. For a new database whose seeders use authentication tables, run `python -B reactor migrate`, then `python -B reactor auth:migrate`, then `python -B reactor seed`. When upgrading an existing application, keep already applied legacy migration files for rollback.

[Module index](README.md) · [Español](../es/migrations-and-seeders.md)
