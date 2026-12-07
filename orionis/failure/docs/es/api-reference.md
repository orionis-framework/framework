# Referencia de API de fallos

[Índice del manual](README.md) · [English](../en/api-reference.md)

## Importaciones

| Interfaz | Módulo |
| --- | --- |
| Servicio `Catch` | [`orionis.failure`](../../__init__.py) |
| Fachada `Catch` | [`orionis.support.facades`](../../../support/facades/__init__.py) |
| `ICatch` | [`orionis.failure.contracts`](../../contracts/__init__.py) |
| `IBaseExceptionHandler` | [`orionis.failure.contracts.handler`](../../contracts/handler.py) |
| `BaseExceptionHandler` | [`orionis.failure.base`](../../base/__init__.py) |
| `FailureContext`, `FailureHandling`, `FailureReceipt`, `Throwable` | [`orionis.failure.entities`](../../entities/__init__.py) |
| `KernelContext` | [`orionis.failure.enums`](../../enums/__init__.py) |
| `capture`, `capture_result`, `capture_nowait`, `operation`, `get_runtime` | [`orionis.failure.runtime`](../../runtime.py) |
| `CatchProvider` | [`orionis.failure.provider`](../../provider.py) |

## Manejador de aplicación

Estos son los hooks asíncronos que exige `IBaseExceptionHandler`.

```text
async handleFailure(exception: BaseException, context: FailureContext) -> FailureHandling | None
async handleResult(value: object, context: FailureContext) -> FailureHandling | None
```

Registra una clase a nivel de módulo con `app.withExceptionHandler(HandlerClass)` antes de crear la aplicación. `BaseExceptionHandler` proporciona ambos hooks. Su `handleFailure()` devuelve un plan `FailureHandling` y su `handleResult()` devuelve `None`. Un override puede devolver `None` para omitir efectos.

```text
BaseExceptionHandler(default_responses: DefaultResponses, application: IApplication)
toThrowable(exception: BaseException) -> Throwable
isExceptionIgnored(exception: BaseException) -> bool
```

`dont_catch` es un `frozenset` vacío por defecto. `isExceptionIgnored()` comprueba la clase exacta de la excepción y lanza `TypeError` con un valor que no sea una excepción. `toThrowable()` conserva el traceback nativo y construye el mensaje con `str(exception)`.

Estos métodos directos obsoletos emiten `DeprecationWarning`. El runtime invoca los dos hooks actuales. Consulta [Políticas de fallos](policies-and-reference.md).

```text
async report(exception: BaseException, log: ILogger) -> Throwable | None
async handleCLI(exception: BaseException, console: Console) -> None
async handleHTTP(exception: BaseException, request: Request | TransportAdapter) -> Response | None
```

## Servicio y fachada Catch

```text
Catch(app: IApplication)
async capture(exception: BaseException, *, context: FailureContext) -> FailureReceipt | None
async exception(exception: BaseException, request: Request | TransportAdapter | None = None) -> Response | None
```

El servicio implementa `ICatch`. La fachada resuelve ese singleton mediante `await Catch.resolve()` y expone los dos métodos asíncronos. `capture()` requiere un runtime activo y se ocupa de la observación sin solicitar presentación. `exception()` necesita un ámbito con una entrada `kernel` y solicita presentación para `KernelContext.HTTP` o `KernelContext.CONSOLE`. En HTTP, pasa la petición o el adaptador de transporte. Si falta el ámbito o el kernel, lanza `RuntimeError`. El uso explícito del servicio también puede presentar mediante un coordinador independiente. Si falla la presentación diferida, se vuelve a lanzar la excepción original. Consulta [Catch](../../catch.py) y el [stub de la fachada](../../../support/facades/catch.pyi).

## Puntos de entrada del runtime

```text
async capture(
    exception: BaseException,
    *,
    app: object | None = None,
    runtime: FailureRuntime | None = None,
    flow: str = "runtime",
    phase: str = "execution",
    operation: str | None = None,
    correlation_id: str | None = None,
    parent_event_id: str | None = None,
    expected: bool = False,
    metadata: Mapping[str, object] | None = None,
) -> FailureReceipt | None

async capture_result(
    value: object,
    *,
    app: object | None = None,
    runtime: FailureRuntime | None = None,
    flow: str = "runtime",
    phase: str = "result",
    operation: str | None = None,
    correlation_id: str | None = None,
    expected: bool = True,
    metadata: Mapping[str, object] | None = None,
) -> FailureReceipt | None

capture_nowait(
    exception: BaseException,
    *,
    app: object | None = None,
    runtime: FailureRuntime | None = None,
    flow: str = "runtime",
    phase: str = "execution",
    operation: str | None = None,
    correlation_id: str | None = None,
    expected: bool = False,
    metadata: Mapping[str, object] | None = None,
) -> asyncio.Future | ThreadFuture | None
```

