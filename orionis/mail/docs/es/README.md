# Correo

Orionis compone correos a partir del sobre, el contenido y los adjuntos. Renderiza las vistas configuradas, lee los adjuntos del almacenamiento y entrega el mensaje MIME resultante a un transporte. Usa `Mail` o inyecta `IMailManager` en el código de aplicación.

| Objetivo | Guía |
| --- | --- |
| Declarar destinatarios, componer los cuerpos y añadir adjuntos | [Composición](composing-mail.md) |
| Enviar desde una aplicación iniciada, usar callbacks e interpretar resultados | [Envíos y resultados](sending-and-results.md) |
| Elegir un mailer, configurar SMTP, publicar un `.eml` o añadir un driver | [Transportes y extensiones](transports-and-extensions.md) |
| Consultar importaciones públicas, firmas y excepciones | [Referencia de API](api-reference.md) |

## Requisitos

Orionis requiere Python 3.14 o posterior. Para enviar desde una aplicación necesitas iniciarla y declarar un remitente en el mensaje o en la configuración de correo, además de configurar un mailer. Los cuerpos basados en vistas y los adjuntos usan los servicios de vistas y almacenamiento de la aplicación. Usa el mailer `file` para comprobar la entrega localmente.

Consulta el [manual de View](../../../view/docs/es/README.md) para las plantillas y el [manual de Storage](../../../storage/docs/es/README.md) para los discos y las rutas de adjuntos.

[Índice del módulo y ejemplos de compatibilidad](../README.es.md) · [English](../en/README.md) · [llms.txt](../llms.txt)
