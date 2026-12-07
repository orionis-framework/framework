# ORM y consultas

[Resumen del módulo](../README.es.md) | [English](../en/README.md) |
[Índice para agentes](../llms.txt)

1. [Modelos, atributos y persistencia](models-and-attributes.md): definir una entidad, proteger entrada y guardar cambios.
2. [Consultar, actualizar y paginar](querying.md): builders de modelos y tablas, filtros, joins, agregados, paginación, lotes y escrituras masivas.
3. [Relacionar y cargar modelos](relationships.md): relaciones directas, carga anticipada y tablas pivote.
4. [Eventos, scopes y soft deletes](events-and-scopes.md): comportamiento de dominio, políticas de consulta y eliminación lógica.
5. [Factories y pruebas](factories-and-testing.md): datos reproducibles, estados, secuencias y persistencia controlada.
6. [Tipos y restricciones del esquema](schema-and-type-reference.md): catálogo de tipos, modificadores, claves compuestas y definiciones compartidas.
7. [Referencia de API](api-reference.md): importaciones admitidas, configuración, tipos de retorno y errores.

El framework requiere Python 3.14 o posterior. Los ejemplos de declaración y
composición no se conectan a una base. Los que ejecutan consultas indican qué
tablas necesitan; usa una base aislada para probarlos.
