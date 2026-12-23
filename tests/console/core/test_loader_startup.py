# ruff: noqa: PLC0415, PT009, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Keep runtime reflection annotations and intentionally deferred imports.
"""Exercise loader startup."""

from __future__ import annotations
import importlib
import json
import subprocess
import sys
import tempfile
import unittest
from io import StringIO
from pathlib import Path
from textwrap import dedent
from unittest.mock import AsyncMock, Mock, patch
from rich.console import Console
from orionis.console.base.command import BaseCommand
from orionis.console.commands.support.list import HelpCommand
from orionis.console.core.contracts.reactor import IReactor
from orionis.console.core.loader import Loader
from orionis.console.core.reactor import Reactor

_ROOT = Path(__file__).resolve().parents[3]


class StartupCommand(BaseCommand):
    """Provide an importable command for cached resolution checks."""

    signature = "startup:cached"
    description = "Exercise cached command resolution."
    timestamps = False

    def handle(self) -> None:
        """
        Execute the command without side effects.

        Returns
        -------
        None
            Leave application state and output unchanged.
        """


def command_metadata(command: type[BaseCommand]) -> dict:
    """
    Build cache metadata for an importable command fixture.

    Parameters
    ----------
    command : type[BaseCommand]
        Command class whose identity and settings populate the cache entry.

    Returns
    -------
    dict
        Serializable command metadata with no declared arguments.
    """
    return {
        "module_path": command.__module__,
        "class": command.__name__,
        "method": "handle",
        "signature": command.signature,
        "description": command.description,
        "timestamps": command.timestamps,
        "arguments": [],
    }


async def _render_listing(reactor: IReactor) -> str:
    """Render the built-in listing with the selected reactor.

    Parameters
    ----------
    reactor : orionis.console.core.contracts.reactor.IReactor
        Command registry used for this invocation.

    Returns
    -------
    str
        Plain text rendered by the command's Rich panel.
    """
    output = StringIO()
    console = Console(file=output, width=120, color_system=None)
    await HelpCommand().handle(reactor, console)
    return output.getvalue()


