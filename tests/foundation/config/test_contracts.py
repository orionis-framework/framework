# ruff: noqa: PLC0415, PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Keep runtime reflection annotations and intentionally deferred imports.
"""Exercise configuration contracts."""

import ast
import re
import tempfile
from dataclasses import asdict, fields
from pathlib import Path
from typing import get_args, get_type_hints
from orionis.foundation.config.app import App
from orionis.foundation.config.database import Oracle
from orionis.foundation.config.http import Cors
from orionis.foundation.config.startup import Configuration
from orionis.foundation.core_config import CORE_CONFIG
from orionis.support.entities.base import BaseEntity
from tests.foundation.config.test_environment import (
    ConfigurationTestCase,
    configuration_classes,
)


class TestConfigurationContracts(ConfigurationTestCase):
    """Test configuration contracts."""

    def testAllDefaultsAndSerializedConfigurationsConstruct(self) -> None:
        """Construct and round-trip every entity and application subclass.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        for cls in configuration_classes(self.modules, BaseEntity):
            with self.subTest(entity=cls.__module__):
                original = cls()
                self.assertEqual(asdict(cls(**asdict(original))), asdict(original))

    def testEveryFieldRejectsAnUnsupportedObject(self) -> None:
        """Exercise the initialization guards of every declared field.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        for cls in configuration_classes(self.modules, BaseEntity):
            for field in fields(cls):
                with (
                    self.subTest(entity=cls.__name__, field=field.name),
                    self.assertRaises((TypeError, ValueError)),
                ):
                    cls(**{field.name: object()})

    def testNullabilityMatchesDeclaredTypesOrNormalizedDefaults(self) -> None:
        """Distinguish nullable options, normalized defaults and required values.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        for cls in configuration_classes(self.modules, BaseEntity):
            annotations = get_type_hints(cls)
            for field in fields(cls):
                with self.subTest(entity=cls.__name__, field=field.name):
                    if issubclass(cls, Cors) and field.name in (
                        "allow_origins",
                        "allow_methods",
                        "allow_headers",
                    ):
                        self.assertEqual(
                            getattr(cls(**{field.name: None}), field.name),
                            ["*"],
                        )
                    elif type(None) in get_args(annotations[field.name]):
                        values = {field.name: None}
                        if cls is Oracle and field.name == "service_name":
                            values["sid"] = "XE"
                        cls(**values)
                    else:
                        with self.assertRaises((TypeError, ValueError)):
                            cls(**{field.name: None})

    def testBootstrapDefaultsPreserveExplicitApplicationChoices(self) -> None:
        """Compare the application templates with their framework bases.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        overrides = {
            "BootstrapAppAuth": ("session", "redirect_to", "/login"),
            "BootstrapCache": ("prefix", None, ""),
            "BootstrapMcp": (
                "allowed_origins",
                None,
                ["https://inspector.orionis-framework.com"],
            ),
        }
        self.environment.values["APP_KEY"] = bytes(range(32))
        for cls in configuration_classes(self.modules, BaseEntity):
            if not cls.__module__.startswith("config."):
                continue
            with self.subTest(entity=cls.__name__):
                expected = asdict(cls.__bases__[0]())
                if cls.__name__ in overrides:
                    section, field, value = overrides[cls.__name__]
                    if field is None:
                        expected[section] = value
                    else:
                        expected[section][field] = value
                self.assertEqual(asdict(cls()), expected)

    def testStartupContainsEveryCoreConfigurationSection(self) -> None:
        """Include hashing, scheduler and view in nested startup validation.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.assertEqual(set(Configuration().toDict()), set(CORE_CONFIG))
        configured = Configuration(
            hashing={"bcrypt": {"rounds": 4}},
            scheduler={"jitter": 0, "misfire_grace_time": None},
            view={"cache_size": 0, "autoescape": False},
        )
        self.assertEqual(configured.hashing.bcrypt.rounds, 4)
        self.assertIsNone(configured.scheduler.misfire_grace_time)
        self.assertFalse(configured.view.autoescape)
        with self.assertRaises(ValueError):
            Configuration(hashing={"bcrypt": {"rounds": 32}})

    def testPublicExportsRemainImportable(self) -> None:
        """Import the whole configuration tree and verify its declared exports.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        for module in self.modules:
            for name in getattr(module, "__all__", ()):
                with self.subTest(module=module.__name__, export=name):
                    self.assertTrue(hasattr(module, name))

    def testConfigurationMethodsFollowProjectConventions(self) -> None:
        """Protect camelCase methods and Python protocol method names.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        for root in (Path("config"), Path("orionis/foundation/config")):
            for path in root.rglob("*.py"):
                tree = ast.parse(path.read_text(encoding="utf-8"))
                for node in ast.walk(tree):
                    if not isinstance(node, ast.ClassDef):
                        continue
                    for method in node.body:
                        if not isinstance(
                            method,
                            (ast.FunctionDef, ast.AsyncFunctionDef),
                        ):
                            continue
                        with self.subTest(path=str(path), method=method.name):
                            special = re.fullmatch(r"__[a-z_]+__", method.name)
                            camel = re.fullmatch(
                                r"_{0,2}[a-z][a-zA-Z0-9]*",
                                method.name,
                            )
                            self.assertTrue(special or camel)

    def testValidationFunctionsStayInTheSharedModule(self) -> None:
        """Keep standalone validators in the shared configuration module.

        Returns
        -------
        None
            Assertions reject validation functions defined outside the module.
        """
        root = Path("orionis/foundation/config")
        misplaced = []
        for path in root.rglob("*.py"):
            if path == root / "validation.py":
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"))
            misplaced.extend(
                f"{path}:{node.name}"
                for node in tree.body
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name.lstrip("_").startswith("validate")
            )
        self.assertEqual(misplaced, [])

    def testNoConfigurationUsesRuntimeAssertions(self) -> None:
        """Keep validation active when Python runs with optimization enabled.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        for module in self.modules:
            if module.__file__ is None:
                continue
            tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
            self.assertFalse(
                any(isinstance(node, ast.Assert) for node in ast.walk(tree)),
            )

    def testInvalidAppDoesNotGenerateOrPersistAKey(self) -> None:
        """Validate all application fields before generating a missing key.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        for options in ({"maintenance": 1}, {"timezone": "Missing/Zone"}):
            with (
                self.subTest(options=options),
                self.assertRaises((TypeError, ValueError)),
            ):
                App(key=None, **options)
        self.assertEqual(self.environment.writes, [])

    def testEmptyRoutingFileDoesNotBlockConfigurationBoot(self) -> None:
        """Allow empty optional route files while rejecting non-routing code.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        from orionis.foundation.application import Application

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            nested = root / "nested"
            nested.mkdir()
            path = root / "api.py"
            path.write_text("\n", encoding="utf-8")
            app = Application()
            resolve = app._Application__resolveAndValidateRoutingFiles
            expected_path = path.resolve()
            for route_path in (path, nested / ".." / "api.py"):
                with self.subTest(path=str(route_path)):
                    self.assertEqual(
                        resolve(str(route_path), {"orionis.support.facades.router"}),
                        [expected_path],
                    )
            path.write_text("value = 1\n", encoding="utf-8")
            with self.assertRaises(TypeError):
                resolve(str(path), {"orionis.support.facades.router"})
