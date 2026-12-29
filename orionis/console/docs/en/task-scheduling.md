# Schedule commands

The scheduler uses APScheduler 3 to run registered Orionis commands on the
application event loop. Use the queues subsystem for durable job dispatch,
retry policy, and failed-job storage.
[Queues](../../../queues/docs/en/README.md)

## Define the application agenda

The stock bootstrap registers `app.console.scheduler.Scheduler` with
`app.withScheduler(Scheduler)`. In your own bootstrap, register an importable
`BaseScheduler` subclass before creating the application. For a compiled
bootstrap, rebuild the snapshot when changing its scheduler registration.
Override `tasks(schedule: ISchedule)` to declare commands. The CLI accepts
either a synchronous or asynchronous implementation. The base implementation
declares no tasks. This example assumes a registered `reports:build` command
that accepts `--format=json`. [Commands and arguments](commands-and-arguments.md)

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

Run these commands from the application root. The installed `orionis`
entry point accepts the same subcommands.

```shell
orionis schedule:list
orionis schedule:work
```

- `schedule:list` invokes `tasks()` and validates the declarations against the
  Reactor registry. It reads the declared metadata without starting a native
  scheduler or listing jobs that exist only in a persistent store.
- `schedule:work` invokes `tasks()`, binds available lifecycle hooks, starts
  the scheduler and waits for shutdown. Stop the worker with Ctrl+C. Supported
  backend errors report exit code `1`.

## Choose a trigger and its options

`command(signature, args=None, purpose=None)` returns the `ITask` builder.
Use the exact registered signature and a list of string tokens for CLI
arguments. The signature is the job ID, so another declaration with the same
signature replaces it. Use separate registered commands that share a service
when one workload needs independent schedules.

Set options before selecting the trigger so that date bounds and jitter are
present when it is built. Modifiers return the builder and trigger methods
return `True` after installing a trigger. A missing trigger or unknown command
fails validation when the schedule is inspected or started.

| Timing | Representative methods |
| --- | --- |
| Elapsed interval | `everySeconds(seconds)`, `everyMinutes(minutes)`, `everyHours(hours)`, `hourly()`, `everyDays(days)`, `everyWeeks(weeks)`, `every(weeks=0, days=0, hours=0, minutes=0, seconds=0)` |
| Local calendar | `everyMinuteAt(seconds)`, `everyMinutesAt(minutes, seconds)`, `hourlyAt(minute, second=0)`, `everyHoursAt(hours, minute, second=0)`, `daily()`, `dailyAt(hour, minute=0, second=0)`, `everyDaysAt(days, hour, minute=0, second=0)` |
| Weekdays | `everyMondayAt(hour, minute=0, second=0)` and the other weekday methods, or `cron(day_of_week="mon-fri", hour="9", minute="0")` |
| One date | `onceAt(year, month, day, hour=0, minute=0, second=0)` sets both date bounds and sets the instance limit to one. |

Use integers for interval and clock fields. Weekday methods accept hours from 0 to 23 and minutes and seconds from 0 to 59. Boolean values and strings such as `"9"` raise `ValueError` in weekday methods and `every()`.

`every()` accepts nonnegative interval components with at least one positive
value. `cron(year=None, month=None, day=None, week=None, day_of_week=None,
hour=None, minute=None, second=None)` requires at least one field and uses
APScheduler field expressions. Calendar steps such as `everyDaysAt()`
match positions in the calendar field. Use `everyDays()` for a fixed elapsed
interval.

The builder captures the application zone when constructed. The stock
fallback is `UTC`, with `APP_TIMEZONE` in application configuration.
`startDate`, `endDate` and `onceAt` reject nonexistent local times and select
the first occurrence of repeated times. Calendar triggers skip nonexistent
matches and select the first occurrence of repeated times. Elapsed intervals
remain fixed in seconds so their displayed local time can shift across a
clock change.

| Modifier | Effect |
| --- | --- |
| `purpose(purpose: str)` | Sets a nonempty label. |
| `startDate(year, month, day, hour=0, minute=0, second=0)` and `endDate(...)` | Set the local scheduling window. |
| `coalesce(*, coalesce=True)` | Submit the most recent due time when several runs would otherwise be submitted together. |
| `misfireGraceTime(seconds=60)` | Set positive seconds of lateness tolerance for this task. |
| `maxInstances(max_instances: int)` | Set the positive instance limit per job in this scheduler. |
| `randomDelay(max_seconds=10)` | Samples a jitter cap from zero through the supplied maximum, which must be in `0..120`. `randomDelay(0)` overrides the configured jitter for that task. |

`onceAt`, `everySeconds`, `everyMinuteAt`, `everyMinutesAt`, `hourlyAt`,
`everyHoursAt` and their wrappers use exact timing. They ignore `TASKS_JITTER`
and reject a nonzero sampled delay. Other triggers apply the task-specific
jitter cap or the configured default, including `every(seconds=...)`. The
following standalone example constructs an elapsed trigger without starting
the scheduler.

```python
from orionis.console.fluent import Task


task = Task("reports:build", ["--format=json"])
task.randomDelay(0).startDate(2030, 1, 1)
assert task.every(hours=1, minutes=30)
entity = task.entity(misfire_grace_time=30)
assert entity.trigger.interval.total_seconds() == 5400
```

[Fluent task contract and convenience methods](../../fluent/contracts/task.py) ·
[Calendar implementation](../../fluent/_calendar.py)

## Configure persistence

The `scheduler` section is typed by the framework and configured by
`config/scheduler.py` in the stock application. The declared task options
override the relevant scheduler defaults.

