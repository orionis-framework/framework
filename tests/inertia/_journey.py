# ruff: noqa: S101, PLR2004, PT018
# Use literal HTTP statuses in assertions in this isolated protocol script.
"""Run isolated HTTP negotiations in a fresh interpreter, including warm boot."""

import asyncio
import json
import re
import sys
from collections.abc import AsyncIterator, Awaitable, Callable
from http.cookies import SimpleCookie
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast
from unittest.mock import patch
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path.cwd()))
from orionis import Application

if TYPE_CHECKING:
    from granian._granian import RSGIHTTPProtocol
    from granian.rsgi import Scope


type Result = tuple[int, dict[str, str], bytes]
type Call = Callable[..., Awaitable[Result]]


class Headers(dict):
    """Implement the RSGI header accessor for a synthetic protocol."""

    def getAll(self, key: str) -> list[str]:
        """Return all captured occurrences of a lowercased header.

        Parameters
        ----------
        key : str
            Lowercase name of the response header.

        Returns
        -------
        list[str]
            The captured header values, or an empty list for a missing header.
        """
        return [self[key]] if key in self else []

    get_all = getAll


class Protocol:
    """Capture a non-streaming RSGI response."""

    def __init__(self, body: bytes) -> None:
        """Provide the bytes that would arrive from Granian.

        Parameters
        ----------
        body : bytes
            Encoded bytes of the incoming request.

        Returns
        -------
        None
            Store the incoming payload for asynchronous iteration.
        """
        self.body = body

    def responseBytes(self, status: int, headers: list, body: bytes) -> None:
        """Collect the status, headers and body.

        Parameters
        ----------
        status : int
            HTTP response status.
        headers : list
            Header pairs supplied by the RSGI application.
        body : bytes
            Complete response payload.

        Returns
        -------
        None
            Store the complete response tuple for the caller.
        """
        self.result = status, headers, body

    def responseEmpty(self, status: int, headers: list) -> None:
        """Record a version control response without a body.

        Parameters
        ----------
        status : int
            HTTP response status.
        headers : list
            Header pairs retained on the empty response.

        Returns
        -------
        None
            Record the status and headers alongside an empty byte string.
        """
        self.result = status, headers, b""

    response_bytes = responseBytes
    response_empty = responseEmpty

    def responseFile(self, status: int, headers: list, path: str) -> None:
        """Collect the bytes streamed by Granian for an RSGI file response.

        Parameters
        ----------
        status : int
            HTTP status.
        headers : list
            Header pairs.
        path : str
            Server-selected file path.

        Returns
        -------
        None
            Save a complete response for the test client.
        """
        self.result = status, headers, Path(path).read_bytes()

    response_file = responseFile

    async def __aiter__(self) -> AsyncIterator[bytes]:
        """Yield a complete request body once for nonempty submissions.

        Yields
        ------
        bytes
            One request payload when the submission is nonempty.
        """
        if self.body:
            yield self.body


async def rollout(mode: str, call: Call, cookies: SimpleCookie) -> None:
    """Move a pending transfer across two releases and back using a file session.

    Parameters
    ----------
    mode : str
        Deployment stage being exercised.
    call : Call
        HTTP client for the active application release.
    cookies : SimpleCookie
        Browser cookies restored across worker restarts.

    Returns
    -------
    None
        Check one-time delivery and persist browser state for the next release.
    """
    state = Path("browser-state.json")
    if mode != "stage":
        client = json.loads(await asyncio.to_thread(state.read_text, encoding="utf8"))
        cookies.load(client["cookies"])
        stale = {"x-inertia": "true", "x-inertia-version": client["version"]}
        status, headers, body = await call(client["location"], header=stale)
        assert status == 409 and not body
        assert headers["x-inertia-location"].endswith(client["location"])
        status, _, body = await call(headers["x-inertia-location"])
        assert status == 200
        page = _bootstrap_page(body)
        assert page["url"] == "/reports" and page["flash"] == {
            "notice": client["version"],
        }
        assert page["version"] == ("green" if mode == "upgrade" else "blue")
        assert (await call(client["location"]))[0] == 410
        assert (
            await call(
                "/reports",
                header={"x-inertia": "true", "x-inertia-version": page["version"]},
            )
        )[0] == 200
        if mode == "rollback":
            return
    else:
        assert (await call("/reports"))[0] == 200
    version = "green" if mode == "upgrade" else "blue"
    headers = {
        "x-inertia": "true",
        "x-inertia-version": version,
        "x-xsrf-token": cookies["XSRF-TOKEN"].value,
    }
    status, response, _ = await call(
        "/reports",
        method="POST",
        header=headers,
        data={"name": version},
    )
    assert status == 303
    await asyncio.to_thread(
        state.write_text,
        json.dumps(
            {
                "location": response["location"],
                "version": version,
                "cookies": "; ".join(f"{k}={v.value}" for k, v in cookies.items()),
            },
        ),
        encoding="utf8",
    )


