# Views

[Module overview](../README.md) · [Español](../es/README.md) · [Agent index](../llms.txt)

1. [Rendering pages](rendering-templates.md): context, pending renders, HTTP responses and forms.
2. [Layouts and helpers](template-language.md): Jinja, links, sessions, translation and escaping.
3. [Configuration and extensions](configuration-and-extensions.md): loaders, caches, warmup and provider boot.
4. [API reference](api-reference.md): public entry points, synchronous vs. asynchronous operations and exceptions.
5. [Vite assets](../../../vite/docs/en/README.md) covers the built-in Jinja helpers, development servers and production builds.

The framework requires Python 3.14+; it supplies Jinja2, MarkupSafe,
Markdown and msgspec. A booted application supplies the facade and built-in
helpers. The isolated engine example needs no application or HTTP request.
