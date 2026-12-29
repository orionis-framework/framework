# Programar comandos

El scheduler usa APScheduler 3 para ejecutar comandos registrados de
Orionis en el bucle de eventos de la aplicación. Usa el subsistema de
colas para despachar jobs duraderos, definir reintentos y guardar el
historial de fallos. [Colas](../../../queues/docs/es/README.md)

## Definir la agenda de la aplicación

El bootstrap de la plantilla registra `app.console.scheduler.Scheduler`
con `app.withScheduler(Scheduler)`. En tu propio bootstrap registra una
subclase importable de `BaseScheduler` antes de crear la aplicación. Si
usas un bootstrap compilado, reconstruye la instantánea al cambiar su
registro. Sobrescribe `tasks(schedule: ISchedule)` para declarar comandos.
La CLI acepta una implementación síncrona o asíncrona. La implementación
base deja la agenda vacía. Este ejemplo requiere un comando registrado
`reports:build` que acepte `--format=json`.
[Comandos y argumentos](commands-and-arguments.md)

```python
from orionis.console.base import BaseScheduler
from orionis.console.contracts import ISchedule
from orionis.console.entities import TaskEvent as TaskEventData
from orionis.console.enums import TaskEvent


def report_exit(event: TaskEventData) -> None:
    print(f"{event.signature}: exit {event.retval}")


class Scheduler(BaseScheduler):
    def tasks(self, schedule: ISchedule) -> None:
        (
            schedule.command(
                "reports:build", args=["--format=json"], purpose="Daily reports"
            )
            .on(TaskEvent.EXECUTED, report_exit)
            .coalesce()
            .misfireGraceTime(60)
            .maxInstances(1)
            .dailyAt(2, 30)
        )
```

Ejecuta estos comandos desde la raíz de la aplicación. El punto de entrada
instalado `orionis` acepta los mismos subcomandos.

```shell
orionis schedule:list
orionis schedule:work
```

- `schedule:list` invoca `tasks()` y valida las declaraciones contra el
  registro de Reactor. Lee los metadatos declarados sin iniciar un scheduler
  nativo ni enumerar los jobs que solo existen en un almacén persistente.
- `schedule:work` invoca `tasks()`, vincula los hooks de ciclo de vida
  disponibles, inicia el scheduler y espera al apagado. Detén el worker con
  Ctrl+C. Los errores reconocidos del almacén se notifican con código de
  salida `1`.

## Elegir un trigger y sus opciones

`command(signature, args=None, purpose=None)` devuelve el constructor
`ITask`. Usa la firma registrada exacta y una lista de cadenas para los
argumentos de la CLI. La firma es el ID del job, por lo que otra declaración
con la misma firma lo reemplaza. Usa comandos registrados distintos que
compartan un servicio para ejecutar un trabajo con horarios independientes.

Configura las opciones antes de seleccionar el trigger para que incorpore
las fechas límite y el jitter al crearse. Los modificadores devuelven el
constructor y los métodos de trigger devuelven `True` una vez configurado.
Si falta un trigger o el comando es desconocido, la agenda falla al
validarse para consulta o arranque.

| Horario | Métodos representativos |
| --- | --- |
| Intervalo transcurrido | `everySeconds(seconds)`, `everyMinutes(minutes)`, `everyHours(hours)`, `hourly()`, `everyDays(days)`, `everyWeeks(weeks)`, `every(weeks=0, days=0, hours=0, minutes=0, seconds=0)` |
| Calendario local | `everyMinuteAt(seconds)`, `everyMinutesAt(minutes, seconds)`, `hourlyAt(minute, second=0)`, `everyHoursAt(hours, minute, second=0)`, `daily()`, `dailyAt(hour, minute=0, second=0)`, `everyDaysAt(days, hour, minute=0, second=0)` |
| Días de semana | `everyMondayAt(hour, minute=0, second=0)` y sus equivalentes, o `cron(day_of_week="mon-fri", hour="9", minute="0")` |
| Fecha única | `onceAt(year, month, day, hour=0, minute=0, second=0)` establece ambas fechas límite y fija el límite de instancias en uno. |

Usa enteros para los intervalos y las horas. Los métodos semanales admiten horas de 0 a 23 y minutos y segundos de 0 a 59. Los booleanos y las cadenas como `"9"` producen `ValueError` en los métodos semanales y en `every()`.

`every()` acepta componentes no negativos y exige al menos uno positivo.
`cron(year=None, month=None, day=None, week=None, day_of_week=None,
hour=None, minute=None, second=None)` requiere al menos un campo y usa las
expresiones de campo de APScheduler. Los saltos de calendario, como
`everyDaysAt()`, seleccionan posiciones del campo correspondiente. Usa
`everyDays()` para un intervalo fijo de tiempo transcurrido.

