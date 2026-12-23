# Plan de implementación del cliente HTTP saliente de Orionis

Este documento conserva las decisiones y los criterios de aceptación de la primera entrega, implementada sobre Orionis 1.9.0 en la rama `1.x` con Python 3.14+, a partir del commit `931f5fe96`. Los requisitos numerados y las propuestas de ampliación corresponden a ese diseño histórico.

La política vigente admite orígenes HTTP y HTTPS, direcciones IP con puerto y prefijos de ruta en `base_url`. La autorización se aplica al esquema, al host y al puerto. Para configurar una integración o consultar las firmas y los límites vigentes, usa la [guía del cliente HTTP](../http-client.md) y la [referencia de la API HTTP](../api-reference.md).

La primera entrega debe permitir que un controlador, un comando o un proceso sin servidor consulte una integración, obtenga una respuesta con tamaño acotado y libere sus recursos incluso si se cancela la operación. El punto de entrada será `Http`, con el mismo servicio disponible por inyección como `IHttpManager`. HTTPX se ocupará de las conexiones. Orionis será responsable de autorizar el destino, aislar credenciales, fijar los presupuestos y cerrar el pool en el loop que lo abrió.

La seguridad se aprueba por propiedades observables. Por ejemplo, un destino denegado debe producir **cero conexiones**, una respuesta con dos cookies debe producir **cero cookies** en el envío siguiente y el último propietario de un pool debe cerrarlo **exactamente una vez**. La confianza en los destinos, los certificados y las reglas de salida del despliegue también forma parte de la garantía.

## 1. Alcance de la primera entrega

| Incluido en v1 | Decisión |
| --- | --- |
| Formar y enviar peticiones | Constructor fluido síncrono, operaciones de red asíncronas, HTTP/1.1 sobre HTTPS, clientes nombrados y URLs absolutas de orígenes autorizados. |
| Intercambiar datos | Parámetros de consulta, JSON, formulario URL-encoded y bytes. Respuestas completamente leídas y limitadas, con acceso a estado, cabeceras, texto y JSON. |
| Autenticación | Bearer y Basic explícitos, ligados al origen. Las cabeceras de la petición entrante pertenecen al servidor. |
| Administrar recursos | Conexiones reutilizables por ciclo, admisión acotada, tiempos por fase, plazo total y cierre protegido ante cancelación. |
| Probar integraciones | Fake estricto por contexto, aserciones sobre envíos y pruebas del adaptador real con un servidor local. |

Cada operación tiene **un intento**. Se adelanta el plazo total al primer hito para acotar también una respuesta que entregue bytes lentamente. Los reintentos, el streaming público, multipart, HTTP/2, los lotes, las sesiones con cookies y los schemas tipados tienen condiciones de entrada en la sección 9.

## 2. Contrato público

Este ejemplo presupone que la aplicación declaró el cliente `crm` de la sección 3 y completó el arranque. El mismo código de integración puede recibir el manager mediante el contenedor.

```python
from orionis.http.client.contracts.manager import IHttpManager
from orionis.support.facades.http import Http


async def listarContactos(token: str) -> list[dict]:
    response = await (
        Http.client("crm")
        .acceptJson()
        .withToken(token)
        .timeout(5)
        .connectTimeout(2)
        .deadline(8)
        .get("/contacts", params={"active": "true"})
    )
    return response.throw().json("data", default=[])


async def crearContacto(http: IHttpManager, nombre: str) -> int:
    response = await http.client("crm").post("/contacts", json={"name": nombre})
    return response.throw().status()
```

