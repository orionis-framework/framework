# Documentación de `orionis.cache`

| Guía | Para qué sirve |
| --- | --- |
| [Caché de valores](caching-values.md) | Diseñar claves y reglas de invalidación, leer y escribir valores y compartir resoluciones de ausencias concurrentes. |
| [Almacenes y bloqueos](stores-and-locks.md) | Elegir y configurar un almacén, preparar la base de datos y entender el alcance y vencimiento de los bloqueos. |
| [Artefactos derivados de fuentes](source-artifacts.md) | Guardar o reconstruir un diccionario compilado local y aplicar la serialización enriquecida a datos de confianza. |
| [Referencia de API](api-reference.md) | Consultar imports, firmas, valores predeterminados y errores de la fachada y el repositorio. |

Usa Python 3.14 o posterior. Los ejemplos con un repositorio en memoria
pueden ejecutarse sin inicializar la aplicación. La fachada requiere
una aplicación Orionis inicializada. Consulta la guía de almacenes para
los requisitos del sistema de archivos, la base de datos, Redis o Memcached.

[Índice principal](../README.md) · [English](../en/README.md) · [Índice para agentes (`llms.txt`)](../llms.txt)

[Ciclo de vida de la aplicación](../../../foundation/docs/es/README.md) · [ORM](../../../orm/docs/es/README.md)
