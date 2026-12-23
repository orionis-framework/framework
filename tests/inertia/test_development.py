# ruff: noqa: PT009, PT027
"""Test Vite discovery and coordination with the HTTP worker supervisor."""

import json
import os
from http import HTTPStatus
from http.client import BadStatusLine
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock, patch
from watchfiles import Change
from orionis.inertia.client.paths import (
    client_build,
    client_directory,
    development_origin,
)
from orionis.inertia.client.reload import watch_client
from orionis.inertia.runtime import compose


class TestDevelopment(IsolatedAsyncioTestCase):
    """Check the development server boundary independently of Node installation."""

    def setUp(self) -> None:
        """Create a disposable client and application configuration.

        Returns
        -------
        None
            Isolate every test from local marker files and network services.
        """
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.storage = self.root / "storage/framework"
        self.storage.mkdir(parents=True)
        self.marker = self.storage / "vite.hot"
        self.config: dict[str, object] = {"app.env": "development"}
        self.app = Mock()
        self.app.basePath = self.root
        self.app.path.side_effect = {
            "root": self.root,
            "storage_framework": self.storage,
            "storage_logs": self.root / "storage/logs",
        }.__getitem__
        self.app.isDebug.return_value = True
        self.app.isProduction.return_value = False
        self.app.config.side_effect = self.config.get
        self.http = self.enterContext(
            patch("orionis.vite.development.marker.HTTPConnection"),
        )
        self.origin = "http://127.0.0.1:5173"
        self.payload = {
            "schema": 1,
            "instance": "native",
            "baseUrl": self.origin + "/",
            "entries": ["resources/js/app.ts"],
        }

    def testClientLocation(self) -> None:
        """Restrict the frontend working directory to the current application.

        Returns
        -------
        None
            Check conventional clients, nested projects and traversal rejection.
        """
        self.assertEqual(client_directory(self.app), self.root)
        self.config["inertia.client_path"] = "web"
        self.assertEqual(client_directory(self.app), self.root / "web")
        for invalid in ("../outside", "web/../client", str(self.root)):
            self.config["inertia.client_path"] = invalid
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                client_directory(self.app)

    def testPublicDiskBoundaries(self) -> None:
        """Keep the client source, manifest, renderer and framework files private.

        Returns
        -------
        None
            Reject overlapping disk settings before the first build.
        """
        self.config["inertia.client_path"] = "frontend"
        self.config["inertia.manifest"] = "metadata/manifest.json"
        for path in (
            "frontend",
            "storage",
            "storage/inertia/client",
            "storage/framework",
            "frontend/storage/inertia/ssr",
            "metadata",
        ):
            self.config["filesystems.disks.public"] = {"path": path}
            with self.subTest(disk=path), self.assertRaises(ValueError):
                client_build(self.app)

    def testRejectAmbiguousManifestPaths(self) -> None:
        """Require a project-relative manifest before checking the public disk.

        Returns
        -------
        None
            Reject malformed configuration and traversal to a public location.
        """
        for value in (42, "", "/manifest.json", "storage/tmp/../app/public/private"):
            self.config["inertia.manifest"] = value
            with self.subTest(manifest=value), self.assertRaises(ValueError):
                client_build(self.app)

    def testRejectRedirectedParents(self) -> None:
        """Check the client and hot file before following a redirected parent.

        Returns
        -------
        None
            Reject linked inputs even when the link points inside the project.
        """
        self.marker.write_text(json.dumps(self.payload), encoding="ascii")
        self.config["inertia.client_path"] = "storage/framework"
        for method in ("is_symlink", "is_junction"):
            with (
                self.subTest(redirect=method),
                patch.object(
                    Path,
                    method,
                    autospec=True,
                    side_effect=lambda path: path == self.storage.parent,
                ),
            ):
                with self.assertRaises(ValueError):
                    client_directory(self.app)
                self.assertIsNone(development_origin(self.app))
        self.http.assert_not_called()

    def testIgnoreExternalStorage(self) -> None:
        """Ignore an otherwise valid marker outside the application.

        Returns
        -------
        None
            Prevent the external marker from selecting a local service.
        """
        self.marker.write_text(json.dumps(self.payload), encoding="ascii")
        self.app.path.side_effect = {
            "root": self.root / "app",
            "storage_framework": self.storage,
        }.__getitem__
        self.assertIsNone(development_origin(self.app))
        self.http.assert_not_called()

    def testDisabledDiscovery(self) -> None:
        """Ignore automatic and explicit origins outside local development.

        Returns
        -------
        None
            Avoid probing Vite and accessing storage in disabled environments.
        """
        for env, debug, production in (
            ("development", False, False),
            ("development", True, True),
            ("testing", True, False),
            ("production", True, True),
        ):
            self.config["app.env"] = env
            self.app.isDebug.return_value = debug
            self.app.isProduction.return_value = production
            for origin in (None, self.origin):
                self.config["inertia.dev_origin"] = origin
                with self.subTest(env=env, debug=debug, origin=origin):
                    self.assertIsNone(development_origin(self.app))
        self.app.path.assert_not_called()
        self.http.assert_not_called()

    def testIgnoreUntrustedMarkers(self) -> None:
        """Ignore malformed hot files without attempting a network connection.

        Returns
        -------
        None
            Check missing, malformed, remote and disabled development origins.
        """
        self.assertIsNone(development_origin(self.app))
        for raw in (
            self.origin,
            "",
            "{",
            '{"schema":1,"baseUrl":"http://127.0.0.1:5173"}',
        ):
            self.marker.write_text(raw, encoding="ascii")
            self.assertIsNone(development_origin(self.app))
        for origin in (
            "https://example.org:5173/",
            "http://127.0.0.1:0/",
            "http://127.0.0.1:65536/",
            self.origin + "/client/",
            self.origin + "@example.com/",
            self.origin + "\n/",
            "http://localhost:5173/",
            "http://127.0.0.1:05173/",
            self.origin + "?key/",
            self.origin + "#fragment/",
        ):
            self.marker.write_text(
                json.dumps(self.payload | {"baseUrl": origin}),
                encoding="ascii",
            )
            self.assertIsNone(development_origin(self.app))
        self.marker.write_text(json.dumps(self.payload), encoding="ascii")
        self.config["inertia.dev_origin"] = "https://localhost:4200"
        self.assertEqual(development_origin(self.app), "https://localhost:4200")
        self.http.assert_not_called()

    def testSharedMarker(self) -> None:
        """Probe only valid loopback markers for the active Inertia entry.

        Returns
        -------
        None
            Ignore stale or unrelated JSON without contacting another service.
        """
        for invalid in (
            {"schema": True},
            {"instance": ""},
            {"entries": ["other.js"]},
            {"baseUrl": "https://example.org/"},
        ):
            self.marker.write_text(json.dumps(self.payload | invalid), encoding="ascii")
            self.assertIsNone(development_origin(self.app))
        self.marker.write_text(json.dumps(self.payload), encoding="ascii")
        os.utime(self.marker, (1, 1))
        self.assertIsNone(development_origin(self.app))
        self.http.assert_not_called()
        self.marker.touch()
        response = self.http.return_value.getresponse.return_value
        response.status = HTTPStatus.OK
        response.headers.get_content_type.return_value = "application/javascript"
        self.assertEqual(development_origin(self.app), self.origin)
        self.http.assert_called_once_with("127.0.0.1", 5173, timeout=0.5)

    def testManagedOrigin(self) -> None:
        """Reuse the supervisor probe only for the expected local plugin entry.

        Returns
        -------
        None
            Refuse mismatched, missing and legacy markers without a second probe.
        """
        with patch.dict(os.environ, ORIONIS_SERVE_VITE_ORIGIN=self.origin):
            self.marker.write_text(json.dumps(self.payload), encoding="utf8")
            self.assertEqual(development_origin(self.app), self.origin)
            for raw in (
                self.origin,
                "",
                json.dumps(self.payload | {"entries": ["other.ts"]}),
                json.dumps(self.payload | {"baseUrl": "http://127.0.0.1:5174/"}),
            ):
                self.marker.write_text(raw, encoding="utf8")
                with self.assertRaisesRegex(RuntimeError, "managed Inertia"):
                    development_origin(self.app)
            self.app.isProduction.return_value = True
            self.assertIsNone(development_origin(self.app))
        self.http.assert_not_called()

    async def testSkipHeartbeat(self) -> None:
        """Ignore metadata-only heartbeats while observing backend changes.

        Returns
        -------
        None
            Restart a worker only for a simultaneous Python edit.
        """
        self.marker.write_text(json.dumps(self.payload), encoding="ascii")
        beat = (Change.modified, str(self.marker))
        changed = Mock()
        with (
            patch("orionis.inertia.client.reload.awatch") as watch,
            patch("orionis.inertia.client.reload.prepare_frontend") as prepare,
        ):
            watch.return_value.__aiter__.return_value = [
                {beat},
                {beat, (Change.modified, str(self.root / "app.py"))},
                {beat},
            ]
            await watch_client(self.app, (self.root,), changed)
        changed.set.assert_called_once_with()
        prepare.assert_not_called()

    def testRequireLiveClient(self) -> None:
        """Use a live loopback server and ignore stale files and redirects.

        Returns
        -------
        None
            Verify fallback after an unexpected server shutdown.
        """
        self.marker.write_text(json.dumps(self.payload), encoding="ascii")
        connection = self.http.return_value
        response = connection.getresponse.return_value
        response.status = HTTPStatus.OK
        response.headers.get_content_type.return_value = "text/javascript"
        self.assertEqual(development_origin(self.app), self.origin)
        self.http.assert_called_once_with("127.0.0.1", 5173, timeout=0.5)
        connection.request.assert_called_once_with("GET", "/@vite/client")
        response.close.assert_called_once()
        connection.close.assert_called_once()
        response.status = HTTPStatus.FOUND
        self.assertIsNone(development_origin(self.app))
        response.status = HTTPStatus.OK
        response.headers.get_content_type.return_value = "text/html"
        self.assertIsNone(development_origin(self.app))
        connection.request.side_effect = ConnectionRefusedError
        self.assertIsNone(development_origin(self.app))
        connection.request.side_effect = None
        connection.getresponse.side_effect = [TimeoutError, BadStatusLine("bad")]
        self.assertIsNone(development_origin(self.app))
        self.assertIsNone(development_origin(self.app))
        self.assertEqual(connection.close.call_count, connection.request.call_count)

    async def testRejectInvalidPageSettingsBeforeAssetDiscovery(self) -> None:
        """Reject unsupported options and DevTools outside local development.

        Returns
        -------
        None
            Verify that invalid settings prevent asset discovery.
        """
        self.config["inertia"] = {"unexpected": True}
        with self.assertRaisesRegex(TypeError, "Unknown option"):
            await compose(self.app, Mock(), (), {}, {}, {}, Mock(), Mock(), Mock())
        self.config["inertia"] = {"devtools": True}
        self.config["app.env"] = "testing"
        with self.assertRaisesRegex(ValueError, "local debugging"):
            await compose(self.app, Mock(), (), {}, {}, {}, Mock(), Mock(), Mock())
        self.http.assert_not_called()
        self.app.make.assert_not_called()

    async def testDiscoveryCannotSelectRenderer(self) -> None:
        """Reject an automatic browser origin that collides with the renderer.

        Returns
        -------
        None
            Keep the authorized page away from a detected Vite endpoint.
        """
        self.config["inertia"] = {"ssr_url": self.origin}
        with (
            patch(
                "orionis.inertia.runtime.development_origin",
                return_value=self.origin,
            ),
            self.assertRaisesRegex(ValueError, "separate SSR renderer"),
        ):
            await compose(self.app, Mock(), (), {}, {}, {}, Mock(), Mock(), Mock())
        self.app.make.assert_not_called()

    async def testReloadCoordination(self) -> None:
        """Recompile client changes and leave hot updates to the Vite server.

        Returns
        -------
        None
            Verify the compilation and worker restart counts for each edit.
        """
        source = self.root / "resources/js"
        source.mkdir(parents=True)
        changed = Mock()
        changes = [
            self.storage / "cache",
            self.root / "storage/app/public/build/assets/app.js",
            self.root / "storage/inertia/client/manifest.json",
            source / "app.ts",
            self.marker,
            source / "page.vue",
            self.root / "app.py",
        ]
        with (
            patch("orionis.inertia.client.reload.awatch") as watch,
            patch("orionis.inertia.client.reload.prepare_frontend") as prepare,
            patch(
                "orionis.inertia.client.reload.development_origin",
                side_effect=[None, self.origin],
            ),
        ):
            watch.return_value.__aiter__.return_value = [
                {(Change.modified, str(path))} for path in changes
            ]
            await watch_client(self.app, (self.root,), changed)
        self.assertEqual(prepare.call_count, 2)
        self.assertEqual(changed.set.call_count, 3)

    async def testNestedClientReload(self) -> None:
        """Ignore generated files when the Vite client has a separate root.

        Returns
        -------
        None
            Rebuild once for a client edit without looping on its outputs.
        """
        self.config["inertia.client_path"] = "frontend"
        self.config["filesystems.disks.public"] = {"path": "storage/media"}
        self.config["vite"] = {"build_directory": "dist"}
        client = self.root / "frontend"
        source = client / "resources/js/Home.svelte"
        source.parent.mkdir(parents=True)
        changed = Mock()
        with (
            patch("orionis.inertia.client.reload.awatch") as watch,
            patch("orionis.inertia.client.reload.prepare_frontend") as prepare,
        ):
            watch.return_value.__aiter__.return_value = [
                {(Change.modified, str(path))}
                for path in (
                    client / "storage/inertia/ssr/server.mjs",
                    client / "node_modules/vite/bin/vite.js",
                    self.root / "storage/media/dist/assets/app.js",
                    self.root / "storage/inertia/client/manifest.json",
                    source,
                )
            ]
            await watch_client(self.app, (self.root,), changed)
        prepare.assert_called_once_with(self.app)
        changed.set.assert_called_once_with()

    async def testCreatedEnvironmentFile(self) -> None:
        """Discover Vite environment files created after the watcher starts.

        Returns
        -------
        None
            Trigger a rebuild before reloading the worker.
        """
        dotenv = self.root / ".env.production"
        changed = Mock()
        with (
            patch("orionis.inertia.client.reload.awatch") as watch,
            patch("orionis.inertia.client.reload.prepare_frontend") as prepare,
            patch(
                "orionis.inertia.client.reload.client_sources",
                side_effect=[(), (dotenv,), ()],
            ),
        ):
            watch.return_value.__aiter__.return_value = [
                {(Change.added, str(dotenv))},
                {(Change.deleted, str(dotenv))},
            ]
            await watch_client(self.app, (self.root,), changed)
        self.assertEqual(prepare.call_count, 2)
        self.assertEqual(changed.set.call_count, 2)

    async def testReloadAfterBuildError(self) -> None:
        """Keep watching after a malformed build and restart on recovery.

        Returns
        -------
        None
            Preserve the previous worker until the next successful edit.
        """
        package = self.root / "package.json"
        package.touch()
        changed = Mock()
        with (
            patch("orionis.inertia.client.reload.awatch") as watch,
            patch("orionis.inertia.client.reload.sys.stderr"),
            patch(
                "orionis.inertia.client.reload.prepare_frontend",
                side_effect=[TypeError("Invalid chunk"), ValueError("package"), None],
            ),
        ):
            watch.return_value.__aiter__.return_value = [
                {(Change.modified, str(package))},
            ] * 3
            await watch_client(self.app, (self.root,), changed)
        changed.set.assert_called_once_with()
