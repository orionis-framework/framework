# ruff: noqa: PT009, PT027
# Use TestCase assertions and their rich failure messages.
"""Verify development-only Vite preparation before workers launch."""

import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, Mock, patch
from orionis.console.commands.serve.serve import ServerCommand
from orionis.inertia.client.build import client_sources, prepare_frontend
from orionis.test import TestCase
from orionis.vite.development.frontend import prepare_hot
from orionis.vite.development.toolchain import find_tool, tool_environment


class TestFrontend(TestCase):
    """Exercise standalone builds without a network or Node dependency."""

    def setUp(self) -> None:
        """Create a separate application and locked browser project.

        Returns
        -------
        None
            Provide isolated test inputs and a simulated npm and Vite toolchain.
        """
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.client = self.root / "nested client"
        self.storage = self.root / "storage/framework"
        self.output = self.root / "storage/app/public/build"
        self.manifest = self.root / "storage/inertia/client/manifest.json"
        self.vite = self.client / "node_modules/vite/bin/vite.js"
        self.entry = "resources/js/app.ts"
        self.source = self.client / self.entry
        self.source.parent.mkdir(parents=True)
        self.source.touch()
        self.package = self.client / "package.json"
        self.tools = {
            "vite": "8.4.1",
            "@inertiajs/vite": "3.12.0",
            "@orionis-framework/vite-plugin": "0.4.0",
        }
        self.package.write_text(
            json.dumps(
                {
                    "scripts": {"build": "vite build"},
                    "devDependencies": self.tools,
                },
            ),
            encoding="utf-8",
        )
        self.lock = self.client / "package-lock.json"
        self.packages = {
            "": {"devDependencies": self.tools},
            **{
                f"node_modules/{name}": {
                    "version": version,
                    "integrity": "sha512-fixture",
                }
                for name, version in self.tools.items()
            },
        }
        self.lock.write_text(
            json.dumps({"lockfileVersion": 3, "packages": self.packages}),
            encoding="utf-8",
        )
        self.app = Mock()
        self.app.basePath = self.root
        self.app.routePages = (self.root / "routes/pages.py",)
        self.app.isProduction.return_value = False
        self.app.isDebug.return_value = True
        self.app.path.side_effect = {
            "root": self.root,
            "storage_framework": self.storage,
        }.__getitem__
        self.config = {
            "app.env": "development",
            "inertia.entry": self.entry,
            "inertia.client_path": self.client.name,
            "inertia.manifest": "storage/inertia/client/manifest.json",
            "filesystems": {},
        }
        self.app.config.side_effect = self.config.get
        self.which = self.enterContext(
            patch(
                "orionis.vite.development.toolchain.shutil.which",
                side_effect=lambda tool: Path(tool).stem,
            ),
        )
        self.execute = self.enterContext(
            patch(
                "orionis.vite.development.toolchain.subprocess.run",
                side_effect=self.runTool,
            ),
        )
        self.enterContext(patch("orionis.inertia.client.build.sys.stderr"))

    def writeManifest(self) -> None:
        """Create the expected entry and its browser response.

        Returns
        -------
        None
            Make the manifest valid for the framework's release loader.
        """
        self.manifest.parent.mkdir(parents=True, exist_ok=True)
        self.output.mkdir(parents=True, exist_ok=True)
        (self.output / "app.js").touch()
        self.manifest.write_text(
            json.dumps({self.entry: {"file": "app.js", "isEntry": True}}),
            encoding="utf-8",
        )

    def runTool(
        self,
        args: list[str],
        *,
        cwd: Path,
        env: dict[str, str],
        stdin: int,
        check: bool,
    ) -> None:
        """Emulate successful tools and assert their exact execution boundary.

        Parameters
        ----------
        args : list[str]
            Individual arguments passed to the executable.
        cwd : pathlib.Path
            Selected client directory.
        env : dict[str, str]
            Settings selected for this tool.
        stdin : int
            Disabled input stream for automatic builds.
        check : bool
            Require a successful process exit.

        Returns
        -------
        None
            Leave a local Vite installation or a completed client manifest.
        """
        self.assertEqual(cwd, self.client)
        self.assertEqual(stdin, subprocess.DEVNULL)
        self.assertNotIn("APP_KEY", env)
        self.assertNotIn("NODE_OPTIONS", env)
        self.assertTrue(check)
        if args[0] == "npm":
            self.assertEqual(args[1], "ci")
            self.assertIn("--ignore-scripts", args)
            self.vite.parent.mkdir(parents=True, exist_ok=True)
            self.vite.touch()
            for name in self.tools:
                package = self.client / "node_modules" / name / "package.json"
                package.parent.mkdir(parents=True, exist_ok=True)
                package.write_text(json.dumps({"name": name}), encoding="utf-8")
        else:
            self.assertEqual(
                args,
                [
                    "node",
                    str(self.vite),
                    "build",
                    "--no-emptyOutDir",
                ],
            )
            self.writeManifest()

    def testHotUsesManagedInstallationWithoutBuilding(self) -> None:
        """Reuse an npm installation without running a build in hot mode.

        Returns
        -------
        None
            Verify a changed lock triggers only a new dependency installation.
        """
        self.assertEqual(prepare_hot(self.client, inertia=True), self.vite)
        self.assertEqual(prepare_hot(self.client, inertia=True), self.vite)
        self.execute.assert_called_once()
        self.lock.write_text(self.lock.read_text() + "\n", encoding="utf-8")
        self.assertEqual(prepare_hot(self.client, inertia=True), self.vite)
        self.assertEqual(self.execute.call_count, 2)
        self.assertFalse(self.manifest.exists())

    def testHotJinjaWithoutInertiaOrBuildScript(self) -> None:
        """Install a locked Jinja project without requiring an Inertia adapter.

        Returns
        -------
        None
            Require the optional transform only when serving native pages.
        """
        self.tools.pop("@inertiajs/vite")
        self.packages.pop("node_modules/@inertiajs/vite")
        self.package.write_text(
            json.dumps({"dependencies": self.tools}),
            encoding="utf-8",
        )
        self.lock.write_text(json.dumps({"packages": self.packages}), encoding="utf-8")
        self.assertEqual(prepare_hot(self.client, inertia=False), self.vite)
        with self.assertRaisesRegex(ValueError, "@inertiajs/vite"):
            prepare_hot(self.client, inertia=True)
        self.execute.assert_called_once()
        self.assertFalse(self.manifest.exists())

    def testHotPreservesManualInstallation(self) -> None:
        """Keep a manually maintained Vite installation without a lockfile.

        Returns
        -------
        None
            Reject missing plugins without replacing the developer's packages.
        """
        self.lock.unlink()
        with self.assertRaisesRegex(RuntimeError, "Vite is missing"):
            prepare_hot(self.client, inertia=True)
        self.vite.parent.mkdir(parents=True)
        self.vite.touch()
        for name in ("vite", "@inertiajs/vite"):
            package = self.client / "node_modules" / name / "package.json"
            package.parent.mkdir(parents=True, exist_ok=True)
            package.touch()
        with self.assertRaisesRegex(RuntimeError, "@orionis-framework/vite-plugin"):
            prepare_hot(self.client, inertia=True)
        plugin = self.client / "node_modules/@orionis-framework/vite-plugin"
        plugin.mkdir(parents=True)
        (plugin / "package.json").touch()
        self.assertEqual(prepare_hot(self.client, inertia=True), self.vite)
        self.execute.assert_not_called()
        self.assertFalse((self.client / "node_modules/.orionis-lock").exists())

    def testHotRequiresAProjectAndLockedPackagesBeforeInstalling(self) -> None:
        """Reject unrelated projects and unverified npm dependencies.

        Returns
        -------
        None
            Keep npm inactive until a complete lockfile is available.
        """
        self.packages["node_modules/vite"].pop("integrity")
        self.lock.write_text(json.dumps({"packages": self.packages}), encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "Vite is missing"):
            prepare_hot(self.client, inertia=False)
        self.package.unlink()
        with self.assertRaisesRegex(ValueError, "package.json"):
            prepare_hot(self.client, inertia=False)
        self.execute.assert_not_called()

    def testHotEnvironment(self) -> None:
        """Expose public Vite settings without passing private values to Node.

        Returns
        -------
        None
            Restrict hot development to the intended process environment.
        """
        with patch.dict(
            os.environ,
            {"NPM_TOKEN": "registry"},
            APP_KEY="private",
            NODE_OPTIONS="--trace-warnings",
            VITE_THEME="blue",
            PUBLIC_PATH="storage/site",
            ORIONIS_VITE_BUILD_DIRECTORY="browser",
            NODE_ENV="production",
        ):
            env = tool_environment("hot")
            self.assertEqual(env["VITE_THEME"], "blue")
            self.assertEqual(env["NODE_ENV"], "development")
            self.assertTrue({"APP_KEY", "NODE_OPTIONS", "NPM_TOKEN"}.isdisjoint(env))
            build = tool_environment("vite")
            self.assertEqual(build["PUBLIC_PATH"], "storage/site")
            self.assertEqual(build["ORIONIS_VITE_BUILD_DIRECTORY"], "browser")
            self.assertEqual(build.get("VIRTUAL_ENV"), env.get("VIRTUAL_ENV"))
            self.assertTrue({"APP_KEY", "NODE_OPTIONS", "NPM_TOKEN"}.isdisjoint(build))
            self.assertEqual(os.environ["NODE_ENV"], "production")

    def testCachedBuildAndInvalidation(self) -> None:
        """Rebuild once for each source change and reinstall after a lock change.

        Returns
        -------
        None
            Verify unchanged starts skip even the executable lookup.
        """
        prepare_frontend(self.app)
        self.assertEqual(self.execute.call_count, 2)
        self.which.reset_mock()
        prepare_frontend(self.app)
        self.which.assert_not_called()
        self.source.write_text("import './Pages/Home.vue'", encoding="utf-8")
        prepare_frontend(self.app)
        self.assertEqual(self.execute.call_count, 3)
        self.lock.write_text(self.lock.read_text() + "\n", encoding="utf-8")
        prepare_frontend(self.app)
        self.assertEqual(self.execute.call_count, 5)
        self.source.unlink()
        prepare_frontend(self.app)
        self.assertEqual(self.execute.call_count, 6)

    def testSourceFingerprintSkipsRedirectedTrees(self) -> None:
        """Prune linked trees and nested dependencies before scanning sources.

        Returns
        -------
        None
            Detect only changes to files in regular source directories.
        """
        linked = self.source.parent / "linked"
        dependencies = self.source.parent / "node_modules"
        pages = self.source.parent / "pages"
        for folder in (linked, dependencies, pages):
            folder.mkdir()
        with patch.object(
            Path,
            "is_junction",
            autospec=True,
            side_effect=lambda path: path == linked,
        ):
            prepare_frontend(self.app)
            self.execute.reset_mock()
            (linked / "secret.ts").touch()
            (dependencies / "package.js").touch()
            prepare_frontend(self.app)
            self.execute.assert_not_called()
            (pages / "Home.vue").touch()
            prepare_frontend(self.app)
            self.execute.assert_called_once()

    def testPublicDiskBuildAndReuse(self) -> None:
        """Prepare and reuse a public disk release with a private manifest.

        Returns
        -------
        None
            Respect custom disk and build directories and repair missing assets.
        """
        self.config["filesystems.disks.public"] = {"path": "storage/media"}
        self.config["vite"] = {"build_directory": "frontend"}
        self.output = self.root / "storage/media/frontend"
        prepare_frontend(self.app)
        self.assertTrue(self.manifest.is_file())
        self.assertTrue((self.output / "app.js").is_file())
        self.assertEqual(self.execute.call_count, 2)
        self.execute.reset_mock()
        prepare_frontend(self.app)
        self.execute.assert_not_called()
        (self.output / "app.js").unlink()
        prepare_frontend(self.app)
        self.execute.assert_called_once()
        self.assertTrue((self.output / "app.js").is_file())
        self.assertFalse((self.root / "public").exists())

    def testSourceWatchAndPlugin(self) -> None:
        """Rebuild on Vite or adapter edits and ignore private generated files.

        Returns
        -------
        None
            Track client sources without relying on a local plugin copy.
        """
        config = self.client / "vite.config.ts"
        svelte = self.client / "svelte.config.js"
        config.touch()
        svelte.touch()
        prepare_frontend(self.app)
        self.assertCountEqual(
            client_sources(self.client),
            (self.package, self.lock, self.source.parent, config, svelte),
        )
        for file in (
            self.output / "app.js",
            self.root / "resources/views/app.html",
            self.client / "storage/inertia/ssr/server.mjs",
            self.client / "node_modules/@orionis-framework/vite-plugin/inertia.js",
        ):
            file.parent.mkdir(parents=True, exist_ok=True)
            file.touch()
        prepare_frontend(self.app)
        self.assertEqual(self.execute.call_count, 2)
        config.write_text("export default {}", encoding="utf-8")
        prepare_frontend(self.app)
        svelte.write_text("export default {}", encoding="utf-8")
        prepare_frontend(self.app)
        self.assertEqual(self.execute.call_count, 4)

    def testOnlyLockedPluginProjectsCanBuild(self) -> None:
        """Skip unrelated Vite projects and unverified local plugin links.

        Returns
        -------
        None
            Avoid tool resolution until the project declares locked dependencies.
        """
        self.writeManifest()
        for name in tuple(self.tools):
            with self.subTest(name=name), patch.dict(self.tools):
                self.tools.pop(name)
                self.package.write_text(
                    json.dumps(
                        {
                            "scripts": {"build": "vite build"},
                            "devDependencies": self.tools,
                        },
                    ),
                    encoding="utf-8",
                )
                prepare_frontend(self.app)
        self.package.write_text(
            json.dumps(
                {
                    "scripts": {"build": "vite build"},
                    "dependencies": self.tools,
                },
            ),
            encoding="utf-8",
        )
        plugin = "node_modules/@orionis-framework/vite-plugin"
        for item in (None, {}, {"link": True, "integrity": "sha512-local"}):
            with self.subTest(item=item), patch.dict(self.packages, {plugin: item}):
                self.lock.write_text(
                    json.dumps({"packages": self.packages}),
                    encoding="utf-8",
                )
                prepare_frontend(self.app)
        self.which.assert_not_called()
        self.assertFalse(self.storage.exists())

    def testIgnoreInvalidOwnership(self) -> None:
        """Leave developer-managed dependencies intact after a malformed stamp.

        Returns
        -------
        None
            Keep npm ci away from installations without a valid owner marker.
        """
        self.vite.parent.mkdir(parents=True)
        self.vite.touch()
        (self.client / "node_modules/.orionis-lock").write_bytes(b"invalid")
        prepare_frontend(self.app)
        self.execute.assert_called_once()
        self.assertEqual(self.execute.call_args.args[0][0], "node")

    def testToolLookupSkipsImplicitWorkingDirectory(self) -> None:
        """Search only explicitly configured absolute executable directories.

        Returns
        -------
        None
            Ignore empty and relative PATH entries on every platform.
        """
        with (
            patch("os.get_exec_path", return_value=["", ".", "tools"]),
            self.assertRaises(RuntimeError),
        ):
            find_tool("node")
        with self.assertRaises(ValueError):
            find_tool("project-script")
        self.which.assert_not_called()

    def testRepairPartialBuild(self) -> None:
        """Recover from deleted assets and interrupted manifest writes.

        Returns
        -------
        None
            Rebuild once per invalid release while preserving installed tools.
        """
        prepare_frontend(self.app)
        (self.output / "app.js").unlink()
        prepare_frontend(self.app)
        self.assertTrue((self.output / "app.js").is_file())
        self.manifest.write_text("{", encoding="utf-8")
        prepare_frontend(self.app)
        self.manifest.write_text('{"chunk": null}', encoding="utf-8")
        prepare_frontend(self.app)
        prepare_frontend(self.app)
        self.assertEqual(self.execute.call_count, 5)

    def testClientEnvironmentChanges(self) -> None:
        """Detect new, changed and removed Vite environment files.

        Returns
        -------
        None
            Rebuild on each edit without storing environment values.
        """
        prepare_frontend(self.app)
        dotenv = self.client / ".env.production.local"
        dotenv.write_text("VITE_THEME=red", encoding="utf-8")
        prepare_frontend(self.app)
        dotenv.write_text("VITE_THEME=green", encoding="utf-8")
        prepare_frontend(self.app)
        dotenv.unlink()
        prepare_frontend(self.app)
        self.assertEqual(self.execute.call_count, 5)

    def testSeparateBuildSettings(self) -> None:
        """Keep registry credentials away from Vite and detect public settings.

        Returns
        -------
        None
            Rebuild only when the public configuration changes.
        """
        with patch.dict(
            os.environ,
            {"NPM_TOKEN": "registry"},
            APP_KEY="private",
            VITE_THEME="blue",
            NODE_OPTIONS="--trace-warnings",
        ):
            prepare_frontend(self.app)
            npm, vite = self.execute.call_args_list
            self.assertEqual(npm.kwargs["env"]["NPM_TOKEN"], "registry")
            self.assertNotIn("VITE_THEME", npm.kwargs["env"])
            self.assertNotIn("NPM_TOKEN", vite.kwargs["env"])
            self.assertEqual(vite.kwargs["env"]["VITE_THEME"], "blue")
            self.assertEqual(vite.kwargs["env"]["NODE_ENV"], "production")
            with patch.dict(os.environ, APP_KEY="changed"):
                prepare_frontend(self.app)
                self.assertEqual(self.execute.call_count, 2)
                with patch.dict(os.environ, VITE_THEME="green"):
                    prepare_frontend(self.app)
                    self.assertEqual(self.execute.call_count, 3)

    def testMalformedProject(self) -> None:
        """Reject malformed package sections before attempting a build.

        Returns
        -------
        None
            Report a recoverable configuration error during an edit.
        """
        for payload in ("[]", '{"scripts": null}', '{"dependencies": 5}'):
            self.package.write_text(payload, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "package.json"):
                prepare_frontend(self.app)
        self.which.assert_not_called()

    def testRejectLinkedControlFiles(self) -> None:
        """Reject hard links before updating ownership or build state.

        Returns
        -------
        None
            Preserve the original file without running tools.
        """
        original = self.root / "original"
        original.write_bytes(b"unchanged")
        for target in (
            self.storage / "inertia-client.sha256",
            self.storage / "inertia-client.lock",
            self.client / "node_modules/.orionis-lock",
        ):
            target.parent.mkdir(parents=True, exist_ok=True)
            target.unlink(missing_ok=True)
            target.hardlink_to(original)
            with self.assertRaisesRegex(ValueError, "regular"):
                prepare_frontend(self.app)
            target.unlink()
        self.execute.assert_not_called()
        self.assertEqual(original.read_bytes(), b"unchanged")

    def testConcurrentStarts(self) -> None:
        """Serialize multiple preparations against the same application.

        Returns
        -------
        None
            Run npm and Node only once for all the callers.
        """
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(prepare_frontend, [self.app] * 4))
        self.assertEqual(self.execute.call_count, 2)

    def testExistingReleaseAndLocalDependencies(self) -> None:
        """Honor previously built files and developer-owned dependencies.

        Returns
        -------
        None
            Keep a deployment functional without Node and avoid replacing modules.
        """
        self.writeManifest()
        prepare_frontend(self.app)
        self.which.assert_not_called()
        self.vite.parent.mkdir(parents=True)
        self.vite.touch()
        self.lock.write_text(self.lock.read_text() + "\n", encoding="utf-8")
        prepare_frontend(self.app)
        self.execute.assert_called_once()
        self.assertEqual(self.execute.call_args.args[0][0], "node")

    def testExternalOrDisabledClient(self) -> None:
        """Keep Vite, production and custom release workflows independent.

        Returns
        -------
        None
            Skip all tool discovery when local preparation does not apply.
        """
        for key, value in (
            ("inertia.auto_build", False),
            ("inertia.manifest", "client/manifest.json"),
            ("inertia.dev_origin", "http://127.0.0.1:5173"),
            ("app.env", "testing"),
            ("app.env", "production"),
        ):
            with (
                self.subTest(key=key, value=value),
                patch.dict(self.config, {key: value}),
            ):
                prepare_frontend(self.app)
        self.app.isDebug.return_value = False
        prepare_frontend(self.app)
        self.app.isDebug.return_value = True
        self.package.write_text(
            '{"scripts":{"build":"custom"},"dependencies":{"vite":"8"}}',
            encoding="utf-8",
        )
        prepare_frontend(self.app)
        self.package.unlink()
        prepare_frontend(self.app)
        self.which.assert_not_called()

    def testRejectedPaths(self) -> None:
        """Keep traversal, redirected outputs and external client paths out.

        Returns
        -------
        None
            Prevent tool execution for every invalid configuration.
        """
        for client in ("../sibling", str(self.root.parent)):
            with (
                patch.dict(self.config, {"inertia.client_path": client}),
                self.assertRaises(ValueError),
            ):
                prepare_frontend(self.app)
        if os.name != "nt":
            self.output.parent.mkdir(parents=True)
            self.output.symlink_to(self.client, target_is_directory=True)
            with self.assertRaises(ValueError):
                prepare_frontend(self.app)
        self.which.assert_not_called()

    def testMissingOrFailedTool(self) -> None:
        """Report setup errors without launching workers or recording success.

        Returns
        -------
        None
            Leave no completed build when a dependency or build tool fails.
        """
        self.which.side_effect = None
        self.which.return_value = None
        with self.assertRaisesRegex(RuntimeError, "Node.js"):
            prepare_frontend(self.app)
        self.which.side_effect = lambda tool: Path(tool).stem
        self.execute.side_effect = subprocess.CalledProcessError(1, ["npm"])
        with self.assertRaisesRegex(RuntimeError, "exit 1"):
            prepare_frontend(self.app)
        self.assertFalse(self.manifest.exists())
        self.assertFalse((self.storage / "inertia-client.sha256").exists())

    async def testServeLaunchBoundary(self) -> None:
        """Prepare a local frontend before the supervisor only for page apps.

        Returns
        -------
        None
            Avoid execution on an export and an ordinary HTTP application.
        """
        command = ServerCommand()
        command.setArguments({"export": True})
        with (
            patch(
                "orionis.console.commands.serve.serve.build_launch",
                return_value=(["granian"], {}),
            ),
            patch.object(command, "textInfoBold"),
            patch.object(command, "textInfo"),
            patch.object(command, "textMuted"),
            patch.object(command, "newLine"),
            patch.object(command, "exitSuccess"),
            patch(
                "orionis.console.commands.serve.serve.supervise",
                new_callable=AsyncMock,
                return_value=0,
            ) as supervisor,
            patch.object(command, "_ServerCommand__isDebugMode", return_value=False),
        ):
            self.assertEqual(await command.handle(self.app), 0)
            self.which.assert_not_called()
            supervisor.assert_not_awaited()
            command.setArguments({"export": False})
            with patch.object(self.app, "routePages", ()):
                self.assertEqual(await command.handle(self.app), 0)
            self.which.assert_not_called()
            self.assertEqual(await command.handle(self.app), 0)
            self.assertTrue(self.manifest.is_file())
            self.assertEqual(supervisor.await_count, 2)
