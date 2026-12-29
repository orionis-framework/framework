# Salud, errores y rutas predeterminadas

El enrutador registra manejadores GET para `/favicon.ico`, `/robots.txt`, `/sitemap.xml` y la ruta de salud de la aplicación. `DefaultResponses` renderiza las páginas mediante `IViewEngine` y sirve una lista cerrada de recursos incluidos para esas páginas.

## Consultar la referencia HTTP

Con `app.withRouting(..., docs="/docs")`, `GET /docs` abre Swagger UI y `GET /openapi.json` devuelve el contrato OpenAPI (3.2.1 por defecto o 3.1.0 según `config/openapi.py`). Si omites `docs` o usas `None`, las dos rutas quedan desactivadas. Consulta [documentación interactiva](openapi.md). Ambas rutas pasan por el middleware y respetan el modo de mantenimiento.

El visor comparte los estilos y la fuente de las respuestas predeterminadas. Carga el favicon del sitio desde `/favicon.ico` (ICO, SVG o PNG). Para servir la referencia en otra ruta, usa `docs="/reference"` en la llamada existente a `withRouting()`. Un GET registrado por tu aplicación en esa ruta tiene prioridad. Después de los cambios, renueva las cachés de arranque y de rutas y reinicia los procesos HTTP.

## Consultar el estado de la aplicación

La ruta de salud usa `/up` de forma predeterminada y se puede cambiar con `app.withRouting(health=...)`. La comprobación de mantenimiento permite que esta ruta continúe por el flujo HTTP. Devuelve 200 durante el funcionamiento normal y 503 durante el mantenimiento. `Accept: application/json` selecciona un objeto JSON con un campo `message` derivado del estado actual de mantenimiento. Para el resto de peticiones, el servicio renderiza HTML. Para incluir verificaciones de dependencias, proporciona un endpoint de aplicación que las compruebe. [Enrutamiento de la aplicación](../../../foundation/docs/es/README.md)

El servicio conserva hasta dos cuerpos HTML de salud por instancia, uno por estado. Los cambios en el nombre, la configuración regional o la zona horaria de la aplicación invalidan ambos. El reloj del pie de página usa la zona horaria IANA de la aplicación. La respuesta y sus cabeceras son independientes en cada llamada.

## Servir los archivos públicos

Las rutas incluidas buscan primero en el almacenamiento público de la aplicación. El favicon y robots tienen alternativas incluidas en el paquete. El manejador del sitemap sirve el archivo `sitemap.xml` proporcionado o devuelve un HTML 404 si falta. Declara un GET en una de estas tres rutas fijas en las rutas de tu aplicación para reemplazar el manejador incluido.

El servicio conserva la ruta seleccionada y las cabeceras mientras ese archivo esté disponible. Las peticiones ven los cambios del archivo seleccionado y, si se elimina, el servicio vuelve a elegir entre los candidatos. Para elegir un archivo nuevo de mayor prioridad mientras el anterior siga disponible, reinicia la aplicación o elimina la entrada de caché correspondiente del servicio ya resuelto con `del responses["favicon"]`, `del responses["robots_txt"]` o `del responses["sitemap_xml"]`. La apertura aún puede fallar después de construir la respuesta.

## Presentar un error público

```python
from orionis.http.default.responses import DefaultResponses


async def unavailable(pages: DefaultResponses):
    return await pages.error(
        503,
        {"message": "Catalog temporarily unavailable"},
        expects_json=True,
        headers={"Retry-After": "30"},
    )
```

El contenedor puede construir la clase concreta `DefaultResponses` en una aplicación inicializada. Vincula `IDefaultResponses` de forma explícita si quieres que los manejadores dependan de ese contrato. `error()` acepta un estado entero entre 100 y 599 o el `HTTPStatus` del framework, además de contenido de texto o diccionario. JSON coloca el texto en `message` y conserva los valores del diccionario. HTML renderiza la descripción como texto escapado. Si proporcionas una política de caché, el servicio la respeta. En los demás casos emite `Cache-Control: no-cache, no-store, must-revalidate`.

Las páginas de error y excepción se renderizan por petición. `exception()` sirve para diagnóstico y puede mostrar detalles del rastro de ejecución y un enlace de asistencia que contiene datos de diagnóstico. Restringe el acceso a estas páginas mediante la política de depuración y errores de la aplicación. [Manejo de fallos](../../../failure/docs/es/README.md)

## Habilitar las páginas de autenticación

Llama al método una sola vez desde un archivo de rutas web.

```python
from orionis.support.facades import Route

Route.auth()
```

| Método y ruta | Middleware |
|---|---|
| GET y POST `/login`, `/sign-up`, `/forgot-password`, `/reset-password` | `GuestMiddleware` |
| GET `/verify-email` | Flujo web, también para usuarios con sesión iniciada |
| POST `/logout` | `AuthenticateSessionMiddleware` |

El flujo web proporciona sesiones y manejo de CSRF. Pasa `login_controller`, `register_controller` o `forgot_password_controller` para reemplazar el controlador correspondiente. Implementa los métodos que aparecen en el registro de rutas. El controlador de registro incluido resuelve el modelo ORM configurado en `auth.identity.model` al crear o verificar una cuenta y los flujos de cuenta incluidos usan las vistas de la aplicación y sus servicios configurados de autenticación, hashing y correo. Para las cuentas que requieren verificación, el registro programa el correo después de confirmar la transacción. Si la cancelación o el fallo de escritura ocurre dentro del bloque de la transacción, esta se revierte. El controlador envía los fallos ordinarios al gestor central y muestra un error genérico en el formulario. Durante la verificación, un veto a la persistencia produce un error antes de mostrar la página de éxito. Consulta el [registro de rutas](../../routes/auth.py), el [controlador de registro](../../default/controllers/register_controller.py) y la [recuperación de cuenta](../../../auth/docs/es/account-recovery.md).

Las aplicaciones pueden extender [`ProfileController`](../../default/controllers/profile_controller.py) para mostrar el perfil y gestionar los cambios de contraseña. Las rutas de autenticación predeterminadas no registran `/profile`. Registra esas rutas en la aplicación con el middleware de sesión autenticada.

Consulta la [referencia de la API HTTP](api-reference.md) y el [servicio de respuestas predeterminadas](../../default/responses.py). Las pruebas cubren [las cachés](../../../../tests/http/default/test_response_cache.py), [las plantillas](../../../../tests/http/default/test_templates.py), el [enlace de asistencia](../../../../tests/http/default/test_assistance.py) y [las rutas de autenticación](../../../../tests/auth/test_auth_routes.py).
