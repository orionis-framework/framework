# Referencia de la API de `orionis.aio`

`Loop` es la única exportación pública de `orionis.aio`. Usa
`from orionis.aio import Loop`. La exportación se resuelve al acceder a ella y
es la misma clase que devuelve `from orionis.aio.loop import Loop`.
Invoca sus métodos directamente sobre la clase, sin instanciarla.

## Ejecución desde código síncrono

### `Loop.run`

```text
def run[T](coro: Coroutine[Any, Any, T]) -> T: ...
```

Recibe un objeto corrutina nativo, como el que devuelve `main()` para una
función declarada con `async def`. Crea un bucle propio, ejecuta la corrutina
en el hilo llamador y devuelve su valor `T`. Un bucle registrado pero
inactivo se restaura si sigue abierto después de cerrar el bucle administrado.

| Excepción | Cuándo ocurre |
| --- | --- |
| `TypeError("A coroutine object is required")` | `coro` es una función, un valor común u otro tipo de awaitable, como una tarea, un `Future` o una corrutina basada en un generador. La comprobación del tipo se hace primero. |
| `RuntimeError` | Ya hay un bucle activo en el hilo llamador. La corrutina rechazada sigue sin consumirse. Espérala dentro del bucle activo o ciérrala si vas a descartarla. |
| `RuntimeError` durante la limpieza | El bucle administrado se cerró prematuramente o sigue ejecutándose al salir. |

Las excepciones de la corrutina, como `asyncio.CancelledError` y
`KeyboardInterrupt`, se propagan al llamador.

### `Loop.runSync`

```text
def runSync[T](coro: Coroutine[Any, Any, T]) -> T: ...
```

Delega en `Loop.run(coro)` en el hilo llamador. Conserva las precondiciones, el
resultado, el ciclo de vida, las excepciones y el contexto de la llamada. Si
el hilo ya ejecuta un bucle, espera directamente la corrutina con `await`.

## Consulta y gestión del bucle

### `Loop.getEventLoop`

```text
def getEventLoop() -> asyncio.AbstractEventLoop: ...
```

Devuelve el bucle activo en el hilo llamador si existe. En su ausencia,
devuelve el bucle abierto registrado con `asyncio`. Si falta el registro o
contiene un bucle cerrado, crea y registra otro. El llamador se ocupa del
cierre únicamente si esta llamada creó el bucle. Crear o recuperar un bucle
registrado e inactivo lo deja inactivo.

### `Loop.eventLoopContext`

```text
def eventLoopContext() -> Generator[asyncio.AbstractEventLoop]: ...
```

Administrador de contexto **síncrono** que entrega un
`asyncio.AbstractEventLoop` mediante `with Loop.eventLoopContext() as loop:`.
La función en el código fuente está decorada con `@contextmanager` y su
anotación es `Generator[asyncio.AbstractEventLoop]`.

Si ya hay un bucle activo o registrado y abierto, el contexto lo toma prestado
y deja su limpieza a su propietario. En ausencia de un bucle abierto crea uno,
lo registra y lo limpia al salir, incluso si el bloque lanza una excepción.
La salida puede lanzar `RuntimeError` si el bucle propio se cerró manualmente
antes de la limpieza o sigue en ejecución. Consulta el [ciclo de
vida](async-execution.md#gestionar-un-bucle-propio-o-prestado).

### `Loop.isLoopRunning`

```text
def isLoopRunning() -> bool: ...
```

Devuelve `True` si se está ejecutando un bucle en el hilo llamador y `False`
en los demás casos, incluido un hilo con un bucle registrado e inactivo.
La consulta carece de efectos sobre el registro.

## Despacho y programación de tareas

### `Loop.execute`

```text
@overload
async def execute[R, **P](
    func: Callable[P, Awaitable[R]],
    /,
    *args: P.args,
    **kwargs: P.kwargs,
) -> R: ...

@overload
async def execute[R, **P](
    func: Callable[P, R],
    /,
    *args: P.args,
    **kwargs: P.kwargs,
) -> R: ...
```

Usa `await Loop.execute(callback, ...)` desde un bucle activo. Pasa
`func` por posición. `args` y `kwargs` se reenvían al invocable y sus
valores predeterminados son los de esa función. Las sobrecargas expresan el
resultado de un invocable con retorno awaitable o directo. La implementación
usa `Callable[..., Any]` y devuelve `Any` en su anotación de retorno.

Una función clasificada como corrutina por `inspect.iscoroutinefunction()` se
invoca y se espera en el mismo bucle. Para los demás invocables, el
ejecutor predeterminado realiza la llamada con una copia del contexto del
llamador. Después, el bucle espera una vez el resultado si es awaitable o lo
devuelve tal cual. Cada ruta resuelve un solo nivel de awaitable. Si una
función `async def` devuelve otra corrutina, el llamador recibe esa corrutina.

El método lanza `TypeError("The provided object is not callable")` si recibe un
objeto no invocable, como una corrutina ya creada. Los errores al despachar o
ejecutar la función y al esperar su resultado se propagan al llamador.
Enviar trabajo síncrono a un ejecutor predeterminado que ya se ha apagado
puede provocar `RuntimeError`. Si el llamador se cancela durante la espera
del ejecutor, recibe `asyncio.CancelledError`. El trabajo ya iniciado puede
finalizar más tarde.
Consulta [la gestión de resultados abandonados y errores
tardíos](async-execution.md#cancelación-y-errores).

### `Loop.createTask`

```text
def createTask[T](
    coro: Coroutine[Any, Any, T],
    *,
    name: str | None = None,
) -> asyncio.Task[T]: ...
```

Programa `coro` en el bucle activo y devuelve la tarea inmediatamente de
forma síncrona. `name` es opcional y se pasa solo por nombre. Con el valor
predeterminado `None`, `asyncio` se encarga del nombre. La tarea conserva el
contexto de creación y al esperarla se obtiene `T` o la excepción de la
corrutina.

Si el runtime de fallos está activo en el contexto de la operación, este
supervisa la tarea. Durante el apagado del runtime, una nueva tarea supervisada
puede cancelarse antes de que se ejecute su corrutina. En ausencia del runtime,
se aplica la validación de `asyncio.create_task`, incluida la excepción
`TypeError` para objetos incompatibles con su contrato de corrutina. En ambos
caminos, llamar fuera de un bucle activo provoca `RuntimeError`. Si la
programación falla, el llamador conserva la responsabilidad sobre la corrutina
que ya creó.

## Implementación y pruebas

La detección de factorías, la administración de `Runner`, la limpieza de
resultados abandonados y los atributos con prefijo `_` son mecanismos
internos. Para consultar el contrato en el repositorio, usa la
[exportación](../../__init__.py), la [clase](../../loop.py) y las pruebas de
[exportación](../../../../tests/aio/test_package.py),
[ejecución y propiedad](../../../../tests/aio/test_loop.py) y
[cancelación](../../../../tests/aio/test_cancellation.py).

[Índice en español](README.md) · [Guía de ejecución](async-execution.md)
