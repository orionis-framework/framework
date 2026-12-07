# Migraciones y seeders

Las migraciones aplican y revierten cambios de esquema. Los seeders insertan datos de la aplicación y registran qué archivos se han ejecutado. Consulta las importaciones y firmas de los servicios en la [referencia de API](api-reference.md).

## Generar archivos y conservar sus nombres

Ejecuta los generadores desde la raíz de la aplicación.

```shell
python -B reactor make:database-migration create_flags
python -B reactor make:database-seeder default_flags
```

De forma predeterminada escriben en `database/migrations` y `database/seeders`. Las rutas de aplicación correspondientes son `database_migrations` y `database_seeders`. Los generadores añaden al nombre un prefijo `m` o `s` y una marca de tiempo de la zona horaria de la aplicación. El generador de seeders también añade el sufijo `_seeder` al nombre de archivo. [Generadores de consola](../../../console/docs/es/built-in-commands.md)

Cada servicio descubre recursivamente módulos de Python importables en su ruta configurada y ejecuta los pasos en orden lexicográfico por **nombre de archivo sin extensión**. Define una subclase local por archivo. El descubrimiento omite los inicializadores de paquetes y las clases importadas, admite alias de una misma clase y rechaza clases distintas que compartan nombre de archivo, incluso en subdirectorios diferentes. Un directorio ausente produce una lista vacía. Los errores de importación y de acceso al sistema de archivos se propagan. Ambos servicios mantienen en caché las clases descubiertas durante la vida de la instancia. Inicia un proceso nuevo para descubrir módulos recién añadidos.

Los historiales se identifican solo por nombre de archivo sin extensión. Conserva nombres desplegados únicos y estables. Cambiar el nombre de la clase deja intacta la clave del historial. Renombrar el archivo de una migración aplicada puede impedir revertirla. Si renombras un seeder ya ejecutado, el nombre nuevo queda pendiente.

## Escribir una migración reversible

Sustituye el contenido de la migración generada por esta implementación. Para esquemas compartidos con modelos, importa una definición versionada para que los cambios futuros del modelo no alteren la reproducción de la migración. [Guía de esquemas de tabla](schema.md)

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

El contenedor de la aplicación construye cada clase y puede inyectar dependencias en su constructor. El migrador ejecuta `up()` o `down()` y el cambio correspondiente en el historial en una transacción por migración. Las operaciones de `Schema` y `DB` sin conexión explícita heredan la conexión elegida durante el paso, incluida la construcción. La selección explícita puede dirigir el trabajo a otra conexión. Mantén en la tarea propietaria las operaciones que deban compartir la transacción. Las tareas hijas pueden heredar la elección de conexión mientras el paso está activo. La conexión contextual caduca al terminar el paso. [Transacciones y tareas propietarias](transactions.md)

La reversión del DDL depende del motor. Los pasos completados pueden seguir confirmados si falla uno posterior. Ejecuta las migraciones en serie por conexión. El migrador lee qué archivos están pendientes antes de ejecutarlos y no reclama individualmente cada migración de antemano.

## Aplicar, inspeccionar y revertir

Tras añadir la migración y el seeder de esta guía, ejecuta los siguientes comandos desde la raíz de la aplicación. Usan la conexión predeterminada. Para seleccionar una conexión por nombre, pasa `--database NOMBRE` o `-d NOMBRE`. Esta opción se aplica a los comandos de migración y a `seed` y `db:seed`.

```shell
python -B reactor migrate:status
python -B reactor migrate --seed
```

| Comando | Comportamiento |
| --- | --- |
| `migrate` | Ejecuta las migraciones pendientes en orden de nombre de archivo y agrupa esa ejecución en un lote. |
| `migrate --seed` | Ejecuta los seeders pendientes en la misma conexión después de migrar correctamente, incluso si no había migraciones pendientes. De forma predeterminada se omite la carga de datos. |
| `migrate:status` | Crea la tabla del historial si falta y muestra el estado de los archivos descubiertos. |
| `migrate:rollback --step N` | Revierte los últimos N lotes mediante `down()`, empezando por la migración aplicada más recientemente. El valor predeterminado de `--step` o `-s` es un lote. |
| `migrate:reset` | Revierte todas las migraciones aplicadas mediante `down()`. |
| `migrate:refresh` | Revierte todas las migraciones aplicadas de forma predeterminada y vuelve a aplicar los archivos pendientes. Usa `--step N` o `-s N` para limitar la reversión a N lotes. |
| `migrate:fresh` | Revierte las migraciones registradas mediante `down()`, elimina ambos historiales y reaplica los archivos como primer lote. Las tablas ajenas a ese flujo permanecen salvo que una migración las elimine. |
| `seed`, `db:seed` | Ejecutan los seeders pendientes en la conexión seleccionada. |

`migrations` guarda el nombre de la migración sin extensión, el número de lote y la marca de tiempo en la conexión seleccionada. El método `status()` devuelve diccionarios con `migration`, `ran` y `batch` (`None` para pendientes). Enumera los archivos descubiertos, así que un archivo ausente puede seguir en el historial. Antes de ejecutar los métodos `down()`, el migrador comprueba que todos los archivos históricos seleccionados estén disponibles. Una migración ausente provoca `MigrationNotFoundException`.

