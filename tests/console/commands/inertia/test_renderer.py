# ruff: noqa: PT009, PT027
# Use the framework's unittest-compatible assertions.
"""Exercise cooperative supervision of the optional Inertia renderer."""

import asyncio
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, Mock, patch
from orionis.console.commands.inertia import renderer
from orionis.console.commands.inertia.ssr import (
    InertiaStartSsrCommand,
    InertiaStatusCommand,
    InertiaStopSsrCommand,
)
from orionis.test import TestCase


def _application(root: Path, client: str = ".") -> Mock:
    """
    Configure a disposable application with private control storage.

    Parameters
    ----------
    root : pathlib.Path
        Project root owned by this test.
    client : str, optional
        Client directory relative to the project.

    Returns
    -------
    unittest.mock.Mock
        Application with Inertia enabled and isolated runtime paths.
    """
    app = Mock()
    app.routePages = (root / "routes/pages.py",)
    app.path.side_effect = {
        "root": root,
        "storage_framework": root / "storage/framework",
    }.__getitem__
    app.config.side_effect = {"inertia.client_path": client}.get
    return app


def _bundle(client: Path, source: str = "") -> Path:
    """
    Write a local renderer entry point.

    Parameters
    ----------
    client : pathlib.Path
        Selected client directory.
    source : str, optional
        Node script for the renderer fixture.

    Returns
    -------
    pathlib.Path
        Absolute path to the renderer bundle.
    """
    script = client / "storage/inertia/ssr/server.mjs"
    script.parent.mkdir(parents=True)
    script.write_text(source, encoding="utf-8")
    return script


