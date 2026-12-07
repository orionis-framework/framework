# Servidores MCP nativos

Declara herramientas, recursos y prompts como clases de Python. Orionis compila las declaraciones registradas, valida cada llamada y resuelve los manejadores en un ámbito del contenedor. HTTP y STDIO comparten el despachador con `McpTestClient`.

| Objetivo | Guía |
| --- | --- |
| Crear un servidor y probar sus herramientas y reglas de acceso | [Servidores y herramientas](servers-and-tools.md) |
| Publicar un recurso o un prompt y listar un catálogo | [Recursos y prompts](resources-and-prompts.md) |
| Devolver contenido, datos estructurados o metadatos | [Respuestas y contenido](responses-and-content.md) |
| Registrar endpoints, seleccionar transporte y configurar límites | [Transportes y configuración](transports-and-configuration.md) |
| Informar progreso, reanudar una llamada, suscribirse o añadir una extensión | [Flujos avanzados](advanced-workflows.md) |
| Consultar importaciones, firmas y métodos del ciclo de vida | [Referencia de API](api-reference.md) |

## Requisitos

Orionis requiere Python 3.14 o posterior. Este checkout admite la revisión de protocolo `2026-07-28`. Usa el arranque de la aplicación para registrar HTTP o STDIO. Para probar una declaración, usa `McpTestClient` con un contenedor que resuelva sus dependencias.

Consulta el [manual HTTP](../../../http/docs/es/README.md) para el middleware de endpoints, el [manual de autenticación](../../../auth/docs/es/README.md) para las reglas de acceso y [pruebas de MCP](../../../test/docs/es/mcp-testing.md) para verificar llamadas en memoria.

[Índice del módulo](../README.es.md) · [English](../en/README.md) · [llms.txt](../llms.txt)
