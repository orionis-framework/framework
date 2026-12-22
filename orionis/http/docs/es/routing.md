# Rutas, parámetros y grupos

La [referencia HTTP](openapi.md) está desactivada por defecto. Actívala con `docs="/docs"` o una ruta fija personalizada en `withRouting()`. Usa `.document()` para completar el contrato de una operación o fijar su visibilidad. La visibilidad del contrato es independiente de `.public()`.

Declara las rutas en los archivos registrados por `Application.withRouting(web=..., api=..., inertia=..., websocket=...)`. Cada argumento acepta una ruta o una lista de rutas relativas a la raíz de la aplicación. El proveedor vincula el router de la aplicación y fija la fachada `Route` durante el arranque. Al compilar las rutas, el cargador importa primero los archivos web, después los de API, luego los de Inertia si están configurados y por último los de WebSockets. Tanto las acciones de Inertia como las rutas de conexión de los archivos de WebSockets usan el perfil de middleware web.

## Una pequeña API

Coloca este ejemplo en el archivo de rutas API configurado.

```python
from orionis.http import Response, response
from orionis.support.facades import Route


async def show_product(product_id: int) -> Response:
    return response.json({"id": product_id})


async def create_product() -> Response:
    return response.json({"created": True}, status_code=201)


Route.group(
    prefix="/catalog",
    routes=[
        Route.get("/products/{product_id:int}", show_product).name("products.show"),
        Route.post("/products", create_product).name("products.create"),
    ],
)
```

Un GET a `/catalog/products/42` devuelve `{"id":42}` con un ID entero. Un POST a `/catalog/products` devuelve HTTP `201`. Un grupo recibe objetos `FluentRoute` ya registrados y puede incluir otros objetos `RouteGroup`. El grupo exterior antepone su prefijo y su middleware a todos sus descendientes. Cada grupo requiere al menos un miembro.

`middleware`, `without_middleware` y `public` son opciones del grupo. Una ruta con `.public()` o `.public(enabled=False)` explícito tiene prioridad sobre la configuración heredada. En grupos anidados, el grupo descendiente conserva su ajuste explícito de `public`. Al compilar, el orden del middleware es aplicación, grupos desde el exterior hasta el interior y luego ruta. Las exclusiones afectan a toda la cadena y cada clase repetida se ejecuta una vez.

## Parámetros del path

| Sintaxis | Valor |
|---|---|
| `{name}` o `{name:str}` | Texto no vacío dentro de un único segmento. |
| `{name:slug}` | Letras minúsculas ASCII, dígitos y guiones. |
| `{name:int}` | Un `int` obtenido de una secuencia de dígitos. |
| `{name:uuid}` | Un `uuid.UUID` obtenido de un UUID con guiones. |

Orionis pasa a la acción los parámetros convertidos del path como argumentos nombrados. Acepta cada parámetro por el nombre declarado o recíbelos con `**kwargs`. En middleware o al trabajar con `Request`, usa `request.routeParam("name")` para consultar un valor convertido y `request.routeParams()` para consultarlos todos. Los patrones y las conversiones determinan si coincide la URL. Valida el cuerpo por separado según [peticiones y validación](requests-and-validation.md).

## Métodos de registro

- `get`, `post`, `put`, `patch` y `delete` registran acciones HTTP. `query` registra el método HTTP `QUERY` para una lectura con cuerpo. Los parámetros de consulta de la URL se leen desde `Request`.
- `view(path, template)` registra una ruta GET que renderiza una plantilla. `auth()` registra las rutas de autenticación web incorporadas y acepta controladores opcionales de inicio de sesión, registro y recuperación de contraseña. Llámalo una vez desde un archivo de rutas web.
- `websocket` y `hub` registran rutas de conexión en una tabla de despacho aparte. Consulta [WebSockets y Hubs](websockets.md).
- Una acción puede ser una función, una clase invocable o `[Controller, "method"]`. Una acción de controlador diferida debe definirse con `.action(Controller, "method")` antes de compilar. El objeto de configuración también ofrece `.name(...)`, `.prefix(...)`, `.middleware(...)`, `.withOutMiddleware(...)` y `.public()`. El nombre se guarda como metadato de la ruta compilada.

Amplía el archivo de rutas API anterior para exigir un token en otra ruta.

```python
from orionis.auth.middleware import AuthenticateTokenMiddleware

Route.get("/private/products/{product_id:int}", show_product).middleware(
    AuthenticateTokenMiddleware
)
```

## Despacho, fallback y caché

El compilador rechaza rutas estáticas duplicadas para un método, nombres en conflicto y patrones dinámicos con la misma estructura para un método. Las rutas estáticas usan búsqueda directa. Los patrones dinámicos se ordenan por especificidad. Los GET predeterminados de `/favicon.ico`, `/robots.txt` y `/sitemap.xml` se pueden reemplazar en los mismos paths. Un GET de la aplicación en `app.routeDocs` o `/openapi.json` desactiva las dos rutas de documentación integradas.

GET habilita HEAD automáticamente. Un OPTIONS ordinario devuelve HTTP `200` y enumera los métodos disponibles en `Allow`, incluidos HEAD para GET y OPTIONS para un path reconocido. La introspección requiere que los convertidores del path tengan éxito. Si QUERY está disponible, la respuesta incluye `Accept-Query: application/json, application/x-www-form-urlencoded`. Si el path no coincide con una ruta, `Allow` queda vacío o muestra `GET, HEAD, OPTIONS` cuando existe un fallback. Las solicitudes previas CORS siguen la política de [middleware y seguridad](middleware-and-security.md).

Un método que no coincide pasa por el manejo de HTTP `405` y el kernel añade `Allow` si se devuelve ese estado. Registra un solo fallback para peticiones sin coincidencia con `Route.fallback(handler)`. El handler debe devolver un `Response` y elegir su estado, por ejemplo `404`.

Una aplicación compilada puede restaurar las rutas directamente desde una caché versionada. Mantén los handlers y el middleware importables por nombre desde módulos estables para poder resolver sus referencias. Si no hay caché válida o cambia su versión, el cargador importa los archivos de rutas configurados y compila sus declaraciones.

## Documentación relacionada y código

Consulta la [referencia de la API HTTP](api-reference.md), el [ciclo de petición](request-lifecycle.md) y la [guía de autenticación](../../../auth/docs/es/README.md).

La implementación está en el [proveedor del router](../../routes/provider.py), el [cargador de rutas](../../routes/loader.py), el [objeto de configuración](../../routes/fluent.py), el [compilador](../../routes/route_compiler.py), el [resolutor](../../routes/route_resolver.py) y la [caché](../../routes/route_cache.py). Las pruebas cubren [rutas anidadas](../../../../tests/http/routes/test_nested_routing.py), [resolución de rutas](../../../../tests/http/routes/test_routing_runtime.py) y [conflictos de compilación](../../../../tests/http/routes/test_route_compiler.py).

## Inertia v3

Declara un archivo de páginas independiente con `app.withRouting(inertia="routes/pages.py")`. Conserva los registros existentes en esa llamada. Cada archivo de páginas debe estar dentro de la aplicación, aparecer una sola vez y registrar al menos una ruta. Configura las páginas en `config/inertia.py` o define valores predeterminados con `app.withConfigInertia(...)` antes de `create()`. Los campos del archivo tienen prioridad. Consulta [acciones y sesiones de navegador](../../../inertia/docs/es/README.md).
