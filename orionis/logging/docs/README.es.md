# Logging en Orionis

`orionis.logging` registra eventos de aplicación en archivos UTF-8. El servicio se expone mediante `ILogger` y la fachada `Log`. Cada canal define el archivo, el umbral de severidad y la política de rotación. La entrega es síncrona por defecto y admite una cola acotada opcional.

| Tema | Español | English |
| --- | --- | --- |
| Descripción del módulo | [Manual en español](es/README.md) | [English manual](en/README.md) |
| Eventos, severidad y canales activos | [Registro de eventos](es/writing-logs.md) | [Recording events](en/writing-logs.md) |
| Archivos, rotación y retención | [Canales y rotación](es/rotation-and-lifecycle.md) | [Channels and rotation](en/rotation-and-lifecycle.md) |
| Colas, errores de entrega y cierre | [Entrega y cierre](es/delivery-and-shutdown.md) | [Delivery and shutdown](en/delivery-and-shutdown.md) |
| Importaciones, firmas y errores | [Referencia de API](es/api-reference.md) | [API reference](en/api-reference.md) |

[Índice bilingüe](README.md) · [Referencia para agentes de programación](llms.txt)
