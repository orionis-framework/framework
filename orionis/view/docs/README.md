# Orionis View: server-rendered HTML

Use Orionis View to render trusted Jinja templates with application data.
For an HTTP handler, `View.make(...)` prepares an awaitable; awaiting it
produces an `HTMLResponse`. For HTML text alone, inject `IViewEngine` and
await `render(template, context)`. Mail uses this second path.

The environment owns loaders, escaping, filters and globals. The engine
loads and renders a template; the factory and pending view add session flash
and HTTP response options. The compiled-template caches do not store rendered
pages or user-specific context.

| Task | Guide |
| --- | --- |
| Render a controller response, pass data or display form errors | [Rendering templates](en/rendering-templates.md) |
| Compose layouts, call helpers and handle HTML escaping | [Template language](en/template-language.md) |
| Configure search paths, cache bytecode, warm templates or add extensions | [Configuration and extensions](en/configuration-and-extensions.md) |
| Check imports, signatures, return types and failure boundaries | [API reference](en/api-reference.md) |

[English manual](en/README.md) · [Manual en español](README.es.md) · [Agent index](llms.txt)
