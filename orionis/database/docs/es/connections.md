# Configurar conexiones y ejecutar SQL

## Elegir y configurar un motor

La aplicación de la plantilla carga la sección `database` desde `config/database.py`. `BootstrapDatabase` amplía la configuración tipada `Database` con una conexión predeterminada y seis entradas incorporadas. `DB_CONNECTION` selecciona `sqlite` por defecto. Configura la entrada elegida antes del arranque. El bootstrap también puede aplicar opciones con `app.withConfigDatabase(...)` mientras la configuración sea modificable. Los puertos y las variables de entorno de la tabla son los de la plantilla. [Plantilla de aplicación](../../../../config/database.py) · [Tipos de configuración](../../../foundation/config/database/__init__.py)

| Driver | Instalación adicional | Opciones de la plantilla |
| --- | --- | --- |
| `sqlite` | Incluido mediante `aiosqlite` | `DB_DATABASE`, `DB_FOREIGN_KEYS`, `DB_BUSY_TIMEOUT`, `DB_JOURNAL_MODE`, `DB_SYNCHRONOUS` |
| `mysql` | `uv add 'orionis[mysql]'` | Puerto 3306, `DB_SOCKET`, `DB_CHARSET`, `DB_COLLATION`, `DB_STRICT`, `DB_ENGINE` |
| `pgsql` | `uv add 'orionis[pgsql]'` | Puerto 5432, `DB_SEARCH_PATH`, `DB_SSLMODE`, `DB_CHARSET` |
| `oracle` | `uv add 'orionis[oracle]'` | Puerto 1521, `DB_DSN`, `DB_TNS`, `DB_SID`, `DB_SERVICE_NAME`, `DB_ORACLE_THICK_MODE` |
| `sqlserver` | `uv add 'orionis[sqlserver]'` | Puerto 1433, `DB_ODBC_DRIVER`, `DB_ENCRYPT`, `DB_TRUST_SERVER_CERTIFICATE` |
| `redshift` | `uv add 'orionis[redshift]'` | Puerto 5439, TLS y opciones del conector AWS bajo `DB_REDSHIFT_*` |

`orionis[database]` instala todos los drivers opcionales. En un checkout del framework se puede usar `uv sync --extra pgsql` para instalar un extra concreto. SQL Server también requiere ODBC en el sistema. La plantilla selecciona `ODBC Driver 18 for SQL Server`. Orionis expone una API asíncrona para todos los motores. Oracle Thick y Redshift ejecutan las operaciones bloqueantes de base de datos en hilos de trabajo. [Dependencias](../../../../pyproject.toml) · [Dialectos y producción](dialects-and-production.md)

### Direcciones y opciones de sesión

