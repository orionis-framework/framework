# Colas y jobs

`orionis.queues` envía jobs Python serializables y ejecuta sus métodos `handle`
asíncronos mediante el contenedor. La conexión predeterminada `sync` ejecuta
en la tarea que envía el job; `database` y `redis` delegan el trabajo a un worker.

Una **conexión** selecciona el backend; una **cola** identifica un canal en
él. Al esperar `Queue.dispatch(job)` se serializa el estado declarado y se
envía un mensaje versionado. Un worker reserva el mensaje durante un tiempo
limitado, reconstruye el job en un ámbito de dependencias nuevo y confirma
la ejecución, reintenta o registra un fallo. El envío devuelve el ID del
job, no el resultado de `handle`. La reserva no garantiza efectos de negocio
exactamente una vez.

| Tarea | Guía |
| --- | --- |
| Declarar un job, inyectar servicios y elegir destino o demora | [Jobs y envío](es/jobs-and-dispatch.md) |
| Mantener un solo job activo por clase o registro | [Evitar jobs duplicados](es/jobs-and-dispatch.md#evitar-jobs-duplicados) |
| Elegir almacenamiento, configurar tiempos o preparar tablas | [Drivers y configuración](es/drivers-and-configuration.md) |
| Ejecutar workers, diagnosticar reintentos o recuperar fallos | [Workers y fallos](es/workers-and-failures.md) |
| Consultar importaciones, firmas y valores devueltos | [Referencia de API](es/api-reference.md) |

[Manual en español](es/README.md) · [English manual](README.md) · [Índice para agentes](llms.txt)
