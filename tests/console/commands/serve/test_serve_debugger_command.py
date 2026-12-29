# ruff: noqa: PT009, PT027
# Use Orionis TestCase assertions with their native failure messages.
"""
Verify the debugger contract through the serve command's argument parser.

Check listener selection, development safeguards and Vite interoperability.
"""

import asyncio
import os
import sys
from argparse import ArgumentError, ArgumentParser
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from orionis.console.commands.serve.serve import ServerCommand
from orionis.console.debugging import debugger_status
from orionis.support.types.sentinel import MISSING
from orionis.test import TestCase


class TestServeDebuggerCommand(TestCase):
    """
    Exercise debugger startup without opening sockets or launching child processes.

    Replace external servers while preserving the command's validation paths.
    """

    def setUp(self) -> None:
        """
        Isolate development settings, debugger state and server entry points.

        Returns
        -------
        None
            Keep the real option parser and command lifecycle active for each test.
        """
        self.enterContext(
            patch.dict(os.environ, APP_HOST="", APP_PORT="", VITE_PORT=""),
        )
        self.enterContext(patch.object(sys, "dont_write_bytecode", new=True))
        root = Path(self.enterContext(TemporaryDirectory()))
        self.app = Mock(basePath=root, routePages=())
        self.app.isProduction.return_value = False
        self.app.isDebug.return_value = True
        self.settings = {"app.env": "development", "app.port": 8001}
        self.app.config.side_effect = self.settings.get
        self.output = StringIO()
        self.parser = ArgumentParser(exit_on_error=False)
        for argument in ServerCommand.arguments:
            argument.addToParser(self.parser)
        self.error = self.enterContext(patch.object(ServerCommand, "error"))
        self.backend = self.enterContext(
            patch("orionis.console.commands.serve.worker.serve_embedded"),
        )
        self.supervise = self.enterContext(
            patch("orionis.console.commands.serve.serve.supervise", return_value=23),
        )
        self.hot = self.enterContext(patch("orionis.vite.development.hot.hot_server"))
        self.hot.return_value.__aenter__.return_value = "http://127.0.0.1:5174"
        self.sdk = Mock()
        self.sdk.is_client_connected.return_value = False
        self.sdk.listen.side_effect = lambda address: address
        self.enterContext(patch.dict(sys.modules, {"debugpy": self.sdk}))

    async def _serve(self, *args: str) -> int:
        """
        Dispatch one fresh command with the supplied CLI arguments.

        Parameters
        ----------
        *args : str
            Tokens following ``serve``.

        Returns
        -------
        int
            Status returned to the CLI.
        """
        command = ServerCommand()
        parsed = vars(self.parser.parse_args(args))
        command.setArguments({k: v for k, v in parsed.items() if v is not MISSING})
        async with asyncio.timeout(3):
            with redirect_stdout(self.output):
                return await command.handle(self.app)

    async def testKeepDebuggerOptIn(self) -> None:
        """
        Keep the regular development supervisor active with APP_DEBUG enabled.

        Returns
        -------
        None
            Preserve worker reload and avoid all debugger calls.
        """
        with patch("orionis.console.debugging.debugger.import_module") as load:
            self.assertEqual(await self._serve(), 23)
            load.assert_not_called()
        self.assertTrue(self.supervise.await_args_list[-1].kwargs["reload"])
        self.backend.assert_not_awaited()
        self.assertEqual(self.sdk.mock_calls, [])

    async def testMissingDebuggerShowsInstallationHint(self) -> None:
        """
        Report the optional development dependency before starting any service.

        Returns
        -------
        None
            Exit with an actionable diagnostic and keep both listeners closed.
        """
        with patch.dict(sys.modules, {"debugpy": None}):
            self.assertEqual(await self._serve("--hot", "--debugger"), 1)
        self.assertIn("uv add --dev debugpy", self.error.call_args.args[0])
        self.hot.assert_not_called()
        self.backend.assert_not_awaited()

    async def testReuseEditorSessionWithoutListening(self) -> None:
        """
        Reuse an editor-launched session even when the caller requests a wait.

        Returns
        -------
        None
            Avoid a second adapter and start the embedded backend immediately.
        """
        self.sdk.is_client_connected.return_value = True
        self.assertEqual(await self._serve("--debugger", "--debug-wait"), 0)
        self.sdk.configure.assert_not_called()
        self.sdk.listen.assert_not_called()
        self.backend.assert_awaited_once()
        self.assertIn("Reusing the attached debugger", self.output.getvalue())
        self.assertNotIn("Waiting for debugger", self.output.getvalue())

    async def testRestoreSessionOnBackendFailure(self) -> None:
        """
        Restore listener metadata when the HTTP server raises an exception.

        Returns
        -------
        None
            Keep the original failure and discard the pending connection watcher.
        """
        self.backend.side_effect = OSError("Backend startup failed")
        with (
            patch.dict(os.environ, GRANIAN_INTERFACE="previous"),
            debugger_status.set("outer session"),
        ):
            with self.assertRaisesRegex(OSError, "Backend startup failed"):
                await self._serve("--debugger", "--interface", "asgi")
            self.assertEqual(debugger_status.get(), "outer session")
            self.assertEqual(os.environ["GRANIAN_INTERFACE"], "previous")
        self.sdk.configure.assert_called_once_with(subProcess=False)

    async def testUseEmbeddedServerWithIndependentLoopbackListener(self) -> None:
        """
        Bind the debugger to loopback independently of the HTTP address.

        Returns
        -------
        None
            Honor both port boundaries and disable worker reload automatically.
        """
        cases = (
            ((), 5678),
            (("--debug-port=1",), 1),
            (("--no-reload", "--debug-port", "65535"), 65535),
        )
        for flags, port in cases:
            with self.subTest(flags=flags):
                self.sdk.reset_mock()
                self.backend.reset_mock()
                status = await self._serve("--debugger", "--host=::1", *flags)
                self.assertEqual(status, 0)
                self.sdk.listen.assert_called_once_with(("127.0.0.1", port))
                self.assertIn(f"127.0.0.1:{port}", self.output.getvalue())
                self.backend.assert_awaited_once()
                options = self.backend.await_args_list[-1].args[1]
                self.assertEqual((options.host, options.port), ("::1", 8001))
        self.supervise.assert_not_awaited()

    async def testKeepViteHotWithDebugger(self) -> None:
        """
        Retain managed Vite while serving directly in the debugger process.

        Returns
        -------
        None
            Share the shutdown signal and release Vite after the backend stops.
        """
        status = await self._serve("--hot", "--vite-port=5174", "--debugger")
        self.assertEqual(status, 0)
        self.sdk.listen.assert_called_once_with(("127.0.0.1", 5678))
        self.assertEqual(self.hot.call_args.kwargs["vite_port"], 5174)
        self.assertIs(
            self.hot.call_args.kwargs["stop"],
            self.backend.await_args_list[-1].args[2],
        )
        self.hot.return_value.__aexit__.assert_awaited_once()
        self.supervise.assert_not_awaited()

    async def testWaitForEditorBeforeStartingViteAndHttp(self) -> None:
        """
        Defer both services until the requested editor attaches.

        Returns
        -------
        None
            Start Vite and the embedded backend once the debugger is connected.
        """
        listening = asyncio.Event()
        connected = asyncio.Event()
        self.sdk.listen.side_effect = lambda _address: listening.set()
        self.sdk.is_client_connected.side_effect = connected.is_set
        async with asyncio.timeout(3), asyncio.TaskGroup() as tasks:
            command = tasks.create_task(
                self._serve("--debugger", "--debug-wait", "--hot"),
            )
            await listening.wait()
            self.hot.assert_not_called()
            self.backend.assert_not_awaited()
            connected.set()
        self.assertEqual(command.result(), 0)
        self.assertIn("Waiting for debugger", self.output.getvalue())
        self.assertIn("Debugger connected", self.output.getvalue())
        self.hot.assert_called_once()
        self.backend.assert_awaited_once()

    async def testInterruptDebuggerWaitBeforeLaunchingServers(self) -> None:
        """
        Honor a shutdown request received before an editor connects.

        Returns
        -------
        None
            Leave the command successfully without launching any server.
        """
        with patch("orionis.console.commands.serve.serve.shutdown_signals") as signals:
            self.sdk.listen.side_effect = lambda _: signals.call_args.args[0].set()
            status = await self._serve("--debugger", "--debug-wait", "--hot")
        self.assertEqual(status, 0)
        self.sdk.listen.assert_called_once()
        self.hot.assert_not_called()
        self.backend.assert_not_awaited()
        self.supervise.assert_not_awaited()

    async def testRejectConflictingOrMalformedOptions(self) -> None:
        """
        Reject dependent flags, invalid ports and collisions before startup.

        Returns
        -------
        None
            Identify the conflict without starting an HTTP or debugger listener.
        """
        cases = (
            (("--debug-port=5678",), "--debugger"),
            (("--debug-wait",), "--debugger"),
            (("--debugger", "--export"), "--export"),
            (("--debugger", "--debug-port=0"), "--debug-port"),
            (("--debugger", "--debug-port=-1"), "--debug-port"),
            (("--debugger", "--debug-port=65536"), "--debug-port"),
            (("--debugger", "--debug-port=8001"), "Orionis port"),
            (("--debugger", "--port=5678"), "Orionis port"),
            (("--debugger", "--hot", "--vite-port=5678"), "Vite port"),
        )
        for args, expected in cases:
            with self.subTest(args=args):
                self.error.reset_mock()
                self.assertEqual(await self._serve(*args), 1)
                self.assertIn(expected, self.error.call_args.args[0])
        with self.assertRaises(ArgumentError):
            await self._serve("--debugger", "--debug-port=auto")
        self.hot.assert_not_called()
        self.backend.assert_not_awaited()
        self.supervise.assert_not_awaited()
        self.sdk.listen.assert_not_called()

    async def testRejectInheritedPortConflicts(self) -> None:
        """
        Check collisions against effective environment ports and CLI overrides.

        Returns
        -------
        None
            Ignore inactive Vite settings and prioritize explicit ports.
        """
        os.environ.update(APP_PORT="5678", VITE_PORT="int:5678")
        self.assertEqual(await self._serve("--debugger"), 1)
        self.assertEqual(await self._serve("--debugger", "--port=8080", "--hot"), 1)
        self.sdk.listen.assert_not_called()
        self.hot.assert_not_called()
        self.assertEqual(await self._serve("--debugger", "--port=8080"), 0)
        self.backend.assert_awaited_once()

    async def testRestrictDebuggerToDebugEnabledDevelopment(self) -> None:
        """
        Refuse debugging outside a debug-enabled development application.

        Returns
        -------
        None
            Prevent the debugger and backend from starting in unsafe profiles.
        """
        for env, debug, production in (
            ("development", False, False),
            ("development", True, True),
            ("testing", True, False),
            ("production", True, True),
        ):
            with self.subTest(env=env, debug=debug, production=production):
                self.settings["app.env"] = env
                self.app.isDebug.return_value = debug
                self.app.isProduction.return_value = production
                self.assertEqual(await self._serve("--debugger"), 1)
                self.assertIn("development", self.error.call_args.args[0])
        self.sdk.listen.assert_not_called()
        self.backend.assert_not_awaited()
        self.supervise.assert_not_awaited()

    async def testReportDebuggerStartupFailure(self) -> None:
        """
        Return an error if the debugger cannot bind its socket.

        Returns
        -------
        None
            Avoid running the HTTP application without its requested debugger.
        """
        self.sdk.listen.side_effect = RuntimeError("Address already in use")
        self.assertEqual(await self._serve("--debugger", "--debug-port=5921"), 1)
        self.assertIn("5921", self.error.call_args.args[0])
        self.backend.assert_not_awaited()
        self.supervise.assert_not_awaited()
