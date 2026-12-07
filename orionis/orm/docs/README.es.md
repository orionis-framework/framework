# ORM y consultas

`orionis.orm` ofrece modelos Active Record, un constructor fluido de consultas
SQL, relaciones y factories de datos de prueba. Los modelos devuelven instancias
tipadas; `DB.table(...)` usa el mismo lenguaje de consultas, pero devuelve
diccionarios.

Los modelos asocian columnas declaradas con atributos, registran cambios y
pueden añadir eventos, scopes y eliminación lógica. Las relaciones se consultan
individualmente o se cargan por lotes. Las factories construyen modelos sin
base de datos o los guardan mediante su ciclo de vida normal.

El builder compone un plan mutable de forma síncrona. Usa `await` para leer o
escribir datos y `async for` para recorrer lotes.
[Database](../../database/docs/es/README.md) resuelve conexiones, compila los
planes para el dialecto SQL y administra transacciones y migraciones.
Arranca la aplicación antes de usar `DB` o consultar modelos y crea antes las
tablas: declarar un modelo o una `TableDefinition` no ejecuta DDL.

## Elegir una guía

[Índice en español](es/README.md) | [English index](README.md) |
[Índice para agentes (`llms.txt`)](llms.txt)

| Tarea | Guía |
| --- | --- |
| Declarar modelos, convertir atributos o guardar registros | [Modelos, atributos y persistencia](es/models-and-attributes.md) |
| Filtrar, unir, paginar, leer por lotes o escribir en bloque | [Consultas](es/querying.md) |
| Definir relaciones o trabajar con una tabla pivote | [Relaciones](es/relationships.md) |
| Reutilizar filtros o controlar el ciclo de vida de un modelo | [Eventos, scopes y eliminación lógica](es/events-and-scopes.md) |
| Generar datos de prueba con estados y secuencias | [Factories y pruebas](es/factories-and-testing.md) |
| Elegir tipos, valores predeterminados o restricciones | [Tipos y restricciones del esquema](es/schema-and-type-reference.md) |
| Verificar importaciones, configuración, firmas y excepciones | [Referencia de API](es/api-reference.md) |
