# Contenedor de servicios

El contenedor asocia una clase de contrato o un alias con una implementación. Usa anotaciones de tipo disponibles en tiempo de ejecución para resolver dependencias. Puede crear un servicio en cada resolución, reutilizarlo por contenedor o reutilizarlo dentro del ámbito (scope) activo.

## Por dónde empezar

| Objetivo | Guía |
| --- | --- |
| Registrar una clase o instancia, resolver un servicio o inyectar argumentos en un callable | [Registro e invocación](bindings-and-invocation.md) |
| Registrar servicios de carga inmediata o diferida con `Application` o exponerlos mediante una fachada | [Proveedores y fachadas](providers-and-facades.md) |
| Aislar el estado de una petición o un comando, entender las tareas hijas o gestionar los valores de un ámbito | [Ámbitos y concurrencia](scopes-and-concurrency.md) |
| Consultar una importación, firma, valor predeterminado o excepción | [Referencia de API](api-reference.md) |

## Componentes

- `Container` implementa `IContainer`. Los ejemplos independientes usan subclases distintas porque el constructor devuelve un contenedor por clase concreta.
- `ScopeManager` guarda instancias para un contexto asíncrono. Los kernels HTTP y de consola abren ámbitos en sus respectivos puntos de entrada.
- `Application` extiende `Container` y controla el ciclo de vida de los proveedores. Las fachadas resuelven a través de la aplicación o leen del ámbito activo, según la clase de fachada.

Orionis requiere Python 3.14 o posterior. Importa en tiempo de ejecución los tipos que el contenedor debe inyectar. Resuelve los registros de tipo `scoped` dentro de `async with container.beginScope():`.

El contenedor no tiene opciones de entorno propias. Configura el descubrimiento y el inicio de proveedores en `Application`.

Para el inicio de la aplicación y la integración con esquemas, consulta [foundation](../../../foundation/docs/es/README.md) y [schemas](../../../schemas/docs/es/README.md).

[Portada en español](../README.es.md) · [Índice bilingüe](../README.md) · [English](../en/README.md) · [llms.txt](../llms.txt)
