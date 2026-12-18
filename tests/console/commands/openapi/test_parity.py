# ruff: noqa: PT009
# Use Orionis TestCase assertions for process and inventory comparisons.
"""Compare the CLI inventory with a real, independently booted ASGI application."""

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import dedent
from orionis.test import TestCase

_STARTUP = """
import asyncio
import json
import sys
from pathlib import Path
sys.path.insert(1, sys.argv[1])
from orionis.foundation.application import Application
from orionis.foundation.enums.lifespan import Lifespan
from orionis.foundation.enums.runtimes import Runtime
from orionis.http.routes.loader import RouteLoader
from hooks import common, exclusive

async def main():
    app = Application(base_path=Path.cwd())
    app.withRouting(api=["first.py", "second.py"]).create()
    app.on(Lifespan.STARTUP, common)
    app.on(Lifespan.STARTUP, exclusive, runtime=Runtime.HTTP)
    try:
        if sys.argv[2] == "cli":
            return await app.handleCommand(["openapi:export", "--output", "api.json"])
        events = iter(["lifespan.startup", "lifespan.shutdown"])
        async def receive():
            return {"type": next(events)}
        async def send(event):
            assert event["type"].endswith(".complete"), event
            if event["type"] == "lifespan.startup.complete":
                assert "orionis.http.openapi.builder" not in sys.modules
                assert "orionis.http.openapi.site" not in sys.modules
                loader = await app.build(RouteLoader)
                routes = [
                    [r.method, r.path] for bucket in loader.load().values()
                    for r in [*bucket["static"].values(), *bucket["dynamic"]]
                    if r.path.startswith("/inventory/")
                ]
                Path("http.json").write_text(json.dumps(routes), encoding="utf-8")
        await app({"type": "lifespan"}, receive, send)
    finally:
        await app.aclose()

sys.exit(asyncio.run(main()))
"""


class TestInventoryParity(TestCase):
    """Exercise multiple files, shared hooks and deliberately divergent startup."""

    def testHttpOnlyCallbackIsTheOnlyDifference(self) -> None:
        """Compare actual route sets with neither process reusing the other's cache.

        Returns
        -------
        None
            The test fails on either a missing shared or an extra CLI operation.
        """
        framework = Path(__file__).resolve().parents[4]
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "hooks.py").write_text(
                dedent("""\
                from orionis.support.facades import Route

                async def handler() -> dict[str, int]:
                    raise AssertionError("The inventory must not invoke this action")

                def common():
                    route = Route.get("/inventory/shared", handler)
                    route.document(visibility="internal")

                def exclusive():
                    route = Route.get("/inventory/http-only", handler)
                    route.document(visibility="internal")
            """),
                encoding="utf-8",
            )
            for file, method in (("first", "get"), ("second", "query")):
                (root / f"{file}.py").write_text(
                    "from orionis.support.facades import Route\n"
                    "from hooks import handler\n"
                    f'Route.{method}("/inventory/{file}", handler)\n',
                    encoding="utf-8",
                )
            for runtime in ("cli", "http"):
                result = subprocess.run(  # noqa: S603 - known temporary application
                    [sys.executable, "-B", "-c", _STARTUP, str(framework), runtime],
                    cwd=root,
                    env={**os.environ, "PYTHONUTF8": "1"},
                    capture_output=True,
                    encoding="utf-8",
                    timeout=90,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            actual = json.loads((root / "http.json").read_bytes())
            paths = json.loads((root / "api.json").read_bytes())["paths"]
            http = {tuple(key) for key in actual}
            cli = {
                (verb.upper(), url) for url, verbs in paths.items() for verb in verbs
            }
            self.assertEqual(
                cli,
                {
                    ("GET", "/inventory/first"),
                    ("QUERY", "/inventory/second"),
                    ("GET", "/inventory/shared"),
                },
            )
            self.assertEqual(http, cli | {("GET", "/inventory/http-only")})