def client(app: Application, cookies: SimpleCookie) -> Call:
    """Send HTTP requests through the application with a shared cookie jar.

    Parameters
    ----------
    app : Application
        Application receiving the test requests.
    cookies : SimpleCookie
        Cookie jar shared across visits.

    Returns
    -------
    Call
        A request function bound to the application and cookie jar.
    """

    async def call(  # noqa: PLR0913 - exercise both transport interfaces
        path: str,
        *,
        method: str = "GET",
        data: dict | None = None,
        header: dict | None = None,
        rsgi: bool = False,
        mount: str = "",
    ) -> Result:
        """Submit a request and collect distinct Set-Cookie fields.

        Parameters
        ----------
        path : str
            Request path with an optional query string.
        method : str, optional
            HTTP verb to send.
        data : dict | None, optional
            Request payload to encode as JSON.
        header : dict | None, optional
            Additional request headers.
        rsgi : bool, optional
            Whether to send the request through RSGI.
        mount : str, optional
            Application mount prefix for ASGI requests.

        Returns
        -------
        Result
            The status code, normalized response headers and body bytes.
        """
        parts = urlsplit(path)
        headers = Headers(host="orionis.test")
        if cookies:
            headers["cookie"] = "; ".join(f"{k}={v.value}" for k, v in cookies.items())
        raw = json.dumps(data).encode() if data is not None else b""
        if raw:
            headers.update(
                {"content-type": "application/json", "content-length": str(len(raw))},
            )
        headers.update(header or {})
        if rsgi:
            protocol = Protocol(raw)
            scope = SimpleNamespace(
                proto="http",
                http_version="1.1",
                rsgi_version="1.0",
                server="127.0.0.1:8000",
                client="127.0.0.1:50001",
                scheme="http",
                method=method,
                path=parts.path,
                query_string=parts.query,
                authority=headers["host"],
                headers=headers,
            )
            await app.__rsgi__(cast("Scope", scope), cast("RSGIHTTPProtocol", protocol))
            status, pairs, body = protocol.result
        else:
            messages = []

            async def receive() -> dict:
                """Return the complete body once.

                Returns
                -------
                dict
                    A final ASGI request frame containing the encoded payload.
                """
                return {"type": "http.request", "body": raw, "more_body": False}

            async def send(message: dict) -> None:
                """Collect HTTP response frames.

                Parameters
                ----------
                message : dict
                    ASGI response event emitted by the application.

                Returns
                -------
                None
                    Append the frame to the captured response messages.
                """
                messages.append(message)

            await app(
                {
                    "type": "http",
                    "root_path": mount,
                    "method": method,
                    "path": parts.path,
                    "scheme": "http",
                    "server": ("127.0.0.1", 8000),
                    "client": ("127.0.0.1", 50001),
                    "http_version": "1.1",
                    "query_string": parts.query.encode(),
                    "headers": [(k.encode(), v.encode()) for k, v in headers.items()],
                },
                receive,
                send,
            )
            status = messages[0]["status"]
            body = b"".join(message.get("body", b"") for message in messages)
            pairs = [(k.decode(), v.decode()) for k, v in messages[0]["headers"]]
        for k, v in pairs:
            if k.lower() == "set-cookie":
                cookies.load(v)
        return status, {k.lower(): v for k, v in pairs}, body

    return call


