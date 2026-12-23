# Consultar una API externa

Usa la fachada `Http` de `orionis.support.facades` o inyecta `IHttpManager` en un controlador o comando. Ambos usan el cliente saliente de la aplicación. La lista inicial de orígenes permitidos está vacía y el cliente solo envía peticiones a orígenes configurados de forma explícita.

## Configurar una integración

En la aplicación, define `BootstrapHttpClient` en `config/http_client.py`. Un perfil con nombre vincula un constructor de peticiones a una URL base y permite fijar límites más estrictos para una operación que para otra dentro del mismo servicio.

```python
from dataclasses import dataclass, field

from orionis.foundation.config.http_client import HttpClientConfig, HttpClientProfile


@dataclass(frozen=True, kw_only=True)
class BootstrapHttpClient(HttpClientConfig):
    allowed_origins: tuple[str, ...] = ("https://crm.example.com",)
    clients: dict[str, HttpClientProfile | dict[str, object]] = field(
        default_factory=lambda: {
            "crm": HttpClientProfile(base_url="https://crm.example.com"),
            "crm_search": HttpClientProfile(
                base_url="https://crm.example.com",
                headers={"Accept": "application/json"},
                connect_timeout=1.0,
                deadline=4.0,
                max_response_bytes=262_144,
            ),
        },
    )
```

`Http.client("crm")` usa los límites de la aplicación. `Http.client("crm_search")` usa un plazo de cuatro segundos y admite un cuerpo de respuesta de hasta 256 KiB.

| Campo del perfil | Valor |
| --- | --- |
| `base_url` (obligatorio) | URL HTTP o HTTPS de un origen autorizado, con un prefijo de ruta opcional para la API y puerto explícito si hace falta. |
| `headers` | Nombres y valores de cabecera por defecto, por ejemplo `{"Accept": "application/json"}`. Se guardan en la configuración compilada. |
| `connect_timeout`, `read_timeout`, `write_timeout`, `pool_timeout` | Segundos positivos y finitos por fase de E/S o de espera de conexión en el pool del transporte. |
| `deadline` | Segundos positivos y finitos para la operación, incluida la admisión y la lectura completa de la respuesta. |
| `max_request_bytes`, `max_response_bytes` | Enteros positivos que limitan en bytes el cuerpo de la petición codificada y el cuerpo de la respuesta en memoria. |

Los tiempos y tamaños omitidos heredan los límites de la aplicación. Cada perfil establece el máximo que pueden usar sus constructores. Los perfiles se validan al arrancar y admiten tanto `HttpClientProfile` como diccionarios con claves equivalentes. Mantén las credenciales en el punto de uso y usa `withToken()` o `withBasicAuth()` después de vincular la petición con un destino.

El bootstrap por defecto lee `HTTP_CLIENT_ALLOWED_ORIGINS` y `HTTP_CLIENT_CLIENTS` de `.env`. Conserva ese bootstrap para configurar integraciones solo mediante variables de entorno.

```dotenv
HTTP_CLIENT_ALLOWED_ORIGINS="list:['https://crm.example.com']"
HTTP_CLIENT_CLIENTS="dict:{'crm': {'base_url': 'https://crm.example.com'}}"
```

La autorización abarca el esquema, el host y el puerto normalizados. Si permites `http://127.0.0.1:8080/api` como base, `.get("/health")` desde ese perfil solicita `http://127.0.0.1:8080/api/health`. La lista autoriza el origen completo y el prefijo del perfil proporciona una ruta base. La forma abreviada de IP y puerto, como `127.0.0.1:8080`, selecciona HTTP. Usa HTTPS para cifrar el tráfico y configura el DNS y las reglas de salida para los destinos de la integración.

## Enviar una petición y leer la respuesta

Los métodos de configuración son síncronos y devuelven constructores independientes. Usa `await` con métodos terminales como `get()`, `post()` y `send(method, url, ...)`. Pasa rutas que empiecen por `/` a los perfiles con nombre o a un constructor vinculado por `Http.baseUrl(...)`. Una petición sin base recibe una URL absoluta de un origen permitido.

```python
from orionis.http.client.contracts.manager import IHttpManager


async def get_contact(http: IHttpManager, token: str) -> object:
    crm = http.client("crm").withToken(token).acceptJson()
    result = await crm.connectTimeout(2).deadline(8).get("/contacts/42")
    return result.throw().json("data")
```

Usa `crm.maxResponseBytes(131_072)` para limitar la respuesta mientras se lee. La cadena nueva aplica el menor valor entre el límite vigente y el entero positivo indicado. Si se supera, el cliente lanza `HttpSizeLimitException` antes de acumular el cuerpo completo.

