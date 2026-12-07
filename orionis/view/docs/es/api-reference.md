# Referencia de API de vistas

[Manual](README.md) · [English](../en/api-reference.md)

## Puntos de entrada públicos

| Importación | Uso |
| --- | --- |
| `from orionis.support.facades import View` | Fachada de `IViewFactory`. El proveedor de vistas la fija al arrancar. `await View.resolve()` obtiene la fábrica. |
| `from orionis.http import response` | `response.view(...)` delega en `View.make(...)` con las mismas opciones. |
| `from orionis.view.contracts.factory import IViewFactory` | Inyecta la fábrica síncrona de respuestas HTML diferidas. Implementación: `orionis.view.factory.ViewFactory(engine)`. |
| `from orionis.view.contracts.engine import IViewEngine` | Inyecta el motor que devuelve texto. Implementación: `orionis.view.engine.Jinja2Engine(environment)`. |
| `from orionis.view.contracts.environment import IViewEnvironment` | Personaliza el entorno compartido durante el arranque. Implementación: `orionis.view.environment.ViewEnvironment(app)`. |
| `from orionis.foundation.config.view import View as ViewConfig` | Opciones de configuración, **no** la fachada de renderizado. |

Ni `orionis.view` ni `orionis.view.contracts` reexportan estas clases.
Consulta [configuración](configuration-and-extensions.md) para las opciones,
el orden de búsqueda y el registro de servicios.

## De la plantilla al resultado

| Llamada | Tipo y efecto |
| --- | --- |
| `View.make(template, *, status_code=200, headers=None, background=None, context=None, **variables)` | Síncrona; devuelve `orionis.view.pending.PendingView`. `template` identifica la plantilla. `context` admite un mapping; las variables por nombre prevalecen en claves repetidas. |
| `pending.withStatusCode(status_code)`, `.withHeaders(headers)`, `.withBackground(background)` | Síncronas; devuelven la misma vista pendiente. Encolan estado HTTP (100–599), mapping de cabeceras de texto o `BackgroundTask`/`None`. Las opciones iniciales se aplican antes de las encadenadas. |
| `pending.withFlash(key, value=None)`, `.withInput(values)`, `.withErrors(errors)` | Síncronas; devuelven la misma vista pendiente. Encolan un valor, un mapping de datos de formulario o errores por campo (mapping o excepción de validación). Se aplican a la sesión disponible **antes** del render. |
| `pending.addHeader(key, value)`, `.setHeader(key, value)`, `.removeHeader(key)`, `.withCookie(key, value="", ...)` | Encolan operaciones públicas de respuesta. Los argumentos se comprueban al aplicarlas, no al encadenarlas. `withHeaders` reemplaza las cabeceras coincidentes sin distinguir mayúsculas. |
| `await pending` o `await pending.render()` | Renderiza de nuevo **cada vez**. Construye una `HTMLResponse`, añade `X-Orionis-Render: SSR` salvo que ya exista y aplica las operaciones encoladas en orden. Adjuntar una tarea de fondo no la ejecuta durante el render. |
| `await engine.render(template, context)` | `str`; recibe el contexto como diccionario, no opciones de respuesta. No aplica flash, cabeceras ni cookies ni construye una respuesta HTTP. |
| `await engine.warmup(*templates)` | `None`; hook opcional sin efecto en el contrato base. La implementación Jinja carga cada plantilla indicada sin renderizarla. |

La fábrica crea un mapping de contexto nuevo, pero no copia los valores
anidados. Evita modificar esos datos o los argumentos encolados entre
`make` y `await`. Para pasar variables de plantilla llamadas `template`,
`context`, `status_code`, `headers` o `background`, colócalas en el mapping
explícito. Consulta los [ejemplos de renderizado](rendering-templates.md).

## Extensiones del entorno

`addGlobal(name, value)`, `addFilter(name, callback)`, `addTest(name, callback)`
y `addExtension(extension)` son síncronos y devuelven `None`.
`getJinjaEnvironment()` devuelve el `jinja2.Environment` compartido, no una
copia. Registra extensiones durante el arranque del proveedor; no guardes
estado de una petición en el entorno. El [catálogo de helpers](template-language.md)
enumera los nombres disponibles en plantillas; las funciones Python internas
que los construyen no son puntos de entrada de la aplicación.

## Diagnóstico de fallos

Importa `ViewException`, `ViewTemplateNotFoundException`, `ViewRenderException`
y `ViewRouteException` desde `orionis.view.exceptions`. Las tres últimas
son subclases distintas de `ViewException`.

| Etapa | Resultado observable |
| --- | --- |
| Fábrica o encadenamiento | Un `context` que no sea mapping ni `None` produce `TypeError` inmediato. Un atributo de respuesta inexistente o no invocable produce `AttributeError`. Las opciones HTTP inválidas producen `TypeError` o `ValueError` al construir o modificar la respuesta **después** del render. |
| Carga principal en `render` de Jinja | Si falta la plantilla, `ViewTemplateNotFoundException`. Otros errores Jinja de carga o compilación producen `ViewRenderException` con su causa. |
| Evaluación de Jinja | Un `TemplateError` durante el render (incluida una plantilla incluida ausente) se convierte en `ViewRenderException`. Un helper puede lanzar su propia excepción: por ejemplo, una ruta con nombre inválida produce `ViewRouteException` al usar el motor directamente. |
| Espera de la vista pendiente | Conserva `ViewTemplateNotFoundException`, `ViewRenderException` y `orionis.support.concurrency.WorkQueueFullError` del motor. Las demás excepciones del motor se envuelven en `ViewRenderException` con `__cause__`. Si no puede resolverse la sesión, se omite el flash; los errores al aplicarlo no son errores de plantilla. |
| Precarga o configuración del entorno | La precarga Jinja puede propagar `jinja2.TemplateNotFound` o errores de sintaxis nativos. La saturación del pool produce `WorkQueueFullError`; un fallo al registrar una extensión produce `ViewException`. No todos los errores de configuración o filesystem se envuelven en errores de vista. |