async def mixed_dispatch(
    call: Call,
    visit: dict[str, str],
    *,
    rsgi: bool,
) -> None:
    """Observe actual page dispatch from the very first GET of a mixed app.

    Parameters
    ----------
    call : Call
        Client for the mixed set of page, web and API routes.
    visit : dict[str, str]
        Headers identifying an Inertia visit.
    rsgi : bool
        Whether to dispatch through RSGI instead of ASGI.

    Returns
    -------
    None
        Verify that only page requests invoke the page runtime.
    """
    from orionis.inertia.http.dispatcher import PageRuntime  # noqa: PLC0415 - keep disabled boots clean

    # Install the spy before the first request can bind the kernel's dispatcher.
    with patch.object(
        PageRuntime,
        "dispatch",
        autospec=True,
        side_effect=PageRuntime.dispatch,
    ) as dispatch:
        for path, expected in (("/api", {"api": True}), ("/web", {"web": True})):
            status, headers, body = await call(path, header=visit, rsgi=rsgi)
            dispatch.assert_not_called()
            assert status == 200 and "x-inertia" not in headers
            assert json.loads(body) == expected

        status, headers, body = await call("/reports", header=visit, rsgi=rsgi)
        dispatch.assert_awaited_once()
        assert status == 200 and headers["x-inertia"] == "true"
        assert json.loads(body)["component"] == "Reports"


async def run(mode: str) -> None:
    """Exercise both HTTP transports using a disposable application.

    Parameters
    ----------
    mode : str
        Scenario selected by the parent test process.

    Returns
    -------
    None
        Check the selected HTTP journey and close the temporary application.
    """
    app = Application(base_path=Path.cwd())
    app.compile(path="cache")
    environment = {
        "assets": "development",
        "devtools": "development",
        "translations-dev": "development",
        "production": "production",
    }
    app.withConfigApp(
        env=environment.get(mode, "testing"),
        debug=mode in {"devtools", "assets", "translations-dev"},
    )
    deployment = mode in {"stage", "upgrade", "rollback"}
    app.withConfigSession(driver="file" if deployment else "memory")
    app.withConfigAuth(session={"redirect_to": "/reports"})
    enabled = mode != "off"
    mixed = mode in {"dispatch-asgi", "dispatch-rsgi", "assets", "production"}
    app.withRouting(
        api="api.py",
        web="web.py" if mixed else None,
        inertia="pages.py" if enabled else None,
    )
    if deployment:
        app.withConfigInertia(version="green" if mode == "upgrade" else "blue")
    elif enabled:
        app.withConfigInertia(
            version="b17" if mixed or mode == "devtools" else "from-code",
            devtools=mode == "devtools",
        )
    app.create()
    if not deployment and not mixed and mode != "devtools":
        assert app.config("inertia.version") == "b17"
        assert app.config("inertia.transfer_ttl") == 180
    cookies = SimpleCookie()

    call = client(app, cookies)
    visit = {
        "x-inertia": "true",
        "x-inertia-version": "b17",
        "x-requested-with": "XMLHttpRequest",
    }
    try:
        if mode.startswith("translations"):
            await translations(call, visit, local=mode == "translations-dev")
            return
        if mode in {"assets", "production"}:
            await browser_assets(call, local=mode == "assets")
            return
        if mode == "devtools":
            await diagnostics(call, cookies)
            return
        if mixed:
            await mixed_dispatch(call, visit, rsgi=mode == "dispatch-rsgi")
            return
        if deployment:
            await rollout(mode, call, cookies)
            return
        status, headers, body = await call("/api", header=visit)
        assert (
            status == 200
            and "x-inertia" not in headers
            and json.loads(body) == {"api": True}
        )
        if not enabled:
            assert "orionis.inertia" not in sys.modules
            assert (await call("/reports"))[0] == 404
            return
        custom = mode == "root-view"
        assert app.config("inertia.root_view") == ("app" if custom else None)
        await representations(call, cookies, visit, custom=custom)
        await validation(call, cookies, visit)
        await deliveries(call, cookies, visit)
        await authentication(call, cookies, visit)
    finally:
        await app.aclose()


