# ruff: noqa: PT009, PT027
# Use Orionis TestCase assertions and their native failure messages.
"""Test the CLI contract between the HTTP supervisor and managed Vite."""

import os
from argparse import ArgumentError, ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, Mock, patch
from orionis.console.commands.serve.serve import ServerCommand
from orionis.support.types.sentinel import MISSING
from orionis.test import TestCase
from orionis.vite.development.hot import HotServerError


class TestHotCommand(TestCase):
    """Exercise Vite option parsing and coordinated startup without binding ports."""

    def setUp(self) -> None:
        """Isolate the backend and Vite launchers behind the actual command parser.

        Returns
        -------
        None
            Configure a local development application for this invocation.
        """
        self.enterContext(
            patch.dict(os.environ, APP_HOST="", APP_PORT="", VITE_PORT=""),
        )
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.app = Mock(basePath=root, routePages=(root / "routes/pages.py",))
        self.app.isProduction.return_value = False
        self.app.isDebug.return_value = True
        self.settings = {"app.env": "development", "filesystems": {}, "app.port": 8001}
        self.app.config.side_effect = self.settings.get
        self.command = ServerCommand()
        self.parser = ArgumentParser(exit_on_error=False)
        for argument in self.command.arguments:
            argument.addToParser(self.parser)
        self.enterContext(
            patch.object(
                self.command,
                "_ServerCommand__isDebugMode",
                return_value=False,
            ),
        )
        self.error = self.enterContext(patch.object(self.command, "error"))
        self.hot = self.enterContext(patch("orionis.vite.development.hot.hot_server"))
        self.prepare = self.enterContext(
            patch("orionis.inertia.client.build.prepare_frontend"),
        )
        self.backend = self.enterContext(
            patch(
                "orionis.console.commands.serve.serve.supervise",
                new_callable=AsyncMock,
                return_value=23,
            ),
        )

    async def _serve(self, *args: str) -> int:
        """Parse a serve invocation through the command's registered arguments.

        Parameters
        ----------
        *args : str
            Command tokens following the serve signature.

        Returns
        -------
        int
            Exit status reported to the console kernel.
        """
        supplied = vars(self.parser.parse_args(args))
        self.command.setArguments(
            {k: v for k, v in supplied.items() if v is not MISSING},
        )
        return await self.command.handle(self.app)

    async def testEnvironmentPorts(self) -> None:
        """Read server settings through the native environment facade.

        Returns
        -------
        None
            Apply both ports and the backend host to the intended listeners.
        """
        os.environ.update(
            APP_HOST="127.0.0.2",
            APP_PORT="8002",
            VITE_PORT="int:5175",
        )
        self.assertEqual(await self._serve("--hot"), 23)
        options = self.backend.await_args_list[-1].args[1]
        self.assertEqual((options.host, options.port), ("127.0.0.2", 8002))
        self.assertEqual(self.hot.call_args.kwargs["host"], "127.0.0.2")
        self.assertEqual(self.hot.call_args.kwargs["port"], 8002)
        self.assertEqual(self.hot.call_args.kwargs["vite_port"], 5175)

    async def testOverrideEnvironment(self) -> None:
        """Skip invalid environment settings overridden by command arguments.

        Returns
        -------
        None
            Use the supplied host and ports for one invocation only.
        """
        os.environ.update(APP_HOST="bad:80", APP_PORT="int:x", VITE_PORT="false")
        status = await self._serve(
            "--hot",
            "--host=127.0.0.3",
            "--port=8003",
            "--vite-port=5176",
        )
        self.assertEqual(status, 23)
        self.assertEqual(self.hot.call_args.kwargs["host"], "127.0.0.3")
        self.assertEqual(self.hot.call_args.kwargs["port"], 8003)
        self.assertEqual(self.hot.call_args.kwargs["vite_port"], 5176)
        self.assertEqual(os.environ["VITE_PORT"], "false")

    async def testIgnoreInactiveVitePort(self) -> None:
        """Ignore Vite settings during a normal backend launch.

        Returns
        -------
        None
            Preserve the backend environment and compiled frontend workflow.
        """
        os.environ.update(APP_HOST="::1", APP_PORT="str:8044", VITE_PORT="int:x")
        self.assertEqual(await self._serve(), 23)
        options = self.backend.await_args_list[-1].args[1]
        self.assertEqual((options.host, options.port), ("::1", 8044))
        self.hot.assert_not_called()
        self.prepare.assert_called_once_with(self.app)

    async def testInvalidEnvironment(self) -> None:
        """Reject malformed settings and collisions before either server starts.

        Returns
        -------
        None
            Report the offending variable without starting a frontend build.
        """
        for key, values in (
            ("APP_PORT", ("-1", "0", "65536", "true", "1.2", "int:bad")),
            ("VITE_PORT", ("0", "65536", "false", "8001", "bad", "int:bad")),
            ("APP_HOST", ("http://localhost", "localhost:8000", "true")),
        ):
            for value in values:
                with (
                    self.subTest(key=key, value=value),
                    patch.dict(
                        os.environ,
                        {key: value},
                    ),
                ):
                    self.assertEqual(await self._serve("--hot"), 1)
                    self.assertIn(key, self.error.call_args.args[0])
        self.hot.assert_not_called()
        self.backend.assert_not_awaited()
        self.prepare.assert_not_called()

    async def testPortOverridesAreIndependent(self) -> None:
        """Forward the explicit Vite port separately from the backend address.

        Returns
        -------
        None
            Verify both token forms and the boundaries of the valid TCP range.
        """
        cases = ((("--vite-port=1",), 1), (("--vite-port", "65535"), 65535))
        for tokens, port in cases:
            with self.subTest(tokens=tokens):
                self.hot.reset_mock()
                status = await self._serve(
                    "--host=127.0.0.2",
                    "--port=8002",
                    "--hot",
                    *tokens,
                )
                self.assertEqual(status, 23)
                backend = self.backend.await_args_list[-1]
                self.assertEqual(backend.args[1].port, 8002)
                self.assertTrue(backend.kwargs["reload"])
                self.assertIs(
                    backend.kwargs["vite_origin"],
                    self.hot.return_value.__aenter__.return_value,
                )
                self.hot.assert_called_once_with(
                    self.app,
                    host="127.0.0.2",
                    port=8002,
                    vite_port=port,
                    stop=backend.kwargs["stop"],
                )
                self.hot.return_value.__aenter__.assert_awaited_once()
                self.hot.return_value.__aexit__.assert_awaited_once()
                self.prepare.assert_not_called()

    async def testAutomaticVitePortWithoutWorkerReload(self) -> None:
        """Allow Vite to choose its port independently of Python worker reloads.

        Returns
        -------
        None
            Keep the managed server enabled for Jinja and the backend port intact.
        """
        self.app.routePages = ()
        self.assertEqual(await self._serve("--hot", "--no-reload"), 23)
        self.assertIsNone(self.hot.call_args.kwargs["vite_port"])
        self.assertEqual(self.hot.call_args.kwargs["port"], 8001)
        self.assertFalse(self.backend.await_args_list[-1].kwargs["reload"])

    async def testInvalidOptionsStopBeforeLaunch(self) -> None:
        """Reject unsafe profiles, invalid ports and conflicting modes.

        Returns
        -------
        None
            Ensure no command export, frontend build or server starts on failure.
        """
        cases = (
            (("--vite-port=5174",), "--hot"),
            (("--hot", "--export"), "--export"),
            (("--hot", "--vite-port=0"), "65535"),
            (("--hot", "--vite-port=-1"), "65535"),
            (("--hot", "--vite-port=65536"), "65535"),
            (("--hot", "--vite-port=8001"), "Orionis port"),
            (("--hot", "--port=8080", "--vite-port=8080"), "Orionis port"),
        )
        for args, expected in cases:
            with self.subTest(args=args):
                self.assertEqual(await self._serve(*args), 1)
                self.assertIn(expected, self.error.call_args.args[0])
        for env, debug, production in (
            ("development", False, False),
            ("development", True, True),
            ("testing", True, False),
        ):
            with self.subTest(env=env, debug=debug, production=production):
                self.settings["app.env"] = env
                self.app.isDebug.return_value = debug
                self.app.isProduction.return_value = production
                self.assertEqual(await self._serve("--hot"), 1)
                self.assertIn("development", self.error.call_args.args[0])
        with self.assertRaises(ArgumentError):
            await self._serve("--hot", "--vite-port=auto")
        self.hot.assert_not_called()
        self.backend.assert_not_awaited()
        self.prepare.assert_not_called()

    async def testStartupFailureReportsPort(self) -> None:
        """Report a Vite startup failure without launching the HTTP worker.

        Returns
        -------
        None
            Preserve the port diagnostic and return a nonzero exit status.
        """
        message = "Vite port 5180 is already in use."
        self.hot.return_value.__aenter__.side_effect = HotServerError(message)
        self.assertEqual(await self._serve("--hot", "--vite-port=5180"), 1)
        self.error.assert_called_once_with(message, timestamp=False)
        self.backend.assert_not_awaited()

    async def testInterruptWhileStartingVite(self) -> None:
        """Honor a shutdown request that arrives while Vite is starting.

        Returns
        -------
        None
            Release the Vite context and avoid launching a new HTTP worker.
        """
        # The stop event is only available after the command enters the context.
        self.hot.return_value.__aenter__.side_effect = (
            lambda: self.hot.call_args.kwargs["stop"].set()  # noqa: PLW0108
        )
        self.assertEqual(await self._serve("--hot"), 0)
        self.backend.assert_not_awaited()
        self.hot.return_value.__aexit__.assert_awaited_once()
