# Motores y operación en producción

Orionis compila planes de consulta estructurados mediante SQLAlchemy Core para el driver seleccionado. El motor determina el DDL disponible, las restricciones, el comportamiento de los bloqueos y la generación de identidades. Consulta [conexiones](connections.md) para la instalación y configuración y la [referencia de API](api-reference.md) para las firmas del compilador y la conexión.

## Drivers y modos de conexión

| Clave del driver | Conexión de la aplicación | Motor síncrono |
| --- | --- | --- |
| `sqlite` | `aiosqlite`, incluido con Orionis | `sqlite3` de Python |
| `mysql` | `aiomysql` para MySQL y MariaDB | `pymysql` |
| `pgsql` | `asyncpg` | `psycopg2` |
| `oracle` | `oracledb` en modo Thin predeterminado o Thick en un hilo de trabajo | `oracledb` |
| `sqlserver` | `aioodbc` con un controlador ODBC del sistema | `pyodbc` con el mismo controlador |
| `redshift` | `redshift-connector` en un hilo de trabajo con `sqlalchemy-redshift` | El mismo conector y dialecto |

PostgreSQL aplica `charset`, `search_path` y `sslmode` configurados en ambas rutas. El motor síncrono del [almacén de tareas del planificador](../../../console/docs/es/task-scheduling.md) también recibe estas opciones. MySQL instala la codificación, la intercalación y el modo SQL configurados en las sesiones nuevas. Oracle admite nombre de servicio, SID, DSN o alias TNS. El modo Thick requiere las bibliotecas de Oracle Client y comparte el modo del driver en todo el proceso.

La plantilla de SQL Server establece `DB_ENCRYPT=yes` y `DB_TRUST_SERVER_CERTIFICATE=True`. Configura la verificación de certificados según la política de confianza del despliegue. El extra de Python y el controlador ODBC del sistema son dependencias distintas. Al configurar el pool o el transporte, usa los ajustes documentados por driver. [Configuración de base de datos incluida](../../../../config/database.py)

## Inspeccionar el SQL y elegir tipos compatibles

En SQL Server, el constructor de consultas lee el número de filas afectadas
en la misma conexión justo después de cada `UPDATE` o `DELETE` planificado.
Esto añade una consulta y devuelve la cuenta de la sentencia original incluso
con `SET NOCOUNT ON` o un trigger `AFTER` que modifica otras filas.

`Connection.toSql(plan)` renderiza un SELECT con el dialecto y prefijo configurados sin abrir una conexión. Los constructores de consultas también exponen `toSql()`. Usa el valor predeterminado `literal_binds=False` para el diagnóstico. `literal_binds=True` puede exponer valores enlazados y falla con tipos que carecen de representación literal.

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

El ejemplo verifica la generación de la sugerencia de bloqueo para actualización en SQL Server. Los bloqueos compartidos se compilan como `WITH (HOLDLOCK, ROWLOCK)` y los de actualización como `WITH (UPDLOCK, ROWLOCK)`. Comprueba la duración del bloqueo y la contención en una transacción del servidor de destino. La [guía de transacciones](transactions.md) explica quién controla la conexión.

El SQL tipado depende tanto de los tipos registrados en el compilador como del dialecto. Las fábricas `strictArray()`, `numericCommon()`, `matchType()` y `schemaType()` del blueprint declaran descriptores, pero el compilador lanza `QueryException` al generar sus tipos SQL. Para DDL que requiere un tipo nativo sin correspondencia, usa una migración con SQL del motor.

Oracle emite `Identity()` al declarar `.autoIncrement()` de forma explícita. El compilador de SQL Server conserva las claves primarias enteras asignadas por el cliente si no se solicita `.autoIncrement()`. SQLite usa `INTEGER` en una clave primaria de tipo entero grande y autoincremental para aplicar el comportamiento de rowid. Elige y verifica la estrategia de identidad antes de desplegar migraciones.

## Zonas horarias de sesión y almacenamiento temporal

Cada vez que se adquiere una conexión, PostgreSQL, MySQL, Oracle y Redshift usan la zona horaria activa de `config/app.py`. MySQL requiere las tablas de zonas horarias del servidor para una zona IANA como `America/Bogota`. Con la zona `UTC`, Orionis configura el desplazamiento `+00:00`. SQLite y SQL Server siguen las reglas de sus propios relojes. `CURRENT_TIMESTAMP` de SQLite devuelve UTC.

