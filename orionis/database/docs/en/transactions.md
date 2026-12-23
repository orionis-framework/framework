# Transactions and concurrency

## Commit and roll back a unit of work

Use `async with connection.transaction():` to run several operations atomically on a single connection. The context commits on normal exit and rolls back if an exception escapes, including cancellation raised in the body. Catch exceptions outside the block whose work you want to roll back. If the body handles an error and exits normally, the context attempts to commit.

A root transaction checks out a physical connection and holds it until the root settles. Nested calls in the same task use savepoints and end the innermost level on commit or rollback. The outer transaction still determines whether released savepoint changes persist. Redshift rejects nesting with `TransactionException`.

```python
import asyncio

from orionis.database import Connection, TransactionException


async def main() -> None:
    db = Connection("tx", {"driver": "sqlite", "database": ":memory:"})
    try:
        await db.statement("CREATE TABLE events (name TEXT NOT NULL)")

        async with db.transaction():
            assert db.inTransaction()
            await db.execute("INSERT INTO events VALUES (:name)", {"name": "outer"})

            try:
                async with db.transaction():
                    await db.execute(
                        "INSERT INTO events VALUES (:name)", {"name": "inner"}
                    )
                    raise ValueError("discard inner work")
            except ValueError:
                pass

            child = asyncio.create_task(db.select("SELECT name FROM events"))
            try:
                await child
            except TransactionException:
                pass
            else:
                raise AssertionError("The child must not use the parent's transaction")

        assert not db.inTransaction()
        assert await db.select("SELECT name FROM events") == [{"name": "outer"}]
    finally:
        await db.disconnect()


asyncio.run(main())
```

Each operation outside an explicit transaction uses a temporary transaction. It commits on success or rolls back on failure before releasing its checkout. Within an explicit transaction, operations reuse that checkout and leave control of the transaction to its owner. See [Connections](connections.md).

## Keep the same task and connection

Transaction state belongs to a connection object and its owning asyncio task. A child task can inherit a reference to an active transaction, and using that connection in the child while the parent transaction is active raises `TransactionException`. `db.inTransaction()` reports whether the **current** task owns an active level. A child can use the connection independently once the inherited transaction has settled. Run queries and public transaction-control calls sequentially in the owning task. `asyncio.gather()` and `asyncio.create_task()` can move a coroutine into a child task.

The ORM's pagination count and page query run sequentially inside a transaction. Outside a transaction, independent operations may use separate pooled connections and pagination can run both steps concurrently. In-memory SQLite has one physical connection and serializes independent checkouts. [ORM queries](../../../orm/docs/en/querying.md)

In a booted application, use `async with DB.transaction():` with the default connection. For a named transaction, keep a gateway scoped to that name for both the context and the statements. This example assumes the registered `reporting` connection has the `notes` table.

```python
from orionis.support.facades import DB


async def add_note(body: str) -> None:
    reporting = DB.connection("reporting")
    async with reporting.transaction():
        await reporting.execute(
            "INSERT INTO notes (body) VALUES (:body)", {"body": body}
        )
```

Entering `DB.transaction("reporting")` does not change the connection chosen by later unnamed `DB` calls. Use the scoped gateway or pass the same name to each call. Orionis transactions do not span multiple named connections.

For manual control, use `await db.begin()`, `await db.commit()`, and `await db.rollback()`. The facade and its gateway use `beginTransaction(name=None)`, `commit(name=None)`, and `rollback(name=None)`, all awaited. Committing or rolling back with no active level raises `TransactionException`. Prefer the context manager to keep failure and cancellation cleanup with the transaction. [API reference](api-reference.md)

## Cancellation, cleanup, and driver limits

- Waiting for a pooled connection remains cancellable. After a commit or rollback is submitted, Orionis waits for the operation to settle before propagating cancellation and releases or invalidates the connection as appropriate. Oracle Thin execution and the worker-backed drivers also drain pending I/O before releasing the session. The server may finish an operation even if the caller is cancelled.
- If `COMMIT` was submitted, the changes may persist even when the caller receives `CancelledError`. Check the durable outcome before retrying an operation that was committing.
- If ordinary rollback or cleanup fails while an exception is escaping the block, Orionis keeps the body's exception primary and reports secondary errors through the failure runtime. SQLAlchemy diagnostics are redacted before reporting. A transaction-control failure can raise `TransactionException`, and a failure releasing a settled checkout can raise `QueryException`.
- Keep transactions short. A database-backed queue dispatch stored by the owning task on that same connection joins its transaction. A Redis dispatch or an external HTTP request is outside it. Database-queue reservations and any work outside the SQL connection have their own lifecycle. [Queue drivers](../../../queues/docs/en/drivers-and-configuration.md)
- DDL and savepoint behavior are backend-specific. Test a migration's failure path on its target engine before relying on DDL rollback. [Migrations and seeders](migrations-and-seeders.md)

[Module index](README.md) · [Connection](../../connection.py) · [Transaction context](../../transaction.py) · [Español](../es/transactions.md)
