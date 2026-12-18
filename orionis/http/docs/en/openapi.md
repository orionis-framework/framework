# Document HTTP routes with OpenAPI

[HTTP](README.md) · [Español](../es/openapi.md)

## Enable the built-in HTTP reference

**Orionis registers no documentation route by default.** Omitting `docs` from `withRouting()` is equivalent to `docs=None`. The health path still defaults to `/up`. You can export a contract from the CLI while HTTP documentation is disabled.

To enable the viewer and JSON at `/docs`, add `docs="/docs"` to the existing `withRouting()` call before `create()`. Keep the other route files and settings for your application.

```python
app.withRouting(api="routes/api.py", health="/up", docs="/docs")
```

For a custom URL, use `docs="/reference"` instead. Choose a nonempty static path without parameters or a query string. Keep it separate from the health path, `/favicon.ico`, `/robots.txt` and `/sitemap.xml`. Your own GET route at the configured path takes precedence.

After enabling, moving or disabling the reference, clear or rebuild the bootstrap and route caches and restart every HTTP process. Repeat after editing route declarations. Each process caches its own reference.

Open the configured path in a browser. The read-only viewer uses the same styles and font as the default responses and requests your site's favicon at `/favicon.ico` (ICO, SVG or PNG). It needs no CDN, Swagger UI installation or exported files.

To read the OpenAPI 3.2.1 document, request JSON at the **same URL**. This example uses `docs="/docs"`.

```http
GET /docs HTTP/1.1
Host: localhost
Accept: application/json
```

Orionis uses the HTTP routes loaded in the serving process. It excludes the built-in reference itself and system routes. There is no separate `/openapi.json` endpoint. If the contract fails validation, the server returns a generic 503 for both formats. Use `openapi:export --report` with the corresponding audience in a trusted environment to inspect diagnostics. The report stays private.

| Application settings | What the viewer and JSON can show |
| --- | --- |
| `app.env` is `development` **and** `app.debug` is `True` | An internal inventory. API actions appear even without `.document()`. Web actions need explicit internal or public visibility. |
| All other combinations, including testing and development without debug | Only operations marked `.document(visibility="public")`, with strict validation. Without a public selection, the reference is empty. |

Operations marked `visibility="hidden"` never appear. HTTP clients cannot change the audience. Review each operation's access requirements, descriptions, examples and nested fields before opting in. Documentation visibility does not authorize API calls.

Keep the development server on a trusted network. Middleware and maintenance mode apply to the built-in reference. If the reference is private, restrict both HTML and JSON at the same path or disable it. Avoid shared caches for development responses.

## Export a private inventory

Run this command at the root of a trusted application using the same configuration and route files as the server.

```sh
uv run orionis openapi:export --report
```

The command writes `openapi.json` and, with `--report`, a separate private `report.json` in `app.path("storage_app_private") / "openapi" / "internal"`. It uses OpenAPI 3.2.1, the title from `app.name` or `API`, local version `0.0.0` and no default `servers`. The built-in viewer works independently of these files.

Bootstrap imports Python modules and may execute providers, callbacks and annotation code. Use a build environment without production credentials. The exporter inspects the compiled inventory and signatures without calling handlers, resolving request services or running business validation. Compare with `route:list` and HTTP startup when registration depends on the execution profile.

## Infer a request and a response

Put the declarations in an importable API route module registered at [startup](routing.md).

```python
from orionis.schemas import Schema
from orionis.support.facades import Route


class PreviewIn(Schema, rename="camel", forbid_unknown_fields=True):
    display_name: str
    note: str | None


class PreviewOut(Schema, rename="camel"):
    company_id: int
    display_name: str


async def preview(company_id: int, payload: PreviewIn) -> PreviewOut:
    return PreviewOut(company_id=company_id, display_name=payload.display_name)


Route.post("/companies/{company_id:int}/preview", preview).name("companies.preview")
```

The contract describes `POST /companies/{company_id}/preview`, its required integer parameter, a JSON object with `displayName` and `note`, a JSON 200 success and the native API 422 error. The client must supply `note` and can send `null`. Fields use the encoded HTTP names. Model docstrings and default values are omitted. Explicit field descriptions and examples are published. Review the entire nested model before sharing it.

