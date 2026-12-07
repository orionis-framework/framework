# Sesiones HTTP

[Resumen del módulo](../README.es.md) · [English](../en/README.md) · [Índice para agentes](../llms.txt)

1. [Estado y flash](state-and-flash.md): preferencias, formularios y navegación entre peticiones.
2. [Almacenamiento y concurrencia](stores-and-concurrency.md): elegir driver e implementar un store.
3. [Configuración y ciclo seguro](configuration-and-security.md): cookies, renovación y rotación.
4. [Referencia de API](api-reference.md): contrato por petición, fachada, gestor y operaciones de almacenamiento.

Necesitas Python 3.14+ y rutas web para persistencia automática. `orionis.session` no reexporta clases en su raíz: inyecta `ISession`, usa la facade `Session` o importa la implementación desde su módulo. Lee antes [HTTP](../../../http/docs/es/README.md) y continúa con [autenticación](../../../auth/docs/es/README.md).
