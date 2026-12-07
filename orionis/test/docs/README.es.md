# Pruebas de aplicaciones

`orionis.test` ejecuta pruebas de aplicación sobre `unittest` de Python.
Usa Reactor cuando el caso necesite Orionis: el método seleccionado, incluso
si es síncrono, se invoca mediante el contenedor de la aplicación iniciada.
Aislar el event loop no aísla una base de datos, la caché ni los singletons.

El motor importa los módulos seleccionados, construye una suite nueva y la
ejecuta en un hilo de trabajo. El procesador registra resultados y diagnósticos;
Reactor los traduce en un código de salida. Para MCP, el cliente en proceso
ejercita el dispatcher JSON-RPC real sin abrir un transporte de red ni
arrancar un servidor aparte.

| Tarea | Guía |
| --- | --- |
| Escribir un caso, inyectar servicios, seleccionar archivos o configurar el CLI | [Escribir y ejecutar pruebas](es/writing-and-running-tests.md) |
| Probar peticiones, herramientas, notificaciones y streams MCP | [Pruebas MCP](es/mcp-testing.md) |
| Ejecutar suites desde código, interpretar estados o consultar informes JSON | [Resultados y referencia de API](es/results-and-reference.md) |

[Manual en español](es/README.md) · [English manual](README.md) · [Índice para agentes](llms.txt)
