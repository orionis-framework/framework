# Configure connections and execute SQL

## Choose and configure a backend

The stock application loads the `database` section from `config/database.py`. `BootstrapDatabase` extends the typed `Database` configuration with a default connection and six built-in entries. `DB_CONNECTION` selects `sqlite` by default. Configure the selected entry before booting. A bootstrap can also apply overrides with `app.withConfigDatabase(...)` while its configuration is mutable. The ports and environment keys below belong to the stock template. [Application template](../../../../config/database.py) · [Database configuration types](../../../foundation/config/database/__init__.py)

| Driver | Additional installation | Stock settings |
| --- | --- | --- |
| `sqlite` | Included through `aiosqlite` | `DB_DATABASE`, `DB_FOREIGN_KEYS`, `DB_BUSY_TIMEOUT`, `DB_JOURNAL_MODE`, `DB_SYNCHRONOUS` |
| `mysql` | `uv add 'orionis[mysql]'` | Port 3306, `DB_SOCKET`, `DB_CHARSET`, `DB_COLLATION`, `DB_STRICT`, `DB_ENGINE` |
| `pgsql` | `uv add 'orionis[pgsql]'` | Port 5432, `DB_SEARCH_PATH`, `DB_SSLMODE`, `DB_CHARSET` |
| `oracle` | `uv add 'orionis[oracle]'` | Port 1521, `DB_DSN`, `DB_TNS`, `DB_SID`, `DB_SERVICE_NAME`, `DB_ORACLE_THICK_MODE` |
| `sqlserver` | `uv add 'orionis[sqlserver]'` | Port 1433, `DB_ODBC_DRIVER`, `DB_ENCRYPT`, `DB_TRUST_SERVER_CERTIFICATE` |
| `redshift` | `uv add 'orionis[redshift]'` | Port 5439, TLS and AWS connector settings under `DB_REDSHIFT_*` |

`orionis[database]` installs all optional drivers. In a framework checkout, use `uv sync --extra pgsql` for a single extra. SQL Server also requires a system ODBC installation. The stock driver name is `ODBC Driver 18 for SQL Server`. Orionis exposes an async API for every backend. Oracle Thick and Redshift route their blocking database operations through worker threads. [Dependencies](../../../../pyproject.toml) · [Dialects and production](dialects-and-production.md)

### Addressing and session options

