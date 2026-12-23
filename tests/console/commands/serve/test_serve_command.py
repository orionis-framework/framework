# ruff: noqa: FBT003, PT009, PT027, S104, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Keep established public and external protocol names and signatures.
"""Exercise ``ServerCommand``."""

import asyncio
import os
import json
import shutil
import signal
import subprocess
import sys
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, Mock, patch
from orionis.console.commands.serve.serve import ServerCommand
from orionis.console.commands.serve.launch import (
    ServeOptions,
    build_launch,
    shell_command,
    watch_paths,
)
from orionis.console.commands.serve.worker import serve_embedded
from orionis.support.types.sentinel import MISSING
from orionis.test import TestCase


class _Application:
    """
    Expose server settings from an isolated application root.

    The fixture exposes only the server settings needed by these tests.
    """

    __slots__ = (
        "basePath",
        "compiled",
        "compiledInvalidationPathsDirs",
        "compiledInvalidationPathsFiles",
        "entryPoint",
        "production",
        "startAt",
    )

    def __init__(self, base_path: Path, *, production: bool = False) -> None:
        """Store paths and metadata used to build the server command.

        Parameters
        ----------
        base_path : Path
            Existing project directory.
        production : bool, optional
            Whether the server runs in production mode.

        Returns
        -------
        None
            Initialize the fixture state.
        """
        self.basePath = base_path
        self.compiled = False
        self.compiledInvalidationPathsDirs: list[Path] = []
        self.compiledInvalidationPathsFiles: list[Path] = []
        self.entryPoint = "bootstrap.app:app"
        self.production = production
        self.startAt = 123

    def config(self, key: str) -> object:
        """
        Return the configuration requested by the server command.

        Parameters
        ----------
        key : str
            Dot-notated configuration key.

        Returns
        -------
        object
            Configured value or ``None``.
        """
        return {
            "app.name": "Demo App",
            "filesystems": {"disks": {"public": {}}},
        }.get(key)

    def isProduction(self) -> bool:
        """
        Report the selected environment for command construction.

        Returns
        -------
        bool
            Whether the test application is in production mode.
        """
        return self.production

    def path(self, key: str) -> Path:
        """
        Resolve a generated storage directory for the development watcher.

        Parameters
        ----------
        key : str
            Framework storage path key.

        Returns
        -------
        Path
            Absolute directory under the temporary project.
        """
        return self.basePath / key.replace("_", "/")


