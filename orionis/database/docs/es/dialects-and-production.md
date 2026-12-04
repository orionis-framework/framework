# Motores y operación en producción

La API de consultas es común, pero no todos los motores ofrecen las mismas capacidades. Usa tipos y operaciones compatibles con el destino y verifica migraciones contra ese motor. SQLite es útil para ejemplos aislados; no demuestra comportamiento de locks, identidades o DDL de un servidor diferente.

## Conexiones de servidor

PostgreSQL aplica `charset`, `search_path` y `sslmode` a sus rutas async y sync. La primera usa `asyncpg`; la segunda, utilizada también por el job store del scheduler, usa `psycopg2`. El search path no debe perderse al configurar tareas persistentes. MySQL expone charset, collation, modo estricto y engine. Oracle permite servicio, SID, DSN o TNS; SQL Server requiere un driver ODBC disponible en el sistema además del extra Python.

Las opciones TLS tienen consecuencias reales. La plantilla de SQL Server incluye `DB_TRUST_SERVER_CERTIFICATE=True`; adapta ese valor a tu política de validación de certificados antes de producción. No publiques credenciales en manuales de aplicación, logs ni repositorios. Las opciones de pool dependen del dialecto y configuración efectiva; no presupongas variables `DB_POOL_*` inexistentes.

Las sesiones de PostgreSQL, MySQL, Oracle y Redshift usan la zona configurada en `config/app.py`. Para usar una zona IANA como `America/Bogota` en MySQL, el servidor debe tener cargadas sus tablas de zonas horarias. La configuración `UTC` funciona con el desplazamiento `+00:00`.

PostgreSQL `TIMESTAMP WITH TIME ZONE` y MySQL `TIMESTAMP` representan un instante. Al consultarlo desde un cliente SQL externo, la hora que muestra depende de la zona horaria de esa sesión.

En MySQL 8.0.19 y posteriores, una columna tipada `StrictTimestamp(timezone=True)` conserva los dos instantes de una hora repetida y sus microsegundos. Por ejemplo, `2026-11-01T01:30:00-04:00` y `2026-11-01T01:30:00-05:00` se leen y filtran por separado en `America/New_York`. En MySQL anterior a 8.0.19 y MariaDB, la escritura usa la hora local y puede perder esa distinción. Al leer un `TIMESTAMP` con SQL directo, el driver devuelve la hora local sin desplazamiento. `UNIX_TIMESTAMP(columna)` recupera el instante.

En MySQL, el framework crea las columnas `Time`, `DateTime` y `StrictTimestamp` como `TIME(6)`, `DATETIME(6)` y `TIMESTAMP(6)` para conservar microsegundos.

En Oracle, `StrictTimestamp(timezone=True)` usa `TIMESTAMP WITH TIME ZONE` y conserva el instante, los microsegundos y el desplazamiento numérico de la aplicación en esa fecha. Las lecturas tipadas devuelven la hora de la aplicación con el desplazamiento correspondiente a esa fecha. Las columnas `DateTime` de Oracle usan `DATE` con precisión de segundos y guardan la hora local de la aplicación.

SQLite y SQL Server carecen de una zona de sesión equivalente. Las funciones nativas de SQL y los defaults que ejecuta el servidor siguen las reglas del motor. Por ejemplo, `CURRENT_TIMESTAMP` en SQLite produce UTC.

## Amazon Redshift

Redshift utiliza el conector oficial `redshift-connector` y `sqlalchemy-redshift`; no se trata como PostgreSQL a través de asyncpg. Configuración básica:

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

`verify-full` es el valor predeterminado; también se admite `verify-ca`. `DB_REDSHIFT_TIMEOUT=null` desactiva el timeout de socket. IAM añade `DB_REDSHIFT_IAM`, `DB_REDSHIFT_REGION`, `DB_REDSHIFT_CLUSTER_IDENTIFIER`, `DB_REDSHIFT_DB_USER` y opcionalmente `DB_REDSHIFT_PROFILE`. Sin perfil explícito, el conector usa su cadena de credenciales. Serverless añade `DB_REDSHIFT_IS_SERVERLESS`, `DB_REDSHIFT_SERVERLESS_WORK_GROUP` y `DB_REDSHIFT_SERVERLESS_ACCT_ID`.

