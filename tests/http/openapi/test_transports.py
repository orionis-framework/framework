# ruff: noqa: PT009, SLF001, TC001
# Retain runtime schema annotations and the HTTP suite's isolated fixtures.
"""Compare exported contracts with bytes delivered through both HTTP adapters."""

import asyncio
import json
from http import HTTPStatus
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from typing import TYPE_CHECKING, ClassVar, TypedDict
from orionis.container.container import Container
from orionis.container.context.scope import ScopedContext
from orionis.http import (
    EventStreamResponse,
    FileResponse,
    JSONResponse,
    Request,
    Response,
    StreamingResponse,
    response,
)
from orionis.http.adapters.response.asgi import ASGIResponseAdapter
from orionis.http.adapters.response.rsgi import RSGIResponseAdapter
from orionis.http.base import BaseController
from orionis.http.kernel import KernelHTTP
from orionis.http.openapi import MediaSpec, ParameterSpec, ResponseSpec
from orionis.http.openapi.builder import build_document
from orionis.http.routes.loader import RouteLoader
from orionis.http.routes.route_cache import RouteCache
from orionis.http.routes.router import Router
from orionis.schemas import Schema
from orionis.schemas.constraints import MinLength
from orionis.schemas.fields import Field
from orionis.schemas.json_schema import validate_example
from orionis.schemas.metadata import Description, Examples
from orionis.test import TestCase
from tests.auth.test_http import _HttpApp, _HttpCatch, _RsgiProtocol
from tests.http import test_kernel as fixtures
from tests.http.payload.test_body_limits import _BodyReceive
from tests.http.routes.test_nested_routing import compile_router, make_router
from tests.http.test_sse_kernel import _SSEPeer

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

_PATH = "/v1/companies/7/preview"
_TEMPLATE = "/v1/companies/{company_id}/preview"
_VALID = b'{"displayName":"Ana","note":null}'
_JSON = "application/json"
_BINARY = "application/octet-stream"


class PreviewIn(Schema, rename="camel", forbid_unknown_fields=True):
    """Keep this internal request docstring out of public components."""

    display_name: Field[
        str,
        MinLength(3),
        Description("Nombre visible"),
        Examples(["Ana"]),
    ]
    note: str | None
    active: bool = True


class PreviewOut(Schema, rename="camel"):
    """Keep this internal response docstring out of public components."""

    company_id: int
    display_name: str


class PreviewController(BaseController):
    """Count actual controller calls independently of documentation generation."""

    calls: ClassVar[list[int]] = []

    async def preview(self, company_id: int, payload: PreviewIn) -> PreviewOut:
        """Combine the actual URL converter and injected request fields.

        Parameters
        ----------
        company_id : int
            Converted identifier.
        payload : PreviewIn
            Validated request object.

        Returns
        -------
        PreviewOut
            Object whose encoded properties use camel case.
        """
        self.calls.append(company_id)
        return PreviewOut(company_id=company_id, display_name=payload.display_name)

    async def create(self, company_id: int, payload: PreviewIn) -> PreviewOut:
        """
        Return a typed preview with its creation status and resource location.

        Parameters
        ----------
        company_id : int
            Identifier converted from the request path.
        payload : PreviewIn
            Validated input injected by the container.

        Returns
        -------
        PreviewOut
            Preview to validate and encode with the configured HTTP metadata.
        """
        preview = await self.preview(company_id, payload)
        return response.schema(
            preview,
            status_code=201,
            headers={"Location": f"/v1/companies/{company_id}"},
        )


def preview_table(*, documented: bool) -> dict:
    """Register the same grouped action with and without route metadata.

    Parameters
    ----------
    documented : bool
        Enable operation summaries and explicit publication.

    Returns
    -------
    dict
        Kernel-ready buckets from the production router and compiler.
    """
    router = make_router()
    router._setKind("api")
    members = []
    for register in (router.post, router.query):
        route = register("/preview", [PreviewController, "preview"])
        route.name("companies.preview")
        if documented:
            route.document(
                summary="Previsualizar un usuario",
                tags=("Usuarios",),
                visibility="public",
                security=(),
            )
        members.append(route)
    router.group(prefix="/v1/companies/{company_id:int}", routes=members)
    return compile_router(router)