| Operación | Contrato v1 |
| --- | --- |
| `client(name)`, `baseUrl(origin)` | Crean una cadena independiente. Un nombre desconocido falla de inmediato. `baseUrl` designa un origen autorizado. Un cliente nombrado queda vinculado a su origen. |
| `acceptJson()`, `asForm()`, `withHeaders(mapping)`, `withToken(token)`, `withBasicAuth(user, password)` | Devuelven un nuevo `PendingRequest`. Bearer y Basic son excluyentes. Configurar un modo de autenticación reemplaza el anterior en esa rama. |
| `timeout(seconds)`, `connectTimeout(seconds)`, `deadline(seconds)` | El primero propone una duración para las cuatro fases de E/S, limitada por el máximo de cada fase. El segundo ajusta conexión y el tercero establece el presupuesto de la operación. |
| `await get/head/options/query/post/put/patch/delete(...)` | Atajos de `await send(method, url, *, params=…, headers=…, json=…, data=…, content=…)`. Se admite esta lista cerrada de métodos. Todos los atajos recorren el mismo ejecutor. |
| `await query(url, ...)` | Enviar el método HTTP QUERY con el cuerpo y tipo de contenido que describen la consulta. `params=` añade parámetros a la URL. Orionis exige un cuerpo explícito, infiere el tipo para JSON o formulario y exige un `Content-Type` concreto para bytes. El fake y HTTPX deben recibir el mismo método literal, con un único intento. [RFC 10008](https://www.rfc-editor.org/rfc/rfc10008.html#section-2) |
| `params`, `json`, `data`, `content` | Consulta por separado. Un solo cuerpo por envío. `json=None` representa JSON `null`, por lo que se necesita un centinela para el argumento omitido. `data` produce formulario, `content` acepta bytes. Rechazar combinaciones incompatibles con `asForm` o el tipo de contenido, y cuerpos en GET y HEAD. |

Los constructores copian los valores al recibirlos. Para cabeceras y parámetros se usan pares independientes o tuplas. Cuando empieza a ejecutarse el terminal, toma una instantánea del cuerpo antes del primer punto de suspensión. El límite de petición rige durante la serialización. Ningún token, contador de intento ni cuerpo queda asociado al manager. Dos tareas pueden derivar simultáneamente credenciales distintas de la misma cadena.

Para consulta y formulario, admitir un mapa de cadenas o una secuencia ordenada de pares de cadenas que permita repetir claves. Codificar como UTF-8 con el escape correspondiente. En la URL, añadir los pares de `params` tras la consulta existente. El cuerpo JSON admite tipos JSON nativos, claves de objeto de texto y números finitos. `json=` y `data=` determinan el tipo de contenido. `content=` transporta los bytes recibidos.

**Respuesta.** `ClientResponse` es un valor independiente del socket. `status()` devuelve el código, `ok()` reconoce 200, `successful()` cubre 200–299, `clientError()` cubre 400–499, `serverError()` cubre 500–599 y `failed()` la unión de los dos últimos intervalos. `throw()` devuelve la misma respuesta o eleva `HttpStatusException` con acceso explícito a ella. Un 302 o un 404 se pueden inspeccionar directamente.

`headers()` conserva todos los pares en orden. `header(name, default=None)` devuelve la primera coincidencia sin distinguir mayúsculas y `headerValues(name)` devuelve todas. Esto conserva las líneas `Set-Cookie` por separado. `body()` devuelve bytes y `text()` usa el charset declarado o UTF-8 por defecto, con error explícito ante codificación inválida. `json()` analiza los bytes incluso si el servidor omite el tipo MIME. Una ruta como `data.id` recorre claves de objetos separadas por puntos. Una clave ausente admite `default` o eleva `KeyError` si se omitió. Un valor presente `null` devuelve `None`. Un cuerpo vacío o JSON inválido eleva `HttpDecodeException` también cuando se pasó un valor por defecto.

## 3. Configuración e integración con el framework

La clave nueva es `http_client`. La clave existente `http` configura el servidor. El manager obtiene una copia normalizada de `app.config("http_client")` al resolverse. Una nueva configuración administrativa entra en vigor al reiniciar el worker. Los secretos se suministran a la operación para evitar guardarlos en el bootstrap compilado.

Esta plantilla configura una integración CRM. En la plantilla distribuida, `allowed_origins` y `clients` empiezan vacíos.

```python
from dataclasses import dataclass, field

from orionis.foundation.config.http_client import HttpClientConfig, HttpClientProfile


@dataclass(frozen=True, kw_only=True)
class BootstrapHttpClient(HttpClientConfig):
    allowed_origins: tuple[str, ...] = ("https://crm.example.com",)
    clients: dict[str, HttpClientProfile | dict[str, object]] = field(
        default_factory=lambda: {
            "crm": HttpClientProfile(
                base_url="https://crm.example.com",
                headers={"Accept": "application/json"},
                connect_timeout=2.0,
            ),
        },
    )
```

`HttpClientProfile` requiere `base_url`. Los tiempos y tamaños que se omiten heredan los límites globales. La misma política valida los perfiles tipados y los diccionarios que suministran Python o `HTTP_CLIENT_CLIENTS`. [Opciones de un perfil y configuración por entorno](../http-client.md).

| Ajuste | Valor de fábrica | Validación |
| --- | --- | --- |
| `allowed_origins`, `clients` | Vacíos | Cada cliente nombrado requiere un `base_url` HTTPS cuyo origen figure en la lista. Una aplicación que no usa el cliente arranca sin configuración adicional. |
| `connect_timeout`, `read_timeout`, `write_timeout`, `pool_timeout` | 5, 5, 5 y 2 segundos | Reales positivos y finitos. Rechazar booleanos, infinito y NaN. El valor global de cada fase limita los ajustes posteriores. |
| `deadline` | 15 segundos | Positivo, finito y obligatorio. También rige para el fake. |
| `max_request_bytes`, `max_response_bytes` | 1 MiB y 4 MiB | Enteros positivos. Los perfiles pueden reducir estos límites. |
| `max_connections`, `max_keepalive_connections`, `keepalive_expiry` | 32, 16 y 5 segundos | Globales por aplicación, proceso y loop. Conexiones positivas, keep-alive entre cero y ese máximo, caducidad positiva y finita. |
| `max_in_flight`, `max_pending` | 32 y 64 | Operaciones admitidas y máximo de solicitantes en espera por loop. El primero es positivo. Cero en el segundo desactiva la cola. Rechazar booleanos en todos los contadores. |

Dentro del cliente, aplicar los valores globales, los del cliente nombrado, los de la cadena y los argumentos del terminal, en ese orden. Las cabeceras ordinarias se combinan por nombre sin distinción de mayúsculas. Los pares repetidos de consulta conservan su orden. El origen, la verificación TLS y las cabeceras reservadas pasan intactos por esas capas. Para `timeout(n)` usar `min(n, techo_de_la_fase)` en cada fase. El techo es el configurado por el administrador para ese perfil o el global si falta. Así, `timeout(5)` conserva un `pool_timeout` de dos segundos. Una sobrescritura específica como `connectTimeout(n)` o `deadline(n)` que exceda su techo produce error.

Aceptar lista y tupla al normalizar `allowed_origins`. La lectura desde `app.config()` puede transformar las tuplas de la dataclass en listas. Conservar los orígenes normalizados en una colección privada e inmutable. Los perfiles sólo admiten origen, cabeceras y reducciones de tiempos y tamaños. Rechazar opciones desconocidas, incluidos ajustes de capacidad por perfil. [Conversión de las estructuras de configuración](../../../../support/structures/freezer.py).

### Archivos y puntos de integración

| Punto de integración | Trabajo previsto |
| --- | --- |
| `orionis/http/client/` | Contratos `contracts/manager.py` y `contracts/transport.py`, manager, `pending.py`, `request.py`, `response.py`, ejecutor, adaptador `transports/httpx.py`, fake, excepciones y provider. Los tipos para solicitudes y respuestas entrantes siguen perteneciendo al kernel. |
| `orionis/foundation/config/http_client/` | Entidades `BaseEntity` y dataclasses congeladas con campos keyword-only, validación, colecciones propias y exportaciones perezosas. La configuración debe sobrevivir a `asdict` y a su reconstrucción. Añadir `HttpClientOptions` en `config/options.py`. |
| `orionis/foundation/core_config.py`, `orionis/foundation/config/startup.py` | Añadir la entidad a `_CONFIG_ENTITIES`, su campo en `Configuration` y su conversión en `_SECTION_MAP`. Incorporar `withConfigHttpClient` en `Application`, `IApplication` y `support/facades/application.pyi`, con las reglas de configuración compilada de `withConfigMail`. |
| `config/http_client.py` y skeleton | Publicar `BootstrapHttpClient` en el framework y en `skeleton-master/config/` del repositorio de plantillas. Los perfiles mínimos y aplicaciones anteriores pueden usar los defaults internos. Cada variable de entorno nueva de la plantilla se documenta en `.env.reference`. |
| `orionis/foundation/core_providers.py` | Dar de alta `HttpClientProvider` en `CORE_PROVIDER_METADATA`. `register()` síncrono enlaza `self.app.singleton(IHttpManager, HttpManager)`. `async boot()` fija `await Http.pin()`. Ninguno abre sockets, resuelve DNS o carga certificados. |
| `orionis/support/facades/http.py`, `http.pyi`, `__init__.py` | `Http(Facade).getFacadeAccessor()` devuelve `IHttpManager`. Reflejar firmas y asincronía en el stub y exportar con `TYPE_CHECKING`, `__all__` y `_EXPORTS`. Contrato y fachada deben resolver la misma instancia. |
| `pyproject.toml`, `uv.lock` | Declarar HTTPX como dependencia de producción. Empezar con `httpx>=0.28.1,<0.29` y la 0.28.1 que ya figura como transitiva en el lock. Regenerar con `uv lock`, verificar instalación mínima y revisar el rango al actualizar. En el primer envío real, hacer fuera del loop las importaciones en frío y la lectura del almacén de CA. Construir el pool en su loop usando el contexto TLS ya preparado. |

El bootstrap actual combina primero los defaults del núcleo, luego `withConfig…` y al final los campos de la dataclass descubierta, mediante actualización superficial de la sección. Conservar ese orden y probarlo con una plantilla que define `clients`. Para esta actualización, comprobar la sección `http_client` y la entrada de `HttpClientProvider` en los metadatos de proveedores eager al restaurar el snapshot. Si falta alguna, tratarlo como un fallo de caché **antes** de `__commitConfig`, reconstruir desde los archivos de la aplicación y guardar el nuevo snapshot. Comprobar un arranque en frío, uno desde la nueva caché y otro desde una caché de 1.9.0. [Configuración del núcleo](../../../../foundation/core_config.py) · [Carga y compilación](../../../../foundation/application.py) · [Proveedor de Mail](../../../../mail/provider.py) · [Fachada de Mail](../../../../support/facades/mail.py) · [Dependencias](../../../../../pyproject.toml).

## 4. Arranque, concurrencia y cierre

`Application.create()` registra los servicios y puede dejar los boots asíncronos en espera. En una fachada sin fijar, el primer acceso devuelve un despachador asíncrono. Por eso, una cadena como `Http.client("crm").withToken(...)` necesita el manager fijado antes de entrar al código de usuario. En un proveedor que requiera HTTP antes de ese punto, resolver `await app.make(IHttpManager)`. El manager se comparte. El builder y el estado de cada envío tienen un único dueño. [Implementación de las fachadas](../../../../container/facades/meta.py) · [Cadenas independientes de Mail](../../../../mail/manager.py).

**La unidad de propiedad del pool es el ciclo de ejecución.** Añadir a los bordes de `Application` la adquisición y liberación explícitas de un identificador de propietario. El registro es interno a la aplicación e independiente del sistema de reporte de fallos. Adquirir conserva solo metadatos. La primera operación real crea el transporte en el proceso y loop actuales. Un fake o un arranque sin tráfico crea cero transportes.

| Entrada | Cuándo adquirir | Cuándo liberar |
| --- | --- | --- |
| ASGI con lifespan | Antes de los callbacks de startup del worker. Publicar al despachar peticiones la referencia del worker de ese loop. | Después de los callbacks de shutdown y antes de confirmar `lifespan.shutdown.complete`. Un `finally` también libera ante fallo de startup, cancelación, fallo del canal o `lifespan.disconnect`. Un evento repetido es idempotente. |
| RSGI | En el arranque que conduce `__rsgi_init__(loop)`. La ruta de `serve` embebido debe usar la misma adquisición en el loop que ya corre. | Esperar la liberación en la ruta de `__rsgi_del__(loop)` y en la salida del servidor embebido, incluido un fallo de arranque. |
| Reactor, workers y scheduler bajo comando | Cada `handleCommand()` adquiere un identificador propio, antes de los callbacks y del trabajo que pueda usar HTTP. Los jobs utilizan el del runtime que los ejecuta. | En un `finally` exterior que cubra también el fallo de startup. Liberar después de los hooks y de las tareas propias del comando. Un comando que termina conserva el pool si otro propietario sigue activo. |
| Headless, tareas y pruebas que llaman a `await app.boot()` | Adquirir una vez por ciclo headless y loop. Un segundo `boot()` de ese ciclo es idempotente. Revertir la adquisición si falla el arranque. | Integrar la liberación en `await app.aclose()` aunque el reporte de fallos esté desactivado. Respetar la protección de cierre reentrante. El llamador usa `try/finally` o `addAsyncCleanup(app.aclose)` antes de cerrar su loop. |
| Despacho directo sin lifespan o uso por DI sin propietario | En el despacho perezoso, garantizar el pin de `Http` bajo la barrera de inicialización antes de publicar el handler. Si el mismo loop tiene un propietario activo, el envío utiliza esa generación. Sin un ciclo que garantice cierre, adquiere un transporte temporal con los mismos límites de admisión y de conexiones físicas. | En el caso temporal, el envío espera su propio `aclose()` en `finally`. La capacidad física vuelve a estar disponible al terminar el cierre. |

El hook global `app.on(Lifespan.SHUTDOWN, …)` que usa Queue cubre HTTP y CLI. La aplicación almacena los callbacks en conjuntos y `Application.aclose()` tiene una ruta propia para headless. Usar una fase final **después de los hooks**, mantener HTTP disponible para un último envío desde ellos y preservar el error original si también falla la limpieza. Un cierre de CLI dentro de un worker activo sólo libera el identificador de ese comando. [Ciclo de Application](../../../../foundation/application.py) · [Precedente de Queue](../../../../queues/provider.py) · [Servidor embebido](../../../../console/commands/serve/serve.py).

Un proceso sin servidor que utilice la configuración de CRM anterior puede delimitar el ciclo de esta forma.

```python
from orionis.foundation.application import Application
from orionis.support.facades.http import Http


async def consultarEstado(app: Application) -> int:
    await app.boot()
    try:
        response = await Http.client("crm").head("/health")
        return response.status()
    finally:
        await app.aclose()
```

**Reglas del registro y del drenaje**

1. Identificar por aplicación, PID y objeto loop. Dentro del loop compartir un solo transporte v1 con parámetros administrativos estables. Tras un fork, el hijo inicializa su registro antes de usarlo. Nunca se envía ni se cierra a través de sockets heredados. Mantener los locks y futuros de asyncio locales al loop. Proteger brevemente el índice común si hay hilos y retirar sus entradas al liberar el último recurso.
2. Guardar el propietario del worker donde lo encuentre el despacho de peticiones. ASGI puede ejecutar el lifespan y los handlers en tareas hermanas. En los comandos y sus tareas hijas se puede propagar el identificador con `ContextVar`. Un identificador vencido rechaza trabajo nuevo. Un loop de prueba distinto obtiene recursos propios.
3. Hacer atómica la publicación del primer transporte y la transición `abierto → cerrando → cerrado`. La última liberación cierra la admisión de esa generación y despierta a quienes esperaban. Cada operación admitida conserva su referencia hasta haber cerrado su respuesta. Dos cierres de la misma generación esperan la misma tarea. Un nuevo ciclo obtiene una generación independiente.
4. Dar a los envíos activos cinco segundos de gracia. Al vencer, cancelar los envíos propios que sigan pendientes y esperarlos. Rastrear la tarea interna de E/S para que esta cancelación no termine una tarea de aplicación ajena. Finalizar con `await transport.aclose()` en el mismo loop. Aplicar `complete_on_cancel` a la limpieza, preservar `CancelledError` y conservar el error primario. Proteger la limpieza permite que termine después del plazo del envío. [Utilidades de cancelación](../../../../support/concurrency.py).

## 5. Recorrido de una petición y controles de seguridad

`Http / IHttpManager → PendingRequest → PreparedRequest → ejecutor → transporte real o fake → ClientResponse`. `PreparedRequest` lleva método, URL canónica, pares de cabeceras, bytes del cuerpo y política efectiva. Es efímero, con representación textual censurada. El contrato `IHttpTransport.open(prepared)` devuelve un contexto asíncrono para **un intento**. Al entrar, entrega estado, cabeceras y un iterador asíncrono de bytes. Al salir, libera la respuesta, incluso si el ejecutor detuvo la lectura. `await transport.aclose()` cierra los recursos del transporte cuando termina su propietario. El ejecutor controla el plazo y la lectura en ambos adaptadores.

1. **Validar el destino antes de asignar credenciales o transporte.** Comparar el esquema HTTPS, el host IDNA normalizado y el puerto efectivo con los del origen autorizado. Usar el mismo parser para la comparación y el envío. Lista de orígenes exactos, sin comodines. `base_url` designa solo el origen. Para clientes nombrados aceptar rutas que empiecen por una sola barra. Rechazar cambio de autoridad, URL con usuario o contraseña, fragmento, barras inversas y controles. Para URL absoluta usar el mismo objeto URL validado en el envío. Los valores externos se admiten como parámetros o segmentos codificados bajo un origen elegido por la aplicación.
2. **Delimitar las credenciales.** Bearer y Basic requieren una cadena ligada al origen antes de adjuntarlos. Un intento de cambiar ese origen falla aun si ambos destinos constan en la lista. Vincular también las cabeceras de integración personalizadas al origen, ya que podrían contener una clave de API. En una cadena todavía sin destino admitir sólo metadatos ordinarios como `Accept` y `Content-Type`. Reservar `Authorization` a los helpers y rechazar `Cookie`, `Proxy-Authorization`, `Host`, cabeceras de conexión o framing y `Accept-Encoding` en cualquier capa configurable. Validar nombres y valores de cabecera, incluidos caracteres de control, y generar internamente longitud y Host. Las redirecciones se devuelven al llamador con cero saltos.
3. **Acotar memoria, espera y conexiones.** Al entrar en el terminal, calcular `fin = loop.time() + deadline`. En el loop, reservar sin suspensión un cupo activo o de espera antes de copiar el payload. Si ambos están llenos, fallar inmediatamente. Con la reserva hecha, tomar una copia acotada de los valores y después esperar la admisión si corresponde. Liberar la reserva también cuando falle la preparación. Para JSON y formularios, aceptar tipos de datos simples, limitar profundidad y cantidad de elementos, y contar la salida mientras se codifica. Medir tamaños antes de copiar y aplicar límites a la representación codificada. Se proponen 8 KiB para la URL y 16 KiB para el conjunto de cabeceras de petición. Evitar serializar un valor gigante para descubrir al final que excede el máximo. Si una fase de preparación acotada bloquea el progreso del loop, ejecutarla en el executor acotado de Orionis y mantener el cupo hasta que finalice.
4. **Enviar con HTTPX sin estado de usuario compartido.** Usar la interfaz pública `httpx.AsyncHTTPTransport` para conservar el pool y crear un `httpx.Request` nuevo por envío, sin cookie jar. Preconfigurar HTTP/1.1, `http2=False`, `trust_env=False`, `retries=0` y `httpx.Limits`. Preparar la confianza TLS con verificación de certificado y nombre activa. La carga de certificados desde disco se realiza fuera del loop en el primer envío real. Pasar el contexto verificador al transporte. Llamar a `await transport.handle_async_request(request)` con `extensions["timeout"]` que incluya `connect`, `read`, `write` y `pool`. [Transportes de HTTPX](https://www.python-httpx.org/advanced/transports/) · [Extensión de timeouts](https://www.python-httpx.org/advanced/extensions/#timeout) · [Adaptador de la versión de referencia](https://github.com/encode/httpx/blob/0.28.1/httpx/_transports/default.py).
5. **Leer antes de devolver.** Pedir `Accept-Encoding: identity`. Para respuestas con cuerpo, rechazar codificaciones distintas de identidad en v1. Usar `Content-Length` válido para rechazo temprano y contar siempre los bytes reales al iterar `raw_response.stream`, antes de añadir cada bloque al buffer. Así el ejecutor conserva la propiedad del cierre incluso cuando el lector se cancela al llegar a EOF. Respaldar también el caso sin longitud, transferido por chunks. HEAD, 1xx, 204 y 304 carecen de cuerpo de mensaje y pueden llevar metadatos de otra representación. Proteger y esperar `raw_response.aclose()` al abandonar el contexto del intento en éxito, exceso, fallo o cancelación. El usuario obtiene un cuerpo de tamaño comprobado con el socket ya liberado. [Lectura asíncrona en HTTPX](https://www.python-httpx.org/async/#streaming-responses) · [Semántica HTTP](https://www.rfc-editor.org/rfc/rfc9110.html).
6. **Aplicar el plazo a la operación completa.** Envolver admisión, inicialización, espera de conexión, envío y lectura con `asyncio.timeout_at(fin)`. En la cola de Orionis gobierna el plazo total. El `pool_timeout` de HTTPX se aplica al esperar una conexión del transporte. Comprobar el reloj después de tramos síncronos acotados. Traducir únicamente el vencimiento del ámbito propio. Propagar una cancelación del controlador, del comando o del test después de liberar respuesta y cupo. Un timeout de lectura limita inactividad entre bloques y por sí solo permite que una respuesta por goteo ocupe el pool indefinidamente. [Timeouts de HTTPX](https://www.python-httpx.org/advanced/timeouts/) · [Timeouts de asyncio](https://docs.python.org/3.14/library/asyncio-task.html#timeouts).

**Límite de confianza.** La lista de orígenes controla lo que puede solicitar el código. El DNS y las reglas de salida determinan a qué direcciones puede conectarse el proceso. En despliegue, usar DNS controlado y restringir la salida IPv4 e IPv6 a las integraciones permitidas, incluidos los servicios privados autorizados explícitamente. Una comprobación DNS seguida de una segunda resolución independiente en la conexión deja una ventana de cambio. La v1 está diseñada para integraciones conocidas. Aceptar una URL completa de un usuario requiere una política que controle también el destino efectivo al conectar. [Prevención de SSRF de OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html).

**Diagnósticos.** Registrar sólo alias del cliente, método, categoría de resultado, estado, duración e intento. Los mensajes y representaciones de errores, trazas de Orionis y fallos de aserción del fake deben excluir cabeceras sensibles, cuerpos, valores de consulta y rutas con identificadores. El acceso explícito de la aplicación a `response.body()` conserva el contenido. Verificar la salida renderizada por el reporter con secretos centinela, también al encadenar un error de HTTPX.

## 6. Qué recibe el llamador cuando algo falla

Todas las excepciones públicas propuestas derivan de `HttpClientException`, salvo la cancelación de asyncio y el acceso a una clave JSON ausente. Mantener el nombre del cliente y la fase como campos seguros. Conservar las causas técnicas allí donde el reporte pueda proteger sus datos.

| Situación | Resultado observable |
| --- | --- |
| Configuración inválida, cliente desconocido, combinación de cuerpos incorrecta o destino denegado | `HttpConfigurationException`, `HttpRequestException` o `HttpDestinationException` antes del transporte. |
| Sin cupo en cola o propietario que ya cerró | `HttpCapacityException` o `HttpClosedException`. Un cupo liberado queda disponible para otros envíos. |
| Timeout de HTTPX o vencimiento total | `HttpTimeoutException` con fase `connect`, `read`, `write`, `pool` o `deadline`. |
| DNS, conexión, TLS, E/S interrumpida o mensaje HTTP inválido | `HttpTransportException` con categoría de conexión, lectura, escritura o protocolo. TLS conserva la causa de verificación con diagnóstico saneado. Una respuesta truncada tampoco se entrega como completa. |
| Exceso de tamaño o contenido codificado inesperado | `HttpSizeLimitException` distingue petición y respuesta. `HttpDecodeException` identifica una codificación no admitida o una conversión inválida. |
| 4xx/5xx con cuerpo legible | `ClientResponse`. Sólo `throw()` lanza `HttpStatusException`. Un error sin respuesta nunca recibe un código inventado. |
| Cancelación externa | `asyncio.CancelledError` llega al llamador. Cancelar un envío después de transmitirlo puede dejar desconocido el resultado de la operación remota. |

## 7. Pruebas sin Internet

La simulación se elige **al enviar**. Una cadena creada antes de entrar al contexto también queda interceptada. Al fake le llega el mismo `PreparedRequest`, después de la validación de destino. Recorre la misma lectura, presupuesto, límites y taxonomía. Sólo cambia la E/S. Para ejecutar el ejemplo con Reactor, cargar antes del arranque la plantilla de la sección 3 que declara el perfil `crm` y autoriza su origen.

```python
from orionis.support.facades.http import Http
from orionis.test import TestCase


class TestContactos(TestCase):
    async def testConsultaElContacto(self) -> None:
        crm = Http.client("crm").acceptJson()
        url = "https://crm.example.com/contacts/42"
        async with Http.fake(
            {
                ("GET", url): Http.response({"id": 42}, status=200),
            }
        ) as fake:
            response = await crm.get("/contacts/42")
            self.assertEqual(response.throw().json("id"), 42)
            fake.assertSentCount(1)
            fake.assertSent(lambda req: req.method == "GET" and req.url == url)
```

El fake usa un `ContextVar` por manager, restablece el token en `finally` y permite contextos anidados. Las tareas hijas heredan el contexto. Si intentan enviar después de cerrarlo, fallan de forma explícita. Ruta sin fixture o secuencia agotada producen una excepción de prueba, incluso cuando el transporte real está disponible. El historial y los contadores pertenecen al contexto. Las aserciones reciben peticiones capturadas en memoria y los mensajes que se imprimen están saneados.

**Comprobación ya realizada sobre HTTPX.** En Windows, con Python 3.14.6 y HTTPX 0.28.1, un servidor HTTP/1.1 en loopback recibió cuatro GET con `max_connections=1`. Los dos primeros usaron el mismo socket. El cliente leyó un cuerpo en dos fragmentos, conservó dos líneas `Set-Cookie` y la segunda petición llegó sin `Cookie`. En la tercera se agotó un timeout de lectura de 50 ms. Después de cerrar esa respuesta, la cuarta obtuvo una conexión nueva. El servidor observó el cierre del último socket al ejecutar `transport.aclose()`. Las pruebas de aceptación del cliente ejercitan además TLS con una CA efímera, un controlador ASGI, un comando Reactor y los cierres de cada runtime. En el repositorio del framework se encuentran en `tests/http/client/`.

| Prueba que debe existir | Evidencia exigida |
| --- | --- |
| Arranque e instalación mínima | Instalación sin grupos de desarrollo ni benchmark. `create()` registra, el boot fija la fachada, DI y fachada comparten el manager, primera cadena funcional. Importar, arrancar, cerrar sin usar y usar únicamente un fake producen cero aperturas. Comparar métodos sync/async de `.pyi` y contrato. |
| Configuración y actualización | Validar tipos, límites y precedencia. Reconstruir entidades desde diccionario. Arrancar una aplicación anterior sin plantilla y con snapshot anterior. Confirmar el nuevo proveedor, el origen autorizado y la configuración de entrada existente. |
| Aislamiento y seguridad | Ejecutar dos ramas de un builder con tokens diferentes sobre el mismo origen, también en paralelo. Mutar mapas originales, probar conflictos de cabeceras y cambios de origen. Cada servidor recibe sólo su credencial. Todo rechazo previo a transporte deja su contador en cero. |
| Respuesta y wire real | Servidor HTTPS local en puerto efímero y CA exclusiva de prueba. Comprobar JSON, formulario, bytes, cabeceras repetidas, cuerpo vacío, redirección, 404, 500, JSON inválido y nulo. Un certificado inválido falla. Dos envíos sucesivos reutilizan conexión con límite 1. Dos `Set-Cookie` recibidos generan cero cookies en el siguiente envío, también entre tareas. |
| Límites y errores | Probar longitud declarada excesiva, cuerpo sin longitud, chunks, lectura truncada, contenido comprimido y HEAD/304 con longitud de representación grande. Saturar admisión, cancelar en cola y en lectura, agotar cada fase y el plazo con entrega lenta. Después de cada fallo, un envío corto vuelve a entrar. |
| Ciclo de vida | Ejercitar ASGI con/sin lifespan, fallo de startup, desconexión, RSGI normal y embebido, CLI en éxito/error y headless con/sin reporte de fallos. Probar dos comandos solapados y HTTP+CLI en el mismo loop. Un hook final aún puede enviar. Instrumentar ID de loop, apertura, cierre y envíos activos. |
| Carreras y limpieza | Dos primeros envíos crean un solo pool. Dos cierres esperan el mismo resultado. Fallo de creación permite reintentar inicialización. Cancelación repetida durante limpieza conserva el error primario. Repetir en dos loops aislados y en dos procesos de prueba. Al terminar quedan cero streams, transportes y tareas de envío pendientes. |
| Fake y observabilidad | Contextos anidados y concurrentes, cadena previa, hijo tardío, ruta inesperada, error y restauración después de excepción. Inyectar transporte espía que falle si se toca la red real. Revisar que secretos centinela estén ausentes de logs, mensajes y trazas renderizadas. |

Las pruebas de contrato pueden usar un transporte en memoria. Las de TLS, reutilización de sockets y cortes de conexión necesitan el adaptador real contra loopback. Para probar lecturas parciales en memoria, devolver un flujo asíncrono por bloques. Usar barreras y eventos para ordenar carreras en vez de pausas arbitrarias. El `TestCase` de Orionis hereda de `IsolatedAsyncioTestCase`. [Runner de Orionis](../../../../test/cases/case.py) · [Pruebas del ciclo de aplicación](../../../../../tests/foundation/test_application_lifecycle.py) · [Propietarios concurrentes](../../../../../tests/foundation/test_failure_lifecycle.py).

## 8. Orden de implementación y aceptación

| Paso | Cambio revisable | Se puede avanzar cuando… |
| --- | --- | --- |
| 1 | Especificar entidades, configuración, stubs, provider y registro. Incorporar migración de caché y dependencia directa. | Una aplicación mínima arranca conservando su configuración, resuelve el contrato y construye la primera cadena sin tocar la red. |
| 2 | Implementar preparación inmutable, política de destinos, respuesta, excepciones y fake estricto. | Las pruebas de contenido, aislamiento y destino denegado pasan por el mismo ejecutor. |
| 3 | Integrar propiedad por ciclo, admisión, cierre y protecciones de cancelación con un transporte espía. | ASGI, RSGI, CLI y headless cumplen los contadores y el orden de cierre incluso ante fallo. |
| 4 | Incorporar HTTPX, TLS, timeouts de fase, plazo total y lectura limitada. | Pasan las pruebas de intercambio real, reutilización, cancelación y recuperación de capacidad con servidor local. |
| 5 | Ejecutar regresión, revisar trazas y ejercitar los ejemplos desde controlador y comando. Preparar la plantilla y los manuales de uso de la versión liberada. | Todas las filas de la matriz tienen una prueba verde, incluidas aplicación anterior y nueva instalación. La CI completa y el empaquetado mínimo pasan. |

Ejecuta las comprobaciones desde la raíz del repositorio. La suite focal usa el mismo punto de entrada que la CI. [Workflow del framework](../../../../../.github/workflows/test.yml) · [Runner de suites](../../../../../.github/scripts/run_tests.py).

```sh
uv run orionis tests --start-dir=tests/http/client --file-pattern="test_*.py"
uv run orionis tests --start-dir=tests/foundation --file-pattern="test_*.py"
uv run ruff check ./orionis/ --statistics
uv run python -B .github/scripts/run_tests.py --continue-on-error --windows-temp
uv build
```

Probar además la rueda en un entorno limpio, instalando sólo sus dependencias de producción. En el primer despliegue, habilitar un origen de prueba por configuración, verificar tiempo, estado y cierre de un worker, y luego habilitar los orígenes reales. Para retirar una integración, quitar su origen y perfil, desplegar la configuración y drenar los workers anteriores. El cambio de versión debe preservar la configuración y las rutas del servidor HTTP.

## 9. Evolución después de la v1

- **Reintentos explícitos.** Añadir `retry(attempts, backoff)` sólo con cuerpos reproducibles y una única capa de reintentos. `attempts` cuenta el inicial. Empezar con GET, HEAD y OPTIONS, fallos de conexión transitorios identificados y 429/502/503/504. Liberar la respuesta antes de esperar, usar backoff acotado con jitter y respetar `Retry-After` en segundos o fecha HTTP. Si la espera no cabe en el plazo, devolver la última respuesta disponible. Si el último intento falla sin respuesta, propagar el error de transporte. Excluir TLS inválido y cancelación. Para repetir un POST hace falta un contrato de idempotencia comprobado con ese proveedor. [Idempotencia](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2) · [Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3).
- **Streaming, multipart y lotes.** Para `async with Http.stream(...)`, mantener el plazo durante el consumo y cerrar si el lector abandona. Para multipart, fijar tamaños, propiedad de archivos y repetibilidad. Para `Http.pool`, usar factorías y un conjunto acotado de workers, conservar las claves y esperar la cancelación de hermanos ante un error de transporte.
- **Schemas e integraciones avanzadas.** El validador de Orionis admite reglas asíncronas. La API prevista será `user = await response.throw().to(ExternalUser)`, con error de validación de respuesta remota propio. HTTP/2 requiere el extra de HTTPX y pruebas de negociación. Las sesiones con cookies necesitarán un propietario y cierre explícitos. Los hooks de instrumentación deben conservar el tratamiento de secretos. [Validador de Orionis](../../../../schemas/validator.py) · [HTTP/2 en HTTPX](https://www.python-httpx.org/http2/).
