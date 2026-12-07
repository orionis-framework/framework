# Documentación de `orionis.console`

| Guía | Para qué sirve |
| --- | --- |
| [Comandos y argumentos](commands-and-arguments.md) | Descubrir o registrar handlers, definir argumentos tipados y elegir códigos de salida. |
| [Salida y ejecución programática](output-and-programmatic-execution.md) | Usar los métodos de terminal o ejecutar un comando registrado en el proceso actual. |
| [Programación de tareas](task-scheduling.md) | Elegir disparadores y almacenamiento, registrar listeners y operar el scheduler. |
| [Comandos incluidos](built-in-commands.md) | Consultar generadores, operaciones de datos, comandos de mantenimiento y workers. |
| [Referencia de API](api-reference.md) | Consultar puntos de entrada públicos, firmas, valores predeterminados y manejo de fallos. |

Usa Python 3.14 o posterior con las dependencias Rich 15 y APScheduler 3
del proyecto. El lanzador instalado `orionis` importa `bootstrap.app` de
la aplicación actual. El script `reactor` de la plantilla usa el mismo
punto de entrada. Ejecuta los comandos desde la raíz de la aplicación.

Usa el scheduler para ejecutar comandos a horas específicas. Para jobs
serializados con reservas y reintentos, consulta [Colas](../../../queues/docs/es/README.md).

[Índice principal](../README.md) · [English](../en/README.md) · [Índice para agentes (`llms.txt`)](../llms.txt)
