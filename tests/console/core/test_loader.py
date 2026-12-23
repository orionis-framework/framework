# ruff: noqa: PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.console.core.loader``."""

from __future__ import annotations
import inspect
import json
import tempfile
from pathlib import Path
from types import ModuleType
from typing import ClassVar
from unittest.mock import AsyncMock, Mock, patch
from orionis.console.args.argument import Argument
from orionis.console.base.command import BaseCommand
from orionis.console.core.contracts.loader import ILoader
from orionis.console.core.loader import Loader
from orionis.introspection.modules.inspector import ModuleInspector
from orionis.test import TestCase
from orionis.support.types.sentinel import MISSING


class MockCommand(BaseCommand):
    """Provide a mock command class for testing.

    This class serves as a test fixture for command-related tests,
    implementing the BaseCommand interface with predefined attributes
    and a simple handle method.

    Attributes
    ----------
    signature : str
        The command signature identifier.
    description : str
        The command description text.
    timestamps : bool
        Whether to include timestamps in output.
    arguments : list
        The list of command arguments.

    Returns
    -------
    str
        The string "mock handled" when handle method is invoked.
    """

    signature: str = "test:mock"
    description: str = "Test mock command"
    timestamps: bool = True
    arguments: list = None

    def handle(self) -> str:
        """
        Execute the mock command logic.

        Returns
        -------
        str
            A fixed string indicating successful mock execution.
        """
        return "mock handled"


