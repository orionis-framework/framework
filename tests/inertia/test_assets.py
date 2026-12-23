# ruff: noqa: PT009, PT027
# Use unittest assertions and exercise internal contracts directly.
"""Exercise the release manifest boundary and development assets."""

import json
import os
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from orionis.http.responses import FileResponse
from orionis.inertia.client.assets import load_assets
from orionis.inertia.client.static import file_response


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
        # Match the canonical application root even with Windows 8.3 aliases.
        self.root = Path(directory.name).resolve()
        self.build = self.root / "storage/app/public/build"
        self.build.mkdir(parents=True)
        self.manifest = self.root / "storage/inertia/client/manifest.json"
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
        self.assertEqual(assets.build, self.build)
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

    def testIndexOnlyDeclaredOutputs(self) -> None:
        """Keep lazy chunks and imported media in the immutable client index.

        Returns
        -------
        None
            Verify reuse of the validated manifest without publishing other files.
        """
        folder = self.build / "assets" / "icons"
        folder.mkdir(parents=True)
        (folder / "star.png").touch()
        (folder / "private.png").touch()
        self.output["home"]["assets"] = ["assets/icons/star.png"]
        self.manifest.write_text(json.dumps(self.output), encoding="utf-8")
        assets = load_assets(self.root)
        self.assertIsInstance(assets.files, frozenset)
        self.assertEqual(
            assets.files,
            {
                "app.js",
                "app.css",
                "shared.js",
                "lib.css",
                "home.js",
                "assets/icons/star.png",
            },
        )
        self.assertNotIn("star.png", assets.tags)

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

    def testCustomManifestUsesTheSamePublicDisk(self) -> None:
        """Resolve a relocated private manifest independently of the asset path.

        Returns
        -------
        None
            Preserve the browser URLs and require every declared public file.
        """
        name = "storage/releases/manifest.json"
        manifest = self.root / name
        manifest.parent.mkdir(parents=True)
        self.manifest.rename(manifest)
        assets = load_assets(self.root, manifest=name)
        self.assertEqual(assets.build, self.build)
        self.assertIn("/build/app.js", assets.tags)
        self.assertIn("home.js", assets.files)
        (self.build / "home.js").unlink()
        with self.assertRaises(ValueError):
            load_assets(self.root, manifest=name)

    def testRejectPublicManifest(self) -> None:
        """Refuse a valid manifest anywhere on the public disk.

        Returns
        -------
        None
            Keep the manifest private even when it sits beside the build folder.
        """
        for directory in (self.build, self.build.parent):
            path = directory / "manifest.json"
            path.write_bytes(self.manifest.read_bytes())
            name = path.relative_to(self.root).as_posix()
            with self.subTest(path=name), self.assertRaises(ValueError):
                load_assets(self.root, manifest=name)

    def testRejectAmbiguousOrOversizedManifests(self) -> None:
        """Verify byte limits and reject duplicate chunk names or properties.

        Returns
        -------
        None
            Prevent silent replacement of fields during JSON decoding.
        """
        size = self.manifest.stat().st_size
        with patch("orionis.vite.assets.manifest._MAX_MANIFEST_BYTES", size):
            self.assertIn("app.js", load_assets(self.root).files)
            with self.manifest.open("ab") as stream:
                stream.write(b" ")
            with self.assertRaisesRegex(ValueError, "byte limit"):
                load_assets(self.root)
        for ambiguous in (
            '{"file":"shared.js", "file":"app.js", "isEntry":true}',
            '{"file":"app.js", "isEntry":false, "isEntry":true}',
        ):
            self.manifest.write_text(
                '{"resources/js/app.ts":' + ambiguous + "}",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "Duplicate key"):
                load_assets(self.root)

    def testRejectRedirectedReleaseInputs(self) -> None:
        """Refuse redirected manifest files and hidden outputs in the same build.

        Returns
        -------
        None
            Apply the same containment policy during startup and delivery.
        """
        inputs = (
            self.build.parent,
            self.build,
            self.manifest.parent,
            self.manifest,
            self.build / "home.js",
        )
        for path in inputs:
            for method in ("is_symlink", "is_junction"):
                with (
                    self.subTest(path=path, redirect=method),
                    patch.object(
                        Path,
                        method,
                        autospec=True,
                        side_effect=lambda item, target=path: item == target,
                    ),
                    self.assertRaises(ValueError),
                ):
                    load_assets(self.root)
        if os.name != "nt":
            hidden = self.build / ".private"
            hidden.write_bytes(b"private")
            script = self.build / "app.js"
            script.unlink()
            script.symlink_to(hidden)
            with self.assertRaises(ValueError):
                load_assets(self.root)
            self.assertEqual(file_response(script, "*").getStatusCode(), 404)

    def testRejectWrongChunkTypes(self) -> None:
        """Require browser modules and stylesheet links to match Vite outputs.

        Returns
        -------
        None
            Exclude unrelated documents from the HTML entry and preload tags.
        """
        for key, field, value in (
            ("resources/js/app.ts", "file", "app.css"),
            ("resources/js/app.ts", "css", ["shared.js"]),
            ("shared", "file", "lib.css"),
        ):
            output = {**self.output, key: {**self.output[key], field: value}}
            self.manifest.write_text(json.dumps(output), encoding="utf-8")
            with self.subTest(field=field, key=key), self.assertRaises(ValueError):
                load_assets(self.root)

    def testEncodeEntryAndChunkUrls(self) -> None:
        """Escape URL components in both local scripts and production styles.

        Returns
        -------
        None
            Preserve Unicode and reserved characters without adding attributes.
        """
        tags = load_assets(
            self.root,
            entry='resources/js/a" data-other="tool.ts',
            debug=True,
            dev_origin="http://127.0.0.1:5173",
        ).tags
        self.assertIn('a%22%20data-other%3D%22tool.ts"', tags)
        self.assertNotIn(" data-other=", tags)
        sheet = "café & theme.css"
        (self.build / sheet).touch()
        self.output["shared"]["css"] = [sheet]
        self.manifest.write_text(json.dumps(self.output), encoding="utf-8")
        self.assertIn("caf%C3%A9%20%26%20theme.css", load_assets(self.root).tags)

    def testLocalResponseChecksFileBeforeCacheValidation(self) -> None:
        """Honor cache validators only for present, allowed browser resources.

        Returns
        -------
        None
            Verify weak validators, type restrictions and isolated SVG responses.
        """
        path = self.build / "logo.svg"
        path.write_bytes(b"<svg/>")
        response = file_response(path, "")
        self.assertIsInstance(response, FileResponse)
        headers = dict(response.getStringHeaders())
        self.assertEqual(headers["x-content-type-options"], "nosniff")
        self.assertIn("sandbox", headers["content-security-policy"])
        tag = headers["etag"].removeprefix("W/")
        for condition in ("*", tag, f'"stale", W/{tag}'):
            with self.subTest(condition=condition):
                self.assertEqual(file_response(path, condition).getStatusCode(), 304)
        for condition in ("W/*", '"stale"', '"stale", *'):
            with self.subTest(condition=condition):
                self.assertEqual(file_response(path, condition).getStatusCode(), 200)
        path.unlink()
        self.assertEqual(file_response(path, "*").getStatusCode(), 404)
        path.mkdir()
        self.assertEqual(file_response(path, "*").getStatusCode(), 404)
        for name in ("app.js.map", "page.html", "client.py"):
            file = self.build / name
            file.touch()
            self.assertEqual(file_response(file, "*").getStatusCode(), 404)

    def testDeclineHardLinkedAssetsAfterStartup(self) -> None:
        """Reject a public asset replaced with a link to another file.

        Returns
        -------
        None
            Withhold the file and its validators after a rebuild.
        """
        assets = load_assets(self.root)
        self.assertIn("app.js", assets.files)
        private = self.root / "private.js"
        private.write_bytes(b"private")
        script = self.build / "app.js"
        script.unlink()
        script.hardlink_to(private)
        for condition in ("", "*"):
            response = file_response(script, condition)
            self.assertEqual(response.getStatusCode(), 404)
            self.assertFalse(response.hasHeader("ETag"))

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
        self.assertFalse(assets.files)
        self.assertEqual(assets.version, "")
        self.assertLess(
            assets.tags.index("/@vite/client"),
            assets.tags.index("/resources/js/app.ts"),
        )
        react = load_assets(
            self.root,
            debug=True,
            dev_origin=local,
            entry="resources/js/app.tsx",
        )
        self.assertLess(
            react.tags.index("/@react-refresh"),
            react.tags.index("/@vite/client"),
        )
