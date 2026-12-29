# Document and try your API with Swagger UI

[HTTP](README.md) · [Español](../es/openapi.md)

## Open the documentation

In `bootstrap/app.py`, add `docs="/docs"` to the existing `withRouting()` call before `create()`. Keep your project's other routes and settings.

```python
app.withRouting(api="routes/api.py", health="/up", docs="/docs")
```

Start the application from its root using the usual CLI.

```shell
uv run orionis serve --host 127.0.0.1 --port 8000
```

- [GET /docs](http://127.0.0.1:8000/docs) serves **Swagger UI 5.36.0**, the interactive interface. Orionis includes the browser assets.
- [GET /openapi.json](http://127.0.0.1:8000/openapi.json) serves the OpenAPI contract loaded by the interface. The worker builds it on demand from the same compiled routes used for requests. No file generation is needed.

To move the interface, set a custom path such as `docs="/reference"`. The contract stays at `/openapi.json`. Omitting `docs` or setting it to `None` disables both routes. Reserve both GET paths for Orionis. If an application route conflicts with either one, the built-in pair is disabled. The health endpoint keeps its usual path.

## Configure the specification and API metadata

[`config/app.py`](../../../../config/app.py) defines the title and version displayed in Swagger UI. `info.title` uses `app.name` (`APP_NAME`, default `Orionis Application`) and `info.version` uses `app.version` (`APP_VERSION`, default `1.0.0`). Set each value once.

[`config/openapi.py`](../../../../config/openapi.py) reads `OPENAPI_SPEC_VERSION` to select the contract format. Choose [OpenAPI 3.1.0](https://spec.openapis.org/oas/v3.1.0.html) or the default [OpenAPI 3.2.1](https://spec.openapis.org/oas/v3.2.1.html). All other options in this section are optional and default to `None`.

Update existing keys in `.env` and add the ones you need. Use only public contact details.

```dotenv
APP_NAME="API de Gestión Documental"
APP_VERSION="1.0.0"
OPENAPI_SPEC_VERSION="3.1.0"
OPENAPI_SUMMARY="Servicios de gestión documental."
OPENAPI_DESCRIPTION="API REST para la administración y consulta\nde documentos electrónicos.\n"
OPENAPI_TERMS_OF_SERVICE="https://ejemplo.com/terminos"
OPENAPI_CONTACT_NAME="Equipo de Desarrollo"
OPENAPI_CONTACT_URL="https://ejemplo.com/soporte"
OPENAPI_CONTACT_EMAIL="soporte@ejemplo.com"
OPENAPI_LICENSE_NAME="MIT"
OPENAPI_LICENSE_IDENTIFIER="MIT"
```

Restart the application and check `openapi` and `info` at `/openapi.json`. When caching bootstrap settings, monitor `config` and `.env` for invalidation. Unset optional fields are omitted. `terms_of_service` becomes `termsOfService` in JSON. Use absolute HTTP(S) links without credentials and only publish a public mailbox in `contact.email`. A license requires `OPENAPI_LICENSE_NAME` and accepts an SPDX expression in `OPENAPI_LICENSE_IDENTIFIER` or a link in `OPENAPI_LICENSE_URL`. The two fields are mutually exclusive.

In 3.1.0 the contract preserves `QUERY` routes under the `x-query` extension. Swagger UI cannot execute these operations in that format. Choose 3.2.1 for the standard `query` method.

## Configure OpenAPI during bootstrap

If your application defines settings in code, call `withConfigOpenAPI()` before `create()`. Enable the routes separately in `withRouting()`. Add `docs` to your existing registration.

```python
from orionis.foundation.config.openapi import Info

app.withConfigOpenAPI(
    spec_version="3.1.0",
    info=Info(summary="Servicios de gestión documental."),
)
app.withRouting(api="routes/api.py", docs="/docs")
```

The method takes `info` as an `Info` instance or dictionary. Each call replaces the section’s pending options. Fields declared in `config/openapi.py` take precedence, including the entire `info` object. With the stock template, configure the environment variables or edit the file. The application always supplies the title and version.

A valid bootstrap cache restores its saved settings. Invalidate the cache after editing bootstrap code. The contract uses the authentication and cookie settings bound at HTTP startup. Restart the workers after changing those settings.

## Try an operation

Expand a method and review its parameters, media type and expected response. Select **Try it out**, fill in the values and press **Execute**. The request reaches the application and can modify data. Use a test environment with appropriate permissions.

With `app.env="development"` and `app.debug=True`, the interface includes internal API routes. Every other configuration selects only operations marked `visibility="public"`. An empty list can be correct. Protect both the page and the JSON endpoint with the application's access policy. Query strings cannot change the audience.

## Infer a request and a response

Put the declarations in an importable API route module registered at [startup](routing.md).

```python
from orionis.http import response
from orionis.http.openapi import ResponseSpec
from orionis.schemas import Schema
from orionis.support.facades import Route


class PreviewIn(Schema, rename="camel", forbid_unknown_fields=True):
    display_name: str
    note: str | None


class PreviewOut(Schema, rename="camel"):
    company_id: int
    display_name: str


async def preview(company_id: int, payload: PreviewIn) -> PreviewOut:
    result = PreviewOut(company_id=company_id, display_name=payload.display_name)
    return response.schema(
        result,
        status_code=201,
        headers={"Location": f"/companies/{company_id}/preview"},
    )


(
    Route.post("/companies/{company_id:int}/preview", preview)
    .name("companies.preview")
    .document(responses={201: ResponseSpec("Created", headers={"Location": str})})
)
```

The contract describes `POST /companies/{company_id}/preview`, its required integer parameter, a JSON object with `displayName` and `note`, a JSON 201 response with a `Location` header and the native API 422 error. The client must supply `note` and can send `null`. Fields use the encoded HTTP names. Model docstrings and default values are omitted. Explicit field descriptions and examples are published. Review the entire nested model before sharing it.

[`response.schema()`](responses.md) sets the actual status and headers. The generator reads the return annotation and `.document()` without executing the handler. Omit `content` from `ResponseSpec` to infer the JSON body from `PreviewOut`. For a direct `Schema`, the generator defaults to 200 when no success is declared. If the handler can return both 200 and 201, declare both.

When a request and its response share a model, the generator checks which fields are required in each direction. For example, a client can omit a field with a default. The serializer usually includes it in the response unless you use `omit_defaults=True` or assign `msgspec.UNSET` to a field that accepts it. If the requirements differ, the contract has two schemas and updates nested references as well.

Only schemas injected by the container imply request bodies. For multiple injected schemas, declare a single struct covering every reader’s encoded fields, types and requirements across all media. Test the request against both models. Incompatible models prevent publication of a public contract. A default scalar does not create a query parameter. `QUERY` is a separate HTTP method and can carry a body. Confirm GET and DELETE bodies explicitly with `body` and test client support.

A direct dictionary or plain `msgspec.Struct` becomes JSON 200. Only a direct `Schema` triggers output revalidation. Specify constructed `JSONResponse` statuses, web redirects and custom policy errors explicitly.

## Document manual reads

```python
from typing import TypedDict
from orionis.http import JSONResponse, Request, response
from orionis.http.openapi import MediaSpec, ParameterSpec, ResponseSpec
from orionis.support.facades import Route


class TagsResult(TypedDict):
    tags: list[str]


async def search(request: Request) -> JSONResponse:
    return response.json({"tags": list(request.queryParams.getAll("tag"))})


Route.get("/search", search).name("search.tags").document(
    summary="Search by tag",
    visibility="public",
    security=(),
    parameters=(ParameterSpec("query", "tag", list[str], required=False),),
    responses={
        200: ResponseSpec(
            "Matching tags",
            content={
                "application/json": MediaSpec(
                    TagsResult,
                    examples={"sample": {"tags": ["python", "api"]}},
                )
            },
        ),
    },
)
```

Try `/search?tag=python&tag=api`. The contract documents the repeated list with `style: form` and `explode: true`. The action still reads the query. Call `.document()` only once. It also accepts `description`, `tags`, `deprecated` and `operation_id`. Use importable module-level declarations for complex models.

| Intent | Declaration |
| --- | --- |
| Query, cookie, header or existing path parameter | `ParameterSpec("header", "X-Code", str, required=True)`. The route converter takes precedence. |
| Body read via `request.json()` | `BodySpec(content={"application/json": MediaSpec(list[PreviewIn])}, required=True)`. Import `BodySpec` from `orionis.http.openapi`. For forms declare the media type the action accepts. |
| Empty 204 | `ResponseSpec("Deleted", content={})`. Also use an empty map for 1xx, 205 and 304. |
| JSON null | `ResponseSpec("Empty", content={"application/json": MediaSpec(type(None))})`. |
| Redirect or stream | `ResponseSpec("Redirect", content={}, headers={"Location": str})` or `ResponseSpec("Events", content={"text/event-stream": MediaSpec()})`. |

A negotiated error may omit `content`. A public contract requires a success representation or an explicit empty map. Web routes and custom policies should describe actual validation variants. The generator never opens streams or verifies response branches by running the action. Test those responses over HTTP.

To show a file picker, declare the fields the action reads with `await request.form()`. Pass `body=attachment_body` to `.document()`. This example requires `attachment` and accepts optional repeated labels.

```python
from typing import NotRequired, TypedDict
from orionis.http.openapi import BodySpec, MediaSpec
from orionis.http.payload.uploaded_file import UploadedFile


class AttachmentForm(TypedDict):
    attachment: UploadedFile
    label: NotRequired[list[str]]


attachment_body = BodySpec(
    content={"multipart/form-data": MediaSpec(AttachmentForm)},
)
```

## Authentication and visibility

The internal inventory includes API actions unless `visibility="hidden"`. Web actions require `visibility="internal"` or `"public"`. The public contract contains only explicitly public actions and their reachable models. Views, built-in web auth, health and system resources, MCP, WebSocket and hubs are excluded. Fallbacks, implicit HEAD, automatic OPTIONS and CORS do not create artificial operations.

`.public()` controls the automatic layers on the server. Documentation visibility is independent. A guard can resolve guests. Use [authentication middleware](../../../auth/docs/en/README.md) to require identity. Declare `security=()` only for reviewed anonymous access. For a single requirement use `security=({"token": ()},)`. Supported names are `token`, enabled `jwt` and `session` with the effective cookie name. Separate mappings are alternatives. All keys in one mapping are required together. Use `token` and `jwt` as alternatives because both require the `Authorization` header. Roles, permissions and CSRF still require application checks. Descriptions never change those controls.

To try Bearer authentication, choose **Authorize** and enter a valid test token for your application. Swagger UI does not persist authorization across reloads. For sessions, sign in through the browser on the same origin. The browser manages cookies. A CSRF-protected operation still requires the value expected by your application. Keep credentials, keys and real data out of examples and descriptions.

The interface limits requests to the same origin and disables remote validation. Operations retain the application's middleware, permissions and policies. Browsers restrict some methods, headers, cookies and GET bodies. In those cases, check the contract with a suitable HTTP client.

## Verify the result

Using the preview example, send `{"displayName":"Ana","note":null}` to `/companies/7/preview`. Check for a 200 response and the company ID. Omit `note` to check the default API profile's 422 response. Use **Schemas** to inspect model references.

If the contract returns 503, check for duplicate operation IDs, equivalent paths, models that cannot be imported, conflicting metadata, sensitive examples or ambiguous security requirements. The JSON error omits private details. Restart workers after changing routes or metadata and refresh compiled caches if your deployment uses them.
