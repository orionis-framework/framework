# Orionis View: HTML renderizado en el servidor

Usa Orionis View para renderizar plantillas Jinja confiables con datos de
la aplicación. En un controlador HTTP, `View.make(...)` prepara una vista:
al esperarla obtienes una `HTMLResponse`. Si solo necesitas el texto HTML,
inyecta `IViewEngine` y espera `render(template, context)`. El módulo de
correo utiliza esta segunda vía.

El entorno gestiona la búsqueda de archivos, el escape, los filtros y los
helpers. El motor carga y renderiza la plantilla; la fábrica y la vista
pendiente añaden flash de sesión y opciones de respuesta HTTP. Las cachés de
plantillas compiladas no almacenan páginas renderizadas ni datos de usuario.

| Tarea | Guía |
| --- | --- |
| Devolver una respuesta, pasar datos o mostrar errores de formulario | [Renderizar plantillas](es/rendering-templates.md) |
| Componer layouts, usar helpers y controlar el escape de HTML | [Lenguaje de plantillas](es/template-language.md) |
| Configurar rutas, cachés, precarga o extensiones | [Configuración y extensiones](es/configuration-and-extensions.md) |
| Consultar importaciones, firmas, retornos y errores | [Referencia de API](es/api-reference.md) |

[Manual en español](es/README.md) · [English manual](README.md) · [Índice para agentes](llms.txt)