El constructor captura la zona de la aplicación al crearse. La plantilla
usa `UTC` como alternativa si falta `APP_TIMEZONE` en la configuración.
`startDate`, `endDate` y `onceAt` rechazan las horas locales inexistentes y
eligen la primera aparición de una hora repetida. Los triggers de calendario
omiten las horas inexistentes y eligen la primera aparición de las
repetidas. Los intervalos conservan su duración en segundos, por lo que su
hora local puede cambiar cuando se adelanta o atrasa el reloj.

| Modificador | Efecto |
| --- | --- |
| `purpose(purpose: str)` | Define una descripción no vacía. |
| `startDate(year, month, day, hour=0, minute=0, second=0)` y `endDate(...)` | Definen el intervalo permitido de fechas locales. |
| `coalesce(*, coalesce=True)` | Envía la ejecución pendiente más reciente cuando se acumulan varias. |
| `misfireGraceTime(seconds=60)` | Establece una tolerancia positiva de retraso en segundos para la tarea. |
| `maxInstances(max_instances: int)` | Fija el límite positivo de instancias por job dentro de este scheduler. |
| `randomDelay(max_seconds=10)` | Elige al azar un límite de jitter desde cero hasta el máximo indicado, que debe estar entre `0` y `120`. `randomDelay(0)` sustituye el jitter configurado para la tarea. |

`onceAt`, `everySeconds`, `everyMinuteAt`, `everyMinutesAt`, `hourlyAt`,
`everyHoursAt` y sus atajos conservan el horario exacto. Omiten
`TASKS_JITTER` y rechazan un retraso positivo obtenido del muestreo.
Los demás triggers aplican el límite de jitter de la tarea o el
predeterminado de la configuración, incluido `every(seconds=...)`. El
siguiente ejemplo independiente construye un trigger de intervalo sin
arrancar el scheduler.

```python
from orionis.console.fluent import Task


task = Task("reports:build", ["--format=json"])
task.randomDelay(0).startDate(2030, 1, 1)
assert task.every(hours=1, minutes=30)
entity = task.entity(misfire_grace_time=30)
assert entity.trigger.interval.total_seconds() == 5400
```

[Contrato de tarea fluida y atajos](../../fluent/contracts/task.py) ·
[Implementación del calendario](../../fluent/_calendar.py)

## Configurar la persistencia

El framework define los tipos de la sección `scheduler`, que se configura
en `config/scheduler.py` en la aplicación de plantilla. Las opciones
declaradas por tarea prevalecen sobre los valores predeterminados que
correspondan.

| Variable de entorno de la plantilla | Valor predeterminado y efecto |
| --- | --- |
| `TASKS_STORE` | `memory`, con `redis` y `database` como alternativas. |
| `TASKS_MAX_INSTANCES` | `1` instancia concurrente por job en el scheduler. |
| `TASKS_COALESCE` | `True`, agrupa varias ejecuciones pendientes. |
| `TASKS_MISFIRE_GRACE_TIME` | `30` segundos, o `None` para permitir cualquier retraso. |
| `TASKS_REPLACE_EXISTING` | `True`, reemplaza un job persistido con la misma firma declarada al arrancar. |
| `TASKS_JITTER` | `0` segundos, un límite de jitter no negativo para triggers compatibles. |

| Driver | Requisitos del almacén |
| --- | --- |
| `memory` | Jobs en memoria que desaparecen al salir el proceso. |
| `redis` | `REDIS_HOST` (`127.0.0.1`), `REDIS_PORT` (`6379`), `REDIS_DB` (`0`), `REDIS_PASSWORD` (`None`), `REDIS_TASKS_KEY` (`scheduler:tasks`) y `REDIS_RUN_TIMES_KEY` (`scheduler:run_times`). |
| `database` | `DB_TASK_CONNECTION` (conexión predeterminada si se omite) y `DB_TASK_TABLE` (`scheduler_tasks`). APScheduler usa su propio motor SQLAlchemy síncrono y el nombre nativo de tabla, fuera de las transacciones de las peticiones. Requiere el driver síncrono correspondiente. Redshift carece de la unicidad impuesta y los índices que este almacén necesita. |

El arranque con el almacén de base de datos puede crear su tabla nativa
si falta. Para prepararla durante el despliegue, configura un almacén SQL
y ejecuta el siguiente comando. Crea la tabla y los índices si faltan,
conserva los jobs existentes y funciona aunque se haya seleccionado otro
almacén. Devuelve el código `0` en caso de éxito y `1` cuando informa un
error de configuración o de base de datos.

```shell
orionis schedule:migrate
```

