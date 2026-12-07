# Database

`orionis.database` manages named SQL connections, compiles ORM query plans, executes parameterized SQL, and runs transactions, schema changes, migrations, and seeders.

`ConnectionManager` resolves a configured connection by name. Each `Connection` owns its engine and transaction state and uses `SQLCompiler` for ORM plans and table definitions. A booted application exposes the `DB` gateway and the `Schema` facade. SQLite is included in the base installation.

| Topic | English | Español |
| --- | --- | --- |
| Module overview | [English manual](en/README.md) | [Manual en español](es/README.md) |
| Configuration and SQL execution | [Connections](en/connections.md) | [Conexiones](es/connections.md) |
| Atomic operations | [Transactions](en/transactions.md) | [Transacciones](es/transactions.md) |
| Tables and constraints | [Schemas](en/schema.md) | [Esquemas](es/schema.md) |
| Schema evolution and initial data | [Migrations and seeders](en/migrations-and-seeders.md) | [Migraciones y seeders](es/migrations-and-seeders.md) |
| Backend differences | [Dialects and production](en/dialects-and-production.md) | [Dialectos y producción](es/dialects-and-production.md) |
| Imports, signatures, and errors | [API reference](en/api-reference.md) | [Referencia de API](es/api-reference.md) |

[llms.txt](llms.txt) summarizes the public entry points and operating rules for coding agents.