class TestServerCommand(TestCase):
    """
    Verify server launch state and interface lifecycle behavior.

    Use isolated project directories to verify each launch strategy.
    """

    def testDeduplicatesWatchRootsAndPreservesIndividualFiles(self) -> None:
        """
        Keep individual targets while eliminating overlapping directory watches.

        Returns
        -------
        None
            Assert that CLI arguments retain each full path as a single token.
        """
        with TemporaryDirectory(prefix="serve paths ") as temp:
            root = Path(temp).resolve()
            source = root / "source files"
            child = source / "nested"
            child.mkdir(parents=True)
            leaf = source / "settings.txt"
            leaf.touch()
            independent = root / "config file.txt"
            independent.touch()
            app = _Application(root)
            app.compiled = True
            app.compiledInvalidationPathsDirs = [
                source,
                child,
                source,
                root / "missing",
            ]
            app.compiledInvalidationPathsFiles = [leaf, independent]
            self.assertEqual(set(watch_paths(app, root)), {independent, source})
            options = ServeOptions.resolve(app, {})
            argv, env = build_launch(app, options, reload=True)
            self.assertEqual(
                set(env["GRANIAN_RELOAD_PATHS"].split(os.pathsep)),
                {str(source), str(independent)},
            )
            self.assertEqual(argv[argv.index("--workers") + 1], "1")
            self.assertEqual(argv[argv.index("--working-dir") + 1], str(root))
            self.assertEqual(
                {
                    argv[i + 1]
                    for i, item in enumerate(argv)
                    if item == "--reload-paths"
                },
                {str(source), str(independent)},
            )
            manual, _env = build_launch(app, options, reload=False)
            self.assertIn("--no-reload", manual)
            self.assertNotIn("--reload-paths", manual)

    def testShellExportRoundTripsNativeArguments(self) -> None:
        """
        Run the exported command through the operating system's native shell.

        Returns
        -------
        None
            Preserve spaces, quotes and shell metacharacters in arguments.
        """
        values = [
            "space and ' quote",
            "$profile & (value);",
            "folder [one]",
            "L\u2019Atelier",
            "\u2018one\u2019 \u201atwo\u201b",
            "@assets",
        ]
        script = "import json,sys; print(json.dumps(sys.argv[1:]))"
        command = shell_command(
            [sys.executable, "-c", script, *values],
            windows=os.name == "nt",
        )
        if os.name == "nt":
            shell = [
                shutil.which("powershell.exe"),
                "-NoProfile",
                "-NonInteractive",
                "-Command",
            ]
        else:
            shell = ["/bin/sh", "-c"]
        result = subprocess.run(  # noqa: S603 — round-trip fixed local test arguments
            [*shell, command],
            capture_output=True,
            text=True,
            timeout=15,
            check=True,
        )
        self.assertEqual(json.loads(result.stdout), values)

    async def testAlwaysDisablesBytecodeInEveryEnvironment(self) -> None:
        """
        Disable bytecode in the parent and server for every environment.

        Returns
        -------
        None
            Assertions verify that inherited settings cannot enable pyc writes.
        """
        for production in (False, True):
            with (
                self.subTest(production=production),
                TemporaryDirectory() as temporary,
                patch.object(sys, "dont_write_bytecode", False),
                patch.dict(os.environ, {"PYTHONDONTWRITEBYTECODE": "0"}),
            ):
                app = _Application(Path(temporary), production=production)
                command = ServerCommand()

                with (
                    patch(
                        "orionis.console.commands.serve.supervisor._run_child",
                        new_callable=AsyncMock,
                        return_value=0,
                    ) as supervisor,
                    patch.object(
                        command,
                        "_ServerCommand__isDebugMode",
                        return_value=False,
                    ),
                ):
                    await command.handle(app)

                self.assertTrue(sys.dont_write_bytecode)
                self.assertEqual(os.environ["PYTHONDONTWRITEBYTECODE"], "1")
                argv, env, *_events = supervisor.call_args.args
                self.assertEqual(env["PYTHONDONTWRITEBYTECODE"], "1")
                self.assertEqual(argv[1], "-B")

    async def testWorkerFailureReturnsItsStatusAndRestoresSignals(self) -> None:
        """
        Report a worker failure and restore the caller's interrupt handlers.

        Returns
        -------
        None
            Verify signal ownership and exit status after the child exits.
        """
        with TemporaryDirectory() as directory:
            app = _Application(Path(directory))
            command = ServerCommand()
            command.setArguments({"no_reload": True})
            signals = (
                signal.SIGINT,
                signal.SIGBREAK if os.name == "nt" else signal.SIGTERM,
            )
            previous = {sig: signal.getsignal(sig) for sig in signals}
            with (
                patch.object(
                    command,
                    "_ServerCommand__isDebugMode",
                    return_value=False,
                ),
                patch(
                    "orionis.console.commands.serve.supervisor._run_child",
                    new_callable=AsyncMock,
                    return_value=23,
                ),
            ):
                self.assertEqual(await command.handle(app), 23)
            self.assertEqual({sig: signal.getsignal(sig) for sig in signals}, previous)

    def testInstancesHaveIndependentArgumentState(self) -> None:
        """
        Keep arguments private to each server command instance.

        Returns
        -------
        None
            A second instance has fresh command argument storage.
        """
        first = ServerCommand()
        first.setArguments({"port": 9001})
        second = ServerCommand()

        self.assertIsNot(first, second)
        self.assertEqual(second.getArguments(), {})

    def testHostFlagIsOptionalAndParsesAddresses(self) -> None:
        """
        Parse host addresses without requiring the flag.

        Returns
        -------
        None
            The parser accepts IPv4, IPv6 and hostnames.
        """
        command = ServerCommand()
        parser = ArgumentParser()
        for argument in command.arguments:
            argument.addToParser(parser)

        self.assertIs(parser.parse_args([]).host, MISSING)

        for host in ("127.0.0.2", "0.0.0.0", "::1", "localhost"):
            with self.subTest(host=host):
                command.setArguments(vars(parser.parse_args(["--host", host])))
                self.assertEqual(command.getArgument("host"), host)

    def testHostSelectionPreservesEnvironmentDefaults(self) -> None:
        """
        Override the bind address only when the host flag is provided.

        Returns
        -------
        None
            Command arguments and environment use the same resolved address.
        """
        with TemporaryDirectory() as temporary:
            for production in (False, True):
                for host in (None, "0.0.0.0", "127.0.0.2", "::1"):
                    with self.subTest(production=production, host=host):
                        app = _Application(Path(temporary), production=production)
                        command = ServerCommand()
                        command.setArguments({"host": host})
                        options = ServeOptions.resolve(app, command.getArguments())
                        argv, env = build_launch(app, options, reload=not production)

                        default = "0.0.0.0" if production else "127.0.0.1"
                        expected = host if host is not None else default
                        self.assertEqual(
                            argv[argv.index("--host") + 1],
                            expected,
                        )
                        self.assertEqual(
                            env["GRANIAN_HOST"],
                            expected,
                        )

    async def testRepeatedExportsRebuildTheCommand(self) -> None:
        """
        Rebuild the launch command for each invocation of one instance.

        Returns
        -------
        None
            Each export contains one host and port flag with current values.
        """
        with TemporaryDirectory() as temporary:
            app = _Application(Path(temporary))
            command = ServerCommand()
            exported: list[str] = []

            with (
                patch.object(command, "exitSuccess", side_effect=SystemExit(0)),
                patch.object(command, "newLine"),
                patch.object(command, "textInfoBold"),
                patch.object(command, "textInfo"),
                patch.object(command, "textMuted") as output,
            ):
                for host, port in (("0.0.0.0", 9001), ("::1", 9002)):
                    command.setArguments(
                        {
                            "host": host,
                            "port": port,
                            "export": True,
                        },
                    )
                    with self.assertRaises(SystemExit):
                        await command.handle(app)
                    exported.append(output.call_args.args[0])

            self.assertEqual(
                [line.count("--port") for line in exported],
                [1, 1],
            )
            self.assertEqual(
                [line.count("--host") for line in exported],
                [1, 1],
            )
            self.assertIn("--host 0.0.0.0", exported[0])
            self.assertIn("--host ::1", exported[1])
            self.assertNotIn("--host 0.0.0.0", exported[1])
            self.assertIn("--port 9001", exported[0])
            self.assertIn("--port 9002", exported[1])
            self.assertNotIn("--port 9001", exported[1])

    async def testEmbeddedHostFlagOverridesConfiguration(self) -> None:
        """
        Resolve the debugger bind address for both server interfaces.

        Returns
        -------
        None
            The host flag takes precedence while existing fallbacks remain.
        """
        cases = (
            (None, None, "127.0.0.1"),
            (None, "127.0.0.2", "127.0.0.2"),
            ("0.0.0.0", "127.0.0.2", "0.0.0.0"),
            ("::1", "127.0.0.2", "::1"),
        )
        for interface in ("asgi", "rsgi"):
            for host, configured_host, expected in cases:
                with (
                    self.subTest(
                        interface=interface,
                        host=host,
                        config=configured_host,
                    ),
                    TemporaryDirectory() as temporary,
                ):
                    app = Mock()
                    app.basePath = Path(temporary)
                    app.config.side_effect = {
                        "app.host": configured_host,
                        "filesystems": {"disks": {"public": {}}},
                    }.get
                    app.isProduction.return_value = False
                    app._Application__startRsgi = AsyncMock()
                    app._Application__stopRsgi = AsyncMock()
                    server = Mock()
                    server.serve = AsyncMock()
                    command = ServerCommand()
                    command.setArguments({"host": host, "interface": interface})

                    with patch(
                        "granian.server.embed.Server",
                        return_value=server,
                    ) as server_type:
                        await serve_embedded(
                            app,
                            ServeOptions.resolve(app, command.getArguments()),
                            asyncio.Event(),
                        )

                    self.assertEqual(server_type.call_args.kwargs["address"], expected)
                    server.serve.assert_awaited_once()

    async def testEmbeddedAsgiUsesApplicationLifespan(self) -> None:
        """
        Let the ASGI server drive startup and shutdown through lifespan.

        Returns
        -------
        None
            Forward ASGI lifespan to the application and skip the RSGI hooks.
        """
        with TemporaryDirectory() as temporary:
            app = Mock()
            app.basePath = Path(temporary)
            app.config.side_effect = {
                "app.host": "127.0.0.1",
                "filesystems": {"disks": {"public": {}}},
            }.get
            app.isProduction.return_value = False
            app._Application__startRsgi = AsyncMock()
            app._Application__stopRsgi = AsyncMock()
            server = Mock()
            server.serve = AsyncMock()
            command = ServerCommand()
            command.setArguments({"interface": "asgi"})

            with patch(
                "granian.server.embed.Server",
                return_value=server,
            ) as server_type:
                await serve_embedded(
                    app,
                    ServeOptions.resolve(app, command.getArguments()),
                    asyncio.Event(),
                )

            self.assertIs(server_type.call_args.kwargs["target"].app, app)
            server.serve.assert_awaited_once()
            app._Application__startRsgi.assert_not_awaited()
            app._Application__stopRsgi.assert_not_awaited()

    async def testEmbeddedRsgiShutsDownAfterServerFailure(self) -> None:
        """
        Run RSGI lifecycle hooks around the embedded server.

        Returns
        -------
        None
            Shutdown executes even if the embedded server raises an error.
        """
        with TemporaryDirectory() as temporary:
            app = Mock()
            app.basePath = Path(temporary)
            app.config.side_effect = {
                "app.host": "127.0.0.1",
                "filesystems": {"disks": {"public": {}}},
            }.get
            app.isProduction.return_value = False
            app._Application__startRsgi = AsyncMock()
            app._Application__stopRsgi = AsyncMock()
            server = Mock()
            server.serve = AsyncMock(side_effect=RuntimeError("server failure"))
            command = ServerCommand()

            with (
                patch(
                    "granian.server.embed.Server",
                    return_value=server,
                ) as server_type,
                self.assertRaisesRegex(RuntimeError, "server failure"),
            ):
                await serve_embedded(
                    app,
                    ServeOptions.resolve(app, command.getArguments()),
                    asyncio.Event(),
                )

            self.assertIsNot(server_type.call_args.kwargs["target"], app)
            app._Application__startRsgi.assert_awaited_once_with()
            app._Application__stopRsgi.assert_awaited_once_with()
