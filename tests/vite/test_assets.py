# ruff: noqa: PT009, PT027
# Run these tests with the standard unittest runner and its assertion helpers.
"""Verify Vite URL resolution, asset tags and request-scoped snapshots."""

import asyncio
import hashlib
import json
import os
import tempfile
import time
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

from markupsafe import Markup

from orionis.vite import Vite, ViteConfig, ViteError, VitePaths
from orionis.vite import vite as vite_module
from orionis.vite.assets.manifest import validate_outputs
from orionis.vite.assets.paths import ApplicationVitePaths


class AssetsTest(unittest.IsolatedAsyncioTestCase):
    """
    Exercise development and production assets in temporary projects.

    Attributes
    ----------
    root : pathlib.Path
        Temporary project directory.
    paths : ``VitePaths``
        Isolated development and production locations.
    manifest : pathlib.Path
        Manifest file used by simulated builds.
    """

    def setUp(self) -> None:
        """
        Create isolated marker and manifest directories.

        Returns
        -------
        None
            Store paths for the current test and schedule cleanup.
        """
        # Match the canonical application root even with Windows 8.3 aliases.
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.paths = VitePaths(
            root=self.root,
            public_path=self.root / "public",
            public_url="/static",
            hot_file=self.root / "storage/framework/vite.hot",
            development=True,
        )
        self.manifest = self.paths.public_path / "build/.vite/manifest.json"
        self.manifest.parent.mkdir(parents=True)
        self.paths.hot_file.parent.mkdir(parents=True)

    def build(self, chunks: dict) -> str:
        """
        Write a test manifest and calculate its version.

        Parameters
        ----------
        chunks : dict
            Manifest records keyed by source path.

        Returns
        -------
        str
            SHA-256 digest of the bytes written to disk.
        """
        data = json.dumps(chunks).encode()
        self.manifest.write_bytes(data)
        return hashlib.sha256(data).hexdigest()

    def dev(self, entries: list[str] | None = None, **overrides: object) -> None:
        """
        Write a development marker with optional metadata overrides.

        Parameters
        ----------
        entries : list[str] or None, optional
            Published entry paths or None for the default script.
        **overrides : object
            Replacement fields for the test scenario.

        Returns
        -------
        None
            Create or replace the marker in the temporary project.
        """
        marker = {
            "schema": 1,
            "instance": "test-server",
            "baseUrl": "http://localhost:5173/custom/",
            "entries": ["entries/app.js"] if entries is None else entries,
            **overrides,
        }
        self.paths.hot_file.write_text(json.dumps(marker), encoding="utf-8")

    async def testTransitiveStaticImportsAndCssEntry(self) -> None:
        """
        Render transitive imports and an explicit CSS entry in stable order.

        Returns
        -------
        None
            Check deduplication, cycle handling and lazy import exclusion.
        """
        self.build(
            {
                "entries/main.js": {
                    "file": "assets/main.js",
                    "isEntry": True,
                    "imports": ["_a", "_b"],
                    "css": ["assets/main.css"],
                    "dynamicImports": ["lazy"],
                },
                "_a": {
                    "file": "assets/a.js",
                    "css": ["assets/common.css"],
                    "imports": ["_b"],
                },
                "_b": {"file": "assets/b.js", "imports": ["_a"]},
                "entries/admin.css": {"file": "assets/admin.css", "isEntry": True},
                "lazy": {
                    "file": "assets/lazy.js",
                    "css": ["assets/lazy.css"],
                    "isDynamicEntry": True,
                },
            },
        )
        service = Vite(self.paths)
        with self.assertRaisesRegex(ViteError, "explicit"):
            await service.tags()
        tags = await service.tags(
            "entries/main.js",
            "entries/admin.css",
            "entries/main.js",
        )
        self.assertIsInstance(tags, Markup)
        self.assertEqual(
            str(tags).splitlines(),
            [
                '<link rel="stylesheet" href="/static/build/assets/main.css">',
                '<link rel="stylesheet" href="/static/build/assets/common.css">',
                '<link rel="stylesheet" href="/static/build/assets/admin.css">',
                '<link rel="modulepreload" href="/static/build/assets/a.js">',
                '<link rel="modulepreload" href="/static/build/assets/b.js">',
                '<script type="module" src="/static/build/assets/main.js"></script>',
            ],
        )
        with self.assertRaisesRegex(ViteError, "Unknown"):
            await service.tags("lazy")

    async def testDeepImportsAndExplicitDependency(self) -> None:
        """
        Resolve a deep dependency chain with an explicitly selected import.

        Returns
        -------
        None
            Verify script order and prevent a duplicate preload for the import.
        """
        depth = 1500
        chunks = {
            str(index): {
                "file": f"assets/{index}.js",
                "isEntry": index in {0, 1, 2},
                "imports": [str(index + 1)] if index < depth else [],
            }
            for index in range(depth + 1)
        }
        self.build(chunks)
        tags = await Vite(self.paths).tags("0", "2", "1")
        self.assertEqual(tags.count("modulepreload"), depth - 2)
        self.assertEqual(tags.count('type="module"'), 3)
        self.assertLess(tags.index("/0.js"), tags.index("/2.js"))
        self.assertLess(tags.index("/2.js"), tags.index("/1.js"))

    async def testRequestSnapshotSurvivesReplacementAndConcurrentFirstAccess(
        self,
    ) -> None:
        """
        Share one snapshot across concurrent lookups in a request.

        Returns
        -------
        None
            Verify that a new request can observe a replaced manifest.
        """
        first = self.build({"src/app.js": {"file": "one.js", "isEntry": True}})
        service = Vite(self.paths)
        # Count actual loads while concurrent lookups use the public resolver.
        with patch.object(vite_module, "_load", wraps=vite_module._load) as load:  # noqa: SLF001
            results = await asyncio.gather(
                service.version(),
                service.tags(),
                service.version(),
            )
            self.assertEqual(load.call_count, 1)
        second = self.build({"src/app.js": {"file": "two.js", "isEntry": True}})
        self.assertEqual(results[0], first)
        self.assertEqual(await service.version(), first)
        self.assertIn("one.js", await service.tags())
        self.assertEqual(await Vite(self.paths).version(), second)

    async def testDevBaseAndHtmlEscapedPaths(self) -> None:
        """
        Encode special characters under a custom development base URL.

        Returns
        -------
        None
            Check entry selection, path encoding and client injection.
        """
        self.dev(["src/styles.css", "src/special & file.js"])
        service = Vite(self.paths)
        with self.assertRaisesRegex(ViteError, "explicit"):
            await service.tags()
        tags = str(
            await service.tags(
                "src/styles.css",
                "src/special & file.js",
                "src/styles.css",
            ),
        )
        self.assertEqual(tags.count("@vite/client"), 1)
        self.assertIn('href="http://localhost:5173/custom/src/styles.css"', tags)
        self.assertIn(
            'src="http://localhost:5173/custom/src/special%20%26%20file.js"',
            tags,
        )
        self.assertIsNone(await service.version())

    async def testValidDevMarkerIsIgnoredInProduction(self) -> None:
        """
        Ignore valid development markers in production.

        Returns
        -------
        None
            Confirm that tags and versions come from the compiled manifest.
        """
        version = self.build({"main.js": {"isEntry": True, "file": "built.js"}})
        self.dev()
        service = Vite(replace(self.paths, development=False))
        self.assertEqual(await service.version(), version)
        self.assertIn("/static/build/built.js", await service.tags())

    async def testListSelectionMatchesVarargsAndDeduplicatesInDevAndBuild(
        self,
    ) -> None:
        """
        Compare list and positional entry selection in both asset modes.

        Returns
        -------
        None
            Verify order, deduplication and errors for unknown entries.
        """
        entries = ["a.js", "b.js", "a.css", "b.css"]
        self.build({key: {"isEntry": True, "file": key} for key in entries})
        self.dev(entries)
        wanted = ["b.js", "b.css", "a.css", "a.js", "b.js"]
        for development in [False, True]:
            with self.subTest(development=development):
                service = Vite(replace(self.paths, development=development))
                tags = await service.tags(wanted)
                self.assertIsInstance(tags, Markup)
                self.assertEqual(tags, await service.tags(*wanted))
                self.assertEqual(tags.count("/b.js"), 1)
                self.assertEqual(tags.count("@vite/client"), int(development))
                self.assertLess(tags.index("/b.css"), tags.index("/a.css"))
                self.assertLess(tags.index("/a.css"), tags.index("/b.js"))
                self.assertLess(tags.index("/b.js"), tags.index("/a.js"))
                with self.assertRaisesRegex(
                    ViteError,
                    "Unknown Vite entry 'missing.js'",
                ):
                    await service.tags(["a.css", "missing.js"])

    async def testEmptyListRequestsNoTagsEvenWithASingleDefaultEntry(
        self,
    ) -> None:
        """
        Skip asset reads for an explicit empty entry list.

        Returns
        -------
        None
            Distinguish empty selections from implicit default selection.
        """
        service = Vite(self.paths)
        with patch.object(
            vite_module,
            "_load",
            side_effect=AssertionError("Unexpected asset read"),
        ):
            empty = await service.tags([])
            self.assertIsInstance(empty, Markup)
            self.assertEqual(empty, "")
        self.dev(["main.js"])
        self.assertIn("main.js", await service.tags())
        self.assertEqual(await service.tags([]), "")

    async def testListMustBeFlatAndSeparateFromVarargs(self) -> None:
        """
        Reject nested, mixed and nonstring entry arguments.

        Returns
        -------
        None
            Check that invalid argument shapes raise a type error.
        """
        service = Vite(self.paths)
        for args in [
            (["a.css", 7],),
            ([["a.js"]],),
            (["a.css"], "b.js"),
            ("a.css", ["b.js"]),
        ]:
            with (
                self.subTest(args=args),
                self.assertRaisesRegex(TypeError, "flat list of strings"),
            ):
                await service.tags(*args)

    async def testAssetUsesSameManifestSnapshotAsTagsAndVersion(self) -> None:
        """
        Resolve asset URLs against the same manifest as tags and versions.

        Returns
        -------
        None
            Verify CDN URLs and source aliases across a manifest update.
        """
        paths = replace(
            self.paths,
            public_url="https://cdn.example.test/static",
            development=False,
        )
        image = "resources/images/company logo.svg"
        chunks = {
            "main.js": {
                "isEntry": True,
                "src": "main.js",
                "file": "assets/main.js",
                "assets": ["assets/logo-1.svg"],
            },
            image: {"src": image, "file": "assets/logo-1.svg"},
            "_badge": {
                "src": "resources/images/badge.svg",
                "file": "assets/badge-1.svg",
            },
        }
        version = self.build(chunks)
        service = Vite(paths)
        image_url = await service.asset(image)
        self.assertIs(type(image_url), str)
        self.assertEqual(
            image_url,
            "https://cdn.example.test/static/build/assets/logo-1.svg",
        )
        self.build({image: {"file": "assets/logo-2.svg"}})
        self.assertEqual(await service.version(), version)
        self.assertIn(
            "https://cdn.example.test/static/build/assets/main.js",
            await service.tags(),
        )
        self.assertEqual(
            await service.asset("resources/images/badge.svg"),
            "https://cdn.example.test/static/build/assets/badge-1.svg",
        )
        self.assertIn("logo-2.svg", await Vite(paths).asset(image))
        with self.assertRaisesRegex(ViteError, "emitted asset"):
            await service.asset("missing.svg")
        with self.assertRaisesRegex(ViteError, "relative POSIX"):
            await service.asset("../private.svg")

    async def testSourceIndexKeepsDuplicatesAndExplicitKeysDistinct(self) -> None:
        """Index unambiguous source aliases without hiding explicit keys.

        Returns
        -------
        None
            Accept identical outputs while requiring a key for conflicting ones.
        """
        shared = {"src": "logo.svg", "file": "assets/logo.svg"}
        self.build(
            {
                "first": shared,
                "second": shared,
                "light": {"src": "icon.svg", "file": "assets/light.svg"},
                "dark": {"src": "icon.svg", "file": "assets/dark.svg"},
            },
        )
        service = Vite(self.paths)
        self.assertEqual(
            await service.asset("logo.svg"),
            "/static/build/assets/logo.svg",
        )
        with self.assertRaisesRegex(ViteError, "Multiple manifest files"):
            await service.asset("icon.svg")
        self.assertEqual(await service.asset("dark"), "/static/build/assets/dark.svg")

    async def testDevAssetAndReactRefreshShareTheFreshMarker(self) -> None:
        """
        Reuse the development snapshot when the marker disappears.

        Returns
        -------
        None
            Check React Refresh and asset URLs before and after a new scope.
        """
        self.dev()
        service = Vite(self.paths)
        self.assertEqual(
            await service.asset("images/a & b.svg"),
            "http://localhost:5173/custom/images/a%20%26%20b.svg",
        )
        self.paths.hot_file.unlink()
        self.build({"main.js": {"isEntry": True, "file": "assets/main.js"}})
        preamble = await service.reactRefresh()
        self.assertIsInstance(preamble, Markup)
        self.assertIn('from "http://localhost:5173/custom/@react-refresh"', preamble)
        self.assertIn("RefreshRuntime.injectIntoGlobalHook(window)", preamble)
        self.assertIsNone(await service.version())
        self.assertIn("localhost:5173", await service.tags())
        self.assertEqual(await Vite(self.paths).reactRefresh(), "")
        self.manifest.unlink()
        self.assertEqual(
            await Vite(replace(self.paths, development=False)).reactRefresh(),
            "",
        )

    async def testReactPreambleEscapesScriptModuleSpecifier(self) -> None:
        """
        Escape script delimiters in the React Refresh import URL.

        Returns
        -------
        None
            Confirm that URL text cannot close the script element.
        """
        self.dev(
            baseUrl="http://localhost:5173/path</script><script>alert(1)</script>/",
        )
        html = str(await Vite(self.paths).reactRefresh())
        self.assertEqual(html.count("</script>"), 1)
        self.assertIn(r"\u003c/script>", html)

    def testApplicationConfigurationSections(self) -> None:
        """
        Validate optional application settings before resolving provider paths.

        Returns
        -------
        None
            Keep the default disk and reject invalid configuration sections.
        """
        app = Mock(basePath=self.root)
        settings = {}
        app.config.side_effect = settings.get
        defaults = ApplicationVitePaths(app)
        self.assertEqual(defaults.public_path, self.root / "storage/app/public")
        self.assertEqual(defaults.public_url, "/static")
        for key in ("filesystems.disks.public", "vite"):
            with (
                self.subTest(key=key),
                patch.dict(settings, {key: "invalid"}),
                self.assertRaisesRegex(TypeError, "must be a mapping"),
            ):
                ApplicationVitePaths(app)

    def testConfigRejectsPathsEscapingTheBuild(self) -> None:
        """
        Reject unsafe build paths and empty marker filenames.

        Returns
        -------
        None
            Check configuration validation before any filesystem access.
        """
        for values in [
            {"build_directory": "../public"},
            {"manifest_filename": "/temp/manifest.json"},
            {"manifest_filename": "nested/../secret"},
            {"hot_file": ""},
        ]:
            with self.subTest(values=values), self.assertRaises(ValueError):
                ViteConfig(**values)
        for values in (
            {"dev_origin": "https://user@assets.example.test"},
            {"build_directory": "/assets"},
            {"manifest_filename": "../manifest.json"},
        ):
            with self.subTest(values=values), self.assertRaises(ValueError):
                replace(self.paths, **values)

    def testSeparateThePublicDiskAndDevelopmentMarker(self) -> None:
        """Reject escaped disks, public markers and ambiguous browser prefixes.

        Returns
        -------
        None
            Verify configuration boundaries before returning paths to the plugin.
        """
        app = Mock(basePath=self.root)
        for disk, options in (
            ({"path": "../outside"}, {}),
            ({"path": "storage"}, {}),
            ({}, {"hot_file": "storage/app/public/live.json"}),
            ({"url": "//cdn.example.test"}, {}),
            ({"url": "https://user@cdn.example.test"}, {}),
            ({"url": "https://cdn.example.test:99999"}, {}),
            ({"url": "/assets/../private"}, {}),
            ({"url": "/assets\nother"}, {}),
        ):
            app.config.side_effect = {
                "filesystems.disks.public": disk,
                "vite": options,
            }.get
            with (
                self.subTest(disk=disk, options=options),
                self.assertRaises(ValueError),
            ):
                ApplicationVitePaths(app)

    async def testRejectLinkedAndHiddenBuildFiles(self) -> None:
        """Restrict local and deployed output metadata to public assets.

        Returns
        -------
        None
            Prevent hard-linked files and hidden paths from entering the release.
        """
        self.build({"image": {"file": "assets/.private/logo.svg"}})
        hidden = Vite(self.paths)
        with self.assertRaisesRegex(ViteError, "hidden"):
            await hidden.asset("image")
        self.build({"app": {"file": "app.js", "isEntry": True}})
        build = self.manifest.parent.parent
        asset = build / "app.js"
        try:
            asset.hardlink_to(self.manifest)
        except OSError as exc:
            self.skipTest(f"Hard links are unavailable: {exc}")
        linked = Vite(self.paths)
        with self.assertRaisesRegex(ViteError, "without links"):
            await linked.version()
        with self.assertRaisesRegex(ViteError, "regular files"):
            validate_outputs(build, {"app": {"file": "app.js"}})

    async def testManagedOriginRejectsReplacementMarkers(self) -> None:
        """Keep a Jinja worker pinned to the listener started by the supervisor.

        Returns
        -------
        None
            Ignore stale builds when an unrelated server replaces a live marker.
        """
        self.build({"app": {"file": "app.js", "isEntry": True}})
        origin = "http://127.0.0.1:5184"
        with patch.dict(os.environ, {"ORIONIS_SERVE_VITE_ORIGIN": origin}):
            self.dev(baseUrl=origin + "/nested/")
            self.assertIn(origin + "/nested/", await Vite(self.paths).tags())
            self.dev(baseUrl="http://127.0.0.1:5199/")
            replaced = Vite(self.paths)
            with self.assertRaisesRegex(ViteError, "managed server"):
                await replaced.tags()
            built = Vite(replace(self.paths, development=False))
            self.assertIn("/static/build/app.js", await built.tags())

    async def testStaleMissingMalformedUntrustedOrUnknownMarkerUsesBuild(
        self,
    ) -> None:
        """
        Fall back to the compiled build when the marker is unusable.

        Returns
        -------
        None
            Verify version selection across stale and malformed markers.
        """
        version = self.build({"main.js": {"isEntry": True, "file": "built.js"}})
        self.assertEqual(await Vite(self.paths).version(), version)
        self.dev()
        stale = time.time() - 21
        os.utime(self.paths.hot_file, (stale, stale))
        self.assertEqual(await Vite(self.paths).version(), version)
        self.paths.hot_file.write_text("{", encoding="utf-8")
        self.assertEqual(await Vite(self.paths).version(), version)
        for overrides in [
            {"schema": 2},
            {"schema": True},
            {"baseUrl": "javascript:alert(1)/"},
            {"baseUrl": "http://user@example.test/"},
            {"baseUrl": "http://127.0.0.1:5173/../"},
            {"baseUrl": "http://127.0.0.1:5173/%2e%2e/"},
            {"baseUrl": "http://127.0.0.1:5173//"},
            {"entries": ["../etc/passwd"]},
        ]:
            with self.subTest(overrides=overrides):
                self.dev(**overrides)
                self.assertEqual(await Vite(self.paths).version(), version)

    async def testOriginAndMetadataBoundaries(self) -> None:
        """Require explicit trust before loading a proxied Vite origin.

        Returns
        -------
        None
            Reject foreign origins, oversized markers and ambiguous JSON.
        """
        version = self.build({"main.js": {"isEntry": True, "file": "app.js"}})
        proxy = "https://vite.example.test"
        self.dev(["main.js"], baseUrl=proxy + "/dev/")
        self.assertEqual(await Vite(self.paths).version(), version)
        trusted = replace(self.paths, dev_origin=proxy)
        self.assertIn(proxy + "/dev/@vite/client", await Vite(trusted).tags())
        self.dev(["main.js"], baseUrl=proxy + ".invalid/dev/")
        self.assertEqual(await Vite(trusted).version(), version)
        self.dev(["main.js"], baseUrl=proxy + "/dev/", instance="x" * 65536)
        self.assertEqual(await Vite(trusted).version(), version)
        self.manifest.write_text('{"entry":{},"entry":{}}', encoding="utf-8")
        vite = Vite(self.paths)
        with self.assertRaisesRegex(ViteError, "Duplicate key"):
            await vite.tags()

    async def testRejectInvalidModuleTypes(self) -> None:
        """Reject non-module output and mismatched stylesheet references.

        Returns
        -------
        None
            Prevent a non-script manifest entry from becoming executable.
        """
        for entry in (
            {"file": "index.html"},
            {"file": "main.js", "css": ["wrong.js"]},
            {"file": "%2e%2e/main.js"},
            {"file": "main.js", "imports": ["missing"]},
        ):
            self.build({"main.js": {"isEntry": True, **entry}})
            vite = Vite(self.paths)
            with self.subTest(entry=entry), self.assertRaises(ViteError):
                await vite.tags()

    async def testMissingManifestAndMissingChunk(self) -> None:
        """
        Report missing manifests, missing chunks and invalid output paths.

        Returns
        -------
        None
            Check diagnostics for development and production failures.
        """
        local = Vite(self.paths)
        production = Vite(replace(self.paths, development=False))
        with self.assertRaisesRegex(ViteError, "build the assets"):
            await local.tags()
        with self.assertRaisesRegex(ViteError, "Vite production build") as missing:
            await production.tags()
        self.assertNotIn("dev server", str(missing.exception))
        self.build(
            {"main.js": {"file": "entry.js", "isEntry": True, "imports": ["missing"]}},
        )
        incomplete = Vite(self.paths)
        with self.assertRaisesRegex(ViteError, "manifest chunk"):
            await incomplete.tags()
        self.build({"main.js": {"file": "https://other.test/x.js", "isEntry": True}})
        unsafe = Vite(self.paths)
        with self.assertRaisesRegex(ViteError, "relative POSIX"):
            await unsafe.tags()
