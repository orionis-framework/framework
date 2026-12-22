# Referencia de API de `orionis.console`

La consola tiene puntos de entrada para el arranque de la aplicación,
el despacho de comandos, la interacción con el terminal y la programación.
Las firmas omiten el parámetro de clase o instancia.

## Imports públicos

| Importa desde | Puntos de entrada públicos |
| --- | --- |
| `orionis.console` | `Argument`, `Console`, `Dumper` y `ProgressBar`. Son reexportaciones diferidas de las clases originales. |
| `orionis.console.base` | `BaseCommand`, `BaseScheduler` y `BaseTaskListener` para definiciones de aplicación. |
| `orionis.console.contracts` | `ISchedule` para inyección. El contrato del kernel de consola se importa desde `orionis.console.contracts.kernel`. |
| `orionis.support.facades` | `Reactor` despacha comandos y `Schedule` configura o controla el scheduler. Los providers de aplicación las fijan durante el arranque. |
| `orionis.console.core.contracts.reactor` | `IReactor` para inyección en servicios. |
| `orionis.console.enums` y `orionis.console.entities` | Selecciona eventos mediante los enums `SchedulerEvent` y `TaskEvent`. Los listeners reciben datos de `orionis.console.entities`, que usa los mismos nombres de clase. |

El cargador, los avisos de inicio, el enrutamiento de streams de protocolo
y los adaptadores de APScheduler son detalles de implementación. Integra
la aplicación mediante los contratos de comandos y programación.
[Exportaciones del paquete](../../__init__.py)

## Puntos de entrada de comandos

La primera firma pertenece a `Application`. El servicio Reactor ofrece
las otras cuatro mediante la fachada `Reactor`.

```text
async def handleCommand(args: list[str] | None = None) -> int: ...

def command(signature: str, handler: list[type[Any] | str | None] | str) -> ICommand: ...
async def hasCommand(signature: str) -> bool: ...
async def call(signature: str, args: list[str] | None = None) -> int: ...
async def info() -> list[CommandInfo]: ...
```

- `handleCommand()` aplica el ciclo de vida CLI de la aplicación alrededor
  del despacho. Usa una lista nueva si reutilizas los mismos argumentos,
  porque el kernel puede eliminar el prefijo del lanzador y flags iniciales.
- `command()` devuelve una definición fluida. Pasa `[Handler, "method"]`
  o `[Handler]` para elegir `__call__`. Usa una clase importable. Una ruta
  de importación escrita como cadena no se admite como handler.
- `call()` abre un scope de consola y acepta los argumentos sin el nombre
  del comando. Un entero conserva su valor como código de salida.
  Un resultado correcto de otro tipo se convierte en `0` y una excepción
  ordinaria atendida suele convertirse en `1`. La ayuda y los errores de
  argumentos de `argparse` pueden lanzar `SystemExit`.
- `hasCommand()` consulta el registro. `info()` devuelve metadatos ordenados
  y cacheados de los comandos visibles, incluido el parser y la clase
  del handler. Trátalos como datos de solo lectura y registra los comandos
  fluidos antes de la primera carga.

[Ciclo de vida de la aplicación](../../../foundation/docs/es/application-lifecycle.md) · [Contrato de Reactor](../../core/contracts/reactor.py) · [Stub de la fachada](../../../support/facades/reactor.pyi) · [Guía de ejecución](output-and-programmatic-execution.md)

## Definición de comandos

`BaseCommand` define `signature`, `description`, `arguments` y
`timestamps`. Sobrescribe `handle()` con un método síncrono o asíncrono
según el caso. Una subclase puede devolver un entero como código de salida
aunque la implementación base anote `-> None`. Si el constructor es
propio, inicializa el estado con `super().__init__()`.

El primer grupo pertenece a `BaseCommand`. `addToParser()` pertenece a
`Argument` y el último grupo a la definición fluida `ICommand`.

Declara las dependencias de tu comando como parámetros tipados de su
método `handle`. El contenedor las resuelve al ejecutar el comando.

```text
async def handle(*dependencies: object, **named_dependencies: object) -> None: ...
def getArgument(key: str, default: Any | None = None) -> Any | None: ...
def getArguments() -> dict[str, Any]: ...
def setArguments(args: dict[str, Any]) -> None: ...

def addToParser(parser: argparse.ArgumentParser) -> None: ...

def timestamp(*, enabled: bool = True) -> Self: ...
def description(desc: str) -> Self: ...
def arguments(args: list[Argument]) -> Self: ...
```

`getArgument()` usa el valor predeterminado si la clave está ausente.
`getArguments()` devuelve una copia superficial. `Argument` es un
dataclass congelado con campos que se pasan por nombre.

