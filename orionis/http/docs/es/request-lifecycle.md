# Ciclo de petición y controladores

Una aplicación Orionis elige el adaptador del servidor para ASGI o RSGI y despacha HTTP con un kernel por bucle de eventos del worker. Las conexiones WebSocket tienen una rama propia con límite de capacidad y scope de conexión independientes. Los handlers HTTP usan las mismas APIs de `Request` y `Response` en ambos transportes.

## De la admisión a la limpieza

1. El kernel lee los metadatos del transporte. En un path con un `IHttpEndpointPolicy`, `before(adapter)` puede devolver una respuesta antes de la admisión. Cuando el worker alcanza `http.body_limits.max_concurrent_requests`, devuelve HTTP `503` con `Retry-After: 1` antes de abrir un scope. El valor de fábrica es 128 y se configura con `HTTP_MAX_CONCURRENT_REQUESTS`.
2. El contenedor abre un scope para las peticiones admitidas. Dentro de él, el kernel normaliza los metadatos de proxies confiables, revisa el mantenimiento y aplica las validaciones básicas de encabezados y Host. Después atiende las solicitudes previas CORS permitidas o los recursos empaquetados, revisa el tamaño declarado y el encuadre del cuerpo, y aplica el límite opcional por IP. Cada política puede devolver una respuesta anticipada según lo descrito en [middleware y seguridad](middleware-and-security.md).
3. El kernel busca el método HTTP y el path entre las rutas compiladas. Si encuentra una ruta, crea un `Request` con los parámetros convertidos, lo vincula al scope y ejecuta el perfil web, API o público. El cuerpo se lee bajo demanda. La introspección de `OPTIONS` ordinario responde directamente sin ejecutar una acción.
4. La sesión web se guarda al regresar por el middleware cuando corresponde. El kernel adapta la respuesta mediante la política del endpoint si existe, aplica los encabezados de respuesta CORS y realiza el envío en el transporte activo. El scope y la plaza de admisión abarcan el envío y la limpieza, incluidos el streaming y la cancelación. El kernel cierra la petición y sus recursos de entrada antes de salir del scope y luego libera la plaza.

`http.monitor_disconnects` activa la detección de desconexiones HTTP desde el despacho de la aplicación. El valor de fábrica de `HTTP_MONITOR_DISCONNECTS` es falso y una política específica de endpoint puede solicitar la detección. Si la lectura del cuerpo ASGI se interrumpe antes del último frame, lanza `ConnectionError` sin publicar un cuerpo parcial.

## Un controlador de lectura

```python
from orionis.http import Response, response
from orionis.http.base.controller import BaseController


class CatalogController(BaseController):
    async def show(self, product_id: int) -> Response:
        return response.json({"id": product_id, "currency": "USD"})
```

Coloca la clase en un módulo importable de la aplicación. En el archivo de rutas API configurado, impórtala junto a `Route` desde `orionis.support.facades` y registra `Route.get("/products/{product_id:int}", [CatalogController, "show"])`. Orionis pasa `product_id` al handler como argumento nombrado con el valor convertido. Agrega un parámetro tipado `request: Request` cuando el controlador también necesite la petición actual.

`BaseController` sirve como marcador. Orionis construye el controlador mediante el contenedor y prepara el despacho de handlers durante el arranque. También puedes usar una función o una clase con `__call__` como acción. Si declaras una ruta sin acción, agrega `.action(CatalogController, "show")` antes de compilar las rutas.

La acción puede devolver un `Response` explícito, un diccionario para JSON o un `msgspec.Struct` admitido. Los contratos de salida pueden validar resultados estructurados. El fallback global debe devolver un `Response` explícitamente. Consulta [respuestas](responses.md) para ver las factorías y los tipos de retorno.

## Perfiles web, API y público

`Application.withRouting(web=..., api=...)` asigna a cada archivo su perfil de registro. Una ruta web ejecuta la restauración de sesión, CSRF e identidad de sesión en ese orden. Una ruta API resuelve la identidad por token. Ambos perfiles permiten invitados hasta que tu aplicación exige autenticación. Una ruta marcada con `.public()` omite esas capas de sesión, CSRF e identidad. Sigue ejecutando el middleware registrado en la aplicación, el grupo y la ruta y las políticas globales del kernel que correspondan.

Usa `async def` para I/O y espera las APIs asíncronas. Ambos transportes admiten acciones síncronas. Delega el I/O síncrono prolongado o el trabajo de CPU a un servicio adecuado. Mantén los datos de la petición, la sesión y la identidad dentro de su scope. Las instancias de middleware pueden compartirse entre peticiones, así que guarda los datos de cada una en variables locales o `request.state`.

## Fallos y cancelación

Los errores de validación web se traducen dentro de la capa de sesión para que una redirección pueda guardar sus datos flash. El kernel devuelve un HTTP `422` estructurado ante fallos de validación API. Las políticas de endpoint pueden suministrar su propia respuesta de fallo. Consulta otras respuestas del framework en [respuestas predeterminadas](default-responses.md).

Un fallo de streaming posterior al envío de los encabezados no puede cambiar el estado HTTP ya entregado. Completa la preparación que pueda fallar antes de devolver el stream. Si la limpieza lanza una excepción ordinaria mientras se propaga un fallo de la petición o conexión actual, el kernel conserva el fallo principal y registra el error de limpieza. En ausencia de un fallo principal, se propaga el error de limpieza.

## Documentación relacionada y código

Continúa con [rutas](routing.md), [middleware y seguridad](middleware-and-security.md), [peticiones y validación](requests-and-validation.md), [WebSockets](websockets.md) y la [referencia de la API HTTP](api-reference.md).

Consulta el [kernel HTTP](../../kernel.py), el [arranque de la aplicación](../../../foundation/application.py), el [contrato de políticas de endpoint](../../contracts/endpoint_policy.py) y el [manejo de fallos](../../../failure/docs/es/README.md). Las pruebas cubren el [despacho ASGI y RSGI](../../../../tests/http/test_kernel.py), los [recursos por petición](../../../../tests/http/test_execution_resources.py) y la [preparación de handlers](../../../../tests/http/test_handler_plan_warmup.py).
