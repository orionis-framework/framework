# ruff: noqa: PT009, PT027, SLF001
# Use native assertions to isolate the internal origin and port policies.
"""Exercise Vite port selection, startup ownership and shutdown."""

import asyncio
import json
import os
import shutil
import socket
import tempfile
import unittest
from contextlib import AsyncExitStack
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

from watchfiles import Change

from orionis.console.commands.serve.supervisor import debugger_environment
from orionis.vite.development import frontend, hot
from orionis.vite.development.reload import HotReloadFilter


class TestHotServer(unittest.IsolatedAsyncioTestCase):
    """Check local Vite lifecycle rules without requiring a Node installation."""

    def setUp(self) -> None:
        """Create an isolated Inertia client with a private marker directory.

        Returns
        -------
        None
            Prepare the application and the supervisor stop event.
        """
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.storage = self.root / "storage" / "framework"
        self.storage.mkdir(parents=True)
        self.marker = self.storage / "vite.hot"
        self.app = Mock(routePages=("pages",))
        self.app.path.side_effect = {
            "root": self.root,
            "storage_framework": self.storage,
        }.__getitem__
        self.app.config.side_effect = {}.get
        self.stop = asyncio.Event()

    def testOrigins(self) -> None:
        """Restrict browser access to the local application origin.

        Returns
        -------
        None
            Reject wildcard hosts and preserve separate loopback identities.
        """
        self.assertEqual(hot._backend_origin("localhost", 80), "http://localhost")
        self.assertEqual(hot._backend_origin("::1", 8000), "http://[::1]:8000")
        self.assertEqual(
            hot._backend_origin("127.0.0.3", 8003),
            "http://127.0.0.3:8003",
        )
        for host in ("0.0.0.0", "::", "example.com", "localhost/path"):  # noqa: S104
            with self.subTest(host=host), self.assertRaises(hot.HotServerError):
                hot._backend_origin(host, 8000)

    def testAutomaticAndExplicitPorts(self) -> None:
        """Reject occupied exact ports and skip unavailable automatic candidates.

        Returns
        -------
        None
            Keep the Orionis listener separate from the Vite socket.
        """
        for invalid in (0, -1, 65536, True):
            with self.subTest(port=invalid), self.assertRaises(hot.HotServerError):
                hot._select_port(8000, invalid)
        with socket.socket() as busy:
            busy.bind(("127.0.0.1", 0))
            busy.listen()
            port = busy.getsockname()[1]
            with self.assertRaisesRegex(hot.HotServerError, str(port)):
                hot._select_port(8000, port)
            first = hot._select_port(port, None)
            chosen = hot._select_port(first, None)
            self.assertNotIn(chosen, (port, first))
            self.assertEqual(hot._select_port(port, chosen), chosen)

    @unittest.skipUnless(shutil.which("node"), "The Vite bridge requires Node.js")
    async def testBrowserOrigins(self) -> None:
        """Allow the localhost alias only on the matching HTTP port.

        Returns
        -------
        None
            Verify the actual options sent to the local Vite API.
        """
        vite = self.root / "node_modules" / "vite"
        vite.mkdir(parents=True)
        (vite / "package.json").write_text(
            '{"name":"vite","type":"module","main":"index.js"}',
            encoding="utf8",
        )
        (vite / "index.js").write_text(
            "import { writeFileSync } from 'node:fs'\n"
            "export function createServer({ server }) {\n"
            "  writeFileSync('origins.json', JSON.stringify(server.cors.origin))\n"
            "  return { listen() {} }\n"
            "}\n",
            encoding="utf8",
        )
        for host, allowed in (
            ("127.0.0.1", {"127.0.0.1", "localhost"}),
            ("localhost", {"127.0.0.1", "localhost"}),
            ("127.0.0.2", {"127.0.0.2"}),
            ("::1", {"[::1]"}),
        ):
            with self.subTest(host=host):
                child = await hot._launch(
                    self.root,
                    vite / "index.js",
                    hot._backend_origin(host, 8001),
                    5174,
                    strict=True,
                )
                await hot._close(child)
                self.assertEqual(child.returncode, 0)
                origins = (self.root / "origins.json").read_text(encoding="utf8")
                self.assertEqual(
                    set(json.loads(origins)),
                    {f"http://{h}:8001" for h in allowed},
                )

    def testIgnorePlainTextMarker(self) -> None:
        """Ignore text addresses even when the local endpoint is live.

        Returns
        -------
        None
            Require a plugin heartbeat without probing an unverified address.
        """
        origin = "http://127.0.0.1:5173"
        self.marker.write_text(origin + "\n", encoding="ascii")
        script = self.root / "vite.js"
        project = hot._project(self.app, None)
        with (
            patch.object(hot, "live_origin") as probe,
            patch.object(hot, "_select_port", return_value=5174),
            patch.object(hot, "prepare_hot", return_value=script) as prepare,
        ):
            self.assertEqual(hot._prepare(project, 8001, 5174), (script, 5174))
        probe.assert_not_called()
        prepare.assert_called_once_with(self.root, inertia=True)

    def testRejectAmbiguousOrOversizedProjectMetadata(self) -> None:
        """Check npm inputs before any project tool runs.

        Returns
        -------
        None
            Reject repeated dependency records and enforce bounded reads.
        """
        package = self.root / "package.json"
        lock = self.root / "package-lock.json"
        package.write_text(
            '{"devDependencies":{"vite":"1","@orionis-framework/vite-plugin":"1"}}',
            encoding="utf-8",
        )
        lock.write_text('{"packages":{},"packages":{}}', encoding="utf-8")
        with patch.object(frontend, "run_tool") as run:
            with self.assertRaisesRegex(ValueError, "Duplicate key"):
                frontend.prepare_hot(self.root, inertia=False)
            with (
                patch.object(frontend, "_MAX_PROJECT_BYTES", 10),
                self.assertRaisesRegex(ValueError, "package.json exceeds"),
            ):
                frontend.prepare_hot(self.root, inertia=False)
            run.assert_not_called()

    async def testRefuseAnotherServer(self) -> None:
        """Preserve a marker that belongs to an existing server.

        Returns
        -------
        None
            Leave the running server and the frontend tree alone.
        """
        data = json.dumps(
            {
                "baseUrl": "http://127.0.0.1:5173/",
                "schema": 1,
                "instance": "external",
                "entries": ["resources/js/app.ts"],
            },
        )
        self.marker.write_text(data, encoding="utf8")
        server = hot.hot_server(
            self.app,
            host="localhost",
            port=8000,
            vite_port=None,
            stop=self.stop,
        )
        with (
            patch.object(hot, "live_origin", return_value=None) as probe,
            patch.object(hot, "prepare_hot") as prepare,
            self.assertRaisesRegex(
                hot.HotServerError,
                "already owns",
                msg="A second server cannot share the active marker.",
            ),
        ):
            await self.enterAsyncContext(server)
        probe.assert_not_called()
        prepare.assert_not_called()
        self.assertEqual(self.marker.read_text(encoding="utf8"), data)

    async def testLaunchAndShutdown(self) -> None:
        """Start Node with the requested port and limit inherited settings.

        Returns
        -------
        None
            Pass the origin to Vite and close its pipe after worker shutdown.
        """
        child = Mock(returncode=None, wait=AsyncMock())
        script = self.root / "node_modules/vite/bin/vite.js"
        with (
            patch.object(hot, "prepare_hot", return_value=script),
            patch.object(hot, "find_tool", return_value="node"),
            patch.object(hot, "_select_port", return_value=5137),
            patch.object(hot, "_wait_ready", new_callable=AsyncMock),
            patch.object(
                asyncio,
                "create_subprocess_exec",
                return_value=child,
            ) as launch,
            patch.dict(os.environ, {"APP_KEY": "private", "VITE_PORT": "1234"}),
        ):
            async with hot.hot_server(
                self.app,
                host="127.0.0.2",
                port=8002,
                vite_port=5137,
                stop=self.stop,
            ):
                env = launch.call_args.kwargs["env"]
                self.assertEqual(env["VITE_PORT"], "5137")
                self.assertEqual(env["BACKEND_ORIGIN"], "http://127.0.0.2:8002")
                self.assertNotIn("APP_KEY", env)
                self.assertEqual(os.environ["VITE_PORT"], "1234")
                self.assertEqual(launch.call_args.args[-1], "strict")
                self.assertEqual(launch.call_args.kwargs["cwd"], self.root)
                child.stdin.close.assert_not_called()
        child.stdin.close.assert_called_once_with()
        child.wait.assert_awaited()

    async def testColdStart(self) -> None:
        """Wait for the Vite client after the plugin publishes its marker.

        Returns
        -------
        None
            Prevent a cold startup from selecting previously compiled assets.
        """
        project = hot._project(self.app, None)
        origin = "http://127.0.0.1:5137"
        marker = (origin + "/", (project.entry,))
        with (
            patch.object(hot, "read_marker", return_value=marker),
            patch.object(hot, "live_origin", side_effect=[None, origin]) as probe,
            patch.object(asyncio, "sleep", new_callable=AsyncMock) as sleep,
        ):
            verified = await hot._wait_ready(
                Mock(returncode=None),
                self.stop,
                project,
                origin,
            )
        self.assertEqual(verified, origin)
        self.assertEqual(probe.call_count, 2)
        probe.assert_called_with(marker[0])
        sleep.assert_awaited_once()

    async def testJinjaOrigin(self) -> None:
        """Expose the selected listener independently of the Jinja asset prefix.

        Returns
        -------
        None
            Keep the automatically selected port and omit the path in the panel.
        """
        paths = Mock(hot_file=self.marker, dev_origin=None)
        project = hot._project(self.app, paths)
        marker = ("http://127.0.0.1:5199/build/", ("resources/js/app.js",))
        with patch.object(hot, "read_marker", return_value=marker):
            origin = await hot._wait_ready(
                Mock(returncode=None),
                self.stop,
                project,
                None,
            )
        self.assertEqual(origin, "http://127.0.0.1:5199")

    def testDebuggerEnvironment(self) -> None:
        """
        Restore listener settings after the embedded debugger stops.

        Returns
        -------
        None
            Keep the selected origins available only during this server lifetime.
        """
        options = Mock(host="127.0.0.2", port=8002, interface="asgi")
        key = "ORIONIS_SERVE_VITE_ORIGIN"
        origin = "http://127.0.0.1:5175"
        previous = {
            key: "previous",
            "GRANIAN_PORT": "9001",
            "GRANIAN_INTERFACE": "rsgi",
        }
        with patch.dict(os.environ, previous):
            with debugger_environment(options, origin):
                self.assertEqual(os.environ[key], origin)
                self.assertEqual(os.environ["GRANIAN_PORT"], "8002")
                self.assertEqual(os.environ["GRANIAN_INTERFACE"], "asgi")
            with debugger_environment(options, None):
                self.assertNotIn(key, os.environ)
            self.assertEqual(os.environ[key], "previous")
            self.assertEqual(os.environ["GRANIAN_PORT"], "9001")
            self.assertEqual(os.environ["GRANIAN_INTERFACE"], "rsgi")

    def testBackendReloads(self) -> None:
        """Keep controllers and custom paths in a mixed batch of frontend edits.

        Returns
        -------
        None
            Suppress client file replacements and retain backend invalidations.
        """
        self.app.basePath = self.root
        for pages in ((), ("pages",)):
            with self.subTest(pages=pages):
                self.app.routePages = pages
                rule = HotReloadFilter(self.app, (self.storage,))
                views = (
                    "resources/js/Pages/Home.vue",
                    "resources/js/Pages/Home.tsx",
                    "resources/js/Pages/Home.svelte",
                    "resources/js/app.ts",
                    "resources/css/app.css",
                    "resources/views/app.html",
                    "storage/app/public/build/assets/app.js",
                    "storage/framework/vite.hot",
                )
                backend = (
                    "app/http/controllers/report.py",
                    "routes/pages.py",
                    ".env",
                    "src/controller.py",
                    "resources/translations/es.json",
                    "resources/views-extra/flags.txt",
                    "settings/features.toml",
                )
                for event in (Change.added, Change.modified, Change.deleted):
                    selected = [
                        file
                        for file in (*views, *backend)
                        if rule(event, str(self.root / file))
                    ]
                    self.assertEqual(selected, list(backend))

    def testPublicCatalogReload(self) -> None:
        """Leave only selected locale groups to the Inertia development client.

        Returns
        -------
        None
            Preserve backend restarts for other files, disabled groups and Jinja.
        """
        self.app.basePath = self.root
        config = {
            "app.language_path": "translations",
            "inertia.translations": True,
            "inertia.translation_groups": ["ui"],
        }
        self.app.config.side_effect = config.get
        public = str(self.root / "translations/es-CO/ui.json")
        rule = HotReloadFilter(self.app, (self.storage,))
        for event in (Change.added, Change.modified, Change.deleted):
            self.assertFalse(rule(event, public))
            for name in (
                "translations/es-CO.json",
                "translations/es-CO/mail.json",
                "translations/es-CO/nested/ui.json",
                "resources/lang/es-CO/ui.json",
                "app/controllers/page.py",
            ):
                self.assertTrue(rule(event, str(self.root / name)))
        config["inertia.translations"] = False
        self.assertTrue(HotReloadFilter(self.app, ())(Change.modified, public))
        config["inertia.translations"] = True
        self.app.routePages = ()
        self.assertTrue(HotReloadFilter(self.app, ())(Change.modified, public))

    def testCustomDirectories(self) -> None:
        """Recognize configured templates and a nested Vite project.

        Returns
        -------
        None
            Respect template directories and leave other watched files active.
        """
        self.app.basePath = self.root
        self.app.config.side_effect = {
            "inertia.client_path": "client",
            "view.paths": ["templates", str(self.root / "custom/views")],
            "filesystems.disks.public": {"path": "storage/media"},
            "vite": {"build_directory": "dist"},
        }.get
        rule = HotReloadFilter(self.app, (self.storage,))
        for file in (
            "templates/index.html",
            "custom/views/page.jinja",
            "client/src/main.ts",
            "client/resources/css/style.css",
            "client/resources/js/app.ts",
            "storage/media/dist/assets/app.js",
            "storage/inertia/client/manifest.json",
            "client/storage/inertia/ssr/server.mjs",
        ):
            self.assertFalse(rule(Change.modified, str(self.root / file)))
        self.assertTrue(rule(Change.modified, str(self.root / "templates/data.py")))
        self.assertTrue(
            rule(Change.modified, str(self.root / "client/src/config.json")),
        )

    async def testUnexpectedExit(self) -> None:
        """Drain the backend if Vite exits while the worker is serving.

        Returns
        -------
        None
            Surface the unexpected exit as a failed command.
        """
        child = Mock(returncode=7, wait=AsyncMock(return_value=7))
        with (
            patch.object(hot, "prepare_hot", return_value=self.root / "vite.js"),
            patch.object(hot, "_launch", return_value=child),
            patch.object(hot, "_wait_ready", new_callable=AsyncMock),
        ):
            server = hot.hot_server(
                self.app,
                host="localhost",
                port=8000,
                vite_port=None,
                stop=self.stop,
            )
            async with AsyncExitStack() as stack:
                await stack.enter_async_context(server)
                await asyncio.wait_for(self.stop.wait(), 3)
                with self.assertRaisesRegex(hot.HotServerError, "code 7"):
                    await stack.aclose()
        child.stdin.close.assert_called_once_with()
