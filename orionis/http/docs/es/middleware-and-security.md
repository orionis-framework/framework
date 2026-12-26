# Middleware y políticas de seguridad

Registra clases de middleware durante el arranque con `app.withMiddleware(MyMiddleware)`, en un grupo con `middleware=MyMiddleware` o en una ruta con `.middleware(MyMiddleware)`. Cuando una petición HTTP coincide con una ruta, el kernel ejecuta las capas de contexto web o API antes del middleware de aplicación, grupo y ruta. Una ruta marcada con `.public()` omite esas capas de contexto y conserva el middleware registrado y las políticas globales del kernel que correspondan.

## Añadir un ID de petición

```python
from collections.abc import Awaitable, Callable
from uuid import uuid4

from orionis.http import BaseMiddleware, Request, Response


class RequestIdMiddleware(BaseMiddleware):
    async def handle(
        self,
        request: Request,
        call_next: Callable[[], Awaitable[Response]],
    ) -> Response:
        request_id = uuid4().hex
        request.state.request_id = request_id
        result = await call_next()
        result.setHeader("X-Request-ID", request_id)
        return result
```

Registra `RequestIdMiddleware` en las rutas que necesiten el encabezado o con `withMiddleware` para incorporarlo a la cadena de rutas HTTP. El kernel puede reutilizar las instancias de middleware, así que el identificador se guarda en `request.state`. Devuelve un `Response` propio para terminar la petición antes de tiempo o espera una vez a `call_next()` para continuar. Una segunda invocación lanza `RuntimeError`. Usa `try/finally` con los recursos que necesiten limpieza durante la cancelación.

Usa `without_middleware` en un grupo o `.withOutMiddleware(...)` en una ruta para quitar una clase de middleware registrada de la cadena compilada de esa ruta. Las políticas del kernel y las capas de contexto web y API se gestionan por separado.

## Políticas globales del kernel

El kernel ejecuta estas comprobaciones dentro del scope de la petición admitida, antes de crear el `Request` de la ruta. Una respuesta de una comprobación anterior termina el procesamiento de la ruta.

| Orden | Política | Comportamiento |
|---|---|---|
| 1 | Proxies confiables | Establece la IP del cliente y el esquema. |
| 2 | Mantenimiento | Puede devolver una respuesta de mantenimiento. La ruta de salud y los recursos empaquetados del framework omiten esta comprobación. |
| 3 | Encabezados y Host | Devuelve HTTP `400` si el formato de encabezados es inválido, si hay varios Host o si el Host queda fuera de una lista activa. |
| 4 | CORS y recursos empaquetados | Una solicitud previa permitida devuelve `204`. Los recursos aceptan GET y HEAD. Otros métodos en sus paths reciben `405` antes de evaluar la solicitud previa. |
| 5 | Encuadre y tamaño declarado del cuerpo | Un encuadre inválido en `Content-Length` devuelve `400`. Un tamaño declarado superior al límite devuelve `413`. Los lectores del cuerpo aplican límites a medida que llegan los datos. |
| 6 | Límite por IP | Aplica una cuota opcional de ventana deslizante usando la dirección de cliente resuelta. |

La admisión y las políticas de endpoint también influyen en las respuestas anticipadas. Consulta el [ciclo de petición](request-lifecycle.md) para ver el orden completo y [peticiones y validación](requests-and-validation.md) para los límites del cuerpo.

## Configuración de proxies confiables y Host

Usa `http.proxies.trusted_proxies` o `TRUSTED_PROXIES` para definir las direcciones IP o los rangos CIDR de tus proxies inversos. La lista de fábrica es `["127.0.0.1"]`. Los encabezados de reenvío solo se consideran cuando el peer inmediato es confiable. Orionis resuelve el cliente desde `X-Forwarded-For` y acepta `http` o `https` en `X-Forwarded-Proto`. Configura tu proxy inverso para que controle esos encabezados. Una lista de confianza vacía desactiva esta normalización. Los peers exactos de proxy se indexan durante la inicialización. Los rangos de red y los saltos de reenvío se comprueban a medida que llegan las peticiones.

