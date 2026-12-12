# Documentación de `orionis.auth`

En una aplicación nueva, empieza por la configuración y el almacenamiento.
Usa la guía de identidad para elegir el guard e incorporar los controladores.
Añade controles de permisos o de políticas a los endpoints que requieran más
que una identidad autenticada.

| Guía | Para qué sirve |
| --- | --- |
| [Configuración y almacenamiento](configuration.md) | Consultar los valores predeterminados, configurar el modelo y las credenciales y preparar las tablas del framework. |
| [Identidad y sesiones](identity-and-session.md) | Definir el modelo, iniciar o cerrar una sesión de navegador y consultar la identidad de la petición. |
| [Autorización](authorization.md) | Asignar permisos y roles, proteger rutas, registrar políticas e interpretar snapshots. |
| [Tokens personales](personal-access-tokens.md) | Emitir, restringir y revocar credenciales bearer y mantener los registros de tokens. |
| [JWT y refresh rotativo](jwt.md) | Configurar access firmado sin consulta de tokens y familias refresh persistidas de un solo uso. |
| [Recuperación de cuentas](account-recovery.md) | Configurar «recordarme», restablecer contraseñas e integrar las rutas web predeterminadas y la verificación de correo. |
| [Referencia de API](api-reference.md) | Consultar las firmas de la fachada, los imports públicos, los contratos de inyección y los errores. |

El framework requiere Python 3.14 o posterior. Ejecuta los ejemplos de la
fachada y los repositorios en una aplicación Orionis inicializada, con el
modelo ORM configurado y el almacenamiento necesario para la operación. Los
flujos de navegador requieren rutas web con sesiones y protección CSRF. Sigue
los requisitos de cada ejemplo.

[Índice principal](../README.md) · [English](../en/README.md) · [Índice para agentes](../llms.txt)

[HTTP](../../../http/docs/es/README.md) · [Sesiones](../../../session/docs/es/README.md) · [ORM](../../../orm/docs/es/README.md)