class TagsResult(TypedDict):
    """Declare the JSON emitted manually by the search action."""

    tags: list[str]


async def _search(request: Request) -> JSONResponse:
    """Read each repeated search parameter inside the operation.

    Parameters
    ----------
    request : Request
        Injected incoming request.

    Returns
    -------
    JSONResponse
        An explicit created response with a Location header.
    """
    return response.json(
        {"tags": list(request.queryParams.getAll("tag"))},
        status_code=201,
        headers={"Location": "/tags"},
    )


def _null() -> JSONResponse:
    """Send an explicit JSON null representation.

    Returns
    -------
    JSONResponse
        Four JSON bytes.
    """
    return response.json(None)


def _empty() -> Response:
    """Send a response without any representation.

    Returns
    -------
    Response
        Empty 204 response.
    """
    return response.noContent()


def _invalid() -> PreviewOut:
    """Deliberately violate an output constraint after action invocation.

    Returns
    -------
    PreviewOut
        A malformed output for the kernel's native validation path.
    """
    return PreviewOut(company_id="invalid", display_name="Ana")


class _Transfer:
    """Track construction and iteration separately from transport sends."""

    __slots__ = ("path", "phases")

    def __init__(self, path: Path) -> None:
        """Keep the file and producer observations local to this test.

        Parameters
        ----------
        path : Path
            Test-owned download path.

        Returns
        -------
        None
            Start with no controller or stream activity.
        """
        self.path = path
        self.phases: list[str] = []

    async def observe(self, phase: str) -> None:
        """Record a producer or transport notification.

        Parameters
        ----------
        phase : str
            Lifecycle boundary.

        Returns
        -------
        None
            Yield to the transport's disconnect watcher.
        """
        self.phases.append(phase)
        await asyncio.sleep(0)

    async def chunks(self) -> AsyncIterator[bytes]:
        """Produce distinct chunks only during an actual request.

        Yields
        ------
        bytes
            Two binary body fragments.
        """
        for part in (b"first", b"second"):
            await self.observe("produce")
            yield part

    async def events(self) -> AsyncIterator[str]:
        """Produce equivalent text through Orionis's SSE framing.

        Yields
        ------
        str
            Payload of each event.
        """
        async for part in self.chunks():
            yield part.decode()


def _download(transfer: _Transfer) -> FileResponse:
    """Send the test file using the adapter's range support.

    Parameters
    ----------
    transfer : _Transfer
        Isolated download source.

    Returns
    -------
    FileResponse
        The file used for HEAD and partial GET requests.
    """
    transfer.phases.append("file")
    return response.file(transfer.path, media_type=_BINARY)


def _chunks(transfer: _Transfer) -> StreamingResponse:
    """Construct a lazy binary response.

    Parameters
    ----------
    transfer : _Transfer
        Test-owned source.

    Returns
    -------
    StreamingResponse
        Two unframed byte chunks.
    """
    transfer.phases.append("stream")
    return response.stream(transfer.chunks(), media_type=_BINARY)


def _events(transfer: _Transfer) -> EventStreamResponse:
    """Construct a lazy event stream.

    Parameters
    ----------
    transfer : _Transfer
        Test-owned source.

    Returns
    -------
    EventStreamResponse
        Two text events.
    """
    transfer.phases.append("stream")
    return response.eventStream(transfer.events())


class _App(_HttpApp):
    """Supply real controller injection in addition to ordinary handler injection."""

    __slots__ = ()

    async def call(self, instance: object, method: str, **kwargs: object) -> object:
        """Delegate controller calls to the scoped container.

        Parameters
        ----------
        instance : object
            Resolved controller.
        method : str
            Controller method name.
        **kwargs : object
            Converted route parameters.

        Returns
        -------
        object
            Result of the actual controller action.
        """
        return await self.container.call(instance, method, **kwargs)


