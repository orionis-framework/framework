# ruff: noqa: PT009
# Use Orionis TestCase assertions for isolated applications.
"""Exercise the live documentation endpoint during a real HTTP lifespan."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from orionis.test import TestCase
from tests.http.openapi.official_schema import validator


_ROUTES = """
from handlers import example
from orionis.support.facades import Route

Route.get("/api/example", example)
Route.get("/api/staff", example).document(visibility="internal")
Route.get("/api/hidden", example).document(visibility="hidden")
Route.get("/api/open", example).document(visibility="public", security=())
"""
"""Register default, internal, hidden and explicitly public API operations."""

_METADATA = r"""
APP_NAME="API de Gestión Documental"
APP_VERSION="1.0.0"
OPENAPI_SPEC_VERSION="3.1.0"
OPENAPI_SUMMARY="Servicios de gestión documental."
OPENAPI_DESCRIPTION="API REST para la administración y consulta
de documentos electrónicos.
"
OPENAPI_TERMS_OF_SERVICE="https://ejemplo.com/terminos"
OPENAPI_CONTACT_NAME="Equipo de Desarrollo"
OPENAPI_CONTACT_URL="https://ejemplo.com/soporte"
OPENAPI_CONTACT_EMAIL="soporte@ejemplo.com"
OPENAPI_LICENSE_NAME="MIT"
OPENAPI_LICENSE_IDENTIFIER="MIT"
"""
"""Configure the real application and OpenAPI templates through a dotenv file."""


def write_config(root: Path) -> None:
    """Install the stock templates for discovery in isolated HTTP workers.

    Parameters
    ----------
    root : Path
        Temporary application directory for the worker.

    Returns
    -------
    None
        Write the configuration templates and environment overrides.
    """
    folder = root / "config"
    folder.mkdir()
    (folder / "__init__.py").touch()
    source = Path(__file__).resolve().parents[3] / "config"
    for filename in ("app.py", "openapi.py"):
        shutil.copyfile(source / filename, folder / filename)
    (root / ".env").write_text(_METADATA, encoding="utf-8")


_HANDLER = """
from pathlib import Path

async def example() -> dict[str, int]:
    Path("invoked").touch()
    raise AssertionError("Documentation invoked a route action")
"""
"""Keep the action importable independently of the route registration file."""

_WORKER = """
import asyncio
import json
import sys
from pathlib import Path
sys.path.insert(1, sys.argv[1])
from orionis import Application

responses = {}

async def get(app, path, accept, status=200):
    messages = []
    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}
    async def send(message):
        messages.append(message)
    await app({
        "type": "http", "method": "GET", "path": path, "query_string": b"",
        "headers": [(b"host", b"orionis.test"), (b"accept", accept)],
        "scheme": "http", "server": ("orionis.test", 80),
        "client": ("127.0.0.1", 51234), "http_version": "1.1",
    }, receive, send)
    start, *chunks = messages
    assert start["type"] == "http.response.start" and start["status"] == status, start
    headers = {k.lower(): v for k, v in start["headers"]}
    assert headers[b"content-type"].startswith(accept), headers
    body = b"".join(chunk["body"] for chunk in chunks)
    if sys.argv[2] == "browser":
        filename = "asset-" + str(len(responses))
        Path(filename).write_bytes(body)
        responses[path] = {
            "file": filename,
            "headers": {
                k.decode(): v.decode() for k,v in headers.items()
                if k in (b"content-type", b"content-security-policy")
            },
        }
    return body

