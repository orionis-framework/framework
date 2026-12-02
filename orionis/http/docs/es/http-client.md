# Consultar una API externa

Declara en `config/http_client.py` los orígenes HTTP o HTTPS a los que puede conectarse la aplicación. Por defecto la lista está vacía. Un perfil con nombre vincula una integración con un origen autorizado. Puedes definir dos perfiles con el mismo origen y asignarles límites distintos según la operación. Al desplegar, configura el DNS y las reglas de salida para esos destinos.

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

Usa `Http.client("crm")` para aplicar los límites de la aplicación o `Http.client("crm_search")` para una búsqueda que deba terminar en cuatro segundos y devolver como máximo 256 KiB. Pasa los campos del perfil por nombre.

| Campo del perfil | Valor |
| --- | --- |
| `base_url` (obligatorio) | Una URL HTTP o HTTPS de un origen autorizado, con un prefijo de ruta opcional para la API. Incluye el puerto si el servicio usa uno distinto del predeterminado. |
| `headers` | Un diccionario de nombres y valores, por ejemplo `{"Accept": "application/json"}`. Orionis guarda estas cabeceras en la configuración compilada. Pasa las credenciales en la petición con `withToken()` o `withBasicAuth()`. |
| `connect_timeout`, `read_timeout`, `write_timeout`, `pool_timeout` | Segundos positivos y finitos para conectar, leer, escribir o esperar una conexión del pool. |
| `deadline` | Segundos positivos y finitos para toda la operación, incluida la espera de una conexión. |
| `max_request_bytes`, `max_response_bytes` | Enteros positivos que limitan el tamaño en bytes del cuerpo de la petición codificada y del cuerpo de la respuesta en memoria. |

Omite un tiempo o tamaño para heredar el límite de la aplicación. Si un perfil supera el límite global, Orionis lo rechaza al cargar la configuración.

La plantilla original lee `HTTP_CLIENT_ALLOWED_ORIGINS` y `HTTP_CLIENT_CLIENTS` desde `.env`. Si quieres configurar la integración solo mediante variables de entorno, conserva esa plantilla y define ambas variables en `.env`.

```dotenv
HTTP_CLIENT_ALLOWED_ORIGINS="list:['https://crm.example.com']"
HTTP_CLIENT_CLIENTS="dict:{'crm': {'base_url': 'https://crm.example.com'}}"
```

Los diccionarios de Python existentes admiten las mismas claves y pueden convivir con perfiles tipados en `clients`. Orionis aplica las mismas validaciones de origen, cabeceras y límites a ambas formas.

Para un servicio en `http://127.0.0.1:8080/api`, puedes usar esa URL tanto en `allowed_origins` como en el `base_url` del perfil. La lista autoriza el origen completo (esquema, host y puerto). El perfil conserva el prefijo `/api`, por lo que `.get("/health")` solicita `http://127.0.0.1:8080/api/health`. Las formas abreviadas `127.0.0.1:8080` y `[::1]:8080` usan HTTP. Con HTTP, las cabeceras y el cuerpo de la petición viajan sin cifrar.

## Enviar una petición

Un controlador o comando puede recibir `IHttpManager` por inyección o usar la fachada `Http`. Los métodos que configuran la cadena son síncronos y devuelven una nueva petición. Los envíos requieren `await`.

```python
from orionis.http.client.contracts.manager import IHttpManager


async def getContact(http: IHttpManager, token: str) -> dict:
    crm = http.client("crm").withToken(token).acceptJson()
    result = await crm.connectTimeout(2).deadline(8).get("/contacts/42")
    return result.throw().json("data")
```

Para enviar un cuerpo usa uno de los argumentos `json=`, `data=` (formulario) o `content=` (bytes). `params=` acepta un mapa o pares de cadenas, incluso con claves repetidas. Adjunta Bearer o Basic después de seleccionar el origen. Las conexiones se reutilizan dentro del ciclo de la aplicación y cada operación realiza un intento. Los 3xx se entregan al llamador y las cookies recibidas están disponibles como cabeceras de la respuesta.

Las excepciones se importan desde `orionis.http.client.exceptions`. `throw()` eleva `HttpStatusException` para 4xx/5xx. Un fallo sin respuesta eleva `HttpTransportException`. Un `HttpTimeoutException` incluye la fase que venció. `asyncio.CancelledError` conserva su semántica. El plazo total incluye la espera y la lectura completa. Por defecto el límite de petición es 1 MiB, el de respuesta 4 MiB y el plazo 15 s.

## Consultas con cuerpo

Usa `query()` cuando la integración admita **HTTP QUERY**, un método seguro e idempotente. El cuerpo expresa la consulta y `params=` añade parámetros a la URL. Por ejemplo, `await crm.query("/contacts", json={"active": True}, params={"page": "2"})` envía un documento JSON a `/contacts?page=2`. En una respuesta de la integración, `header("Accept-Query")` permite consultar qué formatos anuncia el servidor. [RFC 10008](https://www.rfc-editor.org/rfc/rfc10008.html#section-2)

Orionis exige un cuerpo explícito. `json=` y `data=` declaran su tipo automáticamente. Con `content=`, indica el tipo que espera la integración en la cabecera `Content-Type`. Puedes pasar `content=b""` si ese formato admite una consulta vacía. `send("QUERY", ...)` recorre el mismo camino. El cliente envía el método literal mediante el transporte genérico de HTTPX 0.28 y realiza un intento.

## Probar una integración

Con el perfil anterior cargado antes de arrancar Reactor, el fake comprueba la petición usando el mismo ejecutor. Una ruta inesperada falla dentro del contexto. Las peticiones construidas antes de entrar también quedan interceptadas.

```python
from orionis.support.facades.http import Http
from orionis.test import TestCase


class TestContact(TestCase):
    async def testContactName(self) -> None:
        crm = Http.client("crm")
        async with Http.fake({
            ("GET", "https://crm.example.com/contacts/42"):
                Http.response({"data": {"name": "Ana"}}),
        }) as fake:
            result = await crm.get("/contacts/42")
            self.assertEqual(result.throw().json("data.name"), "Ana")
            fake.assertSentCount(1)
```

El runtime cierra las conexiones de HTTP y CLI. En scripts con `await app.boot()`, ejecuta `await app.aclose()` en un `finally` del mismo loop. La especificación incluye los límites, la política de destinos y la matriz de pruebas. [Diseño y criterios de aceptación](outbound-client/README.md).
