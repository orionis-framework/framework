# Tipos y utilidades de soporte

`orionis.support` reúne tipos Python y utilidades de ejecución compartidos
por el framework. Usa colecciones y cadenas fluidas para operar en memoria,
entidades dataclass para exportar datos y fachadas para acceder a servicios
configurados. Transformar una colección no consulta la base de datos y
serializar una entidad no valida la entrada.

| Tarea | Guía |
| --- | --- |
| Filtrar, agrupar, deduplicar o transformar valores | [Colecciones y cadenas](es/collections-and-strings.md) |
| Elegir una estructura, exportar entidades anidadas o congelar configuración | [Entidades y estructuras](es/entities-and-structures.md) |
| Localizar una fachada, manejar fechas, inspeccionar errores o dimensionar workers | [Fachadas y utilidades](es/facades-and-runtime-utilities.md) |
| Delegar trabajo bloqueante, limitar la cola y terminar la limpieza tras una cancelación | [Concurrencia y cancelación](es/concurrency.md) |

La raíz del paquete no reexporta estas API. `orionis.support.types` y
`orionis.support.facades` cargan sus exportaciones bajo demanda. Las fachadas
respaldadas por el contenedor dependen de la configuración del servicio
correspondiente; los tipos autónomos y los pools propios no requieren arrancar la aplicación.

[Manual en español](es/README.md) · [English manual](README.md) · [Índice para agentes](llms.txt)
