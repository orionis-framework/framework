# Transacciones y concurrencia

## Confirmar y revertir una unidad de trabajo

Usa `async with connection.transaction():` para ejecutar varias operaciones de forma atómica en una sola conexión. El contexto confirma al salir normalmente y revierte si escapa una excepción, incluida la cancelación lanzada dentro del bloque. Captura la excepción fuera del bloque cuyo trabajo quieras revertir. Si el cuerpo maneja el error y termina normalmente, el contexto intenta confirmar.

Una transacción raíz toma prestada una conexión física y la conserva hasta que termina la transacción. Las aperturas anidadas en la misma tarea usan puntos de guardado (savepoints). Cada confirmación o reversión termina el nivel más interno. La transacción exterior determina si persisten los cambios del punto de guardado liberado. Redshift rechaza el anidamiento con `TransactionException`.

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

Cada operación fuera de una transacción explícita usa una transacción temporal. Confirma si termina bien o revierte si falla, antes de devolver la conexión al pool. Dentro de una transacción explícita, las operaciones reutilizan la conexión prestada y dejan el control de la transacción a su propietario. Consulta [conexiones](connections.md).

## Conservar la tarea y la conexión

El estado de una transacción pertenece a un objeto de conexión y a la tarea de asyncio que la abrió. Una tarea hija puede heredar la referencia a una transacción activa. Usar esa conexión en la tarea hija mientras la transacción de su padre está activa genera `TransactionException`. `db.inTransaction()` indica si la tarea **actual** posee un nivel activo. Una tarea hija puede usar la conexión de forma independiente después de que finalice la transacción heredada. Ejecuta las consultas y el control de la transacción en secuencia dentro de la tarea propietaria. `asyncio.gather()` y `asyncio.create_task()` pueden ejecutar la corrutina en una tarea hija.

La paginación del ORM hace el recuento y la lectura de la página en secuencia dentro de una transacción. Fuera de ella, las operaciones independientes pueden usar distintas conexiones del pool y la paginación puede realizar ambos pasos en paralelo. SQLite en memoria tiene una conexión física y serializa los préstamos independientes. [Consultas del ORM](../../../orm/docs/es/querying.md)

En una aplicación iniciada, usa `async with DB.transaction():` con la conexión predeterminada. Para una transacción con nombre, usa el mismo gateway con nombre para el contexto y para las sentencias. Este ejemplo presupone una conexión registrada `reporting` con una tabla `notes`.

```python
from orionis.support.facades import DB


async def add_note(body: str) -> None:
    reporting = DB.connection("reporting")
    async with reporting.transaction():
        await reporting.execute(
            "INSERT INTO notes (body) VALUES (:body)", {"body": body}
        )
```

Entrar en `DB.transaction("reporting")` no modifica la conexión que eligen las llamadas posteriores a `DB` sin nombre. Usa el gateway seleccionado o pasa el mismo nombre a cada llamada. Las transacciones de Orionis se limitan a una conexión.

Para el control manual, usa `await db.begin()`, `await db.commit()` y `await db.rollback()`. La fachada y su gateway exponen `beginTransaction(name=None)`, `commit(name=None)` y `rollback(name=None)`, todos con `await`. Confirmar o revertir sin un nivel activo genera `TransactionException`. Prefiere el contexto asíncrono para que la propia transacción gestione el trabajo de limpieza ante fallos y cancelaciones. [Referencia de API](api-reference.md)

## Cancelación, limpieza y límites del motor

- La espera para obtener una conexión del pool sigue siendo cancelable. Una vez enviada una confirmación o reversión, Orionis espera a que termine antes de propagar la cancelación y libera o invalida la conexión según corresponda. Oracle Thin y los drivers con hilos también esperan a que termine la E/S pendiente antes de liberar la sesión. El servidor puede completar una operación aunque se cancele al llamador.
- Si ya se envió `COMMIT`, los cambios pueden persistir aunque el llamador reciba `CancelledError`. Comprueba el resultado persistido antes de reintentar una operación que se estaba confirmando.
- Si la reversión o la limpieza falla con una excepción ordinaria mientras escapa otra excepción del bloque, Orionis conserva como principal la excepción del cuerpo e informa de los errores secundarios mediante el sistema central de fallos. Se ocultan los detalles de SQLAlchemy antes de informar. Un fallo de control de la transacción puede generar `TransactionException`. Un fallo al devolver una conexión cuya transacción ya terminó puede generar `QueryException`.
- Mantén las transacciones breves. Una publicación en una cola de base de datos participa en la transacción si la tarea propietaria la guarda en la misma conexión. Una publicación en Redis o una petición HTTP externa quedan fuera de ella. Las reservas de la cola y el trabajo externo a la conexión SQL tienen su propio ciclo de vida. [Drivers de colas](../../../queues/docs/es/drivers-and-configuration.md)
- El DDL y los puntos de guardado dependen del motor. Verifica la ruta de fallo de una migración en su motor de destino antes de confiar en la reversión del DDL. [Migraciones y seeders](migrations-and-seeders.md)

[Índice del módulo](README.md) · [Conexión](../../connection.py) · [Contexto de transacción](../../transaction.py) · [English](../en/transactions.md)