async def main():
    app = Application(base_path=Path.cwd())
    sources = ["live_routes.py", "handlers.py"]
    if Path("config").exists():
        sources.extend(["config", ".env"])
    app.compile(path="cache", invalidation_paths=sources)
    if sys.argv[2] == "disabled" or Path("config").exists():
        app.withConfigOpenAPI(
            spec_version="3.2.1", info={"summary": "Before discovery"},
        )
    if Path("programmatic").exists():
        from orionis.foundation.config.openapi import Info
        assert app.withConfigOpenAPI(
            spec_version="3.1.0", info=Info(summary="Programmatic"),
        ) is app
        app.withConfigApp(name="Reports", version="4.5.0")
    if sys.argv[2] == "disabled":
        app.withRouting(api="live_routes.py")
    else:
        app.withRouting(api="live_routes.py", docs="/docs")
    app.create()
    if sys.argv[2] == "cold":
        try:
            app.withConfigOpenAPI(spec_version="3.2.1")
        except RuntimeError:
            pass
        else:
            raise AssertionError("OpenAPI settings should be locked after creation")
    events = []
    async def receive():
        if not events:
            return {"type": "lifespan.startup"}
        await get(app, "/up", b"application/json")
        assert "orionis.http.openapi.builder" not in sys.modules
        if sys.argv[2] == "disabled":
            assert "orionis.http.openapi.reference" not in sys.modules
            await get(app, "/docs", b"application/json", 404)
            await get(app, "/openapi.json", b"application/json", 404)
            assert "orionis.http.openapi.builder" not in sys.modules
            return {"type": "lifespan.shutdown"}
        html = await get(app, "/docs", b"text/html")
        assert b"<html" in html.lower()
        ui = await get(app, "/_orionis/assets/openapi.js", b"text/javascript")
        assert b"SwaggerUIBundle(" in ui and b'url: "/openapi.json"' in ui
        for setting in (b"persistAuthorization: false", b"queryConfigEnabled: false",
                        b'validatorUrl: "none"', b"window.location.origin"):
            assert setting in ui, setting
        assert b"supportedSubmitMethods: []" not in ui
        base = "/_orionis/assets/swagger-ui/"
        bundle = await get(app, base + "swagger-ui-bundle.js", b"text/javascript")
        assert b"SwaggerUIBundle" in bundle
        assert b".swagger-ui" in await get(app, base + "swagger-ui.css", b"text/css")
        assert "orionis.http.openapi.builder" not in sys.modules
        document = await get(app, "/openapi.json", b"application/json")
        if sys.argv[2] == "browser":
            await get(app, "/favicon.ico", b"image/")
            base = "/_orionis/assets/"
            for sheet in ("default.css", "openapi.css"):
                await get(app, base + sheet, b"text/css")
            for name in ("titillium-web-400-latin.woff2",
                         "titillium-web-600-latin.woff2",
                         "titillium-web-700-latin.woff2",
                         "fira-code.ttf"):
                await get(app, base + "fonts/" + name, b"font/")
            Path("responses.json").write_text(json.dumps(responses), encoding="utf-8")
        else:
            assert ("live_routes" in sys.modules) == (sys.argv[2] == "cold")
        Path(sys.argv[2] + ".json").write_bytes(document)
        Path(sys.argv[2] + ".html").write_bytes(html)
        return {"type": "lifespan.shutdown"}
    async def send(event):
        assert event["type"].endswith(".complete"), event
        events.append(event["type"])
    try:
        await app({"type": "lifespan"}, receive, send)
        assert events == ["lifespan.startup.complete", "lifespan.shutdown.complete"]
    finally:
        await app.aclose()