class _Protocol(_RsgiProtocol):
    """Supply inbound bytes and record both normal and bodyless RSGI messages."""

    __slots__ = ("incoming",)

    async def __aiter__(self) -> AsyncIterator[bytes]:
        """Deliver the incoming request body through the transport protocol.

        Yields
        ------
        bytes
            A single body chunk if the request carries data.
        """
        if self.incoming:
            yield self.incoming

    def responseEmpty(self, status: int, headers: list[tuple[str, str]]) -> None:
        """Capture headers and preserve the absence of outbound bytes.

        Parameters
        ----------
        status : int
            Emitted status.
        headers : list[tuple[str, str]]
            Emitted headers.

        Returns
        -------
        None
            Store a status and headers without a representation.
        """
        self.responseBytes(status, headers, b"")

    response_empty = responseEmpty

    def responseFileRange(
        self,
        status: int,
        headers: list[tuple[str, str]],
        path: str,
        start: int,
        end: int,
    ) -> None:
        """Read only the requested interval handed to Granian.

        Parameters
        ----------
        status : int
            HTTP status from the adapter.
        headers : list
            Headers for the selected range.
        path : str
            Test file opened by the protocol.
        start : int
            Inclusive offset.
        end : int
            Exclusive offset.

        Returns
        -------
        None
            Record the delivered bytes.
        """
        with Path(path).open("rb") as source:
            source.seek(start)
            self.responseBytes(status, headers, source.read(end - start))

    response_file_range = responseFileRange


async def _exchange(  # noqa: PLR0913
    kernel: KernelHTTP,
    interface: str,
    method: str,
    target: str,
    payload: bytes = b"",
    *,
    media: str = _JSON,
    extra_headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], bytes]:
    """Send the request and read the emitted bytes from the selected adapter.

    Parameters
    ----------
    kernel : KernelHTTP
        Kernel with real response adapters and a scoped container.
    interface : str
        ASGI or RSGI.
    method : str
        Request verb.
    target : str
        URL path and optional query string.
    payload : bytes
        Raw input data.
    media : str
        Incoming media type.
    extra_headers : dict or None
        Additional request headers, including range and CORS negotiation.

    Returns
    -------
    tuple
        Status, header map and body bytes.
    """
    path, _, query = target.partition("?")
    headers = {
        "host": "orionis.test",
        "accept": _JSON,
        "content-type": media,
        "content-length": str(len(payload)),
        **(extra_headers or {}),
    }
    if interface == "rsgi":
        scope = fixtures._StubRsgiScope(path, method)
        scope.headers = fixtures._StubRsgiHeaders({k: [v] for k, v in headers.items()})
        scope.query_string = query
        protocol = _Protocol()
        protocol.incoming = payload
        await kernel.handleRSGI(scope, protocol)
        return protocol.status, dict(protocol.headers), protocol.body

    messages = []

    async def send(message: dict) -> None:
        """Collect raw ASGI frames.

        Parameters
        ----------
        message : dict
            Frame emitted by the adapter.

        Returns
        -------
        None
            Preserve frame order for body assembly.
        """
        messages.append(message)

    scope = fixtures.make_asgi_scope(
        path,
        method,
        [(k.encode(), v.encode()) for k, v in headers.items()],
    )
    scope["query_string"] = query.encode()
    await kernel.handleASGI(scope, _BodyReceive([payload]), send)
    start = messages[0]
    return (
        start["status"],
        {k.decode(): v.decode() for k, v in start["headers"]},
        b"".join(part.get("body", b"") for part in messages[1:]),
    )