class TestRendererCommands(TestCase):
    """Verify that SSR commands never target arbitrary processes or remote services."""

    async def testRequiresRoutes(self) -> None:
        """
        Reject projects without Inertia routes before touching runtime state.

        Returns
        -------
        None
            Ensure all three commands remain inactive for other stacks.
        """
        app = Mock(routePages=())
        for command in (
            InertiaStartSsrCommand(),
            InertiaStopSsrCommand(),
            InertiaStatusCommand(),
        ):
            with patch.object(command, "error"):
                self.assertEqual(await command.handle(app), 1)
        app.path.assert_not_called()

    async def testMissingBundleOrNode(self) -> None:
        """
        Fail cleanly on missing prerequisites and release acquired locks.

        Returns
        -------
        None
            Ensure an inactive renderer can be stopped repeatedly.
        """
        with TemporaryDirectory() as tmp:
            root = await asyncio.to_thread(Path(tmp).resolve)
            app = _application(root)
            start = InertiaStartSsrCommand()
            with (
                patch.object(start, "error") as error,
                patch.object(renderer, "find_tool", side_effect=RuntimeError) as find,
            ):
                self.assertEqual(await start.handle(app), 1)
                self.assertIn("build:ssr", error.call_args.args[0])
                find.assert_not_called()
                await asyncio.to_thread(_bundle, root)
                self.assertEqual(await start.handle(app), 1)
                self.assertIn("Node.js", error.call_args.args[0])
                find.assert_called_once_with("node")
            self.assertEqual((await renderer.manage(app, "inertia:status"))[0], 1)
            self.assertEqual((await renderer.manage(app, "inertia:stop-ssr"))[0], 0)

    async def testPrivateControlStorage(self) -> None:
        """
        Reject external control paths before creating directories or locks.

        Returns
        -------
        None
            Keep supervisor state inside the current project for every operation.
        """
        with TemporaryDirectory() as tmp:
            parent = await asyncio.to_thread(Path(tmp).resolve)
            root = parent / "app"
            outside = parent / "other"
            app = _application(root)
            app.path.side_effect = {
                "root": root,
                "storage_framework": outside,
            }.__getitem__
            for command in (
                InertiaStartSsrCommand(),
                InertiaStopSsrCommand(),
                InertiaStatusCommand(),
            ):
                with patch.object(command, "error"):
                    self.assertEqual(await command.handle(app), 1)
            self.assertFalse(await asyncio.to_thread(outside.exists))

    async def testRedirectedClientOrControlPath(self) -> None:
        """
        Refuse redirected client, renderer and supervisor files.

        Returns
        -------
        None
            Exercise junction checks on every platform without administrator rights.
        """
        with TemporaryDirectory() as tmp:
            root = await asyncio.to_thread(Path(tmp).resolve)
            client = root / "frontend"
            script = await asyncio.to_thread(_bundle, client)
            storage = root / "storage/framework"
            app = _application(root, "frontend")
            start = InertiaStartSsrCommand()
            with (
                patch.object(renderer, "find_tool") as find,
                patch.object(start, "error"),
            ):
                for path in (
                    client,
                    script.parent,
                    script,
                    storage,
                    storage / ".inertia-ssr.control.lock",
                    storage / ".inertia-ssr.lock",
                    storage / ".inertia-ssr.stop",
                ):
                    with (
                        self.subTest(path=path),
                        patch.object(
                            Path,
                            "is_junction",
                            autospec=True,
                            side_effect=path.__eq__,
                        ),
                    ):
                        self.assertEqual(await start.handle(app), 1)
                find.assert_not_called()

    async def testLaunchAndExitCode(self) -> None:
        """
        Keep runtime flags and client paths separate from shell input.

        Returns
        -------
        None
            Verify production dependencies, secret isolation and failure status.
        """
        with TemporaryDirectory(prefix="inertia project ") as tmp:
            root = await asyncio.to_thread(Path(tmp).resolve)
            client = root / "frontend"
            script = await asyncio.to_thread(_bundle, client)
            app = _application(root, "frontend")
            start = InertiaStartSsrCommand()
            process = Mock(returncode=17)
            with (
                patch.object(start, "error"),
                patch.dict(os.environ, NODE_ENV="development", APP_KEY="test-only"),
                patch.object(renderer, "find_tool", return_value="node"),
                patch.object(
                    asyncio,
                    "create_subprocess_exec",
                    return_value=process,
                ) as launch,
            ):
                self.assertEqual(await start.handle(app), 17)
                self.assertEqual(os.environ["NODE_ENV"], "development")
            self.assertEqual(
                launch.call_args.args,
                ("node", "--optimize-for-size", str(script)),
            )
            self.assertEqual(launch.call_args.kwargs["cwd"], client)
            env = launch.call_args.kwargs["env"]
            self.assertEqual(env["NODE_ENV"], "production")
            self.assertNotIn("APP_KEY", env)
            process.terminate.assert_not_called()

    async def testStopOwnsChild(self) -> None:
        """
        Keep concurrent commands scoped to a single project's supervisor.

        Returns
        -------
        None
            Verify duplicate detection, local status and cooperative stop.
        """
        with TemporaryDirectory() as tmp:
            root = await asyncio.to_thread(Path(tmp).resolve)
            await asyncio.to_thread(_bundle, root)
            app = _application(root)
            other = _application(root / "other")
            process = Mock(returncode=None, wait=AsyncMock(return_value=0))
            started = asyncio.Event()
            with (
                patch.object(renderer, "find_tool", return_value="node"),
                patch.object(
                    asyncio,
                    "create_subprocess_exec",
                    side_effect=lambda *_a, **_kw: started.set() or process,
                ) as launch,
            ):
                async with asyncio.timeout(12), asyncio.TaskGroup() as tasks:
                    active = tasks.create_task(
                        renderer.manage(app, "inertia:start-ssr"),
                    )
                    await started.wait()
                    status = await renderer.manage(app, "inertia:status")
                    self.assertEqual(status[0], 0)
                    duplicate = await renderer.manage(app, "inertia:start-ssr")
                    self.assertEqual(duplicate[0], 1)
                    other_status = await renderer.manage(other, "inertia:status")
                    self.assertEqual(other_status[0], 1)
                    await renderer.manage(other, "inertia:stop-ssr")
                    process.terminate.assert_not_called()
                    result = await renderer.manage(app, "inertia:stop-ssr")
                    self.assertEqual(result[0], 0)
            self.assertEqual(active.result()[0], 0)
            launch.assert_awaited_once()
            process.terminate.assert_called_once()
            process.wait.assert_awaited_once()
            process.kill.assert_not_called()
            self.assertEqual((await renderer.manage(app, "inertia:status"))[0], 1)

    async def testCancelReapsChild(self) -> None:
        """
        Propagate cancellation only after waiting for the child process.

        Returns
        -------
        None
            Verify shutdown and release of the renderer lock.
        """
        with TemporaryDirectory() as tmp:
            root = await asyncio.to_thread(Path(tmp).resolve)
            await asyncio.to_thread(_bundle, root)
            app = _application(root)
            process = Mock(returncode=None, wait=AsyncMock(return_value=0))
            started = asyncio.Event()
            with (
                patch.object(renderer, "find_tool", return_value="node"),
                patch.object(
                    asyncio,
                    "create_subprocess_exec",
                    side_effect=lambda *_a, **_kw: started.set() or process,
                ),
            ):
                async with asyncio.timeout(10), asyncio.TaskGroup() as tasks:
                    active = tasks.create_task(
                        renderer.manage(app, "inertia:start-ssr"),
                    )
                    await started.wait()
                    active.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await active
            process.terminate.assert_called_once()
            process.wait.assert_awaited_once()
            self.assertEqual((await renderer.manage(app, "inertia:status"))[0], 1)

    async def testNodeRuntime(self) -> None:
        """
        Exercise the production environment with a real Node process when present.

        Returns
        -------
        None
            Verify runtime flags and a zero exit without opening a TCP port.
        """
        if not shutil.which("node"):
            self.skipTest("Node.js is unavailable.")
        with TemporaryDirectory() as tmp:
            root = await asyncio.to_thread(Path(tmp).resolve)
            await asyncio.to_thread(
                _bundle,
                root,
                "if (process.env.NODE_ENV !== 'production' || process.env.APP_KEY "
                "|| process.env.NODE_OPTIONS || process.env.SSR_PORT "
                "|| !process.execArgv.includes('--optimize-for-size')) process.exit(7)",
            )
            with patch.dict(
                os.environ,
                APP_KEY="test-only",
                NODE_OPTIONS="--trace-warnings",
                SSR_PORT="13888",
            ):
                code, message = await renderer.manage(
                    _application(root),
                    "inertia:start-ssr",
                )
            self.assertEqual(code, 0, message)