asyncio.run(main())
"""
"""Issue HTTP requests after startup acknowledgement and before shutdown."""


class TestLiveDocs(TestCase):
    """Check worker startup, cache restoration and audience isolation."""

    def _worker(self, root: Path, env: dict, boot: str) -> None:
        """Issue real ASGI requests from an independent process.

        Parameters
        ----------
        root : Path
            Temporary project shared by the workers.
        env : dict
            Environment variables passed to the child process.
        boot : str
            Startup mode identifying the worker's output files.

        Returns
        -------
        None
            Check the worker status and ensure the example action stayed idle.
        """
        framework = Path(__file__).resolve().parents[3]
        environment = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("OPENAPI_")
        }
        result = subprocess.run(  # noqa: S603 - trusted local test worker
            [sys.executable, "-B", "-c", _WORKER, str(framework), boot],
            cwd=root,
            env={**environment, "PYTHONUTF8": "1", **env},
            capture_output=True,
            encoding="utf-8",
            timeout=90,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((root / "invoked").exists())

    def testDocsRequireExplicitRegistration(self) -> None:
        """Keep health available without registering documentation by default.

        Returns
        -------
        None
            Check that health responds while both documentation paths are absent.
        """
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "live_routes.py").write_text(_ROUTES, encoding="utf-8")
            (root / "handlers.py").write_text(_HANDLER, encoding="utf-8")
            self._worker(root, {}, "disabled")

    def testProgrammaticMetadataAndApplicationIdentity(self) -> None:
        """Apply typed settings without a project template and restore on warm boot.

        Returns
        -------
        None
            Compare the cold and cached documents with the bootstrap settings.
        """
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "programmatic").touch()
            (root / "live_routes.py").write_text(_ROUTES, encoding="utf-8")
            (root / "handlers.py").write_text(_HANDLER, encoding="utf-8")
            for boot in ("cold", "warm"):
                self._worker(root, {"APP_ENV": "production"}, boot)
                document = json.loads((root / f"{boot}.json").read_bytes())
                validator("3.1.0").validate(document)
                self.assertEqual(document["openapi"], "3.1.0")
                self.assertEqual(
                    document["info"],
                    {
                        "title": "Reports",
                        "version": "4.5.0",
                        "summary": "Programmatic",
                    },
                )

    def testConfiguredDocsAfterStartupAndCacheRestore(self) -> None:
        """Expose internal endpoints only with explicit development debugging.

        Returns
        -------
        None
            Verify the HTML and JSON responses in separate HTTP workers.
        """
        for environment, debug in (
            ("development", True),
            ("development", False),
            ("production", True),
        ):
            internal = environment == "development" and debug
            expected = {"/api/open"}
            if internal:
                expected.update(("/api/example", "/api/staff"))
            with self.subTest(env=environment, dbg=debug), TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "live_routes.py").write_text(_ROUTES, encoding="utf-8")
                (root / "handlers.py").write_text(_HANDLER, encoding="utf-8")
                env = {
                    "APP_ENV": environment,
                    "APP_DEBUG": str(debug),
                    "APP_VERSION": "3.4.0-rc.1",
                }
                for boot in ("cold", "warm") if internal else ("cold",):
                    self._worker(root, env, boot)
                    document = json.loads((root / f"{boot}.json").read_bytes())
                    validator().validate(document)
                    self.assertEqual(document["openapi"], "3.2.1")
                    self.assertEqual(document["info"]["version"], "3.4.0-rc.1")
                    self.assertEqual(set(document["paths"]), expected)
                    operation = document["paths"]["/api/open"]["get"]
                    self.assertEqual(operation["security"], [])
                    html = (root / f"{boot}.html").read_text(encoding="utf-8")
                    self.assertIn('src="/favicon.ico"', html)
                    self.assertIn("swagger-ui-bundle.js", html)
                    self.assertIn('href="/openapi.json"', html)
                    self.assertIn('href="/_orionis/assets/default.css"', html)
                    for path in (
                        "/api/hidden",
                        "/api/open",
                        "/api/example",
                        "/api/staff",
                    ):
                        self.assertNotIn(path, html)
                    if boot == "warm":
                        cold = json.loads((root / "cold.json").read_bytes())
                        self.assertEqual(document, cold)

    def testOpenAPI31MetadataFromConfigAndCache(self) -> None:
        """Load a complete 3.1.0 Info Object in cold and warm workers.

        Returns
        -------
        None
            Verify the specification revision and all nested metadata fields.
        """
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_config(root)
            (root / "live_routes.py").write_text(_ROUTES, encoding="utf-8")
            (root / "handlers.py").write_text(_HANDLER, encoding="utf-8")
            env = {"APP_ENV": "production"}
            for boot in ("cold", "warm"):
                self._worker(root, env, boot)
                document = json.loads((root / f"{boot}.json").read_bytes())
                html = (root / f"{boot}.html").read_text(encoding="utf-8")
                self.assertIn(
                    "<title>API de Gestión Documental · Swagger UI</title>",
                    html,
                )
                validator("3.1.0").validate(document)
                self.assertEqual(document["openapi"], "3.1.0")
                self.assertEqual(set(document["paths"]), {"/api/open"})
                self.assertEqual(
                    document["info"],
                    {
                        "title": "API de Gestión Documental",
                        "version": "1.0.0",
                        "summary": "Servicios de gestión documental.",
                        "description": (
                            "API REST para la administración y consulta\n"
                            "de documentos electrónicos.\n"
                        ),
                        "termsOfService": "https://ejemplo.com/terminos",
                        "contact": {
                            "name": "Equipo de Desarrollo",
                            "url": "https://ejemplo.com/soporte",
                            "email": "soporte@ejemplo.com",
                        },
                        "license": {"name": "MIT", "identifier": "MIT"},
                    },
                )

    def testSwaggerBrowser(self) -> None:
        """Verify Swagger UI loads the served contract and submits a local request.

        Returns
        -------
        None
            Check the browser's schema fetch and local API response.
        """
        if not os.environ.get("ORIONIS_PLAYWRIGHT_CORE"):
            self.skipTest("Set ORIONIS_PLAYWRIGHT_CORE to run Chromium.")
        node = shutil.which("node")
        self.assertIsNotNone(node)
        script = Path(__file__).with_name("check_swagger.cjs")
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "live_routes.py").write_text(_ROUTES, encoding="utf-8")
            (root / "handlers.py").write_text(_HANDLER, encoding="utf-8")
            write_config(root)
            self._worker(root, {"APP_ENV": "production"}, "browser")
            result = subprocess.run(  # noqa: S603 - trusted browser fixture
                [node, str(script)],
                cwd=root,
                capture_output=True,
                encoding="utf-8",
                timeout=60,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
