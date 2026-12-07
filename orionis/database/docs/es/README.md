# Bases de datos

Orionis separa la construcción de consultas de su ejecución. Los modelos y constructores del ORM describen la consulta. El módulo de base de datos selecciona una conexión, compila el plan para el dialecto SQL correspondiente y lo ejecuta. Usa `DB.table(...)` para obtener filas sin un modelo ORM o `Connection` para ejecutar SQL parametrizado directamente.

## Por dónde empezar

| Objetivo | Guía |
| --- | --- |
| Configurar un driver, elegir una conexión o ejecutar SQL | [Conexiones](connections.md) |
| Agrupar operaciones, usar savepoints o gestionar cancelaciones | [Transacciones](transactions.md) |
| Crear tablas, restricciones y definiciones reutilizables | [Esquemas](schema.md) |
| Aplicar o revertir cambios versionados y registrar datos iniciales | [Migraciones y seeders](migrations-and-seeders.md) |
| Elegir tipos de un dialecto y verificar el comportamiento en producción | [Dialectos y producción](dialects-and-production.md) |
| Consultar una importación, firma, valor predeterminado o excepción | [Referencia de API](api-reference.md) |

## Componentes y requisitos

- `ConnectionManager` selecciona conexiones con nombre a partir de la configuración de la aplicación. Cada `Connection` crea su motor en el primer uso y mantiene el estado de las transacciones de su tarea propietaria.
- `SQLCompiler` traduce planes del ORM y definiciones de tablas en sentencias de SQLAlchemy Core. El dialecto seleccionado determina el SQL resultante y las operaciones admitidas.
- `Schema` convierte las declaraciones de un blueprint en definiciones de tabla. `Migrator` y `SeederRunner` descubren archivos de la aplicación y registran cambios en la conexión seleccionada.

Orionis requiere Python 3.14 o posterior. SQLite funciona con la instalación base. Los demás motores requieren el extra correspondiente y pueden necesitar bibliotecas cliente. Construir consultas y elegir una conexión son operaciones síncronas. Usa `await` para el acceso a la base de datos. Utiliza las fachadas después del arranque de la aplicación o gestiona y desconecta una `Connection` explícita en programas independientes.

Consulta las [consultas del ORM](../../../orm/docs/es/querying.md) y el [arranque de la aplicación](../../../foundation/docs/es/README.md).

[Portada en español](../README.es.md) · [Índice bilingüe](../README.md) · [English](../en/README.md) · [llms.txt](../llms.txt)
