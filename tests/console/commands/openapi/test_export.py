# ruff: noqa: PT009
# Keep the framework's native TestCase assertions.
"""Exercise the real CLI parser and contract writer with isolated application paths."""

import argparse
import io
import json
import os
import subprocess
import sys
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import dedent
from unittest.mock import Mock, patch

from orionis.console.commands.openapi.export import OpenApiExportCommand
from orionis.console.core.commands import CORE_COMMANDS
from orionis.http.routes.fluent import FluentRoute
from orionis.http.routes.entities.compiled_route import CompiledRoute
from orionis.http.routes.enums.route_types import RouteType
from orionis.test import TestCase


async def example() -> dict[str, int]:
    """Fail if export attempts to execute a handler.

    Returns
    -------
    dict[str, int]
        Declared success response for introspection only.

    Raises
    ------
    AssertionError
        On any invocation.
    """
    raise AssertionError


def _routes() -> dict:
    """Supply one compiled operation with an explicit public declaration.

    Returns
    -------
    dict
        Compiled route buckets accepted by the generator.
    """
    declared = FluentRoute("GET", "/products", example).document(
        visibility="public", security=(),
    )
    route = CompiledRoute(
        path="/products", method="GET", type=RouteType.FUNCTION,
        action={"module": __name__, "function": "example"}, kind="api",
        name="products", regex=None, segment_count=1,
        documentation=declared.export()["documentation"],
    )
    return {"GET": {"static": {route.path: route}, "dynamic": []}}


