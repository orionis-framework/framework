# Ejecutar código síncrono y asíncrono

`orionis.aio` integra los bucles de eventos de `asyncio` con puntos de entrada
síncronos, ejecutores y tareas de Orionis. Los ejemplos requieren Python 3.14 o
posterior y una instalación de Orionis. Puedes usar `Loop` sin inicializar una
aplicación ni registrar un proveedor.

## Arquitectura

| Componente | Responsabilidad |
| --- | --- |
| [Paquete `orionis.aio`](../../__init__.py) | Resuelve y almacena la exportación diferida de `Loop`. Importar el paquete por sí solo deja sin inicializar el bucle y el ejecutor. |
| [Clase `Loop`](../../loop.py) | Selecciona la factoría, consulta el registro por hilo de `asyncio` y coordina el despacho de invocables y la creación de tareas. Sus operaciones se llaman sobre la clase. |
| `asyncio` | Aporta el bucle, el ejecutor predeterminado y `asyncio.Runner`, que cierra los bucles que administra `Loop`. |
| [Runtime de fallos](../../../failure/docs/es/README.md) | Supervisa `createTask` y recibe fallos tardíos de `execute` cuando está activo en el contexto de la operación. |

## Elegir cómo ejecutar el trabajo

| Situación | Operación |
| --- | --- |
| Punto de entrada de un script o CLI desde un hilo sin bucle activo | `Loop.run(main())` |
| Adaptador síncrono para una corrutina desde un hilo sin bucle activo | `Loop.runSync(work())` |
| Corrutina conocida en código que ya es asíncrono | `await work()` |
| Invocable que puede ser síncrono o asíncrono | `await Loop.execute(callback, ...)` |
| Trabajo concurrente en el bucle activo | `task = Loop.createTask(work())`, seguido de `await task` para recoger el resultado |
| Bloque que necesita acceder a un bucle con gestión de propiedad | `with Loop.eventLoopContext() as loop:` |

### Iniciar un script e invocar una función

`run` crea y registra un bucle propio. En él, `execute` deriva el trabajo
síncrono al ejecutor predeterminado del bucle, con una copia del contexto
`contextvars` de la tarea que lo invoca. Las reasignaciones hechas con
`ContextVar.set()` en el hilo del ejecutor quedan en esa copia. Los argumentos
posicionales y por nombre se reenvían al invocable.

```python
from collections.abc import Coroutine
from time import sleep
from typing import Any

from orionis.aio import Loop


def blocking_label(*, value: int) -> str:
    sleep(0.01)
    return f"job-{value}"


async def format_label(label: str) -> str:
    return label.upper()


def defer_formatting(label: str) -> Coroutine[Any, Any, str]:
    return format_label(label)


async def main() -> tuple[str, str]:
    label = await Loop.execute(blocking_label, value=7)
    direct = await Loop.execute(format_label, label)
    deferred = await Loop.execute(defer_formatting, label)
    return direct, deferred


print(Loop.run(main()))  # ('JOB-7', 'JOB-7')
```

La detección usa `inspect.iscoroutinefunction(func)`. Cuando devuelve
`True`, `execute` llama a la función en el bucle actual y espera una vez la
corrutina de la llamada. Si la propia función asíncrona devuelve otro
awaitable como valor, le corresponde al llamador esperarlo.

Los demás invocables comienzan en el ejecutor, incluidas las instancias con
`async __call__` que la inspección no clasifique como funciones corrutina. Si
la llamada devuelve un awaitable, se espera una vez en el bucle del llamador.
Esto incluye las corrutinas basadas en generadores. Los generadores ordinarios se
devuelven como valores. Si el invocable devuelve un `Future` pendiente, usa uno
asociado al bucle del llamador. Los argumentos y los recursos usados por la parte
síncrona deben poder utilizarse desde un hilo del ejecutor.

### Programar y observar tareas

`createTask` es una llamada síncrona que programa la corrutina en el bucle
activo y devuelve una tarea. La tarea hereda el contexto de su creación.
Conserva la referencia y usa `await` para obtener su resultado o excepción.

```python
from contextvars import ContextVar

from orionis.aio import Loop


request_id = ContextVar("request_id", default="missing")


async def read_request() -> str:
    return request_id.get()


async def main() -> tuple[str, str]:
    token = request_id.set("req-42")
    try:
        task = Loop.createTask(read_request(), name="read-request")
        request_id.set("next-request")
        return task.get_name(), await task
    finally:
        request_id.reset(token)


print(Loop.run(main()))  # ('read-request', 'req-42')
```

En una operación con runtime de fallos activo, la tarea queda bajo su supervisión
y puede cancelarse al finalizar el runtime. En otras operaciones, `createTask`
delega en `asyncio.create_task`. Las tareas locales de Orionis y los callbacks
posteriores a una respuesta se describen en
[`background`](../../../background/docs/es/README.md). Para persistencia y
reintentos, consulta [`queues`](../../../queues/docs/es/README.md).

### Gestionar un bucle propio o prestado

El registro de `asyncio` pertenece al hilo llamador. `getEventLoop()` busca
primero el bucle activo, después el registrado que siga abierto y, si no
encuentra ninguno, crea y registra uno. El llamador se hace cargo de la
limpieza y del cierre si esta llamada creó el bucle.

