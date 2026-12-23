# Call an external API

Use the `Http` facade from `orionis.support.facades` or inject `IHttpManager` into a controller or command. Both use the application's outbound client. It starts with an empty list of allowed origins and sends only to origins you explicitly configure.

## Configure an integration

In the application, define `BootstrapHttpClient` in `config/http_client.py`. A named profile binds a builder to a base URL and can give one operation tighter limits than another on the same service.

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

`Http.client("crm")` uses the application limits. `Http.client("crm_search")` uses a four-second deadline and a maximum response body of 256 KiB.

| Profile field | Value |
| --- | --- |
| `base_url` (required) | HTTP or HTTPS URL on an allowed origin, with an optional API path prefix and an explicit port if needed. |
| `headers` | Default header names and values, for example `{"Accept": "application/json"}`. They are stored in compiled configuration. |
| `connect_timeout`, `read_timeout`, `write_timeout`, `pool_timeout` | Positive, finite seconds for each I/O phase or the transport's connection-pool wait. |
| `deadline` | Positive, finite seconds for the operation, including admission and full response reading. |
| `max_request_bytes`, `max_response_bytes` | Positive integers bounding the encoded request body and buffered response body. |

Omitted times and sizes inherit the application limits. Each profile sets the ceiling for its builders. Profiles are validated at boot and may use `HttpClientProfile` or dictionaries with equivalent keys. Keep credentials at the call site and use `withToken()` or `withBasicAuth()` after binding the builder to a destination.

The default bootstrap reads `HTTP_CLIENT_ALLOWED_ORIGINS` and `HTTP_CLIENT_CLIENTS` from `.env`. Keep the default bootstrap to configure integrations entirely through environment variables.

```dotenv
HTTP_CLIENT_ALLOWED_ORIGINS="list:['https://crm.example.com']"
HTTP_CLIENT_CLIENTS="dict:{'crm': {'base_url': 'https://crm.example.com'}}"
```

Authorization covers the normalized scheme, host and port. With `http://127.0.0.1:8080/api` as an allowed base, `.get("/health")` on that profile requests `http://127.0.0.1:8080/api/health`. The origin list authorizes the whole origin, and the profile prefix provides a convenient base path. An IP and port shorthand such as `127.0.0.1:8080` selects HTTP. Use HTTPS to encrypt traffic, and configure DNS and outbound network rules for the intended destinations.

## Send a request and read the result

Builder methods are synchronous and return independent builders. Await terminal methods such as `get()`, `post()` and `send(method, url, ...)`. Pass paths starting with `/` to named profiles or a builder bound by `Http.baseUrl(...)`. An unbound request takes an absolute URL on an allowed origin.

```python
from orionis.http.client.contracts.manager import IHttpManager


async def get_contact(http: IHttpManager, token: str) -> object:
    crm = http.client("crm").withToken(token).acceptJson()
    result = await crm.connectTimeout(2).deadline(8).get("/contacts/42")
    return result.throw().json("data")
```

Use `crm.maxResponseBytes(131_072)` to bound the response as it is read. The new chain takes the smaller of its current byte limit and the positive integer supplied. Larger responses raise `HttpSizeLimitException` before the entire body is buffered.

Choose one body argument from `json=`, `data=` for URL-encoded forms, or `content=` for bytes. `params=` accepts a mapping or pairs of strings with repeated names. Each send makes one attempt, returns 3xx responses to the caller for inspection and uses an independent request with no shared cookie jar. Read repeated response fields such as `Set-Cookie` using `headerValues(name)`.

`ClientResponse` has a fully buffered `body()` and provides `text()` and `json()`. `json("data.name", default=None)` follows object keys, with the fallback used when a key is missing. `ok()` checks for 200, `successful()` checks for 2xx and `throw()` raises `HttpStatusException` for 4xx or 5xx. The response stream is released before the client returns the buffered response.

## Send a query with a body

Use `query()` when the integration supports **HTTP QUERY**, a safe, idempotent method. For example, `await crm.query("/contacts", json={"active": True}, params={"page": "2"})` sends a JSON query to `/contacts?page=2`. Read `header("Accept-Query")` on responses that advertise supported formats. [RFC 10008](https://www.rfc-editor.org/rfc/rfc10008.html#section-2)

Both `query()` and `send("QUERY", ...)` require an explicit body. `json=` and `data=` supply the media type. With `content=`, set a concrete `Content-Type` for the integration. Pass `content=b""` if its format defines an empty query.

## Limits and application lifetime

| Application setting | Default |
| --- | --- |
| `HTTP_CLIENT_CONNECT_TIMEOUT`, `HTTP_CLIENT_READ_TIMEOUT`, `HTTP_CLIENT_WRITE_TIMEOUT` | 5 seconds each |
| `HTTP_CLIENT_POOL_TIMEOUT` | 2 seconds |
| `HTTP_CLIENT_DEADLINE` | 15 seconds across preparation, admission, the transport exchange and reading the full response |
| `HTTP_CLIENT_MAX_REQUEST_BYTES`, `HTTP_CLIENT_MAX_RESPONSE_BYTES` | 1 MiB and 4 MiB |
| `HTTP_CLIENT_MAX_CONNECTIONS`, `HTTP_CLIENT_MAX_KEEPALIVE_CONNECTIONS`, `HTTP_CLIENT_KEEPALIVE_EXPIRY` | 32 connections, 16 idle connections, 5 seconds |
| `HTTP_CLIENT_MAX_IN_FLIGHT`, `HTTP_CLIENT_MAX_PENDING` | 32 active operations, 64 waiting operations |

Import public client errors from `orionis.http.client.exceptions`. Configuration and destination errors are raised before choosing a transport. An exhausted admission limit raises `HttpCapacityException`. `HttpTimeoutException.phase` identifies the expired phase, and other transport failures are reported with `HttpTransportException.category`. `HttpSizeLimitException.direction` identifies which side exceeded a size limit. Caller cancellation propagates as `asyncio.CancelledError` after cleanup.

HTTP and CLI lifetimes manage shared outbound resources. For a standalone script, call `await app.boot()` before using `Http` and run `await app.aclose()` in a `finally` block on the same event loop. The final owner drains the admitted operations and closes the pool. [Application lifecycle](../../../foundation/docs/en/application-lifecycle.md).

## Test without network access

Load the named profile during application startup. The fake follows the current execution context and runs through the same request preparation and limit checks. It intercepts a builder that was created before entering the context and raises `HttpFakeException` when an operation matches none of its fixtures.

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

See the [HTTP API reference](api-reference.md), [client configuration](../../../../config/http_client.py), [application and CLI integration tests](../../../../tests/http/client/test_entrypoints.py) and [historical implementation plan in Spanish](../es/outbound-client/README.md).