class TestExportCommand(TestCase):
    """Verify status codes, contract integrity, caching and private reporting."""

    def setUp(self) -> None:
        """Create per-test application paths and a fresh route loader.

        Returns
        -------
        None
            Register cleanup of all generated artifacts.
        """
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        private = self.root / "private"
        self.directory = private / "openapi" / "internal"
        self.output = self.directory / "openapi.json"
        self.app = Mock()
        paths = {"root": self.root, "storage_app_private": private}
        self.app.path.side_effect = paths.get
        self.app.config.side_effect = {"app.name": "Catálogo"}.get
        self.loader = Mock()
        self.loader.load.return_value = _routes()

    async def _run(self, *args: str) -> int:
        """Parse arguments and capture the real command output.

        Parameters
        ----------
        *args : str
            Tokens after the command signature.

        Returns
        -------
        int
            CLI exit status produced by the command.
        """
        parser = argparse.ArgumentParser(allow_abbrev=False)
        command = OpenApiExportCommand()
        for arg in command.arguments:
            arg.addToParser(parser)
        command.setArguments(vars(parser.parse_args(args)))
        with redirect_stdout(io.StringIO()) as output:
            result = await command.handle(self.app, self.loader)
        self.log = output.getvalue()
        return result

    async def testPrivateInventoryAndReproducibleCheck(self) -> None:
        """Check deterministic bytes, UTF-8, diagnostics and stale detection.

        Returns
        -------
        None
            Assert checks never create or rewrite their reference.
        """
        self.assertEqual(CORE_COMMANDS.count(OpenApiExportCommand), 1)
        self.assertEqual(await self._run("--check"), 1)
        self.assertIn("OAS008", self.log)
        self.assertFalse(self.directory.exists())
        self.loader.load.reset_mock()
        self.assertEqual(await self._run("--report"), 0, self.log)
        self.loader.load.assert_called_once_with()
        data = self.output.read_bytes()
        doc = json.loads(data)
        self.assertEqual(doc["openapi"], "3.2.1")
        self.assertEqual(doc["info"], {"title": "Catálogo", "version": "0.0.0"})
        self.assertNotIn("servers", doc)
        self.assertNotIn("diagnostics", doc)
        self.assertEqual(
            data,
            (json.dumps(doc, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
            .encode("utf-8"),
        )
        report = json.loads((self.directory / "report.json").read_bytes())
        self.assertEqual(report["selected"], 1)
        self.assertEqual(await self._run("--check"), 0)
        self.assertEqual(
            await self._run("--check", "--report", "--title", "Changed"), 1,
        )
        report = json.loads((self.directory / "report.json").read_bytes())
        self.assertEqual(report["by_code"]["OAS008"], 1)
        self.assertEqual(self.output.read_bytes(), data)

    async def testStrictEmptyAndPublicSelection(self) -> None:
        """Preserve a valid public reference on empty or invalid exports.

        Returns
        -------
        None
            Exercise relative and absolute output, server URLs and strict mode.
        """
        args = [
            "--audience", "public", "--api-version", "1.0.0", "--title", "Empresas",
            "--server", "https://api.example.test/v1",
            "--output", "contracts/openapi.json", "--report",
        ]
        self.assertEqual(await self._run(*args), 0, self.log)
        contract = self.root / "contracts/openapi.json"
        data = contract.read_bytes()
        self.assertEqual(
            json.loads(data)["servers"], [{"url": "https://api.example.test/v1"}],
        )
        self.assertFalse((contract.parent / "report.json").exists())
        self.assertTrue((self.directory.parent / "public/report.json").exists())
        self.loader.load.return_value = {}
        self.assertEqual(await self._run(*args), 1)
        self.assertIn("OAS008", self.log)
        self.assertEqual(contract.read_bytes(), data)
        self.assertEqual(await self._run("--strict"), 1)
        self.assertFalse(self.output.exists())
        self.assertEqual(await self._run("--output", str(self.output)), 0)
        self.assertEqual(json.loads(self.output.read_bytes())["paths"], {})

    async def testRejectUnsafeOptionsBeforeLoading(self) -> None:
        """Reject unsafe or incompatible options without touching the loader.

        Returns
        -------
        None
            Ensure credentials and query values stay out of diagnostics.
        """
        cases = [
            ("--server", value) for value in (
                "https://user:canary@example.test", "https://api.test?key=canary",
                "https://example.test/#canary", "https://x:70000/",
                "ftp://x/", "https://", "//other.test/", "https://wrong host",
                "/api/../other", "/x%0acanary", "http://[::1", "http://x\\y",
            )
        ]
        cases.extend([
            ("--audience", "public"), ("--check", "--ui-assets", "local"),
            ("--api-version", " "), ("--title", ""), ("--output", ""),
            ("--output", "../outside.json"),
            ("--output", "https://canary@example.test/spec.json"),
            ("--output", "assets/contract.json", "--ui-assets", "assets"),
            ("--output", str(self.directory.parent / "public/report.json")),
            ("--output", str(self.directory / "report.json"), "--report"),
        ])
        for flags in cases:
            with self.subTest(flags=flags):
                self.assertEqual(await self._run(*flags), 2)
                self.assertNotIn("canary", self.log)
        self.loader.load.assert_not_called()
        self.assertFalse(self.directory.exists())

    async def testFailedLoadsWritesAndAssetsPreserveContract(self) -> None:
        """Keep the previous file and remove incomplete writes after failure.

        Returns
        -------
        None
            Confirm status three and that no sensitive exception text leaks.
        """
        self.directory.mkdir(parents=True)
        self.output.write_bytes(b"previous")
        self.loader.load.side_effect = RuntimeError("private-canary")
        self.assertEqual(await self._run(), 3)
        self.assertNotIn("private-canary", self.log)
        self.loader.load.side_effect = None
        self.assertEqual(await self._run("--ui-assets", "missing"), 3)
        with patch.object(Path, "replace", side_effect=PermissionError):
            self.assertEqual(await self._run(), 3)
        self.assertEqual(self.output.read_bytes(), b"previous")
        self.assertEqual(list(self.directory.iterdir()), [self.output])

    async def testReserveTheOtherAudienceDirectory(self) -> None:
        """Reject cross-audience paths before starting a build or a check.

        Returns
        -------
        None
            Protect both default directories, including nested site outputs.
        """
        public = self.directory.with_name("public")
        selected = ("--audience", "public", "--api-version", "1.0")
        for flags, folder in (((), public), (selected, self.directory)):
            for relative in ("openapi.json", "openapi-site/openapi.json", "v1/x.json"):
                with self.subTest(folder=folder, relative=relative):
                    output = str(folder / relative)
                    self.assertEqual(await self._run(*flags, "--output", output), 2)
                    self.assertEqual(
                        await self._run(*flags, "--output", output, "--check"), 2,
                    )
        self.loader.load.assert_not_called()
        self.assertFalse(self.directory.parent.exists())

    async def testKeepManagedViewersSeparateFromStandaloneFiles(self) -> None:
        """Reject overwrites inside viewers and across their paired contracts.

        Returns
        -------
        None
            Check that unrelated destinations and same-audience updates work.
        """
        (self.root / "assets").mkdir()
        flags = ("--output", "contracts/approved.json")
        assets = ("--ui-assets", "assets")
        public = ("--audience", "public", "--api-version", "1.0")
        contract = self.root / "contracts/approved.json"
        viewer = contract.with_name("approved-site")
        with patch("orionis.http.openapi.site._ASSETS", {}):
            self.assertEqual(await self._run(*public, *flags, *assets), 0)
            approved = contract.read_bytes()
            self.assertEqual(await self._run(*flags, *assets), 2)
            self.assertEqual(await self._run(*flags), 2)
            self.assertEqual(await self._run(*public, *flags, "--check"), 0)
            self.assertEqual(await self._run(*public, *flags, *assets), 0)
            for relative in ("openapi.json", "index.html", "extra/data.json"):
                with self.subTest(relative=relative):
                    output = str(viewer / relative)
                    self.assertEqual(await self._run("--output", output), 2)
                    self.assertEqual(await self._run(*public, "--output", output), 2)
        self.assertFalse((viewer / "extra").exists())
        self.assertEqual(contract.read_bytes(), approved)
        self.assertEqual((viewer / "openapi.json").read_bytes(), approved)
        custom = self.root / "custom-site"
        custom.mkdir()
        (custom / "index.html").write_bytes(b"Unrelated")
        (custom / "initializer.js").touch()
        self.assertEqual(await self._run("--output", "custom-site/data.json"), 0)

    async def testSensitiveMetadataNeverReachesOutput(self) -> None:
        """Reject credentials in metadata without exposing them in diagnostics.

        Returns
        -------
        None
            Verify existing artifacts survive and reports contain no secrets.
        """
        self.directory.mkdir(parents=True)
        self.output.write_bytes(b"approved")
        result = await self._run("--report", "--title", "Bearer canary-test-value")
        self.assertEqual(result, 1)
        self.assertIn("OAS007", self.log)
        self.assertNotIn("canary-test-value", self.log)
        self.assertNotIn(
            b"canary-test-value", (self.directory / "report.json").read_bytes(),
        )
        self.assertEqual(self.output.read_bytes(), b"approved")

    def testColdAndWarmCommandInIndependentProcesses(self) -> None:
        """Discover a real command and compare the contract after cache restore.

        Returns
        -------
        None
            Check lazy imports, command and route caches, and action resolution.
        """
        api = self.root / "api.py"
        source = dedent("""\
            from typing import TypedDict
            from orionis.support.facades import Route

            class Found(TypedDict):
                count: int

            async def search() -> Found:
                raise AssertionError("Export called a handler")

            async def other() -> dict[str, str]:
                raise AssertionError("Export called a handler")

            Route.query("/lookup", search).document(
                visibility="public", security=(),
            )
            Route.get("/other", other).document(visibility="public", security=())
        """)
        api.write_text(source, encoding="utf-8")
        script = dedent("""\
            import asyncio, sys
            from pathlib import Path
            sys.path.insert(1, sys.argv[1])
            from orionis.foundation.application import Application
            from orionis.console.core.commands import CORE_COMMANDS

            async def main():
                app = Application(base_path=Path.cwd())
                app.compile(path="cache", invalidation_paths=["api.py"])
                app.withRouting(api="api.py").create()
                try:
                    assert "orionis.http.openapi.builder" not in sys.modules
                    assert "orionis.http.openapi.site" not in sys.modules
                    return await app.handleCommand(sys.argv[2:])
                finally:
                    await app.aclose()

            sys.exit(asyncio.run(main()))
        """)
        flags = [
            "openapi:export", "--audience", "public", "--api-version", "1.0.0",
            "--title", "Empresas", "--output", "contracts/openapi.json",
        ]
        framework = Path(__file__).resolve().parents[4]
        contract = self.root / "contracts/openapi.json"
        def run(*extra: str, seed: str = "17", expected: int = 0) -> dict:
            """Return the contract left on disk by an isolated process."""
            result = subprocess.run(  # noqa: S603 - local fixture and interpreter
                [sys.executable, "-B", "-c", script, str(framework), *flags, *extra],
                cwd=self.root, capture_output=True, check=False, text=True,
                timeout=60, env={**os.environ, "PYTHONHASHSEED": seed},
            )
            self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
            return json.loads(contract.read_bytes())

        cold = run()
        self.assertIn("query", cold["paths"]["/lookup"])
        self.assertIn("Found", cold["components"]["schemas"])
        self.assertEqual(run("--check", seed="41"), cold)
        changed = source.replace("-> Found:", "-> dict[str, float]:")
        api.write_text(changed, encoding="utf-8")
        self.assertEqual(run("--check", expected=1), cold)
        hidden = source.replace('visibility="public"', 'visibility="hidden"', 1)
        api.write_text(hidden, encoding="utf-8")
        updated = run()
        self.assertEqual(set(updated["paths"]), {"/other"})
        self.assertNotIn("Found", json.dumps(updated))
