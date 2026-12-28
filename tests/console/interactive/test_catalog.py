# ruff: noqa: PT009, PT027
# Use the assertions supplied by unittest's isolated asynchronous cases.
"""
Exercise discovery, search and deferred command resolution.

Use application and framework registrations in the same catalog.
"""

from __future__ import annotations

import argparse
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType
from unittest.mock import Mock, patch

from orionis.cache.file_based_cache import FileBasedCache
from orionis.console.args.argument import Argument
from orionis.console.core.contracts.reactor import IReactor
from orionis.console.core.loader import Loader
from orionis.console.core.reactor import Reactor, _command_labels
from orionis.console.interactive.catalog import Catalog, Entry, load_catalog

_PACKAGE = Path(__file__).resolve().parents[3] / "orionis"


def _reactor(app: Mock) -> Reactor:
    """
    Create a dispatcher with a real command loader and inert execution services.

    Parameters
    ----------
    app : unittest.mock.Mock
        Application configured with the fixture paths.

    Returns
    -------
    Reactor
        Dispatcher used solely for registration and discovery.
    """
    return Reactor(app, Loader(app), Mock(), Mock(), Mock(), Mock())


class TestInteractiveCatalog(unittest.IsolatedAsyncioTestCase):
    """
    Check that command discovery and the interactive catalogue agree.

    Check the effective origin after an override or a cache reload.
    """

    def setUp(self) -> None:
        """
        Configure an isolated application directory with a compiled registry.

        Returns
        -------
        None
            Direct discovery and cache writes to a temporary directory.
        """
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.app = Mock()
        self.app.basePath = self.root
        self.app.path.return_value = self.root / "catalog_commands"
        self.app.routingPaths.return_value = []
        self.app.compiled = True
        self.app.compiledPath = self.root / "cache"
        self.app.compiledInvalidationPathsDirs = []
        self.app.compiledInvalidationPathsFiles = []

    async def testMissingCachePath(self) -> None:
        """
        Discover commands in memory when compiled mode has no cache directory.

        Returns
        -------
        None
            Keep built-in metadata available without opening a cache file.
        """
        self.app.compiledPath = None
        with patch("orionis.console.core.loader.FileBasedCache") as cache:
            catalog = await load_catalog(_reactor(self.app))
        cache.assert_not_called()
        self.assertEqual(catalog.entries["env"].origin, "core")

    async def testEffectiveOriginsAndCache(self) -> None:
        """
        Discover class and fluent overrides and restore them from the cache.

        Returns
        -------
        None
            Verify listing parity, source paths and lazy resolution after a hit.
        """
        commands = self.app.path.return_value
        commands.mkdir()
        (commands / "__init__.py").touch()
        (commands / "custom.py").write_text(
            "from orionis.console.base.command import BaseCommand\n"
            "class Custom(BaseCommand):\n"
            "    signature = 'env'\n"
            "    description = 'Custom environment'\n"
            "class Replace(BaseCommand):\n"
            "    signature = 'route:list'\n",
            encoding="utf-8",
        )
        first = self.root / "catalog_routes.py"
        second = self.root / "catalog_extras.py"
        first.write_text(
            "from catalog_fixture import register, handler\n"
            "register('reactor', handler)\n"
            "register('__private__', handler)\n"
            "register('route:list', handler)\n",
            encoding="utf-8",
        )
        second.write_text(
            "from catalog_fixture import register, handler\n"
            "register('route:list', handler).description('Last route')\n",
            encoding="utf-8",
        )
        self.app.routingPaths.return_value = [first, second]
        reactor = _reactor(self.app)
        fixture = ModuleType("catalog_fixture")
        fixture.__dict__["register"] = reactor.command
        fixture.__dict__["handler"] = [Path, "as_posix"]
        with (
            patch.object(sys, "path", [str(self.root), *sys.path]),
            patch.dict(sys.modules, {"catalog_fixture": fixture}),
        ):
            catalog = await load_catalog(reactor)
            self.assertEqual(
                list(catalog.entries),
                [name for name, _ in await _command_labels(reactor)],
            )
            self.assertEqual(
                catalog.entries["env"],
                Entry(
                    "env",
                    "Custom environment",
                    "application_class",
                    "catalog_commands/custom.py",
                ),
            )
            self.assertEqual(
                catalog.entries["route:list"],
                Entry(
                    "route:list",
                    "Last route",
                    "application_route",
                    "catalog_extras.py",
                ),
            )
            self.assertEqual(catalog.entries["reactor"].source, "catalog_routes.py")
            self.assertNotIn("__private__", catalog.entries)
            self.assertIsNone(await catalog.parser("__private__"))
            self.assertEqual(catalog.entries["make:http-controller"].origin, "core")
            self.assertIn("db:seed", catalog.entries)
            self.assertIn("seed", catalog.entries)

            cached = _reactor(self.app)
            with patch("orionis.console.core.loader.importlib") as imports:
                restored = await load_catalog(cached)
                self.assertEqual(restored.entries, catalog.entries)
                self.assertEqual(
                    restored.search("last route"),
                    [catalog.entries["route:list"]],
                )
                imports.import_module.assert_not_called()
            parser = await restored.parser("make:http-controller")
            if parser is None:
                self.fail("Missing controller argument parser")
            self.assertIs(parser, await restored.parser("make:http-controller"))
            self.assertEqual(
                vars(parser.parse_args(["Order", "--api"])),
                {"name": "Order", "invoke": False, "api": True},
            )
            self.assertIs(await restored.parser("tests"), await restored.parser("test"))

    async def testLegacyMetadataAndBrokenHandler(self) -> None:
        """
        Isolate a broken handler without guessing the origin of legacy entries.

        Returns
        -------
        None
            Require a working lookup after the unrelated import fails.
        """
        metadata = {
            "module_path": "pathlib",
            "class": "Path",
            "method": "as_posix",
            "signature": "test",
            "description": "Legacy command",
            "timestamps": False,
            "arguments": [],
        }
        with patch("orionis.console.core.loader.FileBasedCache") as cache:
            cache.return_value.get.return_value = {
                "test": metadata,
                "broken": dict(
                    metadata,
                    signature="broken",
                    module_path="missing_catalog_module",
                ),
            }
            catalog = await load_catalog(_reactor(self.app))
        self.assertEqual(catalog.entries["test"].origin, "unknown")
        self.assertEqual(catalog.search("", "core"), [])
        with self.assertRaises(ModuleNotFoundError):
            await catalog.parser("broken")
        self.assertIsInstance(await catalog.parser("test"), argparse.ArgumentParser)

    async def testOldCompiledRegistryIsRebuilt(self) -> None:
        """
        Invalidate an on-disk registry created before provenance was tracked.

        Returns
        -------
        None
            Rediscover actual origins instead of reusing outdated labels.
        """
        previous = FileBasedCache(
            path=self.app.compiledPath,
            filename="commands",
            monitored_files=[
                _PACKAGE / "console/core/commands.py",
                _PACKAGE / "metadata/framework.py",
            ],
        )
        old = {"legacy": {"signature": "legacy", "description": "Old command"}}
        previous.save(old)
        self.assertEqual(previous.get(), old)
        catalog = await load_catalog(_reactor(self.app))
        self.assertNotIn("legacy", catalog.entries)
        self.assertEqual(catalog.entries["env"].origin, "core")

    async def testAlternateReactorAndExplicitAlias(self) -> None:
        """
        Honor custom information and an explicit tests command.

        Returns
        -------
        None
            Check parser reuse, declared options and hidden names.
        """
        reactor = Mock(spec=IReactor)
        parser = argparse.ArgumentParser()
        reactor.info.return_value = [
            {"signature": "test", "description": "Test", "arguments": parser},
            {
                "signature": "tests",
                "description": "Project check",
                "arguments": [Argument(name_or_flags=["--case", "-c"], type_=str)],
                "origin": "application_route",
                "source": "routes/console.py",
            },
            {"signature": "__hidden__", "description": "Private"},
            {"signature": "other", "description": "Other", "source": "C:/outside.py"},
        ]
        catalog = await load_catalog(reactor)
        self.assertEqual(catalog.resolve("tests"), "tests")
        self.assertEqual(catalog.search("tests"), [catalog.entries["tests"]])
        self.assertIs(await catalog.parser("test"), parser)
        explicit = await catalog.parser("tests")
        if explicit is None:
            self.fail("Missing custom test command parser")
        self.assertIs(await catalog.parser("tests"), explicit)
        self.assertEqual(explicit.parse_args(["-c", "title"]).case, "title")
        self.assertNotIn("__hidden__", catalog.entries)
        self.assertEqual(catalog.entries["other"].source, "")
        self.assertIsNone(await catalog.parser("other"))
        reactor.info.assert_awaited_once_with()
        reactor.call.assert_not_awaited()

    def testSearchRankingAndScopes(self) -> None:
        """
        Prefer exact names, prefixes and pinned matches with accent folding.

        Returns
        -------
        None
            Verify ordering and scopes without adding duplicate alias rows.
        """
        exact = Entry("test", "Run", "core")
        prefix = Entry("test:quick", "Quick", "application_route")
        partial = Entry("app:test", "Custom", "application_class")
        description = Entry("another", "Configuración de test", "unknown")
        entries = [partial, description, prefix, exact]
        catalog = Catalog({item.signature: item for item in entries})
        favorites = ["test:quick", "another", "absent", "another"]
        self.assertEqual(
            catalog.search("  TÉST  ", favorites=favorites),
            [exact, prefix, partial, description],
        )
        self.assertEqual(catalog.search("tests"), [exact])
        self.assertEqual(catalog.search("configuracion"), [description])
        self.assertEqual(catalog.search("test", "core"), [exact])
        self.assertEqual(catalog.search("", "project"), [partial, prefix])
        self.assertEqual(
            catalog.search("", "favorites", favorites),
            [description, prefix],
        )
        self.assertEqual(
            catalog.search("", favorites=favorites),
            [description, prefix, partial, exact],
        )