class TestLoaderStartup(unittest.IsolatedAsyncioTestCase):
    """Verify command cache usage without booting unrelated services."""

    def testDispatchPreservesCommandWordSeparators(self) -> None:
        """
        Dispatch discovered and fluent command names through the console kernel.

        Returns
        -------
        None
            Assert that each exact name reaches its own handler and internal
            fluent commands retain their existing listing behavior.
        """
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            commands = root / "signature_commands"
            commands.mkdir()
            (commands / "__init__.py").touch()
            (commands / "sync.py").write_text(
                dedent("""\
                from orionis.console.base.command import BaseCommand
                from recording import calls

                class SyncUnderscore(BaseCommand):
                    signature = "app:sync_users"
                    timestamps = False
                    def handle(self):
                        calls.append("class underscore")

                class SyncHyphen(BaseCommand):
                    signature = "app:sync-users"
                    timestamps = False
                    def handle(self):
                        calls.append("class hyphen")
                """),
                encoding="utf-8",
            )
            (root / "recording.py").write_text(
                dedent("""\
                calls = []
                class Handler:
                    def direct(self):
                        calls.append("direct")
                    def routed(self):
                        calls.append("route")
                    def hidden(self):
                        calls.append("hidden")
                """),
                encoding="utf-8",
            )
            (root / "signature_routes.py").write_text(
                dedent("""\
                from orionis.support.facades import Reactor
                from recording import Handler
                Reactor.command("sync-users", [Handler, "routed"])
                Reactor.command("route:sync_users", [Handler, "routed"])
                Reactor.command("__internal__", [Handler, "hidden"])
                """),
                encoding="utf-8",
            )
            probe = dedent("""\
                import asyncio, json, os, sys
                from contextlib import redirect_stdout
                from io import StringIO
                from pathlib import Path
                from rich.text import Text
                os.environ["COLUMNS"] = "120"
                sys.path.insert(1, sys.argv[1])
                from orionis.console.core.contracts.reactor import IReactor
                from orionis.foundation.application import Application
                from recording import Handler, calls

                async def main():
                    app = Application(base_path=Path.cwd())
                    app.withConfigPaths(app_console_commands="signature_commands")
                    app.withRouting(console="signature_routes.py").create()
                    try:
                        reactor = await app.make(IReactor)
                        reactor.command("sync_users", [Handler, "direct"])
                        names = ["app:sync_users", "app:sync-users", "sync_users",
                                 "sync-users", "route:sync_users", "__internal__"]
                        with redirect_stdout(StringIO()) as panel:
                            status = await app.handleCommand(["list"])
                        labels = Text.from_ansi(panel.getvalue()).plain.split()
                        codes = [await app.handleCommand([name]) for name in names]
                        visible = {item["signature"] for item in await reactor.info()}
                        print(json.dumps([status, codes, calls,
                                          sorted(set(names) & visible),
                                          sorted(set(names).intersection(labels))]))
                    finally:
                        await app.aclose()

                asyncio.run(main())
                """)
            result = subprocess.run(  # noqa: S603 - runs this test's local fixture
                [sys.executable, "-B", "-c", probe, str(_ROOT)],
                cwd=root,
                capture_output=True,
                check=False,
                text=True,
                timeout=60,
            )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        status, codes, calls, visible, listed = json.loads(
            result.stdout.splitlines()[-1],
        )
        self.assertEqual(status, 0)
        self.assertEqual(codes, [0] * 6)
        self.assertEqual(
            calls,
            [
                "class underscore",
                "class hyphen",
                "direct",
                "route",
                "route",
                "hidden",
            ],
        )
        self.assertEqual(
            visible,
            [
                "app:sync-users",
                "app:sync_users",
                "route:sync_users",
                "sync-users",
                "sync_users",
            ],
        )
        self.assertEqual(listed, visible)

    def makeLoader(self, metadata: dict | None) -> tuple[Loader, Mock]:
        """
        Create a loader with a controlled command-cache result.

        Parameters
        ----------
        metadata : dict | None
            Cached signature-to-metadata mapping, or ``None`` for a cache miss.

        Returns
        -------
        tuple[Loader, Mock]
            Isolated loader and persistence mock used to inspect cache access.
        """
        app = Mock()
        app.compiled = False
        loader = Loader(app)
        persistence = Mock()
        persistence.get.return_value = metadata
        loader._Loader__use_cache = True
        loader._Loader__persistence = persistence
        return loader, persistence

    def testColdLoaderImportDefersCoreCommandRegistry(self) -> None:
        """
        Verify that importing the loader defers built-in commands.

        Returns
        -------
        None
            Assert that the core registry and command modules remain unloaded.
        """
        completed = subprocess.run(
            [
                sys.executable,
                "-B",
                "-c",
                (
                    "import json, sys\n"
                    "from orionis.console.core.loader import Loader\n"
                    "print(json.dumps({'registry': "
                    "'orionis.console.core.commands' in sys.modules, "
                    "'commands': [name for name in sys.modules "
                    "if name.startswith('orionis.console.commands.')]}))\n"
                ),
            ],
            cwd=_ROOT,
            capture_output=True,
            check=True,
            text=True,
            encoding="utf-8",
            timeout=60,
        )
        result = json.loads(completed.stdout)
        self.assertFalse(result["registry"])
        self.assertEqual(result["commands"], [])

    async def testCacheHitImportsOnlyRequestedCommandOnce(self) -> None:
        """
        Verify that a cache hit materializes only the requested command once.

        Returns
        -------
        None
            Assert command reuse, one cache read, and no discovery or writes.
        """
        selected = command_metadata(StartupCommand)
        unrelated = dict(selected, module_path="startup.unused", signature="unused")
        loader, persistence = self.makeLoader(
            {
                StartupCommand.signature: selected,
                "unused": unrelated,
            },
        )

        with (
            patch.object(
                loader,
                "_Loader__loadCoreCommands",
                new_callable=AsyncMock,
            ) as core,
            patch.object(
                loader,
                "_Loader__loadCustomCommands",
                new_callable=AsyncMock,
            ) as custom,
            patch.object(loader, "_Loader__loadFluentCommands") as fluent,
            patch(
                "orionis.console.core.loader.importlib.import_module",
                wraps=importlib.import_module,
            ) as import_module,
        ):
            command = await loader.get(StartupCommand.signature)
            repeated = await loader.get(StartupCommand.signature)
            missing = await loader.get("missing:command")

        self.assertIs(command.obj, StartupCommand)
        self.assertIs(repeated, command)
        self.assertIsNone(missing)
        self.assertEqual(command.args.parse_args([]).__dict__, {})
        import_module.assert_called_once_with(StartupCommand.__module__)
        persistence.get.assert_called_once_with()
        persistence.save.assert_not_called()
        core.assert_not_called()
        custom.assert_not_called()
        fluent.assert_not_called()

    async def testListingDefersCachedHandlersAndParsersUntilInfo(self) -> None:
        """List visible commands without materializing unrelated cached entries.

        Returns
        -------
        None
            Verify sorted labels, deferred imports and complete subsequent info.
        """
        entry = command_metadata(StartupCommand)
        entry["arguments"] = [{"name_or_flags": ["--count"], "type_": "builtins.int"}]
        loader, persistence = self.makeLoader(
            {
                StartupCommand.signature: entry,
                "__internal__": dict(entry, signature="__internal__"),
                HelpCommand.signature: command_metadata(HelpCommand),
            },
        )
        reactor = Reactor(Mock(), loader, Mock(), Mock(), Mock(), Mock())
        with (
            patch("orionis.console.core.loader.importlib", wraps=importlib) as imports,
            patch.object(
                loader,
                "_Loader__buildArgumentParser",
                wraps=loader._Loader__buildArgumentParser,
            ) as parser,
        ):
            await loader.get(HelpCommand.signature)
            output = await _render_listing(reactor)
            imports.import_module.assert_called_once_with(HelpCommand.__module__)
            parser.assert_called_once()

        self.assertNotIn("__internal__", output)
        self.assertLess(output.index("list"), output.index(StartupCommand.signature))
        self.assertIn(StartupCommand.description, output)
        info = await reactor.info()
        self.assertIs(await reactor.info(), info)
        self.assertEqual([cmd["signature"] for cmd in info], ["list", "startup:cached"])
        self.assertIs(info[1]["object"], StartupCommand)
        self.assertEqual(info[1]["arguments"].parse_args(["--count", "3"]).count, 3)
        self.assertEqual(await _render_listing(reactor), output)
        persistence.get.assert_called_once_with()
        persistence.save.assert_not_called()

    async def testListingHonorsCustomReactorAndLoaderInformation(self) -> None:
        """Keep alternate registry implementations in charge of their listing.

        Returns
        -------
        None
            Preserve custom ordering and support an empty loader.
        """
        alternate = Mock(spec=IReactor)
        alternate.info.return_value = [
            {"signature": "zz:last", "description": "Show first."},
            {"signature": "aa:first", "description": "Show second."},
        ]
        output = await _render_listing(alternate)
        self.assertLess(output.index("zz:last"), output.index("aa:first"))
        alternate.info.assert_awaited_once_with()

        loader = Mock(spec=Loader)
        loader.all.return_value = {}
        reactor = Reactor(Mock(), loader, Mock(), Mock(), Mock(), Mock())
        self.assertIn("Available Commands", await _render_listing(reactor))
        loader.all.assert_awaited_once_with()

    async def testCacheMissPreservesDiscoveryOrderAndWritesMetadata(self) -> None:
        """
        Verify discovery order and cache persistence after a miss.

        Returns
        -------
        None
            Assert core, custom, and fluent discovery order and one cache write.
        """
        loader, persistence = self.makeLoader(None)
        selected = command_metadata(StartupCommand)
        calls = []

        async def core_commands() -> None:
            """
            Register core metadata and record its discovery order.

            Returns
            -------
            None
                Append the core stage and store the selected command fixture.
            """
            calls.append("core")
            loader._Loader__metadata[StartupCommand.signature] = selected

        async def custom_commands() -> None:
            """
            Override the description during custom command discovery.

            Returns
            -------
            None
                Append the custom stage and update the shared metadata.
            """
            calls.append("custom")
            loader._Loader__metadata[StartupCommand.signature]["description"] = "custom"

        def fluent_commands() -> None:
            """
            Apply the final description during fluent command discovery.

            Returns
            -------
            None
                Append the fluent stage and replace the preceding description.
            """
            calls.append("fluent")
            loader._Loader__metadata[StartupCommand.signature]["description"] = "fluent"

        with (
            patch.object(
                loader,
                "_Loader__loadCoreCommands",
                side_effect=core_commands,
            ),
            patch.object(
                loader,
                "_Loader__loadCustomCommands",
                side_effect=custom_commands,
            ),
            patch.object(
                loader,
                "_Loader__loadFluentCommands",
                side_effect=fluent_commands,
            ),
        ):
            reactor = Reactor(Mock(), loader, Mock(), Mock(), Mock(), Mock())
            self.assertIn("fluent", await _render_listing(reactor))
            self.assertEqual(loader._Loader__commands, {})
            command = await loader.get(StartupCommand.signature)
            await loader.get(StartupCommand.signature)

        self.assertEqual(calls, ["core", "custom", "fluent"])
        self.assertEqual(command.description, "fluent")
        persistence.get.assert_called_once_with()
        persistence.save.assert_called_once_with({StartupCommand.signature: selected})

    async def testCoreDiscoveryKeepsPublicRegistryClasses(self) -> None:
        """
        Verify that core discovery preserves public command identities.

        Returns
        -------
        None
            Assert registry signatures, module paths, and class names match.
        """
        from orionis.console.core.commands import CORE_COMMANDS

        loader, _ = self.makeLoader(None)
        await loader._Loader__loadCoreCommands()

        self.assertIsInstance(CORE_COMMANDS, tuple)
        self.assertEqual(
            set(loader._Loader__metadata),
            {command.signature for command in CORE_COMMANDS},
        )
        for command in CORE_COMMANDS:
            metadata = loader._Loader__metadata[command.signature]
            self.assertEqual(metadata["module_path"], command.__module__)
            self.assertEqual(metadata["class"], command.__name__)

    async def testSourceChangeInvalidatesCommandMetadata(self) -> None:
        """
        Verify that source changes invalidate cached command metadata.

        Returns
        -------
        None
            Assert that discovery refreshes and persists metadata after an edit.
        """
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "commands.py"
            source.write_text("version = 1\n", encoding="utf-8")
            app = Mock()
            app.compiled = True
            app.compiledPath = Path(temporary) / "compiled"
            app.compiledInvalidationPathsDirs = []
            app.compiledInvalidationPathsFiles = [source]
            original = command_metadata(StartupCommand)
            loader = Loader(app)
            loader._Loader__persistence.save({StartupCommand.signature: original})
            cached = await Loader(app).get(StartupCommand.signature)
            self.assertEqual(cached.description, StartupCommand.description)

            source.write_text("version = 100\n", encoding="utf-8")
            invalidated = Loader(app)
            self.assertIsNone(invalidated._Loader__persistence.get())
            updated = dict(original, description="Source was changed.")

            async def core_commands() -> None:
                """
                Publish refreshed command metadata during core discovery.

                Returns
                -------
                None
                    Store the updated fixture in the invalidated loader.
                """
                invalidated._Loader__metadata[StartupCommand.signature] = updated

            with (
                patch.object(
                    invalidated,
                    "_Loader__loadCoreCommands",
                    side_effect=core_commands,
                ),
                patch.object(
                    invalidated,
                    "_Loader__loadCustomCommands",
                    new_callable=AsyncMock,
                ),
                patch.object(invalidated, "_Loader__loadFluentCommands"),
            ):
                command = await invalidated.get(StartupCommand.signature)

            self.assertEqual(command.description, updated["description"])
            self.assertEqual(
                Loader(app)._Loader__persistence.get(),
                {StartupCommand.signature: updated},
            )


if __name__ == "__main__":
    unittest.main()
