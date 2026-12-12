# Backends and production operation

Orionis compiles structured query plans through SQLAlchemy Core for the selected driver. A backend determines the available DDL, constraints, lock semantics, and identity behavior. Use [connections](connections.md) for installation and configuration and the [API reference](api-reference.md) for the compiler and connection signatures.

## Drivers and connection modes

| Driver key | Application connection | Synchronous engine |
| --- | --- | --- |
| `sqlite` | `aiosqlite`, included with Orionis | Python's `sqlite3` |
| `mysql` | `aiomysql` for MySQL and MariaDB | `pymysql` |
| `pgsql` | `asyncpg` | `psycopg2` |
| `oracle` | `oracledb` Thin by default, or worker-backed Thick | `oracledb` |
| `sqlserver` | `aioodbc` with a system ODBC driver | `pyodbc` with the same system driver |
| `redshift` | Worker-backed `redshift-connector` with `sqlalchemy-redshift` | The same connector and dialect |

PostgreSQL uses the configured `charset`, `search_path`, and `sslmode` on both paths. The synchronous engine used by the [scheduler database job store](../../../console/docs/en/task-scheduling.md) also receives these options. MySQL installs configured charset, collation, and SQL mode on new sessions. The Oracle configuration accepts service name, SID, DSN, or TNS alias. Thick mode requires Oracle Client libraries and uses the same driver mode throughout the process.

SQL Server's template sets `DB_ENCRYPT=yes` and `DB_TRUST_SERVER_CERTIFICATE=True`. Configure certificate verification according to the deployment's trust policy. The Python extra and the system ODBC driver are separate dependencies. Use the documented settings for each driver when configuring pools or transport. [Stock database configuration](../../../../config/database.py)

## Preview SQL and choose compatible types

On SQL Server, the query builder reads the affected row count on the same
connection immediately after each planned `UPDATE` or `DELETE`. This adds one
round trip and returns the count for the target statement even with
`SET NOCOUNT ON` or an `AFTER` trigger that modifies other rows.

`Connection.toSql(plan)` renders a SELECT with the configured dialect and prefix without opening a connection. Query builders also expose `toSql()`. Use the default `literal_binds=False` for diagnostics. `literal_binds=True` can expose bound values and fails for values whose types lack a literal renderer.

```python
from orionis.database import Connection
from orionis.orm.query.expressions import LockMode, SelectPlan, WhereClause
from orionis.orm.schema.table import TableDefinition


connection = Connection("preview", {"driver": "sqlserver", "prefix": "app_"})
plan = SelectPlan(
    table=TableDefinition(name="jobs", schema="dbo"),
    columns=("id",),
    wheres=[WhereClause(column="status", value="pending")],
    lock=LockMode.UPDATE,
)

sql = connection.toSql(plan)
assert "dbo.app_jobs" in sql
assert "WITH (UPDLOCK, ROWLOCK)" in sql
assert "pending" not in sql
```

The snippet verifies the SQL Server rendering of an update-lock hint. Shared locks compile to `WITH (HOLDLOCK, ROWLOCK)`; update locks use `WITH (UPDLOCK, ROWLOCK)`. Test lock duration and contention on the target server inside a transaction. The [transactions guide](transactions.md) describes connection ownership.

Typed SQL depends on the compiler's registered type mappings as well as dialect support. The blueprint factories `strictArray()`, `numericCommon()`, `matchType()`, and `schemaType()` can declare descriptors, but the compiler raises `QueryException` when asked to emit their SQL types. Use a migration with backend-specific SQL for DDL that needs an unsupported native type.

Oracle emits `Identity()` for explicit `.autoIncrement()`. SQL Server's compiler preserves client-managed integer primary keys unless you request `.autoIncrement()`. SQLite uses `INTEGER` for a big-integer auto-incrementing primary key so the key can use rowid semantics. Choose and test the intended identity strategy before deploying migrations.

## Session timezones and temporal storage

On each checkout, PostgreSQL, MySQL, Oracle, and Redshift use the active application timezone from `config/app.py`. MySQL needs server timezone tables to use an IANA zone such as `America/Bogota`. For an application zone of `UTC`, Orionis uses the offset `+00:00`. SQLite and SQL Server follow their own native clock rules. SQLite's `CURRENT_TIMESTAMP` returns UTC.

