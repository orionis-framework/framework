# Call an external API

Declare the HTTP or HTTPS origins your application may contact in `config/http_client.py`. The list is empty by default. A named profile binds an integration to one allowed origin. You can give two profiles the same origin and set different limits for each operation. At deployment, configure DNS and outbound network rules for those destinations.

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

Select `Http.client("crm")` to use the application limits or `Http.client("crm_search")` for a search that must finish within four seconds and return at most 256 KiB. Set profile fields by keyword.

| Profile field | What to supply |
| --- | --- |
| `base_url` (required) | An HTTP or HTTPS URL on an allowed origin, with an optional API path prefix. Include the port when the service uses a non-default port. |
| `headers` | A dictionary of header names and values, such as `{"Accept": "application/json"}`. Orionis stores these headers in the compiled configuration. Supply credentials on the request using `withToken()` or `withBasicAuth()`. |
| `connect_timeout`, `read_timeout`, `write_timeout`, `pool_timeout` | Positive, finite seconds for connecting, reading, writing or waiting for a pooled connection. |
| `deadline` | Positive, finite seconds for the entire operation, including the wait for a connection. |
| `max_request_bytes`, `max_response_bytes` | Positive integers limiting the encoded request body and the buffered response body. |

Omit a timeout or size to inherit the application limit. Orionis rejects a profile that exceeds a global limit when it loads the configuration.

The default bootstrap reads `HTTP_CLIENT_ALLOWED_ORIGINS` and `HTTP_CLIENT_CLIENTS` from `.env`. To configure the integration entirely through the environment, keep the default bootstrap and set both variables in `.env`.

```dotenv
HTTP_CLIENT_ALLOWED_ORIGINS="list:['https://crm.example.com']"
HTTP_CLIENT_CLIENTS="dict:{'crm': {'base_url': 'https://crm.example.com'}}"
```

Existing Python dictionaries use the same keys and can share the `clients` mapping with typed profiles. Both forms go through the same origin, header and limit checks.

For a service at `http://127.0.0.1:8080/api`, you can use that URL in both `allowed_origins` and a profile's `base_url`. The list authorizes the entire origin (scheme, host and port). The profile keeps the `/api` prefix, so `.get("/health")` requests `http://127.0.0.1:8080/api/health`. The shorthand `127.0.0.1:8080` or `[::1]:8080` selects HTTP. HTTP sends headers and request bodies in cleartext.

## Send a request

A controller or command can receive `IHttpManager` through dependency injection or use the `Http` facade. Fluent methods synchronously return independent request builders. Await every send.

```python
from orionis.http.client.contracts.manager import IHttpManager


async def getContact(http: IHttpManager, token: str) -> dict:
    crm = http.client("crm").withToken(token).acceptJson()
    result = await crm.connectTimeout(2).deadline(8).get("/contacts/42")
    return result.throw().json("data")
```

Choose one body argument from `json=`, `data=` for URL-encoded forms, or `content=` for bytes. `params=` accepts a mapping or a sequence of string pairs with repeated keys. Set Bearer or Basic credentials after selecting the origin. Connections are reused within the application lifetime. Each operation makes one attempt. Inspect 3xx responses directly and read received cookies as response headers.

Import the exceptions from `orionis.http.client.exceptions`. `throw()` raises `HttpStatusException` for 4xx/5xx. A failure without a response raises `HttpTransportException`. A `HttpTimeoutException` identifies the phase that expired. Caller cancellation propagates as `asyncio.CancelledError`. The overall deadline includes waiting and reading the full response. Defaults are 1 MiB per request body, 4 MiB per response body and 15 seconds per operation.

## Queries with a request body

Use `query()` with integrations that support **HTTP QUERY**, a safe, idempotent method. The body describes the query and `params=` adds URI parameters. For example, `await crm.query("/contacts", json={"active": True}, params={"page": "2"})` sends a JSON document to `/contacts?page=2`. Read `header("Accept-Query")` on a response to inspect the formats advertised by the server. [RFC 10008](https://www.rfc-editor.org/rfc/rfc10008.html#section-2)

Orionis requires an explicit body. `json=` and `data=` set the media type automatically. With `content=`, supply the integration's media type in the `Content-Type` header. Use `content=b""` when that format defines an empty query. `send("QUERY", ...)` follows the same path. The client sends the literal method using HTTPX 0.28's generic transport and makes one attempt.

## Test an integration

Load the profile above before Reactor startup. The fake runs through the same executor and rejects unexpected requests. Builders created before entering the context are intercepted when sent.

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

HTTP and CLI runtimes close their connections. In scripts started with `await app.boot()`, call `await app.aclose()` in a `finally` on the same loop. The specification covers limits, destination policy and acceptance tests. [Implementation and acceptance criteria (Spanish)](../es/outbound-client/README.md).