class TestDocumentationTransports(TestCase):
    """Verify the published projection against real input and output behavior."""

    def setUp(self) -> None:
        """Isolate the current application scope and controller counters.

        Returns
        -------
        None
            Restore each fixture at test completion.
        """
        self.addCleanup(ScopedContext.reset, ScopedContext.setCurrentScope(None))
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        PreviewController.calls.clear()
        self.addCleanup(PreviewController.calls.clear)

    async def _boot(self, table: dict, transfer: _Transfer | None = None) -> KernelHTTP:
        """Use real container injection, error classification and HTTP adapters.

        Parameters
        ----------
        table : dict
            Route buckets already inspected by the offline builder.
        transfer : _Transfer or None
            Optional request service for download and streaming tests.

        Returns
        -------
        KernelHTTP
            A kernel with no live server, database or network connection.
        """
        app = _App(self.directory)
        self.addCleanup(Container._instances.pop, type(app.container), None)
        if transfer is not None:
            app.instance(_Transfer, transfer)
        errors = fixtures._StubDefaultResponses()
        app._tree["app"] = {
            "name": "Inventory",
            "locale": "en",
            "debug": False,
            "env": "production",
        }
        app.builds = {
            RouteLoader: fixtures._StubRouteLoader(table, None),
            fixtures.DefaultResponses: fixtures.DefaultResponses(app, None, None),
            fixtures.StartSessionMiddleware: fixtures._SessionMiddlewareDouble(),
            fixtures.ResolveSessionIdentityMiddleware: (
                fixtures._IdentityMiddlewareDouble()
            ),
            fixtures.ResolveTokenIdentityMiddleware: (
                fixtures._IdentityMiddlewareDouble()
            ),
            fixtures.HTTPRequestPrinter: fixtures._StubRequestPrinter(),
            ASGIResponseAdapter: ASGIResponseAdapter(),
            RSGIResponseAdapter: RSGIResponseAdapter(),
        }
        app._tree["http"] = fixtures.make_http_config(
            body_limits={"max_body_size": 128, "max_buffer_size": 128},
        )
        kernel = KernelHTTP(app, _HttpCatch(errors, app))
        await kernel.boot()
        return kernel

    async def testLiveReferenceUsesTheActiveTable(self) -> None:
        """Serve the same guarded reference and JSON on both HTTP transports.

        Returns
        -------
        None
            Verify the reference and contract for both ASGI and RSGI.
        """
        router = Router(SimpleNamespace(routeHealthCheck="/up", routeDocs="/docs"))
        router._setKind("api")
        router.get("/private", _null)
        router.post(
            "/preview/{company_id:int}",
            [PreviewController, "preview"],
        ).document(
            security=(),
            visibility="public",
            summary="Preview",
        )
        kernel = await self._boot(compile_router(router))
        for transport in ("asgi", "rsgi"):
            for path, mime in (("/docs", "text/html"), ("/openapi.json", _JSON)):
                status, headers, data = await _exchange(
                    kernel,
                    transport,
                    "GET",
                    path + "?audience=internal",
                    extra_headers={
                        "accept": _JSON if mime == "text/html" else "text/html",
                    },
                )
                self.assertEqual(status, 200, data)
                self.assertTrue(headers["content-type"].startswith(mime))
                self.assertIn("no-store", headers["cache-control"])
                self.assertNotIn(b"/private", data)
                if mime == _JSON:
                    self.assertEqual(
                        list(json.loads(data)["paths"]),
                        ["/preview/{company_id}"],
                    )
                else:
                    self.assertIn(b"swagger-ui-bundle.js", data)
                    self.assertIn(b"/openapi.json", data)
                    self.assertNotIn(b"/preview/{company_id}", data)
                    policy = headers["content-security-policy"]
                    self.assertIn("script-src 'self'", policy)
                    self.assertIn("connect-src 'self'", policy)
                    self.assertNotIn("unsafe-inline", policy)
                status, _, body = await _exchange(kernel, transport, "HEAD", path)
                self.assertEqual((status, body), (200, b""))
        self.assertEqual(PreviewController.calls, [])

    async def testPreviewMatchesBothTransportsAndCacheStates(self) -> None:
        """Validate the preview example against both kernels before and after export.

        Returns
        -------
        None
            Compare emitted statuses, headers and bodies for every request.
        """
        baseline = {}
        for documented in (False, True):
            cold = preview_table(documented=documented)
            cache = RouteCache()
            warm, _ = cache.fromCache(json.loads(json.dumps(cache.toCache(cold, None))))
            audience = "public" if documented else "internal"
            options = {"app": None, "audience": audience, "api_version": "1.0.0"}
            before = list(PreviewController.calls)
            exported = build_document(cold, **options)
            self.assertFalse(exported.has_errors, exported.report)
            reloaded = build_document(warm, **options)
            self.assertFalse(reloaded.has_errors, reloaded.report)
            self.assertEqual(exported.document, reloaded.document)
            self.assertEqual(PreviewController.calls, before)
            document = exported.document
            definitions = document["components"]["schemas"]
            self.assertNotIn("internal request docstring", json.dumps(document))
            self.assertNotIn("internal response docstring", json.dumps(document))
            self.assertEqual(set(document["paths"]), {_TEMPLATE})
            operations = document["paths"][_TEMPLATE]
            self.assertEqual(set(operations), {"post", "query"})
            kernel = await self._boot(warm if documented else cold)
            for method in ("POST", "QUERY"):
                op = operations[method.lower()]
                self.assertEqual(
                    op["operationId"],
                    f"{method.lower()}_companies_preview",
                )
                self.assertEqual(set(op["responses"]), {"200", "422"})
                request_schema = op["requestBody"]["content"][_JSON]["schema"]
                validate_example(json.loads(_VALID), request_schema, definitions)
                for interface in ("asgi", "rsgi"):
                    for path, data, expected in (
                        (_PATH, _VALID, 200),
                        (_PATH, b'{"displayName":"A"}', 422),
                        (_PATH, b'{"displayName":"Ana","note":null,"admin":true}', 422),
                        (_PATH.replace("/7/", "/abc/"), _VALID, 404),
                        (_PATH, b" " * 129, 413),
                    ):
                        with self.subTest(
                            interface=interface,
                            method=method,
                            path=path,
                            expected=expected,
                        ):
                            result = await _exchange(
                                kernel,
                                interface,
                                method,
                                path,
                                data,
                            )
                            key = interface, method, path, data
                            self.assertEqual(baseline.setdefault(key, result), result)
                            status, headers, raw = result
                            self.assertEqual(status, expected, raw)
                            if status not in (200, 422):
                                continue
                            self.assertTrue(headers["content-type"].startswith(_JSON))
                            payload = json.loads(raw)
                            schema = op["responses"][str(status)]["content"][_JSON][
                                "schema"
                            ]
                            validate_example(payload, schema, definitions)
                            if status == HTTPStatus.OK:
                                self.assertEqual(
                                    payload,
                                    {"displayName": "Ana", "companyId": 7},
                                )
                            elif b"admin" not in data:
                                self.assertEqual(
                                    set(payload["errors"]),
                                    {"displayName", "note"},
                                )
                    status, _, _ = await _exchange(
                        kernel,
                        interface,
                        method,
                        _PATH,
                        _VALID,
                        media="text/plain",
                    )
                    self.assertEqual(status, 415)
            self.assertEqual(PreviewController.calls, [*before, 7, 7, 7, 7])

    async def testCreatedSchemaMatchesDocumentedStatusAndHeaders(self) -> None:
        """
        Infer the created response from the controller's schema annotation.

        Returns
        -------
        None
            Compare the public contract and both transports with and without
            a route cache round trip.
        """
        router = make_router()
        router._setKind("api")
        router.post(
            "/v1/companies/{company_id:int}/preview",
            [PreviewController, "create"],
        ).document(
            visibility="public",
            security=(),
            responses={201: ResponseSpec("Created", headers={"Location": str})},
        )
        cold = compile_router(router)
        cache = RouteCache()
        warm, _ = cache.fromCache(json.loads(json.dumps(cache.toCache(cold, None))))
        for cached, table in ((False, cold), (True, warm)):
            result = build_document(
                table,
                app=None,
                audience="public",
                api_version="1.0.0",
            )
            self.assertFalse(result.has_errors, result.report)
            operation = result.document["paths"][_TEMPLATE]["post"]
            definitions = result.document["components"]["schemas"]
            self.assertEqual(set(operation["responses"]), {"201", "422"})
            created = operation["responses"]["201"]
            self.assertEqual(created["headers"]["Location"]["schema"]["type"], "string")
            schema = created["content"][_JSON]["schema"]
            self.assertEqual(schema["$ref"], "#/components/schemas/PreviewOut")
            kernel = await self._boot(table)
            for interface in ("asgi", "rsgi"):
                with self.subTest(interface=interface, cached=cached):
                    status, headers, raw = await _exchange(
                        kernel,
                        interface,
                        "POST",
                        _PATH,
                        _VALID,
                    )
                    self.assertEqual(status, HTTPStatus.CREATED, raw)
                    self.assertEqual(headers["location"], "/v1/companies/7")
                    self.assertTrue(headers["content-type"].startswith(_JSON))
                    payload = json.loads(raw)
                    self.assertEqual(payload, {"companyId": 7, "displayName": "Ana"})
                    validate_example(payload, schema, definitions)
        self.assertEqual(PreviewController.calls, [7, 7, 7, 7])

    async def testRangeHeadOptionsAndPreflightPreserveWireBehavior(self) -> None:
        """Describe a file without synthesizing operations or changing delivery.

        Returns
        -------
        None
            Assert identical statuses, headers and bytes on each transport.
        """
        baseline = {}
        path = self.directory / "fixture.bin"
        path.write_bytes(b"0123456789")
        for documented in (False, True):
            transfer = _Transfer(path)
            router = make_router()
            router._setKind("api")
            route = router.get("/download", _download)
            if documented:
                content = {_BINARY: MediaSpec()}
                route.document(
                    visibility="public",
                    security=(),
                    responses={
                        200: ResponseSpec("Download", content=content),
                        206: ResponseSpec(
                            "Selected range",
                            content=content,
                            headers={"Content-Range": str},
                        ),
                    },
                )
            table = compile_router(router)
            kernel = await self._boot(table, transfer)
            if documented:
                result = build_document(
                    table,
                    app=None,
                    audience="public",
                    api_version="1.0.0",
                )
                self.assertFalse(result.has_errors, result.report)
                operations = result.document["paths"]["/download"]
                self.assertEqual(set(operations), {"get"})
                replies = operations["get"]["responses"]
                self.assertEqual(set(replies), {"200", "206"})
                self.assertIn("Content-Range", replies["206"]["headers"])
            self.assertEqual(transfer.phases, [])
            preflight = {
                "origin": "https://frontend.test",
                "access-control-request-method": "GET",
            }
            for interface in ("asgi", "rsgi"):
                for method, headers, code, expected in (
                    ("GET", {"range": "bytes=2-5"}, 206, b"2345"),
                    ("HEAD", {}, 200, b""),
                    ("OPTIONS", {}, 200, b""),
                    ("OPTIONS", preflight, 204, b""),
                ):
                    with self.subTest(interface=interface, method=method, code=code):
                        result = await _exchange(
                            kernel,
                            interface,
                            method,
                            "/download",
                            extra_headers=headers,
                        )
                        self.assertEqual(
                            baseline.setdefault((interface, method, code), result),
                            result,
                        )
                        status, emitted, body = result
                        self.assertEqual((status, body), (code, expected))
                        if method == "GET":
                            self.assertEqual(emitted["content-range"], "bytes 2-5/10")
                            self.assertEqual(emitted["content-length"], "4")
                            self.assertEqual(emitted["content-type"], _BINARY)
                        elif method == "HEAD":
                            self.assertEqual(emitted["content-length"], "10")
                        elif headers:
                            self.assertIn(
                                "GET",
                                emitted["access-control-allow-methods"],
                            )
                        else:
                            self.assertEqual(
                                set(emitted["allow"].split(", ")),
                                {"GET", "HEAD", "OPTIONS"},
                            )
            self.assertEqual(transfer.phases, ["file"] * 4)

    async def testStreamsRemainLazyOnBothAdapters(self) -> None:
        """Publish opaque media types without opening producers at export.

        Returns
        -------
        None
            Check plain chunks, SSE framing and producer order before and after.
        """
        baseline = {}
        for action, mime, expected in (
            (_chunks, _BINARY, [b"first", b"second"]),
            (_events, "text/event-stream", [b"data: first\n\n", b"data: second\n\n"]),
        ):
            for documented in (False, True):
                transfer = _Transfer(self.directory)
                router = make_router()
                router._setKind("api")
                route = router.get("/events/42", action)
                if documented:
                    route.document(
                        visibility="public",
                        security=(),
                        responses={
                            200: ResponseSpec("Stream", content={mime: MediaSpec()}),
                        },
                    )
                table = compile_router(router)
                kernel = await self._boot(table, transfer)
                if documented:
                    result = build_document(
                        table,
                        app=None,
                        audience="public",
                        api_version="1.0.0",
                    )
                    self.assertFalse(result.has_errors, result.report)
                    op = result.document["paths"]["/events/42"]["get"]
                    self.assertEqual(op["responses"]["200"]["content"], {mime: {}})
                self.assertEqual(transfer.phases, [])
                for interface in ("asgi", "rsgi"):
                    with self.subTest(
                        interface=interface,
                        mime=mime,
                        documented=documented,
                    ):
                        transfer.phases.clear()
                        peer = _SSEPeer(interface, transfer)
                        await asyncio.wait_for(peer.dispatch(kernel), timeout=5)
                        observed = (peer.status, peer.headers, peer.body)
                        self.assertEqual(
                            baseline.setdefault((interface, mime), observed),
                            observed,
                        )
                        self.assertEqual(peer.status, 200)
                        self.assertEqual(
                            peer.headers["content-type"].split(";")[0],
                            mime,
                        )
                        self.assertEqual(peer.body, expected)
                        self.assertEqual(
                            transfer.phases,
                            ["stream", "produce", "send", "produce", "send"],
                        )

    async def testManualResponsesAndInvalidOutputRemainDistinct(self) -> None:
        """Check explicit states and automatic output validation on each adapter.

        Returns
        -------
        None
            Confirm repeated query values, typed headers, null, empty and failure.
        """
        router = make_router()
        router._setKind("api")
        router.post("/search", _search).document(
            visibility="public",
            security=(),
            parameters=(ParameterSpec("query", "tag", list[str], required=False),),
            responses={
                201: ResponseSpec(
                    "Created",
                    headers={"Location": str},
                    content={_JSON: MediaSpec(TagsResult)},
                ),
            },
        )
        router.get("/null", _null).document(
            visibility="public",
            security=(),
            responses={
                200: ResponseSpec("Null", content={_JSON: MediaSpec(type(None))}),
            },
        )
        router.delete("/empty", _empty).document(
            visibility="public",
            security=(),
            responses={204: ResponseSpec("Empty", content={})},
        )
        router.get("/invalid", _invalid).document(visibility="public", security=())
        table = compile_router(router)
        result = build_document(table, app=None, audience="public", api_version="1.0.0")
        self.assertFalse(result.has_errors, result.report)
        paths = result.document["paths"]
        search = paths["/search"]["post"]
        self.assertTrue(search["parameters"][0]["explode"])
        self.assertEqual(search["parameters"][0]["style"], "form")
        self.assertEqual(set(search["responses"]), {"201"})
        self.assertIn("Location", search["responses"]["201"]["headers"])
        self.assertNotIn("content", paths["/empty"]["delete"]["responses"]["204"])
        self.assertEqual(set(paths["/invalid"]["get"]["responses"]), {"200"})
        kernel = await self._boot(table)
        for interface in ("asgi", "rsgi"):
            status, headers, raw = await _exchange(
                kernel,
                interface,
                "POST",
                "/search?tag=python&tag=api",
            )
            self.assertEqual(status, 201, raw)
            self.assertEqual(headers["location"], "/tags")
            self.assertEqual(json.loads(raw), {"tags": ["python", "api"]})
            for method, path, code, body in (
                ("GET", "/null", 200, b"null"),
                ("DELETE", "/empty", 204, b""),
            ):
                status, _, raw = await _exchange(kernel, interface, method, path)
                self.assertEqual((status, raw), (code, body))
            for path, expected in (
                ("/invalid", 500),
                ("/openapi.json", 404),
            ):
                status, _, raw = await _exchange(kernel, interface, "GET", path)
                self.assertEqual(status, expected, raw)
