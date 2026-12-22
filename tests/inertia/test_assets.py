# ruff: noqa: PT009, PT027
# Use unittest assertions and exercise internal contracts directly.
"""Exercise the release manifest boundary and development assets."""

import json
import tempfile
from pathlib import Path
from unittest import TestCase
from orionis.inertia.assets import load_assets


class TestAssets(TestCase):
    """Check output order, release selection and asset containment."""

    def setUp(self) -> None:
        """Build the smallest real Vite output tree with a shared chunk.

        Returns
        -------
        None
            Create the manifest, entry and shared resources in temporary storage.
        """
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.build = self.root / "public" / "build"
        self.manifest = self.build / ".vite" / "manifest.json"
        self.manifest.parent.mkdir(parents=True)
        self.output = {
            "resources/js/app.ts": {
                "isEntry": True,
                "file": "app.js",
                "css": ["app.css"],
                "imports": ["shared"],
                "dynamicImports": ["home"],
            },
            "shared": {
                "file": "shared.js",
                "css": ["lib.css", "app.css"],
                "imports": ["resources/js/app.ts"],
            },
            "home": {"file": "home.js"},
        }
        for name in ("app.js", "shared.js", "app.css", "lib.css", "home.js"):
            (self.build / name).touch()
        self.manifest.write_text(json.dumps(self.output), encoding="utf-8")

    def testStaticCycleAndDynamicIsolation(self) -> None:
        """Check deduplication, deterministic version and excluded lazy chunks.

        Returns
        -------
        None
            Compare the selected assets and versions across repeated reads.
        """
        assets = load_assets(self.root)
        self.assertTrue(assets.version)
        self.assertEqual(assets.version, load_assets(self.root).version)
        self.assertEqual(assets.tags.count("/build/app.css"), 1)
        self.assertLess(assets.tags.index("app.css"), assets.tags.index("lib.css"))
        self.assertLess(assets.tags.index("lib.css"), assets.tags.index("app.js"))
        self.assertIn("shared.js", assets.tags)
        self.assertNotIn("home.js", assets.tags)
        self.manifest.write_text(json.dumps(self.output, indent=4), encoding="utf-8")
        self.assertNotEqual(assets.version, load_assets(self.root).version)
        self.assertEqual(load_assets(self.root, version="build-7").version, "build-7")

    def testRejectUnsafeOrIncompleteBuild(self) -> None:
        """Reject invalid manifests and references outside the release.

        Returns
        -------
        None
            Check that missing or unsafe files invalidate the release.
        """
        with self.assertRaises(ValueError):
            load_assets(self.root, entry="missing.js")
        for bad in (
            "../x.js",
            "/x.js",
            "https://bad.test/a",
            "none.js",
            r"..\a",
            "%2e%2e/x",
        ):
            self.output["home"]["file"] = bad
            self.manifest.write_text(json.dumps(self.output), encoding="utf-8")
            with self.subTest(path=bad), self.assertRaises(ValueError):
                load_assets(self.root)
        self.manifest.write_text("{", encoding="utf-8")
        with self.assertRaises(ValueError):
            load_assets(self.root)
        self.manifest.unlink()
        with self.assertRaises(ValueError):
            load_assets(self.root)

    def testDevRequiresLoopbackAndDebug(self) -> None:
        """Admit only explicit local development with origin and port.

        Returns
        -------
        None
            Check the allowed origin and reject disabled or remote development.
        """
        local = "http://127.0.0.1:5173"
        with self.assertRaises(ValueError):
            load_assets(self.root, dev_origin=local)
        for bad in (
            "http://x.test:5173",
            local + "/index",
            local + "?q",
            "http://localhost",
            "http://a@localhost:4000",
        ):
            with self.subTest(origin=bad), self.assertRaises(ValueError):
                load_assets(self.root, debug=True, dev_origin=bad)
        assets = load_assets(self.root, debug=True, dev_origin=local)
        self.assertEqual(assets.version, "")
        self.assertLess(
            assets.tags.index("/@vite/client"),
            assets.tags.index("/resources/js/app.ts"),
        )
        react = load_assets(
            self.root, debug=True, dev_origin=local, entry="resources/js/app.tsx",
        )
        self.assertLess(
            react.tags.index("/@react-refresh"), react.tags.index("/@vite/client"),
        )
