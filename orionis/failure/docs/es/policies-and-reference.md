# Políticas de manejo de fallos

El manejador de una aplicación recibe la excepción original o un resultado que el responsable de la ejecución ha declarado fallido. El manejador selecciona efectos diferidos. El runtime completa el registro y el responsable de la ejecución decide si solicita la presentación. Consulta la [referencia de API](api-reference.md) para ver las interfaces y [captura y presentación](handling-exceptions.md) para el ciclo de ejecución.

## Registrar el manejador de la aplicación

Define una subclase importable de `BaseExceptionHandler` y llama a `app.withExceptionHandler(YourHandler)` en el arranque antes de `app.create()`. La aplicación guarda el módulo y el nombre de la clase. El valor predeterminado del framework es `BaseExceptionHandler`. Con un arranque compilado se reutiliza la selección guardada hasta invalidar la instantánea. [Manejador de la aplicación de ejemplo](../../../../app/exceptions/handler.py) · [Caché de arranque](../../../foundation/docs/es/paths-and-caching.md)

La aplicación construye el manejador configurado mediante el contenedor y guarda una instancia compartida. La construcción se realiza fuera de los ámbitos de petición y operación. Mantén el estado de una petición o un incidente dentro del método y sus callbacks. Una implementación directa de `IBaseExceptionHandler` debe implementar los dos métodos asíncronos.

- `handleFailure(exception, context)` recibe la excepción original. Devuelve un plan `FailureHandling` o devuelve `None` para entregar el evento sin efectos.
- `handleResult(value, context)` recibe un resultado declarado explícitamente como fallo. La implementación base devuelve `None`. Un plan personalizado puede registrar el resultado y el responsable de la ejecución sigue decidiendo qué hacer con él. El runtime no solicita presentación al capturar resultados.

## Seleccionar u omitir los efectos predeterminados

| Condición | Registro seleccionado por el manejador base | Presentación seleccionada por el manejador base |
| --- | --- | --- |
| La clase exacta de la excepción figura en `dont_catch` | Ninguno | Ninguna |
| La excepción es esperada o el registro está deshabilitado | Ninguno | Disponible |
| Las demás excepciones | Una entrada ERROR con la excepción original y su traza | Disponible |

`dont_catch` es un `frozenset` vacío a nivel de clase por defecto. Añadir una clase excluye ese tipo exacto de los efectos base. Para excluir subclases, inclúyelas por separado. El runtime sigue entregando el incidente al manejador. Usa `context.expected` cuando el responsable de la ejecución espera el fallo y la presentación debe quedar disponible. Las políticas personalizadas deciden cómo tratar los fallos esperados. El runtime omite el registro diferido cuando está deshabilitado y marca la entrega como degradada, con un diagnóstico en stderr para fallos inesperados. [Manejador base](../../base/handler.py) · [Runtime](../../runtime.py)

Para conservar el comportamiento existente en una redefinición, parte del plan heredado y devuélvelo con los cambios necesarios. Deja los callbacks diferidos y evita capturar el mismo evento desde el método o sus callbacks. Una presentación HTTP personalizada en una ruta delegada al manejador debe devolver una respuesta del framework cuando el responsable de la ejecución la necesita.

## Entender la presentación predeterminada

Para HTTP, el presentador base recibe la petición activa o su adaptador de transporte. Recorre el orden de resolución de métodos del tipo de excepción y elige el primer estado que coincida.

| Excepción | Estado |
| --- | --- |
| `AuthenticationException` | 401 |
| `JwtAuthenticationException` | 401 con challenge Bearer invalid_token |
| `JwtRequestException`, `JwtRefreshException` | 400 |
| `JwtStorageException` | 503 |
| `AuthorizationException` | 403 |
| `RouteNotFound` | 404 |
| `MethodNotAllowed` | 405 |
| `PayloadTooLargeException` | 413 |
| `UnsupportedMediaTypeException` | 415 |
| `CSRFTokenMismatchException` | 419 |

Las respuestas con estado asignado usan los mensajes públicos del framework. Con el guard de autenticación `token`, una respuesta de autenticación incluye `WWW-Authenticate: Bearer`. Las demás excepciones producen un 500 sin detalles internos con `Internal Server Error` cuando `app.debug` es falso. Estas rutas usan `request.wantsJson()` para elegir entre JSON y HTML. Con `app.debug` en verdadero, las excepciones sin estado asignado producen HTML de diagnóstico con la ruta, el método y los detalles de la excepción. Activa el modo de depuración solo donde esos detalles se puedan mostrar. [Respuestas predeterminadas](../../../http/default/responses.py)