El conector es síncrono; Orionis ejecuta conexión, queries, resultados y control transaccional en un worker reservado por conexión Core adquirida. Consultas independientes pueden utilizar distintos workers; una transacción conserva el suyo. Cancelar espera la operación en curso antes de limpiar recursos y no garantiza cancelar trabajo en el servidor.

| Capacidad Redshift | Consecuencia |
|---|---|
| Sin savepoints | No anidar transacciones. |
| Sin locks de fila SELECT | `lockForUpdate()` y `sharedLock()` fallan con `QueryException` al ejecutar, también en planes anidados/agregados. |
| Sin DML `RETURNING` | Una identidad generada omitida no se devuelve en `last_insert_id`. |
| `IDENTITY(1,1)` | `autoIncrement()` puede crear identidad nativa, pero un modelo que necesite conocer su clave debe usar una clave generada por el cliente. |
| Sin índices tradicionales | Evitar declaraciones de índices. |
| PK/unique/FK informativas | No basar exclusión mutua o unicidad en esas declaraciones. |

`supportsUniqueConstraints()` devuelve `False`. Cache database, sesiones database, colas database, seeders registrados y job store database del scheduler rechazan Redshift: necesitan unicidad impuesta y, en el scheduler, índices. Estas restricciones no impiden usar Redshift para consultas analíticas y modelos compatibles.

## Diagnóstico, recursos y volumen

`db:show`, `db:table` y `db:wipe` conocen catálogos de Redshift y nombres calificados. Las métricas de tamaño usan bloques asignados de 1 MB; permisos limitados o tablas vacías pueden dejar tamaño desconocido. Las restricciones mostradas son declaraciones, no garantías de enforcement.

Los engines son perezosos y reutilizables. Cierra una conexión directa cuando termines; deja que el ciclo de aplicación cierre las conexiones administradas. `disconnect(name=None)` del gestor cierra todas las cacheadas; con nombre, solamente la seleccionada. No desconectes un servicio compartido mientras otras tareas lo usan.

Al cerrar todas las conexiones administradas, el gestor intenta cerrar cada conexión cacheada aunque una falle. Conserva la cancelación si existe o, en su ausencia, el primer fallo de cierre, y comunica los adicionales al sistema central. Los cierres concurrentes de una conexión bloqueante adquirida o de su worker comparten la finalización y esperan la limpieza por cancelación antes de volver.

Las lecturas materializan resultados completos. Aplica filtros, selección de columnas y paginación; no diseñes un exportador masivo suponiendo streaming de cursores. Divide escrituras grandes y considera que cada lote ocupa memoria. Para errores, diferencia configuración/driver de SQL fallido; conserva métricas de latencia, número de filas y operación de negocio sin exponer datos enlazados. No hay en esta capa garantía general de reintento automático de transacciones.

Las operaciones independientes usan contextos `engine.begin()` y liberan su conexión después de cada llamada; una transacción conserva la conexión hasta terminar sus niveles. El SQL crudo parseado se reutiliza con una caché LRU de 256 textos, sin convertir valores variables en SQL interpolado. En PostgreSQL, los inserts por lotes cuentan filas devueltas por `RETURNING`, incluidas las diferencias cuando un trigger omite una fila de entrada.

Las campañas con credenciales/servidores reales pertenecen a `tests/real_database`, un área local ignorada por Git, con configuración independiente de `.env`. Su existencia o referencias históricas no demuestran una ejecución actual. Cambiar `DB_CONNECTION` tampoco convierte los tests SQLite en pruebas de todos los motores. Valida por separado driver, SQL, DDL, tipos, cancelación y limpieza en cada destino.
