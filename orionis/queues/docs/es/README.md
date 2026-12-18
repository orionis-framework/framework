# Colas y jobs

[Resumen del módulo](../README.es.md) · [English](../en/README.md) · [Índice para agentes](../llms.txt)

1. [Escribir y enviar jobs](jobs-and-dispatch.md) explica el estado permitido, la DI, la identidad de clases y [cómo evitar duplicados](jobs-and-dispatch.md#evitar-jobs-duplicados).
2. [Elegir y configurar un backend](drivers-and-configuration.md): persistencia, conexiones, tablas, Redis y transacciones.
3. [Workers, reintentos y fallos](workers-and-failures.md): leases, concurrencia, timeout, backoff y recuperación.
4. [Referencia de API](api-reference.md): puntos de entrada, retornos, contratos de almacenamiento y excepciones.

Para trabajo durable elige database o Redis y opera un worker separado. `sync`, predeterminado, ejecuta dentro del envío y no conserva trabajo para otro proceso. La durabilidad del mensaje no garantiza que un efecto externo ocurra una sola vez: diseña jobs idempotentes.

El framework requiere Python 3.14 o posterior. Los ejemplos con la fachada
necesitan una [aplicación inicializada](../../../foundation/docs/es/README.md).
`msgspec` codifica el estado y los mensajes. Solo las colas Redis necesitan
un servidor Redis; el almacenamiento SQL usa [Database](../../../database/docs/es/README.md).
