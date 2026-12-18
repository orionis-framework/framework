# Schemas y validación

[Resumen del módulo](../README.es.md) · [English](../en/README.md) · [Índice para agentes](../llms.txt)

1. [Declarar un esquema](declaring-schemas.md): alias de campos, omisión frente a `None`, restricciones y coerción opcional.
2. [Consultar restricciones y metadatos](constraints-and-reference.md): puntos de entrada, firmas, códigos de error y mapa de implementación.
3. [Aplicar reglas](application-rules.md): las 39 reglas incluidas, predicados propios, propiedad de archivos y consultas DNS o SQL.
4. [Validar y manejar errores](validation-and-errors.md): fallos anidados, validación de respuestas y un ejemplo ejecutable de pedido.
5. [Documentar modelos HTTP](../../../http/docs/es/openapi.md) con nombres codificados y ejemplos revisados.

Se requieren Python 3.14+ y `msgspec`. La validación pura no necesita iniciar
una aplicación ni configurar el módulo. Elige deliberadamente las reglas
con E/S: `Unique` necesita una conexión SQL configurada, `ActiveUrl` resuelve
un host y las reglas de uploads pueden leer el archivo del llamador.

Módulos relacionados: [HTTP](../../../http/docs/es/README.md) · [Database](../../../database/docs/es/README.md) · [Realtime](../../../realtime/docs/es/README.md) · [MCP](../../../mcp/docs/es/README.md).
