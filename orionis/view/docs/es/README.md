# Vistas

[Resumen del módulo](../README.es.md) · [English](../en/README.md) · [Índice para agentes](../llms.txt)

1. [Renderizar páginas](rendering-templates.md): contexto, vistas pendientes, respuestas HTTP y formularios.
2. [Layouts y helpers](template-language.md): Jinja, enlaces, sesión, traducción y escape.
3. [Configuración y extensiones](configuration-and-extensions.md): búsqueda de plantillas, cachés, precarga y arranque del proveedor.
4. [Referencia de API](api-reference.md): puntos de entrada, operaciones síncronas y asíncronas y excepciones.
5. [Recursos de Vite](../../../vite/docs/es/README.md) explica los helpers de Jinja, el servidor de desarrollo y la compilación para producción.

El framework requiere Python 3.14 o posterior e incluye Jinja2, MarkupSafe,
Markdown y msgspec. La aplicación iniciada aporta la fachada y los helpers
integrados. El ejemplo de motor aislado no necesita aplicación ni petición HTTP.
