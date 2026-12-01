# Consultar una API externa

Declara en `config/http_client.py` los orígenes HTTPS que puede usar la aplicación. Por defecto la lista está vacía. Usa un perfil nombrado para asociar una integración a su origen. Las cabeceras de los perfiles se guardan en la caché de configuración. Proporciona los secretos al construir cada petición. Al desplegar, configura DNS y reglas de salida que permitan llegar a los destinos previstos.

```python
from dataclasses import dataclass, field

from orionis.foundation.config.http_client import HttpClientConfig


@dataclass(frozen=True, kw_only=True)
class BootstrapHttpClient(HttpClientConfig):
    allowed_origins: tuple[str, ...] = ("https://crm.example.com",)
    clients: dict[str, dict] = field(
        default_factory=lambda: {"crm": {"base_url": "https://crm.example.com"}},
    )
```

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