async def translations(call: Call, visit: dict[str, str], *, local: bool) -> None:
    """Verify the public page catalog and its restricted error fallback.

    Parameters
    ----------
    call : Call
        Isolated application client.
    visit : dict[str, str]
        Headers for a versioned page visit.
    local : bool
        Whether debug development should detect catalog changes automatically.

    Returns
    -------
    None
        Compare document, SSR, partial and failure representations.
    """
    from orionis.inertia.rendering.ssr import Renderer  # noqa: PLC0415
    from orionis.support.facades import Lang  # noqa: PLC0415

    expected = {
        "locale": "es",
        "locales": ["en", "es"],
        "messages": {
            "ui.login.title": "Entrar",
            "ui.save": "Save",
            "ui.safe": "</ScRiPt>",
        },
    }
    partial = {
        **visit,
        "x-inertia-partial-component": "Reports",
        "x-inertia-partial-data": "late",
        "x-inertia-partial-except": "i18n",
    }
    with patch.object(Renderer, "render", return_value=None) as renderer:
        for rsgi in (False, True):
            status, _, body = await call("/reports", rsgi=rsgi)
            assert status == 200, (status, body[:160])
            page = document_page(body, custom=False)
            assert page["props"]["i18n"] == expected
            assert "i18n" in page["sharedProps"]
            assert renderer.await_args is not None
            assert json.loads(renderer.await_args.args[0]) == page
            status, _, body = await call("/reports", header=visit, rsgi=rsgi)
            assert status == 200 and json.loads(body) == page
            status, _, body = await call("/reports", header=partial, rsgi=rsgi)
            assert status == 200 and json.loads(body)["props"] == {
                "late": 42,
                "errors": {},
                "i18n": expected,
            }
            status, _, body = await call("/denied", header=visit, rsgi=rsgi)
            assert status == 403 and b"private" not in body
            assert json.loads(body)["props"] == {
                "status": 403,
                "message": "Forbidden",
                "errors": {},
                "i18n": expected,
            }
        assert renderer.await_count == 2
    assert Lang.get("ui.login.title") == "private-root"
    assert Lang.getLocale() == "es"
    Lang.setLocale("en")
    status, _, body = await call("/reports", header=partial)
    assert status == 200
    assert json.loads(body)["props"]["i18n"] == {
        "locale": "en",
        "locales": ["en", "es"],
        "messages": {"ui.login.title": "Sign in", "ui.save": "Save"},
    }
    Lang.setLocale("es")
    if not local:
        for path in ("/collision", "/conflict"):
            status, _, body = await call(path, header=visit)
            assert status == 500 and b"private-overwrite" not in body
            assert json.loads(body)["props"]["i18n"] == expected
        return
    file = Path("resources/lang/es/ui.json")
    await asyncio.to_thread(file.write_text, '{"save":"Guardar"}', encoding="utf8")
    status, _, body = await call("/reports", header=partial)
    assert status == 200
    assert json.loads(body)["props"]["i18n"]["messages"] == {
        "ui.save": "Guardar",
        "ui.login.title": "Sign in",
    }
    assert Lang.get("ui.save") == "Guardar"
    assert Lang.get("ui.login.title") == "private-root"
    for broken in ("{invalid", json.dumps({"title": "x" * 2048})):
        await asyncio.to_thread(file.write_text, broken, encoding="utf8")
        status, _, body = await call("/denied", header=visit)
        assert status == 403 and b"private" not in body
        assert set(json.loads(body)["props"]) == {"errors", "message", "status"}


async def browser_assets(call: Call, *, local: bool) -> None:
    """Request declared and private browser assets through each transport.

    Parameters
    ----------
    call : Call
        Isolated HTTP client.
    local : bool
        Whether local asset delivery should be active.

    Returns
    -------
    None
        Check static responses and the application route priority.
    """
    prefix = "/build/assets/"
    for rsgi in (False, True):
        url = prefix + "app.js"
        status, headers, body = await call(url, rsgi=rsgi)
        if not local:
            assert status == 404, (status, body[:100])
            continue
        assert status == 200 and body == b"browser", (status, body[:100])
        assert headers["content-type"].startswith("text/javascript")
        assert headers["x-content-type-options"] == "nosniff"
        assert "set-cookie" not in headers
        conditional = {"if-none-match": headers["etag"]}
        status, _, body = await call(url, header=conditional, rsgi=rsgi)
        assert status == 304 and not body
        status, headers, body = await call(url, method="HEAD", rsgi=rsgi)
        assert status == 200 and not body and headers["content-length"] == "7"
        assert (await call(url, method="POST", rsgi=rsgi))[0] == 405
        for name, mime in (
            ("app.css", "text/css"),
            ("icons/a.png", "image/png"),
            ("font.woff2", "font/woff2"),
        ):
            status, headers, _ = await call(prefix + name, rsgi=rsgi)
            assert status == 200 and headers["content-type"].startswith(mime)
        for name in ("app.js.map", "unlisted.js", "../.vite/manifest.json"):
            assert (await call(prefix + name, rsgi=rsgi))[0] == 404
        _, _, custom = await call(prefix + "custom.js", rsgi=rsgi)
        assert json.loads(custom) == {"web": True}