Al revertir la última migración aplicada se elimina también `seeders` en esa conexión. Una reversión parcial conserva su historial de seeders. Si no hay entradas de migración, `reset` no tiene pasos para revertir. Usa `fresh` para eliminar ambos historiales incluso si no hay filas de migraciones. Después de reconstruir, ejecuta `seed` por separado para repoblar los datos. Revisa los efectos de `down()` y comprueba la recuperación antes de revertir una base cuyos datos deban conservarse.

## Añadir datos iniciales con historial

Sustituye el contenido del seeder generado por la siguiente implementación. Ejecútalo cuando exista la tabla.

```python
from orionis.database import Seeder
from orionis.support.facades import DB


class DefaultFlagsSeeder(Seeder):
    async def run(self) -> None:
        await DB.table("flags").insert({"name": "enabled"})
```

`SeederRunner.seed()` devuelve los nombres sin extensión que completó esa llamada. Su tabla `seeders` registra el nombre, el número de lote y la marca de tiempo de finalización. El servicio reclama el nombre mediante una restricción única efectiva y confirma la reclamación junto con los cambios de la misma conexión, en una transacción por seeder. Si falla la reclamación, una lectura de recuperación comprueba si otra ejecución la confirmó. Si falla la lectura, se conservan el error de reclamación y su causa, y el fallo de lectura se comunica al sistema central. Corrige la causa de un paso fallido antes de reintentarlo. Los pasos confirmados anteriormente siguen registrados.

El servicio requiere restricciones únicas efectivas y rechaza Redshift antes de acceder a la base. Para ampliar los datos iniciales, añade un archivo de seeder. `seed` y `db:seed` seleccionan todos los archivos pendientes y carecen de selector por clase u opción `--force`. Las llamadas a servicios externos o los envíos de correo quedan fuera de la reversión transaccional. Mantén estos efectos fuera de los pasos registrados o hazlos idempotentes. Las [factories del ORM](../../../orm/docs/es/factories-and-testing.md) generan modelos de prueba y carecen de historial de seeders o transacción de lote.

## Informar del progreso desde Python

Usa `Migrator` y `SeederRunner` de `orionis.database` en una aplicación inicializada. Sus constructores reciben la aplicación y su gestor de conexiones. Espera sus métodos asíncronos y pasa el nombre como `connection=` para elegir una conexión. Para informar del progreso, pasa `events=` con `MigrationEvents` de `orionis.database.migrations.events` o `SeederEvents` de `orionis.database`. Al omitir `events` no se ejecutan callbacks de progreso.

Los callbacks son síncronos. `on_start(name)` recibe el nombre de archivo sin extensión. `on_success(name, elapsed)` y `on_error(name, elapsed)` también reciben los segundos transcurridos. El callback de éxito se ejecuta después de confirmar la transacción. Si un callback de error falla al informar de un fallo de ejecución, su excepción se comunica al sistema central y el fallo de ejecución se sigue propagando.

## Preparar tablas internas del framework

Estos comandos crean las tablas que faltan a partir de definiciones del framework. Usan la configuración de almacenamiento sin descubrir archivos de la aplicación ni escribir el historial de migraciones.

| Comando | Tablas configuradas | Conexión SQL |
| --- | --- | --- |
| `auth:migrate` | `AUTH_TOKEN_TABLE`, `AUTH_PASSWORD_RESET_TABLE` y las cinco tablas de autorización. | Predeterminada de la aplicación. |
| `cache:migrate` | `DB_CACHE_TABLE` y `DB_CACHE_LOCK_TABLE`. | `DB_CACHE_CONNECTION`. |
| `queue:migrate` | `QUEUE_TABLE` de cada cola SQL y la tabla compartida `QUEUE_FAILED_TABLE`. | `QUEUE_DB_CONNECTION` y `QUEUE_FAILED_DB_CONNECTION`. Las colas SQL adicionales usan sus propias conexiones. |
| `schedule:migrate` | `DB_TASK_TABLE`. | `DB_TASK_CONNECTION`. |
| `session:migrate` | `SESSION_DB_TABLE`. | `SESSION_DB_CONNECTION`. |

Estos comandos funcionan incluso con un driver de memoria, de archivos o síncrono activo. La caché y el planificador requieren su configuración del almacén `database`. Autenticación, caché, colas y sesiones respetan los prefijos de conexión. El planificador utiliza la tabla y los índices nativos del almacén de APScheduler sin iniciar tareas.

Los comandos del framework carecen de opción `--database`. Se pueden volver a ejecutar y conservan los datos existentes. Crean las tablas que faltan y dejan los cambios de estructura de las tablas existentes para las migraciones de aplicación. Una operación correcta devuelve código de salida 0 y un error de conexión o de creación de esquema devuelve 1. Se aplican las restricciones del motor.

`auth:migrate` crea `permissions`, `roles`, `model_has_permissions`, `model_has_roles` y `role_has_permissions`, además de las tablas configuradas de tokens y recuperación de contraseñas. Las tablas de credenciales deben tener nombres distintos entre sí y de los nombres de autorización, sin distinguir mayúsculas. Gestiona en la aplicación las tablas de identidad, roles, permisos, asignaciones, políticas y datos de administradores. En una base nueva cuyos seeders usan tablas de autenticación, ejecuta `python -B reactor migrate`, luego `python -B reactor auth:migrate` y después `python -B reactor seed`. Al actualizar una aplicación, conserva los archivos de las migraciones antiguas ya aplicadas para poder revertirlas.

[Índice del módulo](README.md) · [English](../en/migrations-and-seeders.md)
