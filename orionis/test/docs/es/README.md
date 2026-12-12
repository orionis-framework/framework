# Pruebas de aplicaciones

[Resumen del módulo](../README.es.md) · [English](../en/README.md) · [Índice para agentes](../llms.txt)

1. [Escribir y ejecutar pruebas](writing-and-running-tests.md): ejecutar casos con `orionis tests`, seleccionar métodos y gestionar fixtures.
2. [Probar MCP dentro del proceso](mcp-testing.md): enviar peticiones JSON-RPC, comprobar resultados y liberar suscripciones.
3. [Resultados y referencia de API](results-and-reference.md): firmas del motor, runner nativo, estados e informes en caché.

Se requiere Python 3.14 o posterior. Los métodos de `TestCase` se ejecutan
con la aplicación Orionis iniciada. Puedes seguir usando aserciones, omisiones,
subpruebas y fallos esperados de `unittest`. Los ejemplos MCP también necesitan
un contenedor y una declaración de servidor. Consulta el [ciclo de vida de la
aplicación](../../../foundation/docs/es/README.md) y [MCP](../../../mcp/docs/es/README.md).