async def diagnostics(call: Call, cookies: SimpleCookie) -> None:
    """Check that only the originating local session can read page diagnostics.

    Parameters
    ----------
    call : Call
        HTTP client used to query the diagnostic endpoints.
    cookies : SimpleCookie
        Session cookies identifying the originating browser.

    Returns
    -------
    None
        Verify that the originating session alone can inspect the visit.
    """
    host = {"host": "127.0.0.1"}
    base = "/_inertia/devtools/entries"
    status, headers, _ = await call("/reports", header=host)
    assert status == 200, status
    key = headers["x-inertia-devtools-id"]
    status, _, body = await call(base, header=host)
    assert status == 200 and json.loads(body)[0]["id"] == key
    detail = f"{base}/{key}"
    status, _, body = await call(detail, header=host, rsgi=True)
    assert status == 200 and json.loads(body)["__meta"]["id"] == key
    assert (await call(detail))[0] == 404
    cookies.clear()
    assert (await call(detail, header=host))[0] == 404


def document_page(body: bytes, *, custom: bool) -> dict:
    """Read a single page from its expected document layout.

    Parameters
    ----------
    body : bytes
        HTML delivered by the application.
    custom : bool
        Whether the inherited Jinja view is enabled.

    Returns
    -------
    dict
        Decoded page data from the application mount.
    """
    head, content = body.split(b"</head>")
    assert b"<head>" in head and b"<body>" in content
    for asset in (b"/build/assets/app.js", b"/build/assets/app.css"):
        assert head.count(asset) == 1 and asset not in content
    for marker in (b'data-page="app"', b'<div id="app">'):
        assert marker not in head and content.count(marker) == 1
    title = b"<title>Reports &lt;Q1&gt; &amp; Q2</title>"
    if custom:
        assert title in head and b"<body><main>" in content
    else:
        assert b"<title>" not in head and b"<main>" not in content
    assert b"</ScRiPt>" not in body and b"private-denial-details" not in body
    return _bootstrap_page(content)


def _bootstrap_page(content: bytes) -> dict:
    """Read the Inertia bootstrap data embedded in a document.

    Parameters
    ----------
    content : bytes
        Document or fragment containing the page script.

    Returns
    -------
    dict
        Decoded page sent to the Inertia client.
    """
    script = re.search(rb"<script[^>]*data-page[^>]*>(.*?)</script>", content)
    assert script is not None
    return json.loads(script.group(1))