`eventLoopContext()` toma prestado el bucle activo o el registrado y abierto.
Las tareas y el cierre siguen a cargo del propietario, incluso si el bloque
falla. Si el contexto crea el bucle, se convierte en su propietario. Un
contexto anidado toma prestado el que registró el contexto externo.

```python
from asyncio import AbstractEventLoop

from orionis.aio import Loop


async def calculate(expected_loop: AbstractEventLoop) -> int:
    assert Loop.isLoopRunning()
    assert Loop.getEventLoop() is expected_loop
    return 42


with Loop.eventLoopContext() as outer:
    assert not Loop.isLoopRunning()
    with Loop.eventLoopContext() as inner:
        assert inner is outer
        result = inner.run_until_complete(calculate(inner))
    assert not outer.is_closed()

print(result, outer.is_closed())  # 42 True
```

Entra directamente en `eventLoopContext()` si quieres que la creación y el
cierre queden gestionados por el contexto. Si `getEventLoop()` ya registró un
bucle, un contexto posterior lo toma prestado. Usa `run_until_complete()`
desde código síncrono con un bucle inactivo. En código asíncrono usa `await`.

Al salir, un contexto propietario usa el mismo mecanismo de limpieza de
`asyncio.Runner` que `run` y `runSync`. Cancela las tareas pendientes y espera
su finalización, finaliza los generadores asíncronos, apaga el ejecutor
predeterminado y cierra el bucle. Se restaura el registro previo si su bucle aún
está abierto. En otro caso, se limpia el registro. Conserva abierto e inactivo
el bucle administrado al terminar el bloque para que pueda completarse la
limpieza.

### Adaptar una corrutina a una API síncrona

```python
from orionis.aio import Loop


async def lookup(code: str) -> str:
    return code.upper()


def lookup_sync(code: str) -> str:
    return Loop.runSync(lookup(code))


print(lookup_sync("orionis"))  # ORIONIS
```

`runSync` delega en `run` en el hilo llamador. Cada llamada independiente
administra su propio bucle, sin pasar por un ejecutor compartido. Un recurso
ligado a otro bucle conserva su afinidad. Dentro de un bucle activo, usa
`await lookup(...)`. Si ya creaste una corrutina y `run` o `runSync` la
rechaza porque hay un bucle activo, sigue siendo tu responsabilidad esperarla
o cerrarla.

## Cancelación y errores

- Si se cancela `execute` mientras espera al ejecutor, propaga
  `asyncio.CancelledError`. El envoltorio comprueba una señal al comenzar en el
  ejecutor y omite la llamada si para entonces se procesó la cancelación. Tras
  superar esa comprobación, el invocable puede seguir ejecutándose y completar
  sus efectos secundarios, como el envío SMTP o una escritura de archivo.
- Si la función ya iniciada entrega un resultado abandonado, se cierran las
  corrutinas nativas o basadas en generadores. Se aplica el mismo cierre a
  otros awaitables que expongan un método `close()` síncrono. Para un
  `Future` o una tarea se solicita la cancelación en su propio bucle si sigue
  abierto y se observa su excepción si ya había fallado.
- Los fallos tardíos del ejecutor o de la limpieza se entregan al runtime de
  fallos activo en el contexto de la operación o, en su ausencia, al manejador
  de excepciones del bucle llamador. Esto ocurre después de que el llamador deja
  de esperar el resultado. Si la cancelación llega tras comenzar a esperar el
  awaitable devuelto, se aplican las reglas de cancelación de ese awaitable.
- La concurrencia en el bucle es cooperativa. Los invocables asíncronos deben
  ceder el control para permitir que avancen otras tareas. La capacidad del
  trabajo en hilos depende del ejecutor predeterminado del bucle.

## Selección del bucle y configuración

La selección se aplica al crear un bucle. Los bucles prestados conservan su
implementación y su ejecutor.

| Plataforma | Factoría al crear un bucle |
| --- | --- |
| Fuera de Windows | `uvloop.new_event_loop()` si `uvloop` se importa. Ante `ImportError`, usa `asyncio.new_event_loop()`. |
| Windows | `asyncio.ProactorEventLoop()` cuando está disponible. Si el atributo falta, usa `asyncio.new_event_loop()`. |

La distribución instala `aio` con Orionis y declara `uvloop` como dependencia
fuera de Windows. [Metadatos del paquete](../../../../pyproject.toml)

`Loop` conserva la factoría seleccionada a nivel de clase y protege la detección
de `uvloop` con un bloqueo. Los bucles se registran en `asyncio` por hilo. La
API de `Loop` carece de parámetros para configurar la factoría o los hilos del
ejecutor y no lee claves de configuración ni variables de entorno de Orionis.

## Uso dentro de Orionis

- Las interfaces de consola usan `run` como punto de entrada.
  [`reactor`](../../../../reactor) y [CLI de Orionis](../../../console/cli.py)
- El subsistema de correo usa `execute` para resolver invocables y ejecutar
  trabajo bloqueante. [Compositor](../../../mail/composer.py),
  [SMTP](../../../mail/transports/smtp.py) y
  [transporte de archivo](../../../mail/transports/file.py)
- La supervisión de tareas y el informe de errores se describen en la
  [guía del runtime de fallos](../../../failure/docs/es/README.md).

[Índice en español](README.md) · [Referencia de la API](api-reference.md)
