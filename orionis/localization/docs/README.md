# Localization in Orionis

`orionis.localization` translates application text and selects plural forms from JSON catalogs. A loader discovers and flattens resources, a repository caches locale maps, and the translator applies locale fallback, missing-key handling, and replacements.

The application provider publishes the configured translator through `ITranslator` and `Lang`. You can also construct a translator with your own loader and repository.

| Topic | English | Español |
| --- | --- | --- |
| Module overview | [English manual](en/README.md) | [Manual en español](es/README.md) |
| Translate text, pluralize messages, and use Jinja helpers | [Translating content](en/translating-content.md) | [Traducción de contenido](es/translating-content.md) |
| Organize JSON resources and manage cached catalogs | [Catalogs and cache](en/catalogs.md) | [Catálogos y caché](es/catalogs.md) |
| Select a locale and format local dates | [Locales and dates](en/locales-and-dates.md) | [Idiomas y fechas](es/locales-and-dates.md) |
| Find an import, signature, default, or exception | [API reference](en/api-reference.md) | [Referencia de API](es/api-reference.md) |

[llms.txt](llms.txt) gives coding agents the public APIs, operational rules, and runnable examples.
