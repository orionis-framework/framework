# Orionis Realtime: RPC sobre WebSocket

`orionis.realtime` expone métodos Python seleccionados a clientes conectados.
La ruta del hub fija el códec (JSON en texto o MessagePack binario). El cliente
espera `ready`, invoca un método `@remote` por nombre y correlaciona el resultado
o el stream por ID. El servidor también puede enviar eventos a grupos o pedir
un resultado a un cliente.

El kernel HTTP gestiona la conexión WebSocket. Realtime separa los datos del
cliente de las dependencias del contenedor, construye un hub por invocación
y registra las conexiones disponibles y sus grupos en el worker actual.
Ni el resultado de un broadcast ni la pertenencia a un grupo certifican
una entrega durable.

| Tarea | Guía |
| --- | --- |
| Registrar una ruta, exponer un método o inyectar un servicio | [Hubs y métodos](es/hubs-and-methods.md) |
| Implementar un cliente, consumir streams, cancelar o responder al servidor | [Protocolo](es/protocol-and-streaming.md) |
| Elegir destinatarios, configurar límites o desplegar varios workers | [Grupos y despliegue](es/groups-and-deployment.md) |
| Verificar importaciones, firmas, retornos y errores | [Referencia de API](es/api-reference.md) |

[Manual en español](es/README.md) · [English manual](README.md) · [Índice para agentes](llms.txt)