- `capture()` observa una excepción y devuelve un recibo. Pasa `parent_event_id` para asociar un incidente anterior cuando el trabajo pasa a otra tarea.
- `capture_result()` observa un resultado que su responsable clasifica como fallo. Cada llamada obtiene un recibo y deja el valor original en manos del llamador.
- `capture_nowait()` devuelve una tarea o un futuro de asyncio en el bucle activo del runtime, o un `concurrent.futures.Future` (mostrado como `ThreadFuture`) desde otro hilo. `None` también cubre la programación indisponible o las señales excluidas.

`capture()` y `capture_nowait()` excluyen `CancelledError`, `KeyboardInterrupt`, `SystemExit` y `GeneratorExit` cuando son la excepción recibida directamente. Los grupos de excepciones se entregan intactos. La captura requiere un runtime activo. La cancelación del llamador y las señales de control de un hook o efecto pueden propagarse. Consulta [Gestionar excepciones](handling-exceptions.md).

```text
operation(
    app: object | None = None,
    *,
    runtime: FailureRuntime | None = None,
    flow: str = "runtime",
    operation: str | None = None,
    correlation_id: str | None = None,
    isolated: bool = False,
)
get_runtime(app: object | None = None) -> FailureRuntime | None
```

`operation()` devuelve un gestor de contexto síncrono para los metadatos y la deduplicación. Su responsable sigue capturando o propagando sus propios fallos. Los helpers heredan el flujo, el nombre y la correlación de la operación activa compatible cuando se pasan los valores predeterminados correspondientes. `isolated=True` usa un registro de incidentes separado. `get_runtime()` busca el runtime activo de la aplicación indicada o de la operación actual. Foundation controla la activación, el cierre y la espera de reportes pendientes en las aplicaciones normales.

El tiempo límite cooperativo predeterminado es de 5,0 segundos por acción protegida, incluida la selección mediante hooks, el registro o la presentación. Los adaptadores del framework pueden usar `current_operation()` y `handoff()` para transferir un incidente observado a un responsable compatible y activo. El código de aplicación suele usar los helpers de captura y delegar la propiedad del runtime en Foundation.

## Entidades del incidente

### FailureContext

Contexto inmutable con parámetros por palabra clave. Sus valores predeterminados son `flow="runtime"`, `phase="execution"`, `expected=False` y `reporting_allowed=True`. `operation`, `correlation_id`, `event_id` y `parent_event_id` son `None` por defecto. `metadata` parte de un mapa vacío y queda en modo de solo lectura.

Los metadatos conservan hasta 32 entradas con claves de texto. Las claves admiten hasta 128 caracteres y los valores de texto hasta 1024. Los valores ordinarios admitidos son cadenas, enteros, flotantes, booleanos y `None`. Los valores bajo claves que contienen `password`, `secret`, `token`, `authorization` o `cookie` se sustituyen por `[REDACTED]` sin distinguir mayúsculas. Usa identificadores seguros y deja los objetos de petición y ámbito en manos del responsable de la ejecución. [Implementación del contexto](../../entities/context.py)

### FailureHandling

Plan mutable con parámetros por palabra clave. `logging` y `presentation` tienen valor predeterminado `None`, y `reported` y `degraded` parten de `False`. El callback de registro se ejecuta sin argumentos. El de presentación recibe `flow` y `request` por palabra clave. Ambos son asíncronos.

```text
async complete() -> None
async present(*, flow: str, request: object | None = None) -> object
```

Cada método ejecuta su efecto como máximo una vez y conserva el resultado o el fallo. Las llamadas recursivas al mismo efecto en la tarea que ya lo ejecuta lanzan `RuntimeError`. Devuelve el plan al runtime para que ejecute el registro bajo sus protecciones y deja la presentación al responsable del protocolo. [Implementación del plan](../../entities/handling.py)

### FailureReceipt y Throwable

`FailureReceipt` es inmutable y se construye por palabra clave. Requiere `event_id`. Sus indicadores parten de `False`.

| Indicador | Significado |
| --- | --- |
| `delivered` | El hook configurado devolvió un valor válido, incluido `None`. |
| `reported` | El efecto de registro terminó, posiblemente a través de la política de respaldo. |
| `duplicate` | La excepción reutilizó un incidente de la misma operación. El recibo puede reflejar una entrega todavía en curso. |
| `degraded` | El reporte necesitó respaldo o los efectos no pudieron completarse normalmente. |

`Throwable` es un registro inmutable que se construye por palabra clave con `classtype`, `message`, `args` y `traceback=None`. El manejador base convierte cada argumento a texto y conserva el traceback original. [Implementación de Throwable](../../entities/throwable.py)
