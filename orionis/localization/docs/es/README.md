# Localización

Usa `orionis.localization` para traducir mensajes, elegir formas plurales y reemplazar marcadores de texto. El `ITranslator` configurado y la fachada `Lang` usan el mismo traductor de la aplicación. Cada consulta es síncrona, incluso cuando una ausencia en caché obliga a leer archivos.

| Objetivo | Guía |
| --- | --- |
| Buscar mensajes, elegir plurales o traducir en una plantilla Jinja | [Traducción de contenido](translating-content.md) |
| Publicar recursos JSON, descubrir idiomas o invalidar los catálogos en caché | [Catálogos y caché](catalogs.md) |
| Elegir el idioma por petición o formatear fechas con la zona de la aplicación | [Idiomas y fechas](locales-and-dates.md) |
| Consultar firmas, valores por defecto y errores | [Referencia de API](api-reference.md) |

## Requisitos

Orionis requiere Python 3.14 o posterior. `Lang`, los servicios de traducción inyectados y las funciones estándar de Jinja requieren una aplicación iniciada. Un `Translator` construido directamente puede funcionar con catálogos en archivos o en memoria. El cargador de archivos espera objetos JSON en UTF-8.

Consulta el [manual de Foundation](../../../foundation/docs/es/README.md) para configurar la aplicación y el [manual de View](../../../view/docs/es/README.md) para renderizar plantillas.

[Índice del módulo](../README.es.md) · [English](../en/README.md) · [llms.txt](../llms.txt)