class TestLoader(TestCase):
    """Test ``Loader``."""

    class NestedArgumentType:
        """Represent a nested callable argument type."""

        def __init__(self, value: str) -> None:
            """Store the converted argument value.

            Parameters
            ----------
            value : str
                Value to store.

            Returns
            -------
            None
                Store the converted argument value on the test double.
            """
            # Retain the value produced by the nested argument conversion.
            self.value = value

    def setUp(self) -> None:
        """Set up test fixtures.

        Creates a Loader instance and mock objects needed for testing.

        Returns
        -------
        None
            Prepare ``mock_app`` for the test.
        """
        # FileBasedCache creates this directory on disk, so it must point at a
        # writable temporary location instead of the filesystem root.
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))

        self.mock_app = Mock()
        self.mock_app.compiled = False
        self.mock_app.basePath = root
        self.mock_app.path.return_value = root / "console"
        self.mock_app.routingPaths.return_value = []
        self.mock_app.compiledPath = root / "compiled"
        self.mock_app.compiledInvalidationPathsDirs = []
        self.mock_app.compiledInvalidationPathsFiles = []

    def testInheritsFromILoader(self) -> None:
        """Verify that Loader inherits from ILoader.

        Ensures that the implementation properly implements the
        abstract interface and follows the inheritance hierarchy.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        loader = Loader(self.mock_app)
        self.assertTrue(issubclass(Loader, ILoader))
        self.assertIsInstance(loader, ILoader)

    def testCanBeInstantiated(self) -> None:
        """Verify that Loader can be instantiated.

        Tests that the loader implementation can be created
        without raising any exceptions, unlike the abstract interface.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        loader = Loader(self.mock_app)
        self.assertIsInstance(loader, Loader)
        self.assertIsInstance(loader, ILoader)

    def testInitialization(self) -> None:
        """Verify that Loader initializes correctly.

        Tests that internal state is properly set up during
        construction with proper default values.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        loader = Loader(self.mock_app)
        self.assertTrue(hasattr(loader, "_Loader__fluent_commands"))
        self.assertTrue(hasattr(loader, "_Loader__commands"))
        self.assertTrue(hasattr(loader, "_Loader__metadata"))
        self.assertTrue(hasattr(loader, "_Loader__imported_modules"))
        self.assertTrue(hasattr(loader, "_Loader__app"))
        self.assertTrue(hasattr(loader, "_Loader__use_cache"))
        self.assertTrue(hasattr(loader, "_Loader__persistence"))

    def testInitializationWithCache(self) -> None:
        """Verify that Loader initializes correctly with cache enabled.

        Tests that cache is properly set up when app.compiled is True.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.mock_app.compiled = True
        loader = Loader(self.mock_app)
        self.assertTrue(loader._Loader__use_cache)

    def testCommandCacheTracksCoreRegistryChanges(self) -> None:
        """Invalidate cached command metadata when the core registry changes.

        Returns
        -------
        None
            Assertions verify the registry file is monitored with app sources.
        """
        self.mock_app.compiled = True
        source_dir = self.mock_app.compiledPath.parent
        app_source = source_dir / "app_commands.py"
        core_registry = source_dir / "core_commands.py"
        app_source.write_text("app = 1", encoding="utf-8")
        core_registry.write_text("core = 1", encoding="utf-8")
        self.mock_app.compiledInvalidationPathsFiles = [app_source]

        with patch("orionis.console.core.loader._CORE_COMMANDS_PATH", core_registry):
            loader = Loader(self.mock_app)
            cache = loader._Loader__persistence
            self.assertIsNotNone(cache)
            cache.save({"sample": "command"})

            unchanged_cache = Loader(self.mock_app)._Loader__persistence
            self.assertEqual(unchanged_cache.get(), {"sample": "command"})

            core_registry.write_text("core = 100", encoding="utf-8")
            changed_cache = Loader(self.mock_app)._Loader__persistence
            self.assertIsNone(changed_cache.get())

        self.assertEqual(self.mock_app.compiledInvalidationPathsFiles, [app_source])

    def testRefreshesCachedArgumentsAfterFrameworkUpgrade(self) -> None:
        """Invalidate command definitions saved by an earlier framework release.

        Returns
        -------
        None
            Both legacy definitions and definitions from a prior version expire.
        """
        self.mock_app.compiled = True
        metadata = self.mock_app.compiledPath.parent / "framework.py"
        definition = {"clear:cache": {"arguments": []}}
        with patch("orionis.console.core.loader._FRAMEWORK_METADATA_PATH", metadata):
            # A cache from before metadata tracking has only the old source hash.
            Loader(self.mock_app)._Loader__persistence.save(definition)
            metadata.write_text('VERSION = "1.8.1"\n', encoding="utf-8")
            upgraded = Loader(self.mock_app)._Loader__persistence
            self.assertIsNone(upgraded.get())
            upgraded.save(definition)
            unchanged = Loader(self.mock_app)._Loader__persistence
            self.assertEqual(unchanged.get(), definition)

            metadata.write_text('VERSION = "1.10.0"\n', encoding="utf-8")
            self.assertIsNone(Loader(self.mock_app)._Loader__persistence.get())

    def testInitializationWithoutCache(self) -> None:
        """Verify that Loader initializes correctly without cache.

        Tests that cache is disabled when app.compiled is False.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.mock_app.compiled = False
        loader = Loader(self.mock_app)

        # Check that caching is disabled
        self.assertFalse(loader._Loader__use_cache)
        self.assertIsNone(loader._Loader__persistence)

    def testHasAllRequiredMethods(self) -> None:
        """Verify that Loader implements all required methods.

        Checks that all abstract methods from ILoader are implemented
        in the Loader class.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        loader = Loader(self.mock_app)

        # Check that all required methods exist
        self.assertTrue(hasattr(loader, "get"))
        self.assertTrue(hasattr(loader, "all"))
        self.assertTrue(hasattr(loader, "addFluentCommand"))

    def testAllMethodsAreCallable(self) -> None:
        """Verify that all implemented methods are callable.

        Ensures that the Loader properly implements all methods
        as callable functions.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        loader = Loader(self.mock_app)
        self.assertTrue(callable(loader.get))
        self.assertTrue(callable(loader.all))
        self.assertTrue(callable(loader.addFluentCommand))

    def testAsyncMethods(self) -> None:
        """Verify that async methods are correctly implemented.

        Checks that get and all methods are coroutine functions,
        matching the interface requirements.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        loader = Loader(self.mock_app)
        self.assertTrue(inspect.iscoroutinefunction(loader.get))
        self.assertTrue(inspect.iscoroutinefunction(loader.all))
        self.assertFalse(inspect.iscoroutinefunction(loader.addFluentCommand))

    async def testGetMethodReturnsNoneForNonExistentCommand(self) -> None:
        """Verify that get method returns None for non-existent commands.

        Tests that the get method properly handles requests for
        commands that don't exist.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        loader = Loader(self.mock_app)
        self.assertIsNotNone(await loader.get("list"))
        result = await loader.get("nonexistent:command")
        self.assertIsNone(result)

    async def testAllMethodReturnsDict(self) -> None:
        """Verify that all method returns a dictionary.

        Tests that the all method returns the proper data structure
        for containing command mappings.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        loader = Loader(self.mock_app)
        with patch.object(loader, "_Loader__loadMetadata", new_callable=AsyncMock):
            result = await loader.all()
            self.assertIsInstance(result, dict)

    def testAddFluentCommandValidInput(self) -> None:
        """Verify that addFluentCommand works with valid input.

        Tests that fluent commands can be properly added with
        valid signature and handler.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        loader = Loader(self.mock_app)

        # Mock handler
        handler = [MockCommand, "handle"]

        result = loader.addFluentCommand("test:fluent", handler)
        self.assertIsNotNone(result)

    def testAddFluentCommandInvalidHandlerEmpty(self) -> None:
        """Verify that addFluentCommand raises error with empty handler.

        Tests that proper validation is performed on handler input
        and empty handlers are rejected.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        loader = Loader(self.mock_app)
        with self.assertRaises(ValueError) as context:
            loader.addFluentCommand("test:command", [])
        error_message = str(context.exception)
        self.assertIn("Handler must be a list with at least one element", error_message)

    def testAddFluentCommandInvalidHandlerNotList(self) -> None:
        """Verify that addFluentCommand raises error with non-list handler.

        Tests that handler validation properly rejects non-list inputs.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        loader = Loader(self.mock_app)
        with self.assertRaises(ValueError):
            loader.addFluentCommand("test:command", "not_a_list")

    def testAddFluentCommandInvalidHandlerNotCallable(self) -> None:
        """Verify that addFluentCommand raises error with non-callable handler.

        Tests that the first element of handler must be a callable class.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        loader = Loader(self.mock_app)

        with self.assertRaises(TypeError) as context:
            loader.addFluentCommand("test:command", ["not_callable"])

        error_message = str(context.exception)
        self.assertIn("The first element of handler must be a class", error_message)

    def testGetSignatureValidation(self) -> None:
        """Verify that signature validation works correctly.

        Tests the private __getSignature method with valid and invalid inputs.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        loader = Loader(self.mock_app)
        signature = loader._Loader__getSignature(MockCommand)
        self.assertEqual(signature, "test:mock")

    def testCommandWordSeparators(self) -> None:
        """
        Accept hyphens and underscores between words with or without a namespace.

        Returns
        -------
        None
            Assert exact spelling, existing whitespace handling, and grammar.
        """
        loader = Loader(self.mock_app)
        for signature in (
            "run",
            "sync_users",
            "sync-users",
            "app:sync_users",
            "app:sync-users",
            "app2:sync2_users-3",
            " sync_users ",
        ):
            with (
                self.subTest(signature=signature),
                patch.object(
                    MockCommand,
                    "signature",
                    signature,
                ),
            ):
                self.assertEqual(
                    loader._Loader__getSignature(MockCommand),
                    signature.strip(),
                )

        for signature in (
            "App:sync",
            "1app:sync",
            "app_name:sync",
            "app-name:sync",
            "app:",
            ":sync",
            "app:2sync",
            "app:one:two",
            "sync_",
            "_sync",
            "sync__users",
            "sync--users",
            "sync-_users",
            "sync/users",
        ):
            with (
                self.subTest(signature=signature),
                patch.object(
                    MockCommand,
                    "signature",
                    signature,
                ),
                self.assertRaises(ValueError),
            ):
                loader._Loader__getSignature(MockCommand)

    def testGetSignatureInvalidMissing(self) -> None:
        """
        Verify that __getSignature raises error for missing signature.

        Tests that commands without signature attribute are properly
        rejected.

        Returns
        -------
        None
            Fail unless the operation raises ``ValueError``.
        """
        loader = Loader(self.mock_app)

        class NoSignatureCommand(BaseCommand):
            """Implement ``BaseCommand`` with ``handle``."""

            description = "Test command"
            timestamps = False

            def handle(self) -> str:
                """Return a completed command result.

                Returns
                -------
                str
                    The marker ``handled`` confirming that the command ran.
                """
                return "handled"

        with self.assertRaises(ValueError) as context:
            loader._Loader__getSignature(NoSignatureCommand)

        error_msg = str(context.exception)
        self.assertIn("must have a 'signature' attribute", error_msg)

    def testGetSignatureInvalidType(self) -> None:
        """
        Verify that __getSignature raises error for non-string signature.

        Tests that signature validation rejects non-string types.

        Returns
        -------
        None
            Fail unless the operation raises ``TypeError``.
        """
        loader = Loader(self.mock_app)

        class InvalidSignatureCommand(BaseCommand):
            """Implement ``BaseCommand`` with ``handle``."""

            signature = 123  # Invalid type
            description = "Test command"
            timestamps = False

            def handle(self) -> str:
                """Return a completed command result.

                Returns
                -------
                str
                    The marker ``handled`` confirming that the command ran.
                """
                return "handled"

        with self.assertRaises(TypeError) as context:
            loader._Loader__getSignature(InvalidSignatureCommand)

        error_msg = str(context.exception)
        self.assertIn("'signature' must be a string", error_msg)

    def testGetSignatureInvalidEmpty(self) -> None:
        """
        Validate that __getSignature rejects empty signatures.

        Tests that empty string signatures are properly rejected with
        appropriate error handling.

        Returns
        -------
        None
            Fail unless the operation raises ``ValueError``.
        """
        loader: Loader = Loader(self.mock_app)

        class EmptySignatureCommand(BaseCommand):
            """Implement ``BaseCommand`` with ``handle``."""

            signature: str = ""
            description: str = "Test command"
            timestamps: bool = False

            def handle(self) -> str:
                """Return a completed command result.

                Returns
                -------
                str
                    The marker ``handled`` confirming that the command ran.
                """
                return "handled"

        # Verify that empty signature raises ValueError
        with self.assertRaises(ValueError) as context:
            loader._Loader__getSignature(EmptySignatureCommand)

        error_message: str = str(context.exception)
        self.assertIn("cannot be an empty string", error_message)

    def testGetSignatureInvalidPattern(self) -> None:
        """
        Validate that __getSignature enforces proper naming conventions.

        Tests that signatures must follow the proper naming pattern
        and rejects invalid formats.

        Returns
        -------
        None
            Fail unless the operation raises ``ValueError``.
        """
        loader: Loader = Loader(self.mock_app)

        class InvalidPatternCommand(BaseCommand):
            # Starts with number - invalid pattern
            """Implement ``BaseCommand`` with ``handle``."""

            signature: str = "123invalid"
            description: str = "Test command"
            timestamps: bool = False

            def handle(self) -> str:
                """Return a completed command result.

                Returns
                -------
                str
                    The marker ``handled`` confirming that the command ran.
                """
                return "handled"

        # Verify that invalid pattern raises ValueError
        with self.assertRaises(ValueError) as context:
            loader._Loader__getSignature(InvalidPatternCommand)

        error_message: str = str(context.exception)
        self.assertIn(
            "must contain only alphanumeric characters",
            error_message,
        )

    def testGetSignatureRejectsTrailingInvalidCharacters(self) -> None:
        """Reject an invalid suffix after a valid command signature.

        Returns
        -------
        None
            Assertions verify that the entire signature is validated.
        """
        loader = Loader(self.mock_app)

        class InvalidSuffixCommand(BaseCommand):
            """Derive ``InvalidSuffixCommand`` from ``BaseCommand``."""

            signature = "test:valid!"

        with self.assertRaises(ValueError):
            loader._Loader__getSignature(InvalidSuffixCommand)

    def testGetDescriptionDefault(self) -> None:
        """
        Verify that __getDescription provides default for missing description.

        Tests that commands without a description attribute receive a
        sensible default value.

        Returns
        -------
        None
            Check the value of ``description`` against the expected result.
        """
        loader: Loader = Loader(self.mock_app)

        class NoDescriptionCommand(BaseCommand):
            """Implement ``BaseCommand`` with ``handle``."""

            signature: str = "test:nodesc"
            timestamps: bool = False

            def handle(self) -> str:
                """Return a completed command result.

                Returns
                -------
                str
                    The marker ``handled`` confirming that the command ran.
                """
                return "handled"

        # Verify default description is returned for missing attribute
        description: str = loader._Loader__getDescription(
            NoDescriptionCommand,
        )
        self.assertEqual(description, "No description provided.")

    def testGetDescriptionInvalidType(self) -> None:
        """
        Verify that __getDescription raises error for non-string description.

        Tests that description validation properly rejects non-string types
        and raises appropriate TypeError.

        Returns
        -------
        None
            Fail unless the operation raises ``TypeError``.
        """
        loader: Loader = Loader(self.mock_app)

        class InvalidDescriptionCommand(BaseCommand):
            """Implement ``BaseCommand`` with ``handle``."""

            signature: str = "test:command"
            description: int = 123  # Invalid type
            timestamps: bool = False

            def handle(self) -> str:
                """Return a completed command result.

                Returns
                -------
                str
                    The marker ``handled`` confirming that the command ran.
                """
                return "handled"

        # Verify TypeError is raised for non-string description
        with self.assertRaises(TypeError) as context:
            loader._Loader__getDescription(InvalidDescriptionCommand)

        error_msg: str = str(context.exception)
        self.assertIn("'description' must be a string", error_msg)

    def testGetDescriptionEmpty(self) -> None:
        """
        Verify that __getDescription rejects empty descriptions.

        Tests that empty string descriptions are properly rejected
        with appropriate error handling.

        Returns
        -------
        None
            Fail unless the operation raises ``ValueError``.
        """
        loader: Loader = Loader(self.mock_app)

        class EmptyDescriptionCommand(BaseCommand):
            """Implement ``BaseCommand`` with ``handle``."""

            signature: str = "test:command"
            description: str = ""
            timestamps: bool = False

            def handle(self) -> str:
                """Return a completed command result.

                Returns
                -------
                str
                    The marker ``handled`` confirming that the command ran.
                """
                return "handled"

        # Verify that empty description raises ValueError
        with self.assertRaises(ValueError) as context:
            loader._Loader__getDescription(EmptyDescriptionCommand)

        error_message: str = str(context.exception)
        self.assertIn("cannot be an empty string", error_message)

    def testGetTimestampsDefault(self) -> None:
        """
        Verify that __getTimestamps returns default for missing attribute.

        Tests that commands without timestamps attribute receive
        the default boolean value.

        Returns
        -------
        None
            Check that ``timestamps`` is truthy.
        """
        loader: Loader = Loader(self.mock_app)

        class NoTimestampsCommand(BaseCommand):
            """Implement ``BaseCommand`` with ``handle``."""

            signature: str = "test:notimestamps"
            description: str = "Test command"

            def handle(self) -> str:
                """Return a completed command result.

                Returns
                -------
                str
                    The marker ``handled`` confirming that the command ran.
                """
                return "handled"

        # Verify default timestamps value is returned
        timestamps: bool = loader._Loader__getTimestamps(
            NoTimestampsCommand,
        )
        self.assertTrue(timestamps)

    def testGetTimestampsInvalidType(self) -> None:
        """
        Verify that __getTimestamps raises error for non-boolean timestamps.

        Tests that timestamps validation rejects non-boolean types.

        Returns
        -------
        None
            Fail unless the operation raises ``TypeError``.
        """
        loader: Loader = Loader(self.mock_app)

        class InvalidTimestampsCommand(BaseCommand):
            """Implement ``BaseCommand`` with ``handle``."""

            signature: str = "test:command"
            description: str = "Test command"
            timestamps: str = "not_boolean"  # Invalid type

            def handle(self) -> str:
                """Return a completed command result.

                Returns
                -------
                str
                    The marker ``handled`` confirming that the command ran.
                """
                return "handled"

        # Verify TypeError is raised for non-boolean timestamps
        with self.assertRaises(TypeError) as context:
            loader._Loader__getTimestamps(InvalidTimestampsCommand)

        error_message: str = str(context.exception)
        self.assertIn("'timestamps' must be a boolean", error_message)

    def testGetArgumentsEmpty(self) -> None:
        """
        Verify that __getArguments returns empty list for missing arguments.

        Tests that commands without arguments attribute receive an empty
        list as the default value.

        Returns
        -------
        None
            Check the value of ``arguments`` against the expected result.
        """
        loader: Loader = Loader(self.mock_app)

        class NoArgumentsCommand(BaseCommand):
            """Implement ``BaseCommand`` with ``handle``."""

            signature: str = "test:noargs"
            description: str = "Test command"
            timestamps: bool = False

            def handle(self) -> str:
                """Return a completed command result.

                Returns
                -------
                str
                    The marker ``handled`` confirming that the command ran.
                """
                return "handled"

        # Verify empty list is returned for missing arguments
        arguments: list = loader._Loader__getArguments(
            NoArgumentsCommand,
        )
        self.assertEqual(arguments, [])

    def testGetArgumentsValidArguments(self) -> None:
        """
        Verify that __getArguments handles valid Argument instances.

        Tests that valid Argument instances are properly converted to
        dictionaries with correct structure.

        Returns
        -------
        None
            No return value.
        """
        loader: Loader = Loader(self.mock_app)

        # Create valid argument with correct parameters
        arg: Argument = Argument(
            name_or_flags="--test",
            help="Test argument",
            required=True,
            type_=str,
        )

        class ValidArgumentsCommand(BaseCommand):
            """Implement ``BaseCommand`` with ``handle``."""

            signature: str = "test:args"
            description: str = "Test command"
            timestamps: bool = False
            arguments: ClassVar[list[Argument]] = [arg]

            def handle(self) -> str:
                """Return a completed command result.

                Returns
                -------
                str
                    The marker ``handled`` confirming that the command ran.
                """
                return "handled"

        # Retrieve and validate arguments list
        arguments: list = loader._Loader__getArguments(
            ValidArgumentsCommand,
        )
        self.assertIsInstance(arguments, list)
        self.assertEqual(len(arguments), 1)
        self.assertIsInstance(arguments[0], dict)

    def testArgumentRoundTripResolvesNestedType(self) -> None:
        """Restore a callable nested within an importable class.

        Returns
        -------
        None
            Assert that argument serialization retains the nested callable.
        """
        # Round-trip an importable nested type through command metadata.
        loader = Loader(self.mock_app)
        argument = Argument(
            name_or_flags="--nested",
            type_=self.NestedArgumentType,
        )

        encoded = loader._Loader__argToDict(argument)
        decoded = loader._Loader__argFromDict(encoded)

        self.assertIs(decoded.type_, self.NestedArgumentType)

    def testMissingCachedArgumentTypeCannotDisableConversion(self) -> None:
        """Reject unresolved parser types rather than silently accepting raw strings.

        Returns
        -------
        None
            No return value.
        """
        loader = Loader(self.mock_app)
        for type_name in ("builtins.NoSuchArgumentType", "unknown_argument.Type"):
            with self.subTest(type_name=type_name), self.assertRaises(ImportError):
                loader._Loader__argFromDict(
                    {
                        "name_or_flags": "--count",
                        "type_": type_name,
                    },
                )

    def testArgumentTypePreservesItsModuleDependencyFailure(self) -> None:
        """Surface a real dependency import error while restoring a parser type.

        Returns
        -------
        None
            No return value.
        """
        loader = Loader(self.mock_app)
        failure = ModuleNotFoundError("missing dependency", name="parser_dependency")
        with (
            patch(
                "orionis.console.core.loader.importlib.import_module",
                side_effect=failure,
            ),
            self.assertRaises(ModuleNotFoundError) as caught,
        ):
            loader._Loader__argFromDict(
                {
                    "name_or_flags": "--count",
                    "type_": "application_parser.Count",
                },
            )
        self.assertIs(caught.exception, failure)

    def testCachedLiteralValuesCannotBecomeTheMissingSentinel(self) -> None:
        """Preserve user strings that happen to equal the historical cache marker.

        Returns
        -------
        None
            No return value.
        """
        loader = Loader(self.mock_app)
        argument = Argument(
            name_or_flags="--value",
            nargs="?",
            const="__MISSING__",
            default="__MISSING__",
        )
        metadata = json.loads(json.dumps(loader._Loader__argToDict(argument)))
        parser = loader._Loader__buildArgumentParser(
            [metadata],
            "test:literal",
            "Preserve literal defaults",
        )
        self.assertEqual(parser.parse_args([]).value, "__MISSING__")
        self.assertEqual(parser.parse_args(["--value"]).value, "__MISSING__")
        encoded = loader._Loader__argToDict(Argument(name_or_flags="--value"))
        legacy = {
            key: value
            for key, value in encoded.items()
            if key not in {"const_missing", "default_missing"}
        }
        for metadata in (encoded, legacy):
            with self.subTest(metadata=metadata):
                decoded = loader._Loader__argFromDict(metadata)
                self.assertIs(decoded.default, MISSING)
                self.assertIs(decoded.const, MISSING)

    def testCachedMissingFlagsRejectNonBooleanValues(self) -> None:
        """
        Reject malformed flags instead of interpreting them as legacy absence.

        Returns
        -------
        None
            Protect literal sentinel strings from malformed cache metadata.
        """
        loader = Loader(self.mock_app)
        for name in ("const", "default"):
            for value in (None, 0, "false"):
                with (
                    self.subTest(name=name, value=value),
                    self.assertRaises(TypeError),
                ):
                    loader._Loader__argFromDict(
                        {
                            "name_or_flags": "--value",
                            name: "__MISSING__",
                            f"{name}_missing": value,
                        },
                    )

    async def testCustomDiscoveryIgnoresImportedCommands(self) -> None:
        """Register only command classes defined in the discovered module.

        Returns
        -------
        None
            Assert that imported commands are excluded from local discovery.
        """
        # Expose a local command beside a reexported command in the same module.
        module_name = "app.console.commands.sample"
        local_command = type(
            "LocalCommand",
            (BaseCommand,),
            {"__module__": module_name, "signature": "test:local"},
        )
        module = ModuleType(module_name)
        module.ImportedCommand = MockCommand
        module.LocalCommand = local_command
        loader = Loader(self.mock_app)

        with (
            patch.object(
                ModuleInspector,
                "discoverModules",
                return_value=[module_name],
            ),
            patch(
                "orionis.console.core.loader.importlib.import_module",
                return_value=module,
            ),
        ):
            await loader._Loader__loadCustomCommands()

        self.assertEqual(
            set(loader._Loader__metadata),
            {"test:local"},
        )

    def testMissingConsoleRoutesAllowSlimCommandDiscovery(self) -> None:
        """Keep core commands available before console routing is enabled.

        Returns
        -------
        None
            Assert that absent console routes do not trigger module imports.
        """
        # Check both absent and explicitly empty route registrations.
        for routes in (None, []):
            with self.subTest(routes=routes):
                self.mock_app.routingPaths.return_value = routes
                loader = Loader(self.mock_app)
                with patch(
                    "orionis.console.core.loader.importlib.import_module",
                ) as import_module:
                    loader._Loader__importFluentCommandRoutes()
                import_module.assert_not_called()

    def testGetArgumentsInvalidType(self) -> None:
        """
        Verify that __getArguments raises error for non-list arguments.

        Tests that arguments validation rejects non-list types.

        Returns
        -------
        None
            Fail unless the operation raises ``TypeError``.
        """
        loader: Loader = Loader(self.mock_app)

        class InvalidArgumentsCommand(BaseCommand):
            """Implement ``BaseCommand`` with ``handle``."""

            signature: str = "test:command"
            description: str = "Test command"
            timestamps: bool = False
            arguments: str = "not_a_list"  # Invalid type

            def handle(self) -> str:
                """Return a completed command result.

                Returns
                -------
                str
                    The marker ``handled`` confirming that the command ran.
                """
                return "handled"

        # Verify TypeError is raised for non-list arguments
        with self.assertRaises(TypeError) as context:
            loader._Loader__getArguments(InvalidArgumentsCommand)

        error_msg: str = str(context.exception)
        self.assertIn("'inputs' must return a list", error_msg)

    def testGetArgumentsInvalidArgumentType(self) -> None:
        """
        Verify that __getArguments raises error for non-Argument instances.

        Tests that all elements in arguments list must be Argument
        instances.

        Returns
        -------
        None
            Fail unless the operation raises ``TypeError``.
        """
        loader: Loader = Loader(self.mock_app)

        class InvalidArgumentTypeCommand(BaseCommand):
            """Implement ``BaseCommand`` with ``handle``."""

            signature: str = "test:command"
            description: str = "Test command"
            timestamps: bool = False
            # Invalid element type - must be Argument instance
            arguments: ClassVar[list[str]] = ["not_an_argument"]

            def handle(self) -> str:
                """Return a completed command result.

                Returns
                -------
                str
                    The marker ``handled`` confirming that the command ran.
                """
                return "handled"

        # Verify TypeError is raised for non-Argument elements
        with self.assertRaises(TypeError) as context:
            loader._Loader__getArguments(InvalidArgumentTypeCommand)

        error_msg: str = str(context.exception)
        self.assertIn("must contain only Argument instances", error_msg)

    def testBuildArgumentParserWithArguments(self) -> None:
        """
        Build argument parser with the provided arguments.

        Tests that ArgumentParser is properly constructed with given
        arguments and no exceptions are raised during parser creation.

        Returns
        -------
        None
            Check that ``parser`` has a value.
        """
        loader: Loader = Loader(self.mock_app)

        # Test with empty arguments list - parser should still be created
        parser = loader._Loader__buildArgumentParser(
            [],
            "test:sig",
            "Test description",
        )

        self.assertIsNotNone(parser)

    def testClassIsNotAbstract(self) -> None:
        """
        Verify that Loader is not an abstract class.

        Ensures that Loader can be instantiated and does not have
        any remaining abstract methods.

        Returns
        -------
        None
            No return value.
        """
        self.assertFalse(inspect.isabstract(Loader))

    def testMethodsHaveProperDocstrings(self) -> None:
        """
        Verify that implemented methods have proper documentation.

        Checks that all public methods include proper docstrings
        following the project's documentation standards.

        Returns
        -------
        None
            No return value.
        """
        # Verify that methods have non-empty docstrings
        self.assertIsNotNone(Loader.__init__.__doc__)
        self.assertIsNotNone(Loader.get.__doc__)
        self.assertIsNotNone(Loader.all.__doc__)
        self.assertIsNotNone(Loader.addFluentCommand.__doc__)

        # Verify that docstrings are not just whitespace
        self.assertTrue(Loader.__init__.__doc__.strip())
        self.assertTrue(Loader.get.__doc__.strip())
        self.assertTrue(Loader.all.__doc__.strip())
        self.assertTrue(Loader.addFluentCommand.__doc__.strip())
