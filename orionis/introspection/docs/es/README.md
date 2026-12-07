# Introspección y descubrimiento

Usa el módulo para inspeccionar código Python durante el arranque del framework o desde herramientas independientes. Sus reflectores devuelven nombres, miembros y firmas. El contenedor utiliza los metadatos de dependencias para invocar código, y el arranque de la aplicación y la consola pueden usar el descubrimiento de módulos.

| Objetivo | Guía |
| --- | --- |
| Inspeccionar un callable, una clase abstracta, una clase concreta o una instancia | [Reflexión](reflection.md) |
| Leer metadatos de dependencias, analizar importaciones o cargar clases descubiertas | [Dependencias y descubrimiento](dependencies-and-discovery.md) |
| Consultar una importación, firma, valor por defecto o tipo de retorno | [Referencia de API](api-reference.md) |

## Requisitos

Orionis requiere Python 3.14 o posterior. El paquete funciona sin configuración de aplicación y sin un contenedor en ejecución. Sus llamadas son síncronas, incluso cuando describen funciones asíncronas. Algunas operaciones requieren código fuente accesible, un módulo importable o anotaciones disponibles en tiempo de ejecución. Orionis reconoce las subclases de `msgspec.Struct` al registrar metadatos de esquemas.

Consulta el [manual del contenedor](../../../container/docs/es/README.md) para invocar código y resolver servicios, y el [manual de consola](../../../console/docs/es/README.md) para descubrir comandos.

[Índice del módulo](../README.es.md) · [English](../en/README.md) · [llms.txt](../llms.txt)