| Stock environment variable | Default and effect |
| --- | --- |
| `TASKS_STORE` | `memory`, with `redis` and `database` as alternatives. |
| `TASKS_MAX_INSTANCES` | `1` concurrent instance per job in the scheduler. |
| `TASKS_COALESCE` | `True`, collapsing multiple due times. |
| `TASKS_MISFIRE_GRACE_TIME` | `30` seconds, or `None` to allow any lateness. |
| `TASKS_REPLACE_EXISTING` | `True`, replacing a persisted job with the same declared signature on startup. |
| `TASKS_JITTER` | `0` seconds, a nonnegative jitter cap for compatible triggers. |

| Driver | Storage requirements |
| --- | --- |
| `memory` | In-process jobs which disappear on exit. |
| `redis` | `REDIS_HOST` (`127.0.0.1`), `REDIS_PORT` (`6379`), `REDIS_DB` (`0`), `REDIS_PASSWORD` (`None`), `REDIS_TASKS_KEY` (`scheduler:tasks`) and `REDIS_RUN_TIMES_KEY` (`scheduler:run_times`). |
| `database` | `DB_TASK_CONNECTION` (the default database connection if omitted) and `DB_TASK_TABLE` (`scheduler_tasks`). APScheduler uses its own synchronous SQLAlchemy engine and native table name, outside request transactions. The corresponding synchronous driver must be installed. Redshift lacks the enforced uniqueness and indexes this store requires. |

Database startup can create its missing native table. To prepare it during
deployment, use a configured database store and run the command below. It
creates the table and indexes if absent, preserves existing jobs, and can
run while a different store is selected. Exit code `0` indicates success,
while configuration or database errors reported by the command return `1`.

```shell
orionis schedule:migrate
```

With `replace_existing=True`, startup rebuilds declared signatures using
their current options and zones. Jobs found only in the persistent store
retain their serialized triggers, including older calendar policy. Redeclare
a signature to apply the new policy, or remove retired jobs from the
persistent schedule during a planned change. Keep persistent stores under
trusted write access because APScheduler loads serialized job records.
Operate one scheduler worker for an agenda. Persistence and `maxInstances`
alone provide neither leader election nor a cross-process mutex.

[Stock scheduler configuration](../../../../config/scheduler.py) ·
[Database preparation](../../../database/docs/en/migrations-and-seeders.md) ·
[Store implementation](../../tasks/store.py)

## Observe events and manage shutdown

Use event enums from `orionis.console.enums` to subscribe and the
corresponding event data classes from `orionis.console.entities` to read
callback data. `schedule:work` binds `BaseScheduler.onStarted`, `onPaused`,
`onResumed` and `onShutdown`. Lifecycle callbacks observe the updated
scheduler state. For an agenda you run programmatically, call
`schedule.on(event, listener)` before boot to register each hook. Pass a
`SchedulerEvent` enum member. A new listener replaces the previous one
for that lifecycle event.

Use `task.on(TaskEvent, callback)` to subscribe to `ADDED`, `REMOVED`,
`MODIFIED`, `EXECUTED`, `ERROR`, `MISSED`, `SUBMITTED` or `MAX_INSTANCES`.
`task.registerListener(listener)` accepts a `BaseTaskListener` instance
and attaches its named hooks. Use `on()` for `MODIFIED`, which has no
matching named hook. The last subscription for a task and event wins, and
duplicates generate a warning at boot. Use `async def` for async callbacks.
Sync callbacks run on the event loop, and the scheduler supervises the
coroutine functions it schedules.

Task events carry a signature, job-store name, and event-specific times and
outcome fields. `EXECUTED` carries the command's integer exit code in
`retval`, which can be nonzero. `ERROR` carries an exception when the job
raises. Job errors are observed even without a user listener. Listener
failures are reported separately through Orionis's failure runtime when
active. An interruption, misfire or nonzero exit does not enqueue a retry.
[Event enums](../../enums/events.py) ·
[Task event data](../../entities/task_event.py) ·
[Failure reporting](../../../failure/docs/en/README.md)

The application container provides the singleton `ISchedule`, also
accessible through `orionis.support.facades.Schedule` after startup.
Programmatic callers declare the agenda and hooks themselves before
`boot()`. The main operations, with the instance parameter omitted, are:

```text
def command(signature: str, args: list[str] | None = None, purpose: str | None = None) -> ITask: ...
async def info() -> list[ScheduledTaskInfo]: ...
async def boot() -> None: ...
def shutdown(wait: int | None = None) -> None: ...
async def wait() -> None: ...
```

`state()` returns `STOPPED`, `RUNNING` or `PAUSED`. Use `isStopped()`,
`isRunning()` and `isPaused()` to query them. `pause()` and `resume()`
control scheduling. `pauseTask(signature)`, `resumeTask(signature)`,
`removeTask(signature)` and `removeAllTasks()` manipulate the current
schedule. The control methods return `True` on success and reject
incompatible states. These controls change scheduling and do not cancel a
job already executing. Declarations survive these changes and can rebuild
removed jobs on the next boot.

`boot()` serializes concurrent attempts and reuses an active scheduler.
A failed startup returns to `STOPPED` and cleans up owned resources.
`shutdown()` schedules a single shutdown per boot cycle and returns
immediately. It accepts a nonnegative integer grace period; omitting it
keeps the current period, initially 0.5 seconds. The grace period precedes
native shutdown, which can cancel asynchronous jobs. Always `await wait()`
before restarting. It waits for the native shutdown callback, job
finalizers and managed listeners and propagates retained shutdown
failures. A new `boot()` while shutdown is pending raises `RuntimeError`.
Declaration and lifecycle subscription require a stopped scheduler.

[Manual index](README.md) · [Public API reference](api-reference.md) ·
[Schedule implementation](../../tasks/schedule.py) ·
[Scheduler lifecycle tests](../../../../tests/console/tasks/test_failure_observation.py)
