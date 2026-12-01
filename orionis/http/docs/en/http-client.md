# Call an external API

Declare the permitted HTTPS origins in `config/http_client.py`. The list is empty by default. Give each integration a named profile bound to its origin. Profile headers are stored in the compiled configuration. Supply credentials when building each request. Configure DNS and outbound network rules for those destinations when deploying.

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
