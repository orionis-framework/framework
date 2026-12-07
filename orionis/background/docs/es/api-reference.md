# Referencia de la API de tareas en segundo plano

Usa `from orionis.background import BackgroundTask, BackgroundTasks`. Son
las dos exportaciones diferidas del paquete y corresponden a las mismas
clases que se importan desde `orionis.background.task` y
`orionis.background.tasks`. Para el ciclo de la respuesta y los ejemplos,
consulta la [guía de ejecución](response-tasks.md).

## `BackgroundTask`

```text
class BackgroundTask(IBackgroundTask):
    def __init__[**P](self, func: Callable[P, object], *args: P.args, **kwargs: P.kwargs) -> None: ...
    async def __call__(self) -> None: ...
    async def run(self) -> None: ...
```

Pasa el propio invocable y los argumentos que debe recibir. El constructor
los guarda y clasifica el invocable. La ejecución y la validación de sus
argumentos se difieren hasta esperar la tarea. Puedes pasar `func` por
posición o por nombre. Si el invocable también tiene un argumento por nombre
llamado `func`, fíjalo antes con `functools.partial`.

Usa `await task()` o `await task.run()`. `run()` delega en `self()` y ambos
métodos devuelven `None`. Las funciones corrutina y las instancias con un
`__call__` asíncrono se esperan en el bucle activo, incluidas las variantes
creadas con `functools.partial`. Los demás invocables se ejecutan en el
ejecutor predeterminado del bucle con una copia del contexto `contextvars`
del llamador. Si el invocable síncrono devuelve un objeto que admite `await`,
la tarea lo espera en el bucle del llamador. El resultado final se descarta.
Cada invocación vuelve a ejecutar el invocable.

## `BackgroundTasks`

```text
class BackgroundTasks(BackgroundTask):
    tasks: list[BackgroundTask]
    def __init__(self, tasks: Sequence[BackgroundTask] | None = None) -> None: ...
    def addTask[**P](self, func: Callable[P, object], *args: P.args, **kwargs: P.kwargs) -> None: ...
    async def __call__(self) -> None: ...
```

El constructor copia la secuencia opcional a la lista pública `tasks`.
`None` o una secuencia vacía producen una lista vacía. `addTask()` envuelve
el invocable y sus argumentos en una `BackgroundTask`, la agrega a la lista
y devuelve `None`. Completa la colección antes de ejecutarla o devolver la
respuesta.

Usa `await tasks()` o el método heredado `await tasks.run()`. La colección
espera sus elementos en orden de inserción y se detiene ante la primera
excepción o cancelación. Una colección vacía devuelve `None` de inmediato.
Si vuelves a ejecutarla, empieza por el primer elemento de su contenido
actual. Puedes anidar colecciones en la secuencia del constructor o pasar
una colección como invocable a `addTask()`.

## `IBackgroundTask`

Importa el contrato abstracto desde `orionis.background.contracts.task`.

```text
class IBackgroundTask(ABC):
    @abstractmethod
    async def run(self) -> None: ...
```

Implementa `run()` para consumidores de este contrato. Para personalizar
una tarea que se adjunta a una respuesta o colección, hereda de
`BackgroundTask` y redefine `async __call__()`. Las respuestas y colecciones
invocan directamente la tarea, y el método heredado `run()` usa esa misma
implementación.

## Adjuntar una tarea a una respuesta HTTP

Importa `Response` desde `orionis.http` u `orionis.http.responses`. Esta
es la parte de su interfaz relacionada con tareas en segundo plano.

```text
class Response:
    def __init__(
        self: Self,
        content: Any | None = None,
        status_code: HTTPStatus | int = 200,
        headers: Mapping[str, str] | None = None,
        media_type: str | None = None,
        background: BackgroundTask | None = None,
    ) -> None: ...
    def withBackground(self: Self, background: BackgroundTask | None) -> Self: ...
    async def runBackground(self: Self) -> None: ...
```

Una respuesta tiene un solo atributo `background`. El constructor y
`withBackground()` aceptan `BackgroundTask`, sus subclases o `None`.
Otros valores producen `TypeError`, incluido un objeto que solo cumple
`IBackgroundTask`. `withBackground(task)` reemplaza la tarea y devuelve
la misma respuesta. `withBackground(None)` la desvincula.

`runBackground()` espera la tarea mediante `await background()` si el
atributo se evalúa como verdadero. Devuelve `None` y conserva la tarea
adjunta. Al volver a invocarlo puedes repetir el trabajo. Los adaptadores
HTTP llaman a este método tras una entrega que admite el callback.
Deja esa llamada a cargo del adaptador en los handlers de ruta.

La factoría `response` de `orionis.http` acepta `background=None` en
`make`, `html`, `json`, `text`, `redirect`, `stream`, `eventStream`, `file`,
`download`, `noContent` y `view`. En `response.view()` y `View.make()`,
`background` se pasa exclusivamente por nombre.
`PendingView.withBackground(background)` devuelve la vista pendiente y
encola el cambio para validarlo al esperar la vista.
[Respuestas HTTP](../../../http/docs/es/responses.md) ·
[Renderizado de plantillas](../../../view/docs/es/rendering-templates.md)

## Fallos de ejecución

- Un invocable o argumentos inválidos normalmente producen `TypeError`
  al ejecutar la tarea. Los errores del invocable o del objeto que espera
  la tarea se propagan después del intento de reportarlos.
- La ejecución normal registra el éxito mediante la fachada `Log` de la
  aplicación. Identifica el invocable por su `__qualname__` si está disponible,
  o por el nombre de su clase. Mantén el logger disponible para las
  invocaciones manuales. Un fallo al registrar el éxito se propaga después de
  completar el efecto. Si el invocable falla, un error del logger de respaldo
  conserva la excepción original del invocable.
- Si llega una cancelación durante la espera del ejecutor, la tarea espera
  a que termine el trabajo síncrono antes de propagar `asyncio.CancelledError`.
  Si el ejecutor devuelve un objeto que admite `await` y quedó abandonado,
  lo libera cuando es posible. La cancelación durante trabajo asíncrono
  sigue el comportamiento del invocable o resultado que se está esperando.

[Índice en español](README.md) · [Implementación de la tarea](../../task.py) ·
[Implementación de la colección](../../tasks.py) · [Contrato](../../contracts/task.py) ·
[Implementación de la respuesta](../../../http/responses.py)