- **PostgreSQL.** `TIMESTAMP WITH TIME ZONE` representa un instante. Un cliente externo lo muestra según su zona horaria de sesión.
- **MySQL y MariaDB.** El compilador emite `TIME(6)`, `DATETIME(6)` y `TIMESTAMP(6)` para `Time`, `DateTime` y `StrictTimestamp`. Desde MySQL 8.0.19, `StrictTimestamp(timezone=True)` escribe con desplazamientos y lee o filtra por época Unix. Distingue ambas ocurrencias de una hora repetida, como `2026-11-01T01:30:00-04:00` y `2026-11-01T01:30:00-05:00` en `America/New_York`. Las versiones anteriores de MySQL y MariaDB escriben la hora local y pueden perder esa distinción. Al leer `TIMESTAMP` por SQL directo, el driver de MySQL devuelve la hora de la sesión sin desplazamiento. `UNIX_TIMESTAMP(columna)` permite obtener el instante.
- **Oracle.** `StrictTimestamp(timezone=True)` usa `TIMESTAMP WITH TIME ZONE` y conserva el instante y el desplazamiento numérico con precisión de microsegundos. Las lecturas tipadas expresan el instante en la zona de la aplicación. `DateTime` usa `DATE` de Oracle y guarda la hora local de la aplicación con precisión de segundos.
- **SQL Server.** `StrictTimestamp` se compila como el tipo nativo `TIMESTAMP`/rowversion. Para guardar fechas y horas de calendario, usa `DateTime`.

Consulta el [catálogo de tipos y restricciones del ORM](../../../orm/docs/es/schema-and-type-reference.md) y los [valores predeterminados de esquema](schema.md) para las declaraciones.

## Amazon Redshift

La interfaz asíncrona reserva un hilo de trabajo por cada conexión Core de Redshift adquirida. Las consultas, el almacenamiento de resultados y el control de transacciones pasan por ese hilo. Cuando se cancela el llamador, se espera a que termine el trabajo en curso antes de liberar los recursos. El servidor puede completar una sentencia antes de devolver el control.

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

La verificación TLS usa `verify-full` de forma predeterminada y también admite `verify-ca`. `DB_REDSHIFT_TIMEOUT=null` desactiva el tiempo límite del socket. Para IAM, configura `DB_REDSHIFT_IAM`, `DB_REDSHIFT_REGION`, `DB_REDSHIFT_CLUSTER_IDENTIFIER` y `DB_REDSHIFT_DB_USER` según el despliegue. El ajuste opcional `DB_REDSHIFT_PROFILE` selecciona un perfil de AWS. En su ausencia, el conector usa su cadena de credenciales. Para Redshift Serverless, usa `DB_REDSHIFT_IS_SERVERLESS`, `DB_REDSHIFT_SERVERLESS_WORK_GROUP` y `DB_REDSHIFT_SERVERLESS_ACCT_ID`.

| Capacidad | Comportamiento de la aplicación |
| --- | --- |
| Transacciones sin savepoints | Usa un solo nivel transaccional. |
| SELECT sin bloqueos de fila | `lockForUpdate()` y `sharedLock()` lanzan `QueryException` al compilar, también en planes anidados o agregados. |
| DML sin `RETURNING` | Una identidad generada por el servidor y omitida en la inserción queda ausente de `last_insert_id`. |
| `IDENTITY(1,1)` nativa | `.autoIncrement()` declara una identidad. Asigna una clave desde el cliente cuando se necesite de inmediato. |
| Sin índices tradicionales | Omite declaraciones de índices. |
| Claves primarias, únicas y foráneas informativas | Asegura la unicidad o las reglas referenciales en otra capa si son necesarias para la aplicación. |

`supportsUniqueConstraints()` devuelve `False` para Redshift. La caché, las sesiones y las colas con almacenamiento en base de datos, las migraciones del esquema de autorización, los seeders con seguimiento y el almacén de tareas del planificador lo rechazan porque dependen de restricciones efectivas o índices.

`db:show`, `db:table` y `db:wipe` manejan catálogos y nombres calificados de Redshift. Las métricas de tamaño usan bloques de 1 MiB de `SVV_TABLE_INFO`. Con permisos limitados o tablas vacías, el tamaño puede quedar sin determinar. Los detalles de restricciones describen las declaraciones del catálogo.

## Gestionar conexiones y verificar despliegues

Una conexión independiente tiene su propio ciclo de vida. Ciérrala con `await connection.disconnect()`. Deja que la aplicación cierre las conexiones administradas y coordina a los consumidores antes de desconectar un motor compartido. La guía de [conexiones](connections.md) describe la limpieza del gestor y la de [transacciones](transactions.md) explica la adquisición y la cancelación.

Los métodos de lectura materializan resultados completos. Para lecturas grandes, selecciona las columnas necesarias, filtra y pagina. Divide escrituras grandes en lotes apropiados para el despliegue. Las inserciones parametrizadas por lotes en PostgreSQL cuentan las filas que devuelve `RETURNING 1`, por lo que el total puede diferir del tamaño de entrada cuando un trigger omite una fila. El SQL directo cachea hasta 256 textos analizados y enlaza por separado los valores de cada ejecución.

Distingue los fallos de inicialización del driver y los de consulta mediante las excepciones públicas. Registra nombres de conexión, identificadores de operaciones, tiempos y recuentos de filas sin exponer credenciales ni valores. Gestiona los reintentos de transacciones en la aplicación.

Los ejemplos SQLite y las comprobaciones de compilación cubren comportamientos distintos de los que verifica una prueba de integración con servidor. Verifica el DDL, los bloqueos, las identidades, las restricciones y la cancelación en el motor de destino. Las pruebas opcionales con motores reales del núcleo viven en `tests/real_database`, que Git ignora y que usa configuración y credenciales independientes.

[Índice del módulo](README.md) · [English](../en/dialects-and-production.md)
