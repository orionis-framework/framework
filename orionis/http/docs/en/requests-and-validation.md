# Reading requests and validating input

The [OpenAPI contract](openapi.md) infers injected schemas. Declare manually read parameters with `ParameterSpec`.

Use `Request` as a type annotation to receive the current request in a route handler. Properties such as `method`, `path`, `scheme`, `url`, `baseUrl`, `headers`, `queryParams`, `cookies`, `ip`, `port` and `state` are synchronous. Use `routeParam(name)` to read a matched path parameter. Header names are case-insensitive, and `headers.getAll(name)` and `queryParams.getAll(name)` retain repeated values in order. An authorization header or a value in `bearerToken` still needs to be verified by the application's guard. [Authentication](../../../auth/docs/en/README.md)

## Choosing a body reader

| Reader | Input and result |
|---|---|
| `await request.body()`, `await request.raw()` | Complete body as bytes. |
| `await request.text()` | Complete body decoded as UTF-8, regardless of the declared media type. |
| `await request.json()` | Accepts `application/json` and `+json` subtypes. Preserves any valid JSON value, including arrays, scalars and `null`. An empty or malformed JSON body raises `ValueError`. |
| `await request.xml()`, `await request.msgpack()` | Explicit decoders that ignore the declared media type. The XML decoder rejects entity declarations. |
| `await request.formUrlEncoded()` | Accepts `application/x-www-form-urlencoded` and retains the last value for each field name, including empty values. |
| `await request.form()` | Accepts `multipart/form-data` with a boundary and returns a `FormData` containing text and uploads. |
| `await request.payload()` | Selects a registry parser by normalized MIME type, streams multipart into `FormData` or falls back to bytes when there is no parser. |
| `await request.data()` | Returns a dictionary from the exact MIME types `application/json`, `application/msgpack`, `application/x-www-form-urlencoded` or `multipart/form-data`. JSON and MessagePack require a top-level mapping. In forms, a single occurrence is a scalar and repeated names become lists. |
| `async for chunk in request.stream()` | Yields body chunks as they arrive. |

Readers that require a particular MIME type raise `UnsupportedMediaTypeException` for incompatible input. `data()` raises `TypeError` if JSON or MessagePack decoding succeeds with a value that is not a mapping. Choose `json()` for a vendor JSON subtype or a top-level array. See [forms and uploads](forms-and-uploads.md) for file ownership and multipart limits.

## Validating input in a handler

```python
from orionis.http import Request, response
from orionis.schemas import Schema
from orionis.schemas.validator import Schema as Validator


class Preferences(Schema):
    theme: str
    compact: bool = False


async def save_preferences(request: Request):
    preferences = await Validator.validate(await request.data(), Preferences)
    return response.json({"theme": preferences.theme, "compact": preferences.compact})
```

The container can also inject a parameter annotated with the schema class. It reads `request.data()` and validates it before calling the handler. Use either injection or explicit validation in the example above. Instantiating `Preferences(...)` directly trusts the values passed to it. See [schemas](../../../schemas/docs/en/README.md).

`wantsJson()`, `wantsHtml()`, `wantsXml()` and `accepts(mime)` inspect `Accept`. These are simple header checks without quality-value ranking. `isAjax()` checks for `X-Requested-With: XMLHttpRequest`. Choose a representation with these helpers and check permission separately.

By default, the kernel returns 422 JSON for schema validation errors on API routes and on web requests asking for JSON or marked as AJAX. For other web requests it redirects with validation errors and filtered old input when a session is available. The destination comes from session history, an allowed local or same-origin referrer, or the current request URL. Decoder and body-read errors follow their own handling, so a failed parse can produce a different status. Keep complete request bodies out of logs when they can contain credentials. See [HTTP validation](../../validation.py) and [sessions](../../../session/docs/en/README.md).

## Reading input once and setting limits

Use one body consumer at a time. After a successful full buffered read, subsequent readers can use the cached bytes. Iterating over the stream consumes it without creating that cache, and a later or concurrent reader of an unbuffered body can raise `RuntimeError`.

| Setting in `config/http.py` | Initial value | Scope |
|---|---:|---|
| `HTTP_MAX_BODY_SIZE` | 16 MiB | Total received request body, including multipart framing. |
| `HTTP_MAX_BUFFER_SIZE` | 2 MiB | Full-body materialization by `body()` and parsers that read all bytes. |
| `HTTP_MAX_CONCURRENT_REQUESTS` | 128 | Active HTTP requests per application kernel, through delivery and cleanup. |

A body can fit the total budget and exceed the buffer budget. For large bodies, stream the chunks or set both budgets deliberately. The kernel returns 400 for invalid Content-Length framing before calling the handler and enforces the total as chunks arrive. Exceeding a size budget normally returns 413. See [the limit configuration](../../../../config/http.py).

## Extending media types

```python
from orionis.http.payload.media_types import DEFAULT_MEDIA_TYPES

registry = DEFAULT_MEDIA_TYPES.extend(
    {"application/vnd.example.label": lambda raw: raw.decode("utf-8")}
)
parser = registry.get("application/vnd.example.label")
assert parser is not None and parser(b"ready") == "ready"
assert DEFAULT_MEDIA_TYPES.get("application/vnd.example.label") is None
```

Pass `registry=` to a `Request` constructed by your integration. `extend()` creates an independent registry and `register()` modifies its receiver. The kernel uses the default registry, and `data()` has its own fixed dispatch.

See the [HTTP API reference](api-reference.md), [Request](../../request.py) and [BodyStream](../../payload/body.py). Tests cover [request readers](../../../../tests/http/test_request.py), [request limits](../../../../tests/http/test_request_limits.py) and [validation](../../../../tests/http/test_validation.py).