Con `replace_existing=True`, el arranque reconstruye las firmas declaradas
con sus zonas y opciones actuales. Los jobs que figuran solo en el almacén
persistente conservan el trigger serializado, incluidas políticas de
calendario antiguas. Vuelve a declarar una firma para aplicar la política
nueva o retira los jobs obsoletos de la agenda persistente durante un cambio
planificado. Restringe el acceso de escritura a usuarios de confianza porque
APScheduler carga registros de jobs serializados. Opera un worker por
agenda. La persistencia y `maxInstances` por sí solos carecen de elección
de líder y de exclusión mutua entre procesos.

[Configuración de la plantilla](../../../../config/scheduler.py) ·
[Preparación de la base de datos](../../../database/docs/es/migrations-and-seeders.md) ·
[Implementación del almacén](../../tasks/store.py)

## Observar los eventos y gestionar el apagado

Usa los enums de `orionis.console.enums` para suscribirte y las clases de
datos correspondientes de `orionis.console.entities` para leer los datos
del callback. `schedule:work` vincula `BaseScheduler.onStarted`, `onPaused`,
`onResumed` y `onShutdown`. Los callbacks de ciclo de vida observan el
estado actualizado del scheduler. Si ejecutas tu propia agenda, usa
`schedule.on(event, listener)` antes del arranque para registrar cada hook.
Pasa un miembro del enum `SchedulerEvent`. Un nuevo listener sustituye al
anterior para ese evento.

Usa `task.on(TaskEvent, callback)` para suscribirte a `ADDED`, `REMOVED`,
`MODIFIED`, `EXECUTED`, `ERROR`, `MISSED`, `SUBMITTED` o `MAX_INSTANCES`.
`task.registerListener(listener)` recibe una instancia de `BaseTaskListener`
y vincula sus hooks por nombre. Usa `on()` para `MODIFIED`, que carece de hook
específico. Prevalece la última suscripción para cada tarea y evento, y los
duplicados generan un aviso al arrancar. Usa `async def` para callbacks
asíncronos. Los callbacks síncronos se ejecutan en el bucle y el scheduler
supervisa las funciones corrutina que programa.

Los eventos de tarea incluyen firma, nombre del almacén y campos de tiempo
y resultado según el evento. `EXECUTED` incluye el código entero del
comando en `retval`, que puede ser distinto de cero. `ERROR` incluye una
excepción cuando el job la lanza. El scheduler observa errores de jobs
aunque no haya listeners registrados. Los fallos de listeners se reportan
por separado mediante el runtime de fallos de Orionis si está activo.
Una interrupción, una ejecución omitida o un código diferente de cero
no encolan un reintento.
[Enums de eventos](../../enums/events.py) ·
[Datos de evento de tarea](../../entities/task_event.py) ·
[Reporte de fallos](../../../failure/docs/es/README.md)

El contenedor de la aplicación ofrece el singleton `ISchedule`, también
accesible por `orionis.support.facades.Schedule` tras inicializar la
aplicación. Al controlar el scheduler por código, registra la agenda y sus
hooks antes de `boot()`. Las operaciones principales, sin el parámetro de
instancia, son:

```text
def command(signature: str, args: list[str] | None = None, purpose: str | None = None) -> ITask: ...
async def info() -> list[ScheduledTaskInfo]: ...
async def boot() -> None: ...
def shutdown(wait: int | None = None) -> None: ...
async def wait() -> None: ...
```

`state()` devuelve `STOPPED`, `RUNNING` o `PAUSED`. Los métodos
`isStopped()`, `isRunning()` e `isPaused()` consultan esos estados.
`pause()` y `resume()` controlan el scheduler. `pauseTask(signature)`,
`resumeTask(signature)`, `removeTask(signature)` y `removeAllTasks()`
modifican la agenda en ejecución. Los métodos de control devuelven `True`
si completan la operación y rechazan estados incompatibles. Cambian la
programación y dejan terminar los jobs ya en ejecución. Las declaraciones
de código sobreviven a estos cambios y pueden reconstruir los jobs
eliminados en el siguiente arranque.

`boot()` serializa los intentos concurrentes y reutiliza un scheduler
activo. Si falla el arranque, vuelve a `STOPPED` y limpia sus recursos.
`shutdown()` programa un solo apagado por arranque y devuelve el control
de inmediato. Acepta un periodo de gracia entero no negativo. Al omitirlo
conserva el periodo actual, inicialmente 0,5 segundos. El periodo precede
al cierre nativo, que puede cancelar jobs asíncronos. Usa `await wait()`
antes de reiniciar. Espera al callback nativo de cierre, a los finalizadores
de jobs y a los listeners supervisados, y propaga los fallos retenidos del
apagado. Si llamas a `boot()` durante un apagado pendiente, obtienes
`RuntimeError`. Las declaraciones y suscripciones de ciclo de vida
requieren un scheduler detenido.

[Índice del manual](README.md) · [Referencia de API](api-reference.md) ·
[Implementación de Schedule](../../tasks/schedule.py) ·
[Pruebas del ciclo de vida](../../../../tests/console/tasks/test_failure_observation.py)
