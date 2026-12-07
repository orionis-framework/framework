# Realtime: hubs sobre WebSocket

[Resumen del módulo](../README.es.md) · [English](../en/README.md) · [Índice para agentes](../llms.txt)

1. [Crear hubs y métodos remotos](hubs-and-methods.md).
2. [Protocolo, streams y resultados de clientes](protocol-and-streaming.md).
3. [Grupos, broadcasts y despliegue](groups-and-deployment.md).
4. [Referencia de API: importaciones, destinatarios, registro y errores](api-reference.md).

Requiere Python 3.14+, una aplicación inicializada y servidor ASGI/RSGI con WebSocket. Lee [WebSocket](../../../http/docs/es/websockets.md), [autenticación](../../../auth/docs/es/README.md) y [contenedor](../../../container/docs/es/README.md). El protocolo Orionis Realtime v1 requiere un cliente que implemente sus envelopes; no promete compatibilidad con SignalR.
