# Logging

Usa `Log` o inyecta `ILogger` para registrar eventos desde una aplicación Orionis iniciada. El servicio `Logger` inicializa el canal configurado en el primer uso. El canal predeterminado es `stack`, un solo archivo sin rotación.

| Objetivo | Guía |
| --- | --- |
| Escribir mensajes, consultar canales o usar el logger estándar de Python | [Registro de eventos](writing-logs.md) |
| Configurar rutas, umbrales, rotación y retención | [Canales y rotación](rotation-and-lifecycle.md) |
| Dimensionar una cola, manejar saturación, cambiar de canal o cerrar el logger | [Entrega y cierre](delivery-and-shutdown.md) |
| Consultar firmas, importaciones y puntos de extensión | [Referencia de API](api-reference.md) |

## Requisitos

Orionis requiere Python 3.14 o posterior. El proceso necesita acceso de escritura a los destinos configurados. Define los valores compartidos en la sección `logging` de la aplicación. Usa una aplicación iniciada para la fachada y los servicios del contenedor, o construye un logger independiente y hazte cargo de su cierre.

Consulta el [manual de Foundation](../../../foundation/docs/es/README.md) para el ciclo de vida de la aplicación y el [manual de Failure](../../../failure/docs/es/README.md) para la gestión centralizada de errores.

[Índice del módulo](../README.es.md) · [English](../en/README.md) · [llms.txt](../llms.txt)
