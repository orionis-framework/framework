# ruff: noqa: PT009
# Use Orionis TestCase assertions for isolated applications.
"""Exercise the live documentation endpoint during a real HTTP lifespan."""

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from orionis.test import TestCase


_ROUTES = """
from handlers import example
from orionis.support.facades import Route

Route.get("/api/example", example)
Route.get("/api/staff", example).document(visibility="internal")
Route.get("/api/hidden", example).document(visibility="hidden")
Route.get("/api/open", example).document(visibility="public", security=())
"""
"""Register default, internal, hidden and explicitly public API operations."""

_HANDLER = """
from pathlib import Path

async def example() -> dict[str, int]:
    Path("invoked").touch()
    raise AssertionError("Documentation invoked a route action")
"""
"""Keep the action importable independently of the route registration file."""

_WORKER = """
import asyncio
import sys
from pathlib import Path
sys.path.insert(1, sys.argv[1])
from orionis import Application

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
    return b"".join(chunk["body"] for chunk in chunks)

async def main():
    app = Application(base_path=Path.cwd())
    app.compile(path="cache", invalidation_paths=["live_routes.py", "handlers.py"])
    if sys.argv[2] == "disabled":
        app.withRouting(api="live_routes.py")
    else:
        app.withRouting(api="live_routes.py", docs="/docs")
    app.create()
    events = []
    async def receive():
        if not events:
            return {"type": "lifespan.startup"}
        await get(app, "/up", b"application/json")
        assert "orionis.http.openapi.builder" not in sys.modules
        if sys.argv[2] == "disabled":
            await get(app, "/docs", b"application/json", 404)
            assert "orionis.http.openapi.builder" not in sys.modules
            return {"type": "lifespan.shutdown"}
        html = await get(app, "/docs", b"text/html")
        assert b"<html" in html.lower()
        document = await get(app, "/docs", b"application/json")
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
        """Issue real ASGI requests from an independent process."""
        framework = Path(__file__).resolve().parents[4]
        result = subprocess.run(  # noqa: S603 - trusted local test worker
            [sys.executable, "-B", "-c", _WORKER, str(framework), boot],
            cwd=root, env={**os.environ, "PYTHONUTF8": "1", **env},
            capture_output=True, encoding="utf-8", timeout=90, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((root / "invoked").exists())

    def testDocsRequireExplicitRegistration(self) -> None:
        """Keep health available without registering documentation by default."""
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "live_routes.py").write_text(_ROUTES, encoding="utf-8")
            (root / "handlers.py").write_text(_HANDLER, encoding="utf-8")
            self._worker(root, {}, "disabled")

    def testConfiguredDocsAfterStartupAndCacheRestore(self) -> None:
        """Expose internal endpoints only with explicit development debugging.

        Returns
        -------
        None
            Verify the negotiated responses in separate HTTP workers.
        """
        for environment, debug in (
            ("development", True), ("development", False), ("production", True),
        ):
            internal = environment == "development" and debug
            expected = {"/api/open"}
            if internal:
                expected.update(("/api/example", "/api/staff"))
            with self.subTest(env=environment, dbg=debug), TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "live_routes.py").write_text(_ROUTES, encoding="utf-8")
                (root / "handlers.py").write_text(_HANDLER, encoding="utf-8")
                env = {"APP_ENV": environment, "APP_DEBUG": str(debug)}
                for boot in (("cold", "warm") if internal else ("cold",)):
                    self._worker(root, env, boot)
                    document = json.loads((root / f"{boot}.json").read_bytes())
                    self.assertEqual(document["openapi"], "3.2.1")
                    self.assertEqual(set(document["paths"]), expected)
                    operation = document["paths"]["/api/open"]["get"]
                    self.assertEqual(operation["security"], [])
                    html = (root / f"{boot}.html").read_text(encoding="utf-8")
                    self.assertIn('src="/favicon.ico"', html)
                    self.assertIn('href="/_orionis/assets/default.css"', html)
                    for path in (
                        "/api/hidden", "/api/open", "/api/example", "/api/staff",
                    ):
                        self.assertEqual(path in html, path in expected, path)
                    if boot == "warm":
                        cold = json.loads((root / "cold.json").read_bytes())
                        self.assertEqual(document, cold)