| Campo de `Argument` | Tipo y valor predeterminado |
| --- | --- |
| `name_or_flags` | `str` o `Iterable[str]`, obligatorio. |
| `action` | `str`, `ArgumentAction` o `None`, con `None` por defecto. |
| `nargs` | `int`, `str` o `None`, con `None` por defecto. |
| `default`, `const` | `Any`, con `MISSING` por defecto. El sentinel se distingue de `None`. |
| `type_` | `Callable[[str], Any]` o `None`, con `None` por defecto. |
| `choices` | `Iterable[Any]` o `None`, con `None` por defecto. |
| `required` | `bool`, con `False` por defecto. |
| `help`, `dest`, `version` | `str` o `None`, con `None` por defecto. |
| `metavar` | `str`, `tuple[str, ...]` o `None`, con `None` por defecto. |
| `extra` | `dict[str, Any]`, con un diccionario vacío nuevo por defecto. |

Los campos inválidos pueden lanzar `TypeError` o `ValueError`. `argparse`
también valida algunas combinaciones al registrar la definición.
[Comandos y argumentos](commands-and-arguments.md) · [Implementación de Argument](../../args/argument.py) · [Contrato fluido](../../fluent/contracts/command.py)

## Terminal y depuración

`Console` ofrece las siguientes operaciones síncronas de salida y entrada.
`BaseCommand` las hereda. En este grupo solo `sleep()` requiere `await`.

```text
def writeLine(message: str) -> None: ...
def table(headers: list, rows: list) -> None: ...
def success(message: str, *, timestamp: bool = True) -> None: ...
def info(message: str, *, timestamp: bool = True) -> None: ...
def warning(message: str, *, timestamp: bool = True) -> None: ...
def fail(message: str, *, timestamp: bool = True) -> None: ...
def error(message: str, *, timestamp: bool = True) -> None: ...
def ask(question: str) -> str: ...
def confirm(question: str, *, default: bool = False) -> bool: ...
def secret(question: str) -> str: ...
def choice(question: str, choices: list, default_index: int = 0) -> str: ...
def anticipate(question: str, options: list, default: None = None) -> str: ...
def exitSuccess(message: str | None = None) -> None: ...
def exitError(message: str | None = None) -> None: ...
async def sleep(seconds: float) -> None: ...
```

`exitSuccess()` y `exitError()` lanzan `SystemExit`. `Dumper.dump(...)`
y `Dumper.dd(...)` son métodos estáticos de depuración. `dd()` termina la
ejecución normal y puede interrumpir una petición HTTP en modo de depuración
con una respuesta de volcado. Fuera de HTTP, `dd(redirect_output=True)` usa
`os._exit(1)` y omite la limpieza normal del proceso. `ProgressBar` captura el stream de salida
al construirse. Usa dimensiones positivas e incrementos no negativos.

```text
def __init__(total: int = 100, width: int = 50) -> None: ...
def start() -> None: ...
def advance(increment: int = 1) -> None: ...
def finish() -> None: ...
```

[Contrato de consola](../../output/contracts/console.py) · [Contrato de Dumper](../../debug/contracts/dumper.py) · [Guía de salida](output-and-programmatic-execution.md)

## Control del scheduler

Usa `ISchedule` o la fachada `Schedule`. El contrato declara `Self`
como retorno de `on()`. El stub de la fachada lo expresa como `ISchedule`.

```text
def command(signature: str, args: list[str] | None = None, purpose: str | None = None) -> ITask: ...
async def info() -> list[ScheduledTaskInfo]: ...
async def boot() -> None: ...
def on(event: SchedulerEvent, listener: Callable[[SchedulerEventEntity], object]) -> Self: ...
def state() -> str: ...
def isRunning() -> bool: ...
def isPaused() -> bool: ...
def isStopped() -> bool: ...
def pauseTask(signature: str) -> bool: ...
def resumeTask(signature: str) -> bool: ...
def removeTask(signature: str) -> bool: ...
def removeAllTasks() -> bool: ...
def pause() -> bool: ...
def resume() -> bool: ...
def shutdown(wait: int | None = None) -> None: ...
async def wait() -> None: ...
```

`command()` devuelve un `ITask` fluido. Configura las opciones y los
listeners antes de seleccionar un disparador terminal. `boot()` inicia
las tareas ya registradas en el servicio. El comando `schedule:work`
también carga la definición de la aplicación y conecta sus hooks.
`shutdown()` solicita la parada. Usa `await wait()` para esperar el cierre.
La guía describe las precondiciones de control, las firmas de disparadores,
los eventos y el almacenamiento.

[Contrato del scheduler](../../contracts/schedule.py) · [Contrato de tareas](../../fluent/contracts/task.py) · [Stub de la fachada Schedule](../../../support/facades/schedule.pyi) · [Guía de programación](task-scheduling.md)

[Índice en español](README.md) · [English](../en/api-reference.md)