- **SQLite.** Set `DB_DATABASE` for the file path or use `:memory:`. The engine always derives its URL from the `database` field. The SQLite entity's `url`, filled by `DB_URL` or derived from the path, is informational. The stock path is `database/database.sqlite`, with a 5000 ms busy timeout, `DELETE` journaling, `NORMAL` synchronization, and foreign keys `OFF`. Enable `DB_FOREIGN_KEYS` when the application relies on enforcement. An in-memory database has one pooled physical connection with exclusive checkout.
- **Host-based drivers.** MySQL, PostgreSQL, SQL Server, and Redshift use separate host, port, database, and credential fields. The stock environment keys are `DB_HOST`, `DB_PORT`, `DB_DATABASE`, `DB_USERNAME`, and `DB_PASSWORD`. Passwords preserve whitespace and explicitly empty strings. Supply per-entry values in code when different named connections need different addresses or credentials.
- **Oracle addressing.** A DSN takes priority over a TNS name and both bypass host and port. Otherwise the SID takes priority over the service name. The stock config also exposes `DB_ENCODING` and `DB_NENCODING`. Use Thin mode by default. Set `DB_ORACLE_THICK_MODE=True` or configure `Oracle(thick_mode=True)` to enable Thick mode, and make Oracle Client libraries available before starting Python. Add the directory containing `oci.dll` to `PATH` on Windows or configure the system library search path, preferably with `ldconfig`, on Linux. Keep one Oracle mode for all connections in a process and restart workers when changing modes. [Oracle Client initialization](https://python-oracledb.readthedocs.io/en/stable/user_guide/initialization.html)
- **Prefixes and sessions.** `DB_PREFIX` and `DB_PREFIX_INDEXES` configure prefixes where the corresponding entity exposes them. Raw SQL uses the physical names you write. The stock template applies shared `DB_CHARSET` only to the selected driver among MySQL, PostgreSQL, and SQL Server. Orionis reapplies the application timezone when checking out MySQL, PostgreSQL, Oracle, or Redshift sessions. [Dialect implementation](../../dialect.py)

## Execute SQL in memory

Pass input data in a separate mapping using named `:param` placeholders. Table and column identifiers require application-controlled names, such as a value selected from an allowlist.

```python
import asyncio

from orionis.database import Connection


async def main() -> None:
    db = Connection("docs", {"driver": "sqlite", "database": ":memory:"})
    try:
        await db.statement(
            "CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT NOT NULL)"
        )
        values = {"body": "Hello"}
        affected = await db.execute("INSERT INTO notes (body) VALUES (:body)", values)
        rows = await db.select(
            "SELECT id, body FROM notes WHERE body = :body", values
        )
        assert affected == 1
        assert rows == [{"id": 1, "body": "Hello"}]
    finally:
        await db.disconnect()


asyncio.run(main())
```

| Direct connection method | Result |
| --- | --- |
| `select(query, bindings=None)` | A materialized list of dictionaries, empty when no rows match. Bindings apply to raw SQL. |
| `execute(sql, bindings=None)` | The driver's affected row count. Some operations and drivers cannot report a meaningful count. |
| `statement(sql, bindings=None)` | `True` after successful execution. Use it when the statement's result can be discarded. |
| `scalar(plan)` | The first column of the first row, or `None` if there are no rows. |
| `insert(plan)` | An `InsertResult` with `row_count` and an optional `last_insert_id` for a single row. |
| `update(plan)`, `delete(plan)` | The driver's row count. An update may count matched rows. |

`scalar()`, `insert()`, `update()`, and `delete()` receive ORM plans. A batch insert against a declared table rejects keys missing from that declaration. See the [API reference](api-reference.md) and [ORM query guide](../../../orm/docs/en/querying.md).

## Select a named connection in an application

Use `DB` once the application's providers have booted. This example assumes a registered `reporting` connection with a `notes` table.

```python
from orionis.support.facades import DB


async def find_note(body: str) -> dict[str, object] | None:
    reporting = DB.connection("reporting")
    return await reporting.table("notes").where("body", body).first()


async def count_notes() -> list[dict[str, object]]:
    return await DB.select("SELECT COUNT(*) AS total FROM notes", name="reporting")
```

`DB.connection("reporting")` returns a new gateway scoped to that name. Use `DB.table("notes", connection="reporting")` to select a connection for a single builder, or the `name` argument when calling `DB.select()`, `DB.execute()`, and `DB.statement()`. Per-call names take precedence over the gateway's name. When a call has no explicit or gateway name, it uses the active migration connection if present, or the manager's default. A table builder captures that selection when created. Reads and writes target the same selected connection. Choose a separate configured name explicitly to use a reader.

Inject `IConnectionManager` from `orionis.database.contracts` to work with the application's connection registry. `manager.connection(name)` caches a `Connection` per name. The object validates its driver at construction and creates the engine only when database access requires it. Keep use of a live async engine on its event loop.

- The typed stock configuration accepts the six built-in names. To add a custom name at runtime, call `manager.addConnection(name, config)` with a driver configuration dictionary. It validates the name and mapping type. Registered names are case-sensitive. When initialized from a mapping, the manager checks the exact configured default first, then falls back to its lowercase spelling.
- `hasConnection(name)` checks registration. `configFor(name)` exposes the registered configuration, which may contain credentials. `setDefaultName(name)` changes future selections that rely on the default. Set it during application setup.
- Replacing a configuration with `addConnection()` leaves the old cached connection serving until `await manager.disconnect(name)` evicts and disposes it. With no name, the manager evicts and attempts to dispose every cached connection. Stop work using those connections before disposing them. For a standalone `Connection`, use `await db.disconnect()` when its owner finishes.

## Diagnose failures

An unknown configured name raises `ConnectionNotFoundException` when resolved. An invalid driver raises `UnsupportedDriverException` when constructing a connection. A missing optional driver raises `MissingDatabaseDependencyException` when its engine initializes. Database execution errors converted into `QueryException` expose the connection name and a diagnostic label without SQL text, bound values, or the underlying driver message. Keep credentials and bindings out of application diagnostics too. [Exception types](../../exceptions.py)

[Module index](README.md) · [Transactions](transactions.md) · [Español](../es/connections.md)
