# Servidor y cliente HTTP

Orionis ofrece una API de aplicación común sobre ASGI y RSGI. El kernel resuelve rutas y middleware dentro del ámbito de la petición. Un handler puede leer una `Request` normalizada y devolver una respuesta ordinaria, un archivo, un flujo de bytes o eventos SSE. Las rutas WebSocket reciben una conexión `WebSocket`. Usa `Http` para las llamadas salientes.

## Por dónde empezar

| Objetivo | Guía |
| --- | --- |
| Seguir una petición por el kernel, el contenedor y el controlador | [Ciclo de petición](request-lifecycle.md) |
| Registrar rutas HTTP o WebSocket, parámetros y grupos | [Enrutamiento](routing.md) |
| Activar `/docs`, revisar la visibilidad y exportar un contrato HTTP | [OpenAPI](openapi.md) |
| Leer metadatos y formatos de cuerpo o validar la entrada | [Peticiones y validación](requests-and-validation.md) |
| Procesar formularios, campos repetidos y cargas temporales | [Formularios y archivos](forms-and-uploads.md) |
| Construir respuestas, redirecciones, archivos, cabeceras y cookies | [Respuestas](responses.md) |
| Transmitir bytes o enviar eventos SSE | [Streaming y SSE](streaming-and-sse.md) |
| Gestionar el handshake, los mensajes y el cierre WebSocket | [WebSocket](websockets.md) |
| Configurar middleware, hosts, CORS, CSRF y límites | [Middleware y seguridad](middleware-and-security.md) |
| Usar las rutas de salud, errores o autenticación opcional | [Respuestas predeterminadas](default-responses.md) |
| Configurar un perfil saliente, hacer una llamada o probarla con un fake | [Cliente HTTP saliente](http-client.md) |
| Consultar una importación o firma pública | [Referencia de API](api-reference.md) |

## Componentes y requisitos

- `Route` registra endpoints HTTP y WebSocket. El kernel coordina la admisión, las políticas, el ámbito, el enrutamiento, la ejecución y la limpieza.
- `Request`, las clases de respuesta y `WebSocket` proporcionan interfaces de aplicación sobre el transporte. Algunas capacidades de streaming y handshake dependen del adaptador.
- `Http` e `IHttpManager` exponen el cliente saliente. Su configuración está en `http_client`. Las políticas del servidor están en `http`.

Orionis requiere Python 3.14 o posterior. Usa una aplicación inicializada para las fachadas y los servicios del contenedor. Los ejemplos independientes indican sus propios requisitos.

Manuales relacionados [Foundation](../../../foundation/docs/es/README.md) · [Sesiones](../../../session/docs/es/README.md) · [Autenticación](../../../auth/docs/es/README.md) · [Esquemas](../../../schemas/docs/es/README.md) · [Vistas](../../../view/docs/es/README.md) · [Realtime](../../../realtime/docs/es/README.md).

[Diseño histórico del cliente](outbound-client/README.md) · [Portada en español](../README.es.md) · [Índice bilingüe](../README.md) · [English](../en/README.md) · [llms.txt](../llms.txt)