async def representations(
    call: Call,
    cookies: SimpleCookie,
    visit: dict[str, str],
    *,
    custom: bool,
) -> None:
    """Verify document and JSON equivalence and version handling on both interfaces.

    Parameters
    ----------
    call : Call
        HTTP client for the document and page requests.
    cookies : SimpleCookie
        Cookies shared by successive visits.
    visit : dict[str, str]
        Headers for a versioned page request.
    custom : bool
        Whether the application opted into an inherited Jinja root view.

    Returns
    -------
    None
        Compare the initial document, partial data and version responses.
    """
    for rsgi in (False, True):
        for path, expected in (("/reports?q=acta", 200), ("/denied", 403)):
            status, headers, body = await call(path, rsgi=rsgi)
            assert status == expected, (status, body[:200])
            assert headers["content-type"].startswith("text/html")
            assert "x-inertia" not in headers and "x-inertia" in headers["vary"].lower()
            assert "XSRF-TOKEN" in cookies, headers
            initial = document_page(body, custom=custom)
            assert "i18n" not in initial["props"]
            if expected == 200:
                assert initial["props"]["q"] == "acta"
                assert initial["props"]["safe"] == "</ScRiPt>"
                assert "late" not in initial["props"]
                assert initial["deferredProps"] == {"default": ["late"]}
            else:
                assert initial["component"] == "Error"
                assert initial["props"]["status"] == expected
            status, headers, body = await call(path, header=visit, rsgi=rsgi)
            assert status == expected and headers["x-inertia"] == "true"
            assert headers["content-type"].startswith("application/json")
            assert json.loads(body) == initial
        status, headers, body = await call(
            "/reports",
            header={"x-inertia": "true"},
            rsgi=rsgi,
        )
        assert status == 409 and "x-inertia" not in headers and not body, (
            status,
            headers,
        )
    partial = {
        **visit,
        "x-inertia-partial-component": "Reports",
        "x-inertia-partial-data": "late",
    }
    page = json.loads((await call("/reports", header=partial))[2])
    assert page["props"] == {"late": 42, "errors": {}}, page

    # Interleave facade-only actions on both transports within the same session.
    visits = await asyncio.gather(
        call("/reports/7", header=visit),
        call("/reports/8", header=visit, rsgi=True),
    )
    for item, (status, _, body) in enumerate(visits, start=7):
        assert status == 200, (status, body[:200])
        page = json.loads(body)
        assert page["url"] == f"/reports/{item}"
        assert page["props"]["id"] == item


async def validation(call: Call, cookies: SimpleCookie, visit: dict[str, str]) -> None:
    """Require CSRF for normal validation and for probes on both transports.

    Parameters
    ----------
    call : Call
        HTTP client that submits the form and validation probes.
    cookies : SimpleCookie
        Cookie jar holding the browser's CSRF token.
    visit : dict[str, str]
        Headers identifying a page visit.

    Returns
    -------
    None
        Check CSRF enforcement and the validation statuses.
    """
    status, _, _ = await call(
        "/reports",
        method="POST",
        header=visit,
        data={"name": "valid"},
    )
    assert status in {403, 419}, status
    form = {**visit, "x-xsrf-token": cookies["XSRF-TOKEN"].value}
    probe = {**form, "precognition": "true"}
    status, h, b = await call("/reports", method="POST", header=probe, data={})
    assert status == 422 and "name" in json.loads(b)["errors"], (status, h, b[:200])
    status, h, b = await call(
        "/reports",
        method="POST",
        header=probe,
        data={"name": "ok"},
    )
    assert status == 204 and h["precognition-success"] == "true" and not b, (
        status,
        h,
        b,
    )

    for data, expected in (({}, 422), ({"name": "ok"}, 204)):
        status, _, body = await call(
            "/reports",
            method="POST",
            header=probe,
            data=data,
            rsgi=True,
        )
        assert status == expected, (status, body[:100])