Usa `http.security.allowed_hosts` o `ALLOWED_HOSTS` para permitir nombres de host exactos y subdominios con un comodín inicial como `*.example.com`. Una lista activa valida el encabezado Host completo antes de comparar el nombre sin distinguir mayúsculas ni tener en cuenta el puerto. Usa corchetes en el encabezado para los literales IPv6 y omítelos en la lista. Los formatos inválidos y los puertos fuera del intervalo de 0 a 65535 devuelven HTTP `400`. La lista predeterminada empieza vacía y la configuración añade el nombre de host de `APP_URL` cuando identifica un host no local. Una lista efectiva vacía o `"*"` admite cualquier nombre de host y conserva las demás comprobaciones de encabezados.

## CORS

Configura los orígenes con `http.cors.allow_origins` o `CORS_ALLOW_ORIGINS`. La política HTTP de fábrica permite todos los orígenes sin credenciales. Para peticiones con credenciales, activa `CORS_ALLOW_CREDENTIALS` y restringe los orígenes al esquema, host y puerto de tus aplicaciones web. El arranque rechaza combinar credenciales con el origen comodín. `CORS_ALLOW_ORIGIN_REGEX` añade un patrón que debe coincidir con el origen completo. Ajusta `CORS_ALLOW_METHODS`, `CORS_ALLOW_HEADERS`, `CORS_EXPOSE_HEADERS` y `CORS_MAX_AGE` según el caso. La duración de la caché de solicitudes previas es de 600 segundos de fábrica. Un comodín en los métodos permitidos se expande a los verbos admitidos, incluido QUERY.

La misma variable `CORS_ALLOW_ORIGINS` suministra los valores predeterminados de [WebSocket](websockets.md) y [MCP](../../../mcp/docs/es/transports-and-configuration.md). Cada transporte interpreta esos valores según su propia política. MCP requiere orígenes HTTP o HTTPS explícitos.

Una solicitud previa CORS permitida es una petición OPTIONS con `Origin` y `Access-Control-Request-Method`. Recibe HTTP `204` con los encabezados de permisos configurados. Un origen no permitido sigue el procesamiento HTTP normal sin encabezados de permiso CORS. CORS regula el acceso del navegador a las respuestas. Exige autenticación y autorización en las rutas protegidas.

## Sesión y CSRF

El contexto web restaura la sesión, aplica CSRF y resuelve la identidad de sesión en ese orden. Exige middleware de autenticación en las rutas protegidas. Consulta la [guía de autenticación](../../../auth/docs/es/README.md) para el middleware de sesión.

`CSRF_ENABLED` está activo por defecto. GET, HEAD, OPTIONS y TRACE se consideran seguros para esta comprobación. Los demás métodos buscan el token de sesión primero en `X-CSRF-Token` o `X-XSRF-Token`, y luego en `_csrf` o `csrf_token` para formularios URL-encoded y multipart. Los tipos de formulario admiten mayúsculas y minúsculas. Si el nombre de un formulario aparece en un parámetro de otro tipo de medio, el middleware no lee el cuerpo. Los clientes JSON usan un encabezado. Usa `request.csrfToken()` o `request.csrf_token` al renderizar un formulario. El manejador de fallos de fábrica traduce un token ausente o inválido a HTTP `419`. `CSRF_TOKEN_LENGTH` define la cantidad de bytes aleatorios antes de codificarlos en un formato seguro para URL y vale 32 de fábrica. `CSRF_SESSION_KEY` controla dónde se guarda el token en la sesión. Mantén activas las capas de sesión y CSRF en los endpoints que acepten credenciales de sesión del navegador.

`CSRF_XSRF_COOKIE` está desactivado por defecto. Al habilitarlo, la cookie predeterminada es `XSRF-TOKEN`, legible desde JavaScript para que pueda enviar `X-XSRF-Token`. La cookie usa `Secure` con HTTPS o cuando se activa `CSRF_COOKIE_SECURE`. Usa `CSRF_COOKIE_NAME`, `CSRF_COOKIE_PATH`, `CSRF_COOKIE_DOMAIN` y `CSRF_COOKIE_SAME_SITE` para personalizar esta cookie. La sesión web tiene su propia cookie.