El kernel HTTP observa las excepciones ordinarias antes de elegir una respuesta. Las políticas del endpoint y las rutas internas para límites de carga, validación o una ruta de respaldo configurada pueden devolver su propia respuesta. Las demás rutas delegan en `Catch.exception()`. Para CLI, la presentación nativa llama a `Console.exception()` y devuelve `None`. Otros flujos pueden reportar mediante sus propios puntos de ejecución. [Kernel HTTP](../../../http/kernel.py) · [Reactor de consola](../../../console/core/reactor.py)

## Personalizar una respuesta conservando el plan

Este manejador omite la clase exacta `PreviewAborted` y elige una respuesta JSON 503 fija para `ServiceBusy` cuando la presentación HTTP recibe una petición activa. Conserva el callback de registro heredado y las demás rutas de presentación. Usa la clase en el registro existente de tu aplicación.

```python
from typing import ClassVar

from orionis.failure.base import BaseExceptionHandler
from orionis.failure.entities import FailureContext, FailureHandling
from orionis.http.responses import JSONResponse


class PreviewAborted(Exception):
    pass


class ServiceBusy(Exception):
    pass


class ExceptionHandler(BaseExceptionHandler):
    dont_catch: ClassVar[frozenset[type[BaseException]]] = frozenset({PreviewAborted})

    async def handleFailure(
        self,
        exception: BaseException,
        context: FailureContext,
    ) -> FailureHandling:
        plan = await super().handleFailure(exception, context)
        fallback = plan.presentation
        if not isinstance(exception, ServiceBusy) or fallback is None:
            return plan

        async def present(*, flow: str, request: object | None = None) -> object:
            if flow == "http" and request is not None:
                return JSONResponse(
                    content={"message": "Service temporarily unavailable"},
                    status_code=503,
                )
            return await fallback(flow=flow, request=request)

        plan.presentation = present
        return plan
```

## Interpretar el contexto y los resultados de los callbacks

- `FailureContext` es inmutable. El flujo, la fase, la operación y los identificadores describen la ejecución sin retener la petición. Los metadatos conservan hasta 32 entradas con claves de texto y valores escalares, truncan las claves y los valores de texto y sustituyen por `[REDACTED]` los valores de claves asociadas a credenciales, como `token` o `authorization`. Usa datos de diagnóstico seguros. El logger predeterminado usa la excepción original y el filtrado de metadatos no sanitiza su mensaje ni su traza.
- `FailureHandling` es mutable y pertenece a un incidente. `complete()` y `present()` coordinan llamadas concurrentes y ejecutan su callback como máximo una vez. Los callbacks fallidos conservan el error y la primera traza. Llamar de forma recursiva a la misma acción desde su propia tarea lanza `RuntimeError`.
- `FailureReceipt.delivered` indica que se completó la entrega al método configurado. `reported` indica que se completó el registro y `degraded` que un efecto necesitó una alternativa o quedó incompleto. Los eventos esperados, excluidos o solo observados pueden entregarse sin una entrada ERROR.

El runtime aplica un tiempo límite cooperativo a la selección del manejador, el registro y la presentación que coordina. Si el método para excepciones falla o devuelve un resultado inválido, puede aplicarse la política base. Si falla el registro, el plan aún puede quedar disponible para presentar el fallo. El runtime diagnostica una sola vez un presentador fallido y propaga el fallo original conservando su causa. La cancelación real del llamador y las señales de control del proceso se propagan desde el reporte. El diagnóstico alternativo de stderr omite mensajes y trazas de las excepciones. [Contexto](../../entities/context.py) · [Plan de manejo](../../entities/handling.py) · [Runtime](../../runtime.py)

## Migrar un manejador antiguo

`BaseExceptionHandler.report()`, `handleHTTP()` y `handleCLI()` siguen disponibles para llamadas directas y emiten `DeprecationWarning`. El runtime y la fachada delegan en los métodos actuales. Mueve la política de excepciones a `handleFailure()`, devuelve el plan heredado para conservar los efectos nativos y coloca la política de resultados declarados fallidos en `handleResult()`. [Contrato del manejador](../../contracts/handler.py) · [Manejador base](../../base/handler.py)

[Volver al índice del módulo](README.md) · [English](../en/policies-and-reference.md)