async def deliveries(call: Call, cookies: SimpleCookie, visit: dict[str, str]) -> None:
    """Correlate notices and named errors across competing requests and rejection.

    Parameters
    ----------
    call : Call
        HTTP client for the competing submissions.
    cookies : SimpleCookie
        Cookies identifying the session that owns the transfers.
    visit : dict[str, str]
        Visit headers shared by the submissions.

    Returns
    -------
    None
        Check that each request consumes only its own flash and error data.
    """
    form = {**visit, "x-xsrf-token": cookies["XSRF-TOKEN"].value}

    async def submit(data: dict, bag: str) -> str:
        """Follow the first leg without claiming its batch.

        Parameters
        ----------
        data : dict
            Fields submitted to the report form.
        bag : str
            Validation error bag named in the request.

        Returns
        -------
        str
            The redirect location carrying the pending transfer.
        """
        status, h, b = await call(
            "/reports",
            method="POST",
            header={**form, "x-inertia-error-bag": bag},
            data=data,
        )
        assert status == 303, (status, h, b[:200])
        return h["location"]

    a, b = await asyncio.gather(submit({}, "a"), submit({"name": "Ada"}, "b"))
    assert a != b and "_orionis_visit=" in a and "Ada" not in b
    assert "flash" not in json.loads((await call("/reports", header=visit))[2])
    status, h, _ = await call(a, header={"x-inertia": "true"})
    assert status == 409 and h["x-inertia-location"].endswith(a)
    deliveries = await asyncio.gather(call(b, header=visit), call(b, header=visit))
    assert sorted(d[0] for d in deliveries) == [200, 410], [
        (d[0], d[2][:100]) for d in deliveries
    ]
    page = json.loads(next(d[2] for d in deliveries if d[0] == 200))
    assert page["flash"] == {"notice": "Ada"} and page["url"] == "/reports"
    page = json.loads((await call(a, header=visit))[2])
    assert "name" in page["props"]["errors"]["a"] and "_orionis_visit" not in str(
        page,
    ), page
    assert (await call("/reports", header={**visit, "x-inertia": "false"}))[0] == 400
    status, h, body = await call(
        "/restricted?_orionis_visit=" + "a" * 43,
        header={"x-inertia": "true", "x-requested-with": "XMLHttpRequest"},
    )
    assert status in (302, 303) and h.get("location") == "/reports", (
        status,
        h,
        body[:100],
    )
    status, h, body = await call("/transition", method="POST", header=form)
    assert status == 409 and not body and h["x-inertia-redirect"].endswith("#form"), (
        status,
        h,
        body[:100],
    )
    status, _, body = await call(h["x-inertia-redirect"], header=visit)
    assert status == 200 and json.loads(body)["props"]["errors"] == {
        "profile": {"email": "invalid"},
        "company": {"name": "required"},
    }, (status, body[:300])
    status, h, _ = await call("/send", method="POST", header=form)
    assert status == 303, (status, h)
    status, h, body = await call(h["location"], header=visit)
    assert (
        status == 410 and b"private" not in body and "no-store" in h["cache-control"]
    ), (status, h, body[:100])


async def authentication(
    call: Call,
    cookies: SimpleCookie,
    visit: dict[str, str],
) -> None:
    """Exercise session rotation, old tokens, logout and mounted destinations.

    Parameters
    ----------
    call : Call
        HTTP client for the session lifecycle.
    cookies : SimpleCookie
        Cookie jar retaining the active session and CSRF token.
    visit : dict[str, str]
        Headers identifying a page visit.

    Returns
    -------
    None
        Verify session rotation, logout and redirects under a mounted path.
    """
    cookies.clear()
    await call("/reports")
    for rsgi in (False, True):
        old = cookies["sessionid"].value
        old_token = cookies["XSRF-TOKEN"].value
        before = {**visit, "x-xsrf-token": old_token}
        status, h, _ = await call("/login", method="POST", header=before, rsgi=rsgi)
        assert status == 303 and "location" in h, (status, h)
        assert (
            cookies["sessionid"].value != old
            and cookies["XSRF-TOKEN"].value != old_token
        )
        status, _, body = await call(h["location"], header=visit, rsgi=rsgi)
        assert (
            status == 200
            and json.loads(body)["props"]["id"] == 7
            and json.loads(body)["flash"]["welcome"]
        ), (status, body[:128])
        status, _, _ = await call("/logout", method="POST", header=before, rsgi=rsgi)
        assert status in (403, 419)
        current = {**visit, "x-xsrf-token": cookies["XSRF-TOKEN"].value}
        status, _, _ = await call("/logout", method="POST", header=current, rsgi=rsgi)
        assert status == 303 and not cookies["sessionid"].value, status
        cookies.clear()
        assert (await call("/restricted", header=visit, rsgi=rsgi))[0] in (302, 303)
        await call("/reports", rsgi=rsgi)
    mounted = {**visit, "x-xsrf-token": cookies["XSRF-TOKEN"].value}
    status, h, _ = await call(
        "/reports",
        method="POST",
        data={},
        header=mounted,
        mount="/admin",
    )
    assert status == 303 and h["location"].startswith(
        "http://orionis.test/admin/reports?",
    ), (status, h)
    status, _, body = await call(
        h["location"].split("/admin", 1)[1],
        header=visit,
        mount="/admin",
    )
    assert status == 200 and json.loads(body)["url"] == "/admin/reports", (
        status,
        body[:200],
    )


if __name__ == "__main__":
    asyncio.run(run(sys.argv[1]))
