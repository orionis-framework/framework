# View API reference

[Manual](README.md) · [Español](../es/api-reference.md)

## Public entry points

| Import | Use |
| --- | --- |
| `from orionis.support.facades import View` | Application facade for `IViewFactory`. The view provider pins it during boot. `await View.resolve()` obtains the factory. |
| `from orionis.http import response` | `response.view(...)` delegates to `View.make(...)` with the same options. |
| `from orionis.view.contracts.factory import IViewFactory` | Inject the synchronous factory for deferred HTML responses. Implementation: `orionis.view.factory.ViewFactory(engine)`. |
| `from orionis.view.contracts.engine import IViewEngine` | Inject the text renderer. Implementation: `orionis.view.engine.Jinja2Engine(environment)`. |
| `from orionis.view.contracts.environment import IViewEnvironment` | Customize the shared environment during boot. Implementation: `orionis.view.environment.ViewEnvironment(app)`. |
| `from orionis.foundation.config.view import View as ViewConfig` | View settings, **not** the rendering facade. |

Neither `orionis.view` nor `orionis.view.contracts` re-exports these classes.
For settings, loader priority and setup order see [configuration](configuration-and-extensions.md).

## From template to result

| Call | Type and effect |
| --- | --- |
| `View.make(template, *, status_code=200, headers=None, background=None, context=None, **variables)` | Synchronous; returns `orionis.view.pending.PendingView`. `template` is the template identifier. `context` accepts a mapping; keyword variables win on duplicate names. |
| `pending.withStatusCode(status_code)`, `.withHeaders(headers)`, `.withBackground(background)` | Synchronous; return the same pending view. Queue an HTTP status (100–599), string header mapping, or `BackgroundTask`/`None`. Constructor options are applied before queued changes. |
| `pending.withFlash(key, value=None)`, `.withInput(values)`, `.withErrors(errors)` | Synchronous; return the same pending view. Queue a value, a mapping of old input, or field errors (mapping or validation exception). Applied to an available session **before** rendering. |
| `pending.addHeader(key, value)`, `.setHeader(key, value)`, `.removeHeader(key)`, `.withCookie(key, value="", ...)` | Queue public response operations. Their arguments are checked on replay, not when chained. `withHeaders` replaces matching header names case-insensitively. |
| `await pending` or `await pending.render()` | Render again on **each** await; construct a fresh `HTMLResponse`, supply `X-Orionis-Render: SSR` unless already set, then replay queued operations in order. Attaching a background task does not run it during render. |
| `await engine.render(template, context)` | `str`; takes a context dictionary, not response options. No flash, headers, cookies or HTTP response construction. |
| `await engine.warmup(*templates)` | `None`; optional hook, a no-op on the base engine contract. The Jinja implementation loads each named template without rendering it. |

The factory builds a new top-level context mapping; it does not deep-copy
the values. Avoid modifying nested data or queued arguments between `make`
and `await`. To pass a template variable named `template`, `context`,
`status_code`, `headers` or `background`, include it in the explicit mapping.
See [rendering templates](rendering-templates.md) for executable examples.

## Environment extensions

`addGlobal(name, value)`, `addFilter(name, callback)`, `addTest(name, callback)`
and `addExtension(extension)` are synchronous and return `None`.
`getJinjaEnvironment()` returns the actual shared `jinja2.Environment`, not
a copy. Use the registration methods in provider boot; do not attach
per-request state to the environment. The [helper catalog](template-language.md)
lists the template-facing names; private Python builder functions are not
application entry points.

## Diagnosing failures

Import `ViewException`, `ViewTemplateNotFoundException`, `ViewRenderException`
and `ViewRouteException` from `orionis.view.exceptions`. The latter three
are separate subclasses of `ViewException`.

| Boundary | Observable outcome |
| --- | --- |
| Factory or pending chain | Non-mapping `context` raises `TypeError` immediately; unknown/noncallable response attributes raise `AttributeError`. Invalid HTTP options raise `TypeError` or `ValueError` during response construction or mutation **after** rendering. |
| Top-level Jinja `render` lookup | Missing template → `ViewTemplateNotFoundException`. Other Jinja loading/compilation errors → `ViewRenderException` with the Jinja cause. |
| Jinja evaluation | A Jinja `TemplateError` while rendering (including a missing included template) becomes `ViewRenderException`. A helper's own exception need not be a Jinja error: e.g. a bad named route raises `ViewRouteException` on the direct engine path. |
| Awaiting the pending view | Preserves `ViewTemplateNotFoundException`, `ViewRenderException` and `orionis.support.concurrency.WorkQueueFullError` from the engine. Other engine exceptions become `ViewRenderException` with the original `__cause__`. Session lookup failure skips queued flash; failures applying flash are not template errors. |
| Warmup or environment setup | Jinja warmup can raise native `jinja2.TemplateNotFound` or syntax errors. A full worker queue raises `WorkQueueFullError`; a failed extension registration raises `ViewException`. Filesystem/configuration errors are not all wrapped as view errors. |