- **SQLite.** Define `DB_DATABASE` con la ruta al archivo o con `:memory:`. El motor siempre deriva su URL del campo `database`. La propiedad `url` de la entidad SQLite, tomada de `DB_URL` o derivada de la ruta, es informativa. La ruta de la plantilla es `database/database.sqlite`, con espera de bloqueo de 5000 ms, journal `DELETE`, sincronización `NORMAL` y claves foráneas `OFF`. Activa `DB_FOREIGN_KEYS` cuando la aplicación depende de su comprobación. Una base en memoria dispone de una conexión física en el pool y la presta de forma exclusiva.
- **Drivers con host.** MySQL, PostgreSQL, SQL Server y Redshift usan campos separados para host, puerto, base y credenciales. Las variables de la plantilla son `DB_HOST`, `DB_PORT`, `DB_DATABASE`, `DB_USERNAME` y `DB_PASSWORD`. La contraseña conserva espacios y cadenas explícitamente vacías. Configura los valores por entrada en el código si las conexiones requieren direcciones o credenciales distintas.
- **Dirección de Oracle.** Un DSN tiene prioridad sobre un nombre TNS y ambos sustituyen a host y puerto. En su ausencia, el SID tiene prioridad sobre el nombre de servicio. La plantilla también expone `DB_ENCODING` y `DB_NENCODING`. El modo predeterminado es Thin. Define `DB_ORACLE_THICK_MODE=True` o configura `Oracle(thick_mode=True)` para activar Thick y habilita las bibliotecas de Oracle Client antes de iniciar Python. Añade a `PATH` el directorio que contiene `oci.dll` en Windows o configura la búsqueda de bibliotecas, preferiblemente con `ldconfig`, en Linux. Usa un solo modo de Oracle por proceso y reinicia los procesos cuando cambies de modo. [Inicialización de Oracle Client](https://python-oracledb.readthedocs.io/en/stable/user_guide/initialization.html)
- **Prefijos y sesiones.** `DB_PREFIX` y `DB_PREFIX_INDEXES` configuran prefijos en las entidades que exponen esos campos. El SQL directo usa los nombres físicos escritos en la sentencia. La plantilla aplica `DB_CHARSET` solo al driver seleccionado entre MySQL, PostgreSQL y SQL Server. Orionis vuelve a aplicar la zona horaria de la aplicación al prestar una sesión de MySQL, PostgreSQL, Oracle o Redshift. [Implementación de dialectos](../../dialect.py)

## Ejecutar SQL en memoria

Pasa los datos de entrada en un diccionario separado mediante marcadores `:param` con nombre. Para los identificadores de tablas o columnas, usa nombres controlados por la aplicación, por ejemplo, de una lista permitida.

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

| Método de la conexión directa | Resultado |
| --- | --- |
| `select(query, bindings=None)` | Lista materializada de diccionarios, vacía si ninguna fila coincide. Los parámetros enlazados se aplican al SQL directo. |
| `execute(sql, bindings=None)` | Número de filas afectadas que comunica el driver. Algunas operaciones y drivers carecen de un recuento significativo. |
| `statement(sql, bindings=None)` | `True` después de ejecutar correctamente. Úsalo cuando puedas descartar el resultado de la sentencia. |
| `scalar(plan)` | Primera columna de la primera fila, o `None` si no hay filas. |
| `insert(plan)` | Un `InsertResult` con `row_count` y un posible `last_insert_id` para una sola fila. |
| `update(plan)`, `delete(plan)` | Recuento del driver. Una actualización puede contar las filas que cumplen el filtro. |

`scalar()`, `insert()`, `update()` y `delete()` reciben planes del ORM. Una inserción por lotes sobre una tabla declarada rechaza las claves ausentes de esa declaración. Consulta la [referencia de API](api-reference.md) y la [guía de consultas del ORM](../../../orm/docs/es/querying.md).

## Seleccionar una conexión en la aplicación

Usa `DB` cuando hayan arrancado los proveedores de la aplicación. Este ejemplo presupone una conexión registrada con nombre `reporting` y una tabla `notes`.

```python
from orionis.support.facades import DB


async def find_note(body: str) -> dict[str, object] | None:
    reporting = DB.connection("reporting")
    return await reporting.table("notes").where("body", body).first()


async def count_notes() -> list[dict[str, object]]:
    return await DB.select("SELECT COUNT(*) AS total FROM notes", name="reporting")
```

`DB.connection("reporting")` devuelve un gateway nuevo asociado a ese nombre. Usa `DB.table("notes", connection="reporting")` para elegir la conexión de un solo constructor de consultas, o el argumento `name` en `DB.select()`, `DB.execute()` y `DB.statement()`. El nombre de la llamada tiene prioridad sobre el del gateway. Si no se especifica ninguno, la llamada usa la conexión de la migración activa cuando existe o la predeterminada del gestor. Un constructor para tabla fija la selección al crearse. Las lecturas y escrituras usan la misma conexión seleccionada. Para usar una réplica de lectura, indica explícitamente su nombre registrado.

Inyecta `IConnectionManager` desde `orionis.database.contracts` para acceder al registro de conexiones de la aplicación. `manager.connection(name)` conserva una `Connection` por nombre. El objeto valida el driver al construirse y crea el motor cuando una operación requiere acceso a la base. Mantén un motor asíncrono activo en su bucle de eventos.

- La configuración tipada de la plantilla admite los seis nombres incorporados. Para añadir un nombre propio en ejecución, llama a `manager.addConnection(name, config)` con un diccionario de configuración del driver. El método valida el nombre y el tipo del diccionario. Los nombres registrados distinguen mayúsculas y minúsculas. Cuando recibe un diccionario al inicializarse, el gestor comprueba primero el nombre predeterminado exacto y, como alternativa, el nombre en minúsculas.
- `hasConnection(name)` comprueba el registro. `configFor(name)` expone la configuración registrada, que puede contener credenciales. `setDefaultName(name)` cambia las selecciones futuras que usan la conexión predeterminada. Configúralo durante el arranque de la aplicación.
- Reemplazar una configuración con `addConnection()` conserva la conexión anterior en la caché hasta que `await manager.disconnect(name)` la retira y libera su motor. Sin nombre, el gestor retira todas las conexiones de la caché e intenta liberar sus motores. Espera a que termine el trabajo que las usa antes de liberarlas. En una `Connection` independiente, llama a `await db.disconnect()` al terminar.

## Diagnosticar errores

Resolver un nombre desconocido genera `ConnectionNotFoundException`. Un driver inválido genera `UnsupportedDriverException` al construir la conexión. Un driver opcional ausente genera `MissingDatabaseDependencyException` cuando se inicializa el motor. Los errores de ejecución convertidos en `QueryException` muestran el nombre de la conexión y una etiqueta de diagnóstico sin incluir el SQL, los valores enlazados ni el mensaje original del driver. Mantén las credenciales y los datos enlazados fuera de los diagnósticos de la aplicación. [Tipos de excepción](../../exceptions.py)

[Índice del módulo](README.md) · [Transacciones](transactions.md) · [English](../en/connections.md)