- **PostgreSQL.** `TIMESTAMP WITH TIME ZONE` represents an instant. An external client's display follows its session timezone.
- **MySQL and MariaDB.** The compiler emits `TIME(6)`, `DATETIME(6)`, and `TIMESTAMP(6)` for `Time`, `DateTime`, and `StrictTimestamp`. From MySQL 8.0.19, typed `StrictTimestamp(timezone=True)` writes with offsets and reads or filters by epoch. It distinguishes both occurrences of a repeated hour, such as `2026-11-01T01:30:00-04:00` and `2026-11-01T01:30:00-05:00` in `America/New_York`. Earlier MySQL versions and MariaDB use a local-time write fallback that can lose the distinction. Raw `TIMESTAMP` reads through the MySQL driver return time in the SQL session without an offset. `UNIX_TIMESTAMP(column)` exposes the instant.
- **Oracle.** `StrictTimestamp(timezone=True)` uses `TIMESTAMP WITH TIME ZONE` and stores the instant and numeric offset at microsecond precision. Typed reads express that instant in the application timezone. `DateTime` maps to Oracle `DATE` and stores application-local wall time at second precision.
- **SQL Server.** `StrictTimestamp` maps to the native `TIMESTAMP`/rowversion type. For calendar date and time data, use `DateTime`.

See the [ORM type and constraint catalog](../../../orm/docs/en/schema-and-type-reference.md) and [schema defaults](schema.md) for declaration details.

## Amazon Redshift

The async connection interface reserves a worker for each checked-out Redshift Core connection. Queries, result buffering, and transaction control run on that worker. A cancelled caller waits for in-flight work before cleanup. The server may complete a statement before control returns.

```dotenv
DB_CONNECTION=redshift
DB_HOST=warehouse.example.test
DB_PORT=5439
DB_DATABASE=dev
DB_USERNAME=app_user
DB_PASSWORD=replace-with-secret
DB_REDSHIFT_SSL=True
DB_REDSHIFT_SSLMODE=verify-full
DB_REDSHIFT_TIMEOUT=30
```

TLS verification defaults to `verify-full` and also accepts `verify-ca`. `DB_REDSHIFT_TIMEOUT=null` disables the socket timeout. For IAM, configure `DB_REDSHIFT_IAM`, `DB_REDSHIFT_REGION`, `DB_REDSHIFT_CLUSTER_IDENTIFIER`, and `DB_REDSHIFT_DB_USER` as required for the deployment. An optional `DB_REDSHIFT_PROFILE` selects an AWS profile. Otherwise the connector uses its credential chain. For Redshift Serverless, use `DB_REDSHIFT_IS_SERVERLESS`, `DB_REDSHIFT_SERVERLESS_WORK_GROUP`, and `DB_REDSHIFT_SERVERLESS_ACCT_ID`.

| Capability | Application behavior |
| --- | --- |
| Transactions without savepoints | Use one transaction level. |
| SELECT without row locks | `lockForUpdate()` and `sharedLock()` raise `QueryException` on compilation, including in nested or aggregate plans. |
| DML without `RETURNING` | A server-generated identity omitted on insert is unavailable in `last_insert_id`. |
| Native `IDENTITY(1,1)` | `.autoIncrement()` declares an identity. Supply a client-generated key when the caller needs it immediately. |
| No traditional indexes | Omit index declarations. |
| Informational primary, unique, and foreign keys | Design for enforcement elsewhere if the application requires uniqueness or referential rules. |

`supportsUniqueConstraints()` returns `False` for Redshift. Database-backed cache, sessions, queues, authorization schema migrations, tracked seeders, and the scheduler database job store reject it because their storage relies on enforced keys or indexes.

`db:show`, `db:table`, and `db:wipe` handle Redshift catalogs and qualified names. Size statistics use 1 MiB blocks reported by `SVV_TABLE_INFO`. Limited permissions and empty tables can leave sizes unknown. Constraint details describe catalog declarations.

## Operate connections and validate deployments

A standalone connection owns its lifecycle. Close it with `await connection.disconnect()`. Let the application close managed connections, and coordinate with other users before explicitly disconnecting a shared engine. [Connections](connections.md) describes manager cleanup. [Transactions](transactions.md) describes checkout ownership and cancellation.

Read methods materialize complete results. For large reads, select the needed columns, filter, and paginate. Split large writes into batches sized for the deployment. Parameterized PostgreSQL batch inserts count rows returned by `RETURNING 1`, so the count can differ from the input size when a trigger suppresses a row. Raw SQL caches up to 256 parsed texts while binding each invocation's values separately.

Differentiate driver initialization and query failures using the public exception classes. Record connection names, operation identifiers, elapsed time, and row counts without exposing credentials or values. Handle transactions requiring retries at the application boundary.

SQLite examples and dialect-compilation checks cover distinct behavior from integration tests on a server. Test DDL, locking, identities, constraints, and cancellation against the deployment's backend. The core's optional real-backend fixtures live under Git-ignored `tests/real_database` and use independent credentials and configuration.

[Module index](README.md) · [Español](../es/dialects-and-production.md)