Elige un argumento de cuerpo entre `json=`, `data=` para formularios URL-encoded o `content=` para bytes. `params=` acepta un mapa o pares de cadenas con nombres repetidos. Cada envío realiza un intento, entrega los 3xx para que puedas consultarlos y usa una petición independiente sin almacenamiento compartido de cookies. Lee campos de respuesta repetidos como `Set-Cookie` con `headerValues(name)`.

`ClientResponse` mantiene todo el `body()` en memoria y ofrece `text()` y `json()`. `json("data.name", default=None)` recorre claves de objetos y devuelve el valor alternativo si falta alguna. `ok()` comprueba si el estado es 200, `successful()` comprueba si es 2xx y `throw()` eleva `HttpStatusException` ante un 4xx o 5xx. El cliente libera el flujo de respuesta antes de devolver el resultado.

## Enviar una consulta con cuerpo

Usa `query()` cuando la integración admita **HTTP QUERY**, un método seguro e idempotente. Por ejemplo, `await crm.query("/contacts", json={"active": True}, params={"page": "2"})` envía una consulta JSON a `/contacts?page=2`. Usa `header("Accept-Query")` en las respuestas que anuncian los formatos admitidos. [RFC 10008](https://www.rfc-editor.org/rfc/rfc10008.html#section-2)

`query()` y `send("QUERY", ...)` requieren un cuerpo explícito. `json=` y `data=` declaran su tipo. Para `content=`, fija un `Content-Type` concreto según la integración. Pasa `content=b""` si su formato define una consulta vacía.

## Límites y ciclo de vida de la aplicación

| Ajuste de la aplicación | Valor por defecto |
| --- | --- |
| `HTTP_CLIENT_CONNECT_TIMEOUT`, `HTTP_CLIENT_READ_TIMEOUT`, `HTTP_CLIENT_WRITE_TIMEOUT` | 5 segundos cada uno |
| `HTTP_CLIENT_POOL_TIMEOUT` | 2 segundos |
| `HTTP_CLIENT_DEADLINE` | 15 segundos para preparación, admisión, intercambio con el transporte y lectura completa de la respuesta |
| `HTTP_CLIENT_MAX_REQUEST_BYTES`, `HTTP_CLIENT_MAX_RESPONSE_BYTES` | 1 MiB y 4 MiB |
| `HTTP_CLIENT_MAX_CONNECTIONS`, `HTTP_CLIENT_MAX_KEEPALIVE_CONNECTIONS`, `HTTP_CLIENT_KEEPALIVE_EXPIRY` | 32 conexiones, 16 conexiones inactivas, 5 segundos |
| `HTTP_CLIENT_MAX_IN_FLIGHT`, `HTTP_CLIENT_MAX_PENDING` | 32 operaciones activas, 64 operaciones en espera |

Importa los errores públicos de `orionis.http.client.exceptions`. Los errores de configuración y destino se elevan antes de elegir un transporte. Si se agota el cupo de admisión, se eleva `HttpCapacityException`. `HttpTimeoutException.phase` identifica la fase vencida y `HttpTransportException.category` describe otros fallos del transporte. `HttpSizeLimitException.direction` identifica si se superó un límite de tamaño en la petición o en la respuesta. La cancelación del llamador se propaga como `asyncio.CancelledError` después de liberar los recursos.

Los ciclos de HTTP y CLI administran los recursos salientes compartidos. En un script independiente, ejecuta `await app.boot()` antes de usar `Http` y `await app.aclose()` en un bloque `finally` del mismo bucle de eventos. El último propietario espera las operaciones admitidas y cierra el pool. [Ciclo de vida de la aplicación](../../../foundation/docs/es/application-lifecycle.md).

## Probar sin acceso a la red

Carga el perfil con nombre durante el arranque de la aplicación. El fake sigue el contexto de ejecución y aplica la misma preparación y los mismos límites. Intercepta un constructor creado antes de entrar al contexto y eleva `HttpFakeException` si la operación no coincide con ninguna de sus respuestas de prueba.

```python
from orionis.support.facades import Http
from orionis.test import TestCase


class TestContact(TestCase):
    async def testContactName(self) -> None:
        crm = Http.client("crm")
        async with Http.fake(
            {
                ("GET", "https://crm.example.com/contacts/42"): Http.response(
                    {"data": {"name": "Ana"}}
                ),
            }
        ) as fake:
            result = await crm.get("/contacts/42")
            self.assertEqual(result.throw().json("data.name"), "Ana")
            fake.assertSentCount(1)
```

Consulta la [referencia de la API HTTP](api-reference.md), la [configuración del cliente](../../../../config/http_client.py), las [pruebas de integración con la aplicación y CLI](../../../../tests/http/client/test_entrypoints.py) y el [plan histórico de implementación](outbound-client/README.md).
