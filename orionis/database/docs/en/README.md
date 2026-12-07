# Database

Orionis separates query construction from execution. Builders and models in the ORM describe the query. The database module selects a connection, compiles the plan for its SQL dialect, and executes it. Use `DB.table(...)` when you need rows without an ORM model or `Connection` when you need direct parameterized SQL.

## Where to start

| Goal | Guide |
| --- | --- |
| Configure a driver, choose a named connection, or execute SQL | [Connections](connections.md) |
| Group operations, use savepoints, or handle cancellation | [Transactions](transactions.md) |
| Create tables, constraints, and reusable definitions | [Schemas](schema.md) |
| Apply or reverse versioned changes and track initial data | [Migrations and seeders](migrations-and-seeders.md) |
| Choose backend-specific types and verify production behavior | [Dialects and production](dialects-and-production.md) |
| Look up an import, signature, default, or exception | [API reference](api-reference.md) |

## Components and prerequisites

- `ConnectionManager` selects named connections from application configuration. Each `Connection` creates its engine on first use and keeps transaction state for its owning task.
- `SQLCompiler` maps ORM plans and table definitions to SQLAlchemy Core statements. The selected dialect determines the resulting SQL and supported operations.
- `Schema` turns blueprint declarations into table definitions. `Migrator` and `SeederRunner` discover application files and track changes on the selected connection.

Orionis requires Python 3.14 or later. SQLite works with the base installation. Other backends need the corresponding extra and may also need client libraries. Constructing queries and choosing a connection are synchronous operations. Await database I/O. Use the facades after application startup, or own and disconnect an explicit `Connection` in a standalone program.

See [ORM queries](../../../orm/docs/en/querying.md) and [application startup](../../../foundation/docs/en/README.md).

[Module index](../README.md) · [Español](../es/README.md) · [llms.txt](../llms.txt)
