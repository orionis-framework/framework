# ruff: noqa: PT009, PT027
# Keep the framework's native TestCase assertions.
"""Verify the offline viewer and safe promotion of the complete directory."""

import json
import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from orionis.http.default import responses
from orionis.http.openapi.reference import _generate
from orionis.http.openapi.site import stage_site
from orionis.http.routes.route_compiler import RouteCompiler
from orionis.test import TestCase
from tests.http.openapi.test_builder import PreviewController, Settings, api


def _sample() -> bytes:
    """Encode recursive references, authentication and a QUERY request.

    Returns
    -------
    bytes
        Test document consumed by the browser.
    """
    node = {"$ref": "#/components/schemas/Tree"}
    tree = {
        "type": "object",
        "properties": {
            "name": {"type": "string"},
            "children": {"type": "array", "items": node},
        },
    }
    success = {"200": {"description": "Success"}}
    content = {
        "application/json": {
            "schema": node,
            "examples": {"person": {"value": {"name": "Ada", "children": []}}},
        },
    }
    return json.dumps({
        "openapi": "3.2.1",
        "info": {"title": "Forest", "version": "1.0"},
        "servers": [{"url": "https://external.test/api"}],
        "paths": {
            "/tree": {
                "get": {"security": [{"token": []}], "responses": success},
                "query": {"requestBody": {"content": content}, "responses": success},
            },
        },
        "components": {
            "schemas": {"Tree": tree},
            "securitySchemes": {"token": {"type": "http", "scheme": "bearer"}},
        },
    }).encode()


class TestStaticSite(TestCase):
    """Keep previous sites, local licenses and read-only settings intact."""

    def testInvalidAssetsCannotReplaceExistingDirectory(self) -> None:
        """Reject absent or altered resources before moving a destination.

        Returns
        -------
        None
            Verify that unrelated output and contract files survive.
        """
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "api.json"
            site = root / "api-site"
            site.mkdir()
            old = site / "index.html"
            old.write_bytes(b"previous")
            output.write_bytes(b"approved")
            for changed in (False, True):
                if changed:
                    (root / "swagger-ui-bundle.js").write_bytes(b"tampered")
                with self.assertRaises(OSError), stage_site(root, output, _sample()):
                    self.fail("Invalid assets were accepted.")
                self.assertEqual(output.read_bytes(), b"approved")
                self.assertEqual(old.read_bytes(), b"previous")

    def testReadOnlyAssetsAndRollback(self) -> None:
        """Verify allowlisting, local CSP, clean updates and paired rollback.

        Returns
        -------
        None
            Assert a failed update never leaves the wrong contract installed.
        """
        with (
            TemporaryDirectory() as tmp,
            patch("orionis.http.openapi.site._ASSETS", {}),
        ):
            root = Path(tmp)
            output = root / "api.json"
            (root / "unrelated.js").write_bytes(b"unexpected")
            site = root / "api-site"
            with stage_site(root, output, b"one"):
                self.assertFalse((site / "unrelated.js").exists())
                index = (site / "index.html").read_text()
                self.assertIn("default-src 'none'", index)
                self.assertNotIn("http:", index)
                self.assertNotIn("https:", index)
                script = (site / "initializer.js").read_text()
                for setting in (
                    "supportedSubmitMethods: []", "queryConfigEnabled: false",
                    "persistAuthorization: false", 'validatorUrl: "none"',
                    'mode: "same-origin"', 'redirect: "error"',
                ):
                    self.assertIn(setting, script)
            with stage_site(root, output, b"two"):
                self.assertEqual((site / "openapi.json").read_bytes(), b"two")
            with self.assertRaises(OSError), stage_site(root, output, b"three"):
                raise OSError
            self.assertEqual((site / "openapi.json").read_bytes(), b"two")
            unexpected = site / "custom.txt"
            unexpected.write_text("custom")
            with self.assertRaises(OSError), stage_site(root, output, b"four"):
                self.fail("Unmanaged content must not be replaced.")
            self.assertEqual(unexpected.read_text(), "custom")

    def testLiveReferenceInBrowser(self) -> None:
        """Verify the HTTP reference, shared assets, filtering and offline download."""
        playwright = os.getenv("ORIONIS_PLAYWRIGHT_CORE")
        if not playwright:
            self.skipTest("Set ORIONIS_PLAYWRIGHT_CORE to run Chromium.")
        routes = [
            api("POST", "/companies/{company_id:int}", [PreviewController, "preview"]),
            api("QUERY", "/items").document(
                summary="</script><script>throw new Error('unsafe')</script>",
            ),
        ]
        table, _ = RouteCompiler().compile([r.export() for r in routes], None)
        result = _generate(Settings(), table, "internal", "Catalog", "en")
        self.assertIsNotNone(result)
        script = Path(__file__).with_name("check_reference.cjs")
        assets = Path(responses.__file__).with_name("assets")
        subprocess.run(  # noqa: S603 - trusted local test
            [shutil.which("node"), script, playwright, assets],
            input=json.dumps({
                "html": result.page.decode(),
                "policy": result.policy,
                "contract": json.loads(result.document),
            }).encode(),
            check=True,
            timeout=35,
        )

    def testOfflineBrowser(self) -> None:
        """Render QUERY and examples with the pinned UI in an isolated browser.

        Returns
        -------
        None
            Verify a same-origin, read-only site when local tooling is available.
        """
        assets = os.getenv("ORIONIS_SWAGGER_UI_DIST")
        playwright = os.getenv("ORIONIS_PLAYWRIGHT_CORE")
        if not assets or not playwright:
            self.skipTest("Set ORIONIS_SWAGGER_UI_DIST and ORIONIS_PLAYWRIGHT_CORE.")
        with TemporaryDirectory() as tmp:
            output = Path(tmp) / "api.json"
            site = Path(tmp) / "api-site"
            with stage_site(Path(assets), output, _sample()):
                self.assertEqual((site / "openapi.json").read_bytes(), _sample())
            script = Path(__file__).with_name("check_site.cjs")
            subprocess.run(  # noqa: S603 - trusted browser fixture, no shell
                [shutil.which("node"), script, site, playwright],
                check=True, timeout=35,
            )
