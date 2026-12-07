# Gestión de fallos de aplicación

Los límites de ejecución del framework observan fallos una vez activado el runtime. Usa `capture()` para la excepción original y `capture_result()` para un valor que el responsable de la ejecución clasifica como fallo. Los responsables de HTTP y CLI pueden pedir a `Catch` que presente una excepción en el ámbito activo.

## Por dónde empezar

| Objetivo | Guía |
| --- | --- |
| Capturar un fallo, interpretar su recibo o programar su observación | [Gestionar excepciones](handling-exceptions.md) |
| Registrar un manejador, conservar o personalizar los efectos predeterminados o migrar hooks antiguos | [Políticas de fallos](policies-and-reference.md) |
| Consultar una importación, firma, valor predeterminado o entidad | [Referencia de API](api-reference.md) |

## Componentes y requisitos

- `FailureRuntime` coordina la entrega, la deduplicación por operación, las protecciones de reporte y las tareas supervisadas.
- `IBaseExceptionHandler` define `handleFailure()` y `handleResult()`. `BaseExceptionHandler` aporta los efectos predeterminados para excepciones, incluido el registro y la presentación HTTP o CLI.
- `FailureContext` contiene datos de diagnóstico inmutables. `FailureHandling` reúne los efectos diferidos de un incidente. `FailureReceipt` comunica su estado.
- `CatchProvider` registra el singleton de `ICatch` y fija la fachada. `Catch.exception()` usa la entrada `kernel` del ámbito activo del contenedor. La captura requiere un runtime activo y funciona sin un ámbito de petición.

Orionis requiere Python 3.14 o posterior. El módulo usa los servicios HTTP, de consola, de registro y de contenedor de la aplicación. En código sin servidor, usa `await app.boot()` y `await app.aclose()` para delimitar el ciclo de ejecución.

Consulta el [arranque de Foundation](../../../foundation/docs/es/README.md), el manual de [HTTP](../../../http/docs/es/README.md) y el de [registro](../../../logging/docs/es/README.md).

[Portada en español](../README.es.md) · [Índice bilingüe](../README.md) · [English](../en/README.md) · [llms.txt](../llms.txt)