## Autenticación de API

Las rutas HTTP de API no públicas usan tokens personales de forma predeterminada (`auth.api_guard="token"`). Tras habilitar JWT, puedes seleccionar `.authGuard("jwt")` en una ruta de API o configurar `auth.api_guard="jwt"` y conservar rutas PAT con `.authGuard("token")`. El guard elegido resuelve la identidad antes de ejecutar el middleware de ruta. Para proteger una ruta JWT, añade `AuthenticateJwtMiddleware` y los controles de permisos o políticas correspondientes. El arranque rechaza el middleware que exige JWT en rutas públicas o web y las combinaciones de guards incompatibles en rutas JWT. La autenticación ocurre al entrar la petición al kernel. Las aplicaciones que sirven streams de larga duración deben definir cuándo revalidar la identidad o cerrar la conexión. Consulta la [guía JWT](../../../auth/docs/es/jwt.md).

En una ruta pública, el primer middleware de autenticación genérico usa `auth.default` si todavía no se ha resuelto ningún guard. El arranque examina el middleware de aplicación y de ruta en orden de ejecución y rechaza la selección implícita de JWT en ese caso. Si la cadena ya resolvió un PAT de forma explícita, el middleware genérico reutiliza ese guard.

## Límite de peticiones

El límite de peticiones está desactivado por defecto. Activa `http.rate_limit.rate_limit_enabled` o `RATE_LIMIT_ENABLED` para aplicar la cuota global. La cuota de fábrica es de 100 peticiones por IP en una ventana deslizante de 60 segundos y se configura con `RATE_LIMIT_REQUESTS` y `RATE_LIMIT_WINDOW`. Las peticiones sin una dirección de cliente resuelta omiten la comprobación. Si se deniega una petición, se devuelve HTTP `429` con la ventana configurada en segundos en `Retry-After`.

`RATE_LIMIT_STORE=memory` usa almacenamiento local del worker y es el valor predeterminado. Los límites de fábrica son de 10.000 claves y 100.000 eventos retenidos y se configuran con `RATE_LIMIT_MAX_KEYS` y `RATE_LIMIT_MAX_EVENTS`. Agotar esa capacidad también puede devolver `429`. `RATE_LIMIT_STORE=redis` comparte cuotas entre workers que usan los mismos ajustes de conexión y prefijo de claves en Redis. Usa `RATE_LIMIT_REDIS_PREFIX` para el espacio de nombres de las claves y `RATE_LIMIT_REDIS_TIMEOUT` para el plazo de cada intento completo en Redis. La configuración de fábrica lee `REDIS_HOST`, `REDIS_PORT`, `REDIS_DB` y `REDIS_PASSWORD`. La conexión se abre bajo demanda. Los errores de Redis se registran en el sistema de fallos y devuelven HTTP `503` con `Retry-After: 1`.

## Documentación relacionada y código

Consulta la [referencia de la API HTTP](api-reference.md), las [rutas](routing.md) y la [configuración HTTP](../../../../config/http.py).

La implementación está en el [kernel](../../kernel.py) y en las políticas de [proxies](../../layer/shared/proxies.py), [Host](../../layer/shared/security.py), [CORS](../../layer/shared/cors.py), [CSRF](../../layer/web/csrf_token.py) y [límites](../../layer/shared/rate_limit.py). Las pruebas cubren [middleware](../../../../tests/http/test_middleware.py), [encabezados y Host](../../../../tests/http/layer/shared/test_security.py), [proxies](../../../../tests/http/layer/shared/test_proxies.py), [CORS](../../../../tests/http/layer/shared/test_cors.py), [CSRF](../../../../tests/http/layer/web/test_csrf_token.py) y [límites](../../../../tests/http/layer/shared/test_rate_limit.py).
