# Responses, cookies and downloads

Describe the status, media and headers of constructed responses with [ResponseSpec](openapi.md).

Import `response` from `orionis.http`. Return the result from a controller and let the ASGI or RSGI adapter handle delivery.

## Choosing a response

```python
import json
from orionis.http import response

result = response.json({"id": 7, "status": "created"}, status_code=201)
result.setHeader("X-Request-ID", "docs-example")
assert result.getStatusCode() == 201
assert json.loads(result.getBody()) == {"id": 7, "status": "created"}
assert result.getHeader("x-request-id") == ["docs-example"]
```

Use `html()` or `text()` for text or bytes. Escape untrusted data before inserting it into raw HTML, or pass it as a template variable with escaping enabled. `json()` serializes values and supports options such as `indent`, `ensure_ascii`, `separators` and `default`. `make()` creates a generic response with an optional media type. `noContent()` defaults to 204.

ASGI and RSGI use the final status at delivery, including changes made with
`withStatusCode()`. For 1xx, 204, 205 and 304 they send no body, ignore ranges
and close streams without reading them. Background work runs once after
successful delivery and cleanup.

An ordinary `HEAD` response can report the known length of its `GET` content.
For 1xx and 204 the adapters omit `Content-Length`. For 205 they send zero.
For 304 they preserve a single valid length when supplied. Only set it to the
length of the corresponding 200 representation.

## Returning a validated schema

Returning a `Schema` directly produces JSON with status 200. To change the status, supply headers or schedule a `BackgroundTask`, call `response.schema()` inside the HTTP handler. Keep the concrete return annotation.

```python
from orionis.http import response
from orionis.schemas import Schema


class PreviewInput(Schema):
    title: str


class PreviewResult(Schema):
    document_id: int
    heading: str


async def preview(document_id: int, payload: PreviewInput) -> PreviewResult:
    result = PreviewResult(document_id=document_id, heading=payload.title.strip())
    return response.schema(
        result,
        status_code=201,
        headers={"Location": f"/documents/{document_id}"},
    )
```

`response.schema()` is synchronous and requires an active HTTP request. It returns the same instance unchanged. The options apply only when the handler returns that instance directly. The kernel validates it before serializing the JSON. If validation fails, the server returns 500 without applying the custom headers or running the optional `background` task. Wrapping the result in `response.json()` bypasses automatic output validation.

Use a status from 200 through 599 except 204, 205 and 304. Use `response.noContent()` for an empty response. Declare the status and headers separately in [OpenAPI](openapi.md).

`response.schema()` copies the headers immediately. It rejects invalid values, duplicate names even when the casing differs, and explicit `Content-Length` or `Transfer-Encoding`. If you set `Content-Type`, use `application/json` with an optional UTF-8 charset.

## Rendering templates

`response.view()` returns an awaitable `PendingView`. Await it to get the rendered `HTMLResponse`. The factory and `View.make()` accept `status_code`, `headers` and `background` as keyword-only HTTP options. With an existing `errors/401.html` template, a handler can set the status and a cache policy as follows. [Views](../../../view/docs/en/README.md)

```python
from orionis.http import response


async def unauthorized(ip: str):
    return await response.view(
        "errors.401",
        status_code=401,
        headers={"Cache-Control": "no-store"},
        ip=ip,
    )
```

`withStatusCode()`, `withHeaders()` and `withBackground()` queue changes that apply in call order after the initial options, with validation when awaited. These methods validate immediately on a constructed response. `withBackground(None)` clears the attached task. Use `context={...}` to pass a template variable named `status_code`, `headers`, `background` or `context`. Other keyword variables override matching keys in that mapping. The rendered response includes `X-Orionis-Render: SSR` unless caller headers override it, regardless of letter case.

## Redirecting with form state

```python
from orionis.http import response

result = (
    response.redirect("/settings", status_code=303)
    .withFlash("notice", "Preferences saved")
    .withInput({"theme": "dark"})
)
assert result.getStatusCode() == 303
assert result.getHeader("location") == ["/settings"]
```

`withFlash()`, `withInput()` and `withErrors()` attach values for the web session middleware to persist. `withInput()` filters old input before flashing, and `withErrors()` accepts a mapping or a normalizable exception. Flash survives the redirect when the application uses the session middleware. Use a trusted destination or validate user-supplied URLs before passing them to `redirect()`. [Sessions](../../../session/docs/en/README.md)

## Setting headers and cookies

`setHeader()` replaces the values for a name, `addHeader()` appends a value and `withHeaders(mapping)` replaces multiple names without changing unrelated headers. Header matching is case-insensitive. `getHeader()` returns a list of values or `None`. Change values through the header methods. Invalid names and unsafe control characters are rejected, including when a returned list is modified and later emitted by the adapter. Explicit headers can override built-in metadata such as a redirect location or file content type.

```python
from orionis.http import response

result = response.text("saved").withCookie(
    "theme",
    "dark",
    secure=True,
    http_only=True,
    same_site="lax",
    max_age=3600,
)
result.deleteCookie("obsolete", path="/")
assert len(result.getHeader("set-cookie")) == 2
```

`withCookie()` returns the response and `setCookie()` returns `None`. A timezone-naive `datetime` passed as `expires` uses the application timezone, and the expiry is serialized in GMT. Use the same `path` and `domain` to delete a cookie. `secure`, `http_only`, `same_site` and `partitioned` control emitted attributes, and the client applies its acceptance rules.

## Serving files and reusing responses

`response.file(path, media_type=..., filename=...)` checks for a regular file and prepares it for delivery. `response.download(path, filename=...)` adds attachment disposition. Resolve paths from authorized identifiers. The file may disappear between response construction and delivery. Both adapters return 206 for a valid single byte range. An invalid, unsatisfiable or multiple range falls back to the full response, and the adapters do not evaluate conditional request headers automatically.

`ResponseTemplate` stores encoded content and base headers and creates independent responses with `make()`. Construct a fresh response or use a template for each request. Attached `BackgroundTask` work is awaited after successful response dispatch and stream cleanup. Use a durable job system for work that must survive a process restart. [Background tasks](../../../background/docs/en/README.md)

```python
from orionis.http import ResponseTemplate

template = ResponseTemplate(
    "ready",
    headers={"X-Service": "catalog"},
    media_type="text/plain",
)
first = template.make()
second = template.make()
first.setHeader("X-Request-ID", "one")
assert not second.hasHeader("X-Request-ID")
assert first.getBody() == second.getBody() == b"ready"
```

See the [HTTP API reference](api-reference.md), [responses](../../responses.py), [factory](../../factory.py), [range selection](../../adapters/response/ranges.py) and [streaming and SSE](streaming-and-sse.md). Tests cover [responses](../../../../tests/http/test_response.py), [transport](../../../../tests/http/adapters/test_response_transport.py) and [reuse](../../../../tests/http/test_response_performance.py).