When a request and its response share a model, the exporter checks which fields are required in each direction. For example, a client can omit a field with a default. The serializer usually includes it in the response unless you use `omit_defaults=True` or assign `msgspec.UNSET` to a field that accepts it. If the requirements differ, the contract has two schemas and updates nested references as well.

Only schemas injected by the container imply request bodies. For multiple injected schemas, declare a single struct covering every reader’s encoded fields, types and requirements across all media. Test the request against both models. Unproven combinations produce OAS003. A default scalar does not create a query parameter. `QUERY` is a separate HTTP method and can carry a body. Confirm GET and DELETE bodies explicitly with `body` and test client support. A return annotation guides inference. A direct dictionary or struct becomes JSON 200. Only a direct `Schema` triggers output revalidation. Specify constructed `JSONResponse` statuses, web redirects and custom policy errors explicitly.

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
            content={"application/json": MediaSpec(
                TagsResult, examples={"sample": {"tags": ["python", "api"]}},
            )},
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

A negotiated error may omit `content`. Strict mode requires a success representation or an explicit empty map. Web routes and custom policies should describe actual validation variants. The exporter never opens streams or verifies response branches by running the action. Test those responses over HTTP.

## Review access and approve the contract

The internal inventory includes API actions unless `visibility="hidden"`. Web actions require `visibility="internal"` or `"public"`. The public contract contains only explicitly public actions and their reachable models. Views, built-in web auth, health and system resources, MCP, WebSocket and hubs are excluded. Fallbacks, implicit HEAD, automatic OPTIONS and CORS do not create artificial operations.

`.public()` controls the automatic layers on the server. Documentation visibility is independent. A guard can resolve guests. Use [authentication middleware](../../../auth/docs/en/README.md) to require identity. Declare `security=()` only for reviewed anonymous access. For a single requirement use `security=({"token": ()},)`. Supported names are `token`, enabled `jwt` and `session` with the effective cookie name. Separate mappings are alternatives. All keys in one mapping are required together. Roles, permissions and CSRF still require application checks. Descriptions never change those controls.

```sh
uv run orionis openapi:export --audience public --title Catalog --api-version 1.0.0 --output contracts/openapi.json
uv run orionis openapi:export --audience public --title Catalog --api-version 1.0.0 --output contracts/openapi.json --check
```

Public CLI exports require an explicit API version and enable `--strict`. Private builds accept `--strict` too. Use `--server /v1` or an HTTP(S) URL without credentials or query to specify only the external deployment prefix. `--output` accepts an application-relative or absolute path. Keep separate destinations for each audience and write outside generated site directories. `--check` compares bytes without replacing the reference or site. Review semantic changes separately before approving the file.

| Code | Review |
| --- | --- |
| OAS001, OAS002 | Conflicting paths or IDs, converters, arguments and duplicate parameters. |
| OAS003, OAS004 | Missing input sources or unknown success status, media or model. |
| OAS005, OAS006 | Unresolvable types, model name collisions or ambiguous security. |
| OAS007, OAS008 | Sensitive data, invalid references or examples, empty selection or stale reference. |

Exit status is 0 on success, 1 for contract errors or differences, 2 for invalid arguments and 3 for handled loading or writing failures. Empty inventories raise a warning and fail strict mode. Keep reports and caches private. Automated credential detection still needs human review.

## Serve a separate static Swagger UI site and roll back

Add `--ui-assets node_modules/swagger-ui-dist` with a local copy of `swagger-ui-dist@5.36.0`. The command checks the hashes and builds `openapi-site/` next to `openapi.json`. This flag cannot be combined with `--check`. Serve the complete directory over HTTP from static hosting with equivalent access controls on HTML, JSON and assets. The command does not deploy it or enable API submissions. For application-hosted files protect each GET, allow only fixed filenames, use `hidden` visibility and avoid `/_orionis/assets/`.

Upgrade all Orionis processes before introducing `.document()`. Rebuild startup, command and route caches in a version-specific directory. Compare clean and warm exports. To roll back, restore the approved site, revert declarations alongside the framework, rebuild compatible caches and restart workers.
