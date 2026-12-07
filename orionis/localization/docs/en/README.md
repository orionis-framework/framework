# Localization

Use `orionis.localization` for translated messages, plural selection, and literal placeholder replacement. The configured `ITranslator` and the `Lang` facade use the same application translator. Each lookup is synchronous, including cache misses that read catalog files.

| Goal | Guide |
| --- | --- |
| Look up messages, choose plurals, or translate in a Jinja template | [Translating content](translating-content.md) |
| Publish JSON resources, check discovery, or refresh cached catalogs | [Catalogs and cache](catalogs.md) |
| Choose a locale per request or format dates using the app timezone | [Locales and dates](locales-and-dates.md) |
| Look up public signatures, defaults, and errors | [API reference](api-reference.md) |

## Requirements

Orionis requires Python 3.14 or later. Use a booted application for `Lang`, injected translation services, and the standard Jinja helpers. A directly constructed `Translator` can run independently with either file-backed or in-memory catalogs. The file loader expects UTF-8 JSON objects.

Read the [Foundation manual](../../../foundation/docs/en/README.md) for application configuration and the [View manual](../../../view/docs/en/README.md) for template rendering.

[Module index](../README.md) · [Español](../es/README.md) · [llms.txt](../llms.txt)
