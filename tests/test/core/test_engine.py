# ruff: noqa: FBT003, PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Keep established public and external protocol names and signatures.
"""Exercise ``orionis.test.core.engine``."""

import contextlib
import ctypes
import io
import json
import os
import shutil
import sys
import tempfile
from contextvars import ContextVar
from pathlib import Path
from unittest.mock import patch
from orionis.test import TestCase
from orionis.test.cases.case import _METHOD_PATTERN
from orionis.test.contracts.engine import ITestingEngine
from orionis.test.core.engine import TestingEngine
from orionis.test.entities.result import TestResult
from orionis.test.enums.status import TestStatus

# Package name used for every generated module tree.
_PACKAGE: str = "_orionis_probe_suite"

# Generated module exposing a single passing test method.
_PASSING_SOURCE: str = '''from orionis.test import TestCase

class GeneratedPassingCase(TestCase):

    def testGeneratedPasses(self) -> None:
        """Assert a condition that always holds."""
        self.assertEqual(1, 1)
'''

# Generated module exposing a single failing test method.
_FAILING_SOURCE: str = '''from orionis.test import TestCase

class GeneratedFailingCase(TestCase):

    def testGeneratedFails(self) -> None:
        """Assert a condition that never holds."""
        self.assertEqual(1, 2)
'''

# Generated module exposing two methods with different name prefixes.
_MIXED_SOURCE: str = '''from orionis.test import TestCase

class GeneratedMixedCase(TestCase):

    def testAlphaGenerated(self) -> None:
        """Assert a condition that always holds."""
        self.assertEqual(1, 1)

    def testBetaGenerated(self) -> None:
        """Assert a condition that always holds."""
        self.assertEqual(2, 2)
'''

# Generated module that cannot be imported.
_BROKEN_SOURCE: str = "def broken(:\n"

_RUN_CONTEXT: ContextVar[str] = ContextVar("orionis_engine_probe", default="unset")

# A nonstandard method prefix must retain dependency injection and async execution.
_CUSTOM_METHOD_SOURCE: str = '''from orionis.test import TestCase

class CustomDependency:
    """Supply a dependency constructed by the test application's container."""

    def __init__(self) -> None:
        """Store the value checked by the custom test method."""
        self.value = "injected"

class GeneratedCustomCase(TestCase):

    async def checkGeneratedPasses(self, dependency: CustomDependency) -> None:
        """Validate an asynchronously executed custom test method.

        Parameters
        ----------
        dependency : CustomDependency
            Dependency resolved by the application's container.
        """
        self.assertEqual(dependency.value, "injected")
'''


class _StubApp:
    """Provide an application double exposing only the members read by the engine."""

    __slots__ = ("_config", "_storage", "basePath")

    def __init__(
        self,
        base_path: Path,
        storage: Path,
        config: dict[str, object] | None = None,
    ) -> None:
        """Store project paths and prepare the default test configuration.

        Parameters
        ----------
        base_path : Path
            Root directory for the generated test suite.
        storage : Path
            Directory returned by the application path lookup.
        config : dict[str, object] | None, optional
            Values that override the default test options.

        Returns
        -------
        None
            Initialize the fixture state.
        """
        self.basePath: Path = base_path
        self._storage: Path = storage
        self._config: dict[str, object] = {
            "testing.verbosity": 0,
            "testing.fail_fast": False,
            "testing.start_dir": str(base_path / _PACKAGE),
            "testing.file_pattern": "test_*.py",
            "testing.method_pattern": "test*",
            "testing.cache_results": False,
        }
        if config:
            self._config.update(config)

    def config(self, key: str) -> object:
        """
        Return the configured value, or None when the key is unknown.

        Parameters
        ----------
        key : str
            Configuration key requested by the testing engine.

        Returns
        -------
        object
            Configured value, or None when the key is absent.
        """
        return self._config.get(key)

    def path(self, key: str) -> Path:
        """
        Return the requested application path used by the engine.

        Parameters
        ----------
        key : str
            Application path key requested by the testing engine.

        Returns
        -------
        Path
            Framework storage path for its dedicated key, otherwise storage.
        """
        if key == "storage_framework":
            return self._storage / "framework"
        return self._storage


class _BareApp:
    """Provide an application double whose testing configuration is entirely absent."""

    __slots__ = ("_storage", "basePath")

    def __init__(self, base_path: Path, storage: Path) -> None:
        """Store project paths for an app without testing configuration.

        Parameters
        ----------
        base_path : Path
            Root directory for the generated test suite.
        storage : Path
            Directory returned by the application path lookup.

        Returns
        -------
        None
            Initialize ``basePath`` and ``_storage`` on the instance.
        """
        self.basePath: Path = base_path
        self._storage: Path = storage

    def config(self, _key: str) -> object:
        """
        Return None for every key, as an application without the section.

        Parameters
        ----------
        _key : str
            Unused configuration key requested by the engine.

        Returns
        -------
        None
            Signal that the application has no matching configuration.
        """
        return None

    def path(self, key: str) -> Path:
        """
        Return the requested application path used by the engine.

        Parameters
        ----------
        key : str
            Application path key requested by the testing engine.

        Returns
        -------
        Path
            Framework storage path for its dedicated key, otherwise storage.
        """
        if key == "storage_framework":
            return self._storage / "framework"
        return self._storage


def _engine_state(engine: TestingEngine, name: str) -> object:
    """
    Read a private engine attribute to verify configuration handling.

    Parameters
    ----------
    engine : TestingEngine
        Engine whose private configuration state is inspected.
    name : str
        Unmangled name of the private attribute.

    Returns
    -------
    object
        Value stored in the requested private engine attribute.
    """
    return getattr(engine, f"_TestingEngine__{name}")


def _write_module(directory: Path, name: str, source: str) -> None:
    """
    Write a generated module inside the given directory.

    Parameters
    ----------
    directory : Path
        Destination directory created when necessary.
    name : str
        Module name without the Python file suffix.
    source : str
        Python source written with UTF-8 encoding.

    Returns
    -------
    None
        Create the directory and write the generated module.
    """
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{name}.py").write_text(source, encoding="utf-8")


def _count_import_entries(entry: str) -> int:
    """
    Count how many times a directory is registered for imports.

    Parameters
    ----------
    entry : str
        Directory entry to count in the import search path.

    Returns
    -------
    int
        Number of matching entries registered in sys.path.
    """
    return sys.path.count(entry)


def _project_alias(directory: Path) -> Path:
    """Create an alternative spelling for an existing project directory.

    Parameters
    ----------
    directory : Path
        Root of the generated project tree.

    Returns
    -------
    Path
        Windows short path or directory symbolic link to the project.

    Raises
    ------
    OSError
        If the operating system cannot provide a directory alias.
    """
    resolved = directory.resolve()
    if sys.platform == "win32":
        get_short_path_name = ctypes.windll.kernel32.GetShortPathNameW
        length = get_short_path_name(str(resolved), None, 0)
        if not length:
            raise ctypes.WinError()
        buffer = ctypes.create_unicode_buffer(length)
        if not get_short_path_name(str(resolved), buffer, length):
            raise ctypes.WinError()
        short_path = Path(buffer.value)
        if short_path != resolved:
            return short_path

    alias = directory / "project-alias"
    alias.symlink_to(resolved, target_is_directory=True)
    return alias


class _EngineTestCase(TestCase):
    """Provide a base scenario creating an isolated project tree for every test."""

    def setUp(self) -> None:
        """Create a disposable project tree before each scenario.

        Guarantees that discovery always runs against a controlled set
        of generated modules.

        Returns
        -------
        None
            Prepare the fixture for each test.
        """
        self._root = Path(tempfile.mkdtemp(prefix="orionis-engine-"))
        self._suite_dir = self._root / _PACKAGE
        self._suite_dir.mkdir(parents=True, exist_ok=True)
        self._storage = self._root / "storage"
        self._sys_path = list(sys.path)

    def tearDown(self) -> None:
        """Discard every side effect produced by the scenario.

        Restores the import machinery and removes the generated project
        tree.

        Returns
        -------
        None
            Clean up the test fixture.
        """
        sys.path[:] = self._sys_path
        for name in [n for n in sys.modules if n.startswith(_PACKAGE)]:
            sys.modules.pop(name, None)
        shutil.rmtree(self._root, ignore_errors=True)

    def _makeEngine(self, config: dict[str, object] | None = None) -> TestingEngine:
        """
        Build an engine bound to a stubbed application.

        Parameters
        ----------
        config : dict[str, object] | None, optional
            Configuration overrides passed to the application double.

        Returns
        -------
        TestingEngine
            Engine using the fixture's application and storage paths.
        """
        app = _StubApp(self._root, self._storage, config)
        return TestingEngine(app)  # type: ignore[arg-type]

    def _cacheFolder(self) -> Path:
        """
        Return the folder where cached reports are expected.

        Returns
        -------
        Path
            Testing report cache directory under framework storage.
        """
        return self._storage / "framework" / "cache" / "testing"


class TestTestingEngineConfiguration(_EngineTestCase):
    """Test testing engine configuration."""

    def testEngineSatisfiesTheContract(self) -> None:
        """Build an engine that honours the testing contract.

        Validates that the concrete engine can be injected wherever the
        contract is requested.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsInstance(self._makeEngine(), ITestingEngine)

    def testConfigurationValuesAreStored(self) -> None:
        """Read every supported option from the application configuration.

        Validates that the engine is fully driven by configuration
        instead of hard coded defaults.

        Returns
        -------
        None
            No return value.
        """
        engine = self._makeEngine(
            {
                "testing.verbosity": 2,
                "testing.file_pattern": "check_*.py",
                "testing.method_pattern": "check*",
            },
        )
        self.assertEqual(_engine_state(engine, "verbosity"), 2)
        self.assertEqual(_engine_state(engine, "file_pattern"), "check_*.py")
        self.assertEqual(_engine_state(engine, "method_pattern"), "check*")

    def testBasePathAndCacheFolderAreResolved(self) -> None:
        """Resolve the base path and the report cache folder on creation.

        Validates that cached reports are written under the storage
        directory published by the application.

        Returns
        -------
        None
            No return value.
        """
        engine = self._makeEngine()
        self.assertEqual(_engine_state(engine, "base_path"), self._root)
        self.assertEqual(_engine_state(engine, "cache_folder"), self._cacheFolder())

    def testTruthyFailFastValuesAreAccepted(self) -> None:
        """Interpret every supported truthy representation of fail fast.

        Validates that environment driven configuration values are
        normalised into a boolean.

        Returns
        -------
        None
            No return value.
        """
        for value in (1, True, "1", "true", "True"):
            engine = self._makeEngine({"testing.fail_fast": value})
            self.assertIs(_engine_state(engine, "fail_fast"), True)

    def testFalsyFailFastValuesAreRejected(self) -> None:
        """Interpret unsupported representations of fail fast as disabled.

        Validates that only the documented truthy values enable the
        early exit behaviour.

        Returns
        -------
        None
            No return value.
        """
        for value in (0, False, "0", "false", "no", None):
            engine = self._makeEngine({"testing.fail_fast": value})
            self.assertIs(_engine_state(engine, "fail_fast"), False)

    def testStartPanelIsEnabledByDefault(self) -> None:
        """Enable the start panel unless it is explicitly disabled.

        Validates the default presentation behaviour of a freshly built
        engine.

        Returns
        -------
        None
            No return value.
        """
        self.assertIs(_engine_state(self._makeEngine(), "with_panel"), True)


class TestTestingEngineConfigurationFallbacks(_EngineTestCase):
    """Test testing engine configuration fallbacks."""

    def _makeBareEngine(self) -> TestingEngine:
        """
        Build an engine bound to an application without configuration.

        Returns
        -------
        TestingEngine
            Engine bound to an application with no configuration section.
        """
        return TestingEngine(_BareApp(self._root, self._storage))  # type: ignore[arg-type]

    def testMissingVerbosityFallsBackToTheDetailedLevel(self) -> None:
        """Report every test in detail when the verbosity is not configured.

        Validates that an absent key never reaches the result processor
        as a missing value.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(_engine_state(self._makeBareEngine(), "verbosity"), 2)

    def testSilentVerbosityIsNotReplacedByTheDefault(self) -> None:
        """Preserve the silent level even though it is a falsy value.

        Validates that zero is treated as a configured level instead of
        a missing one.

        Returns
        -------
        None
            No return value.
        """
        engine = self._makeEngine({"testing.verbosity": 0})
        self.assertEqual(_engine_state(engine, "verbosity"), 0)

    def testMissingStartDirFallsBackToTheTestsFolder(self) -> None:
        """Discover from the conventional folder when none is configured.

        Validates that discovery never receives a missing directory.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(_engine_state(self._makeBareEngine(), "start_dir"), "tests")

    def testMissingPatternsFallBackToTheConventionalGlobs(self) -> None:
        """Match the conventional file and method names by default.

        Validates that discovery keeps working without a testing
        section in the configuration.

        Returns
        -------
        None
            No return value.
        """
        engine = self._makeBareEngine()
        self.assertEqual(_engine_state(engine, "file_pattern"), "test_*.py")
        self.assertEqual(_engine_state(engine, "method_pattern"), "test*")

    def testMissingFlagsFallBackToDisabled(self) -> None:
        """Disable fail fast and report caching when they are not configured.

        Validates that optional behaviours stay opt in.

        Returns
        -------
        None
            No return value.
        """
        engine = self._makeBareEngine()
        self.assertIs(_engine_state(engine, "fail_fast"), False)
        self.assertIs(_engine_state(engine, "json_cache"), False)

    async def testBareConfigurationStillDiscoversTests(self) -> None:
        """Discover tests through the fallback values end to end.

        Validates that the defaults form a usable configuration instead
        of only avoiding a crash.

        Returns
        -------
        None
            No return value.
        """
        _write_module(self._suite_dir, "test_passing", _PASSING_SOURCE)
        engine = self._makeBareEngine().setStartDir(str(self._suite_dir))
        results = await engine.setVerbosity(0).withoutPanel().run()
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].status, TestStatus.PASSED)
        self.assertEqual(results[0].module, f"{_PACKAGE}.test_passing")


class TestTestingEngineSetters(_EngineTestCase):
    """Test testing engine setters."""

    def testSetVerbosityStoresValueAndReturnsSelf(self) -> None:
        """Store the requested verbosity and allow further chaining.

        Validates the fluent contract exposed to the console command.

        Returns
        -------
        None
            No return value.
        """
        engine = self._makeEngine()
        self.assertIs(engine.setVerbosity(2), engine)
        self.assertEqual(_engine_state(engine, "verbosity"), 2)

    def testSetFailFastStoresValueAndReturnsSelf(self) -> None:
        """Store the fail fast flag and allow further chaining.

        Validates that the early exit behaviour can be toggled at
        runtime.

        Returns
        -------
        None
            No return value.
        """
        engine = self._makeEngine()
        self.assertIs(engine.setFailFast(fail_fast=True), engine)
        self.assertIs(_engine_state(engine, "fail_fast"), True)

    def testSetStartDirStoresValueAndReturnsSelf(self) -> None:
        """Store the discovery root and allow further chaining.

        Validates that the console command can narrow a run to a single
        directory.

        Returns
        -------
        None
            No return value.
        """
        engine = self._makeEngine()
        self.assertIs(engine.setStartDir("tests"), engine)
        self.assertEqual(_engine_state(engine, "start_dir"), "tests")

    def testSetFilePatternStoresValueAndReturnsSelf(self) -> None:
        """Store the file pattern and allow further chaining.

        Validates that discovery can be restricted to a subset of the
        generated modules.

        Returns
        -------
        None
            No return value.
        """
        engine = self._makeEngine()
        self.assertIs(engine.setFilePattern("check_*.py"), engine)
        self.assertEqual(_engine_state(engine, "file_pattern"), "check_*.py")

    def testSetMethodPatternStoresValueAndReturnsSelf(self) -> None:
        """Store the method pattern and allow further chaining.

        Validates that the engine keeps its own copy of the pattern used
        while filtering discovered cases.

        Returns
        -------
        None
            No return value.
        """
        engine = self._makeEngine()
        self.assertIs(engine.setMethodPattern("check*"), engine)
        self.assertEqual(_engine_state(engine, "method_pattern"), "check*")

    def testSetMethodPatternPreservesTheCallingContext(self) -> None:
        """Preserve the caller's pattern while configuring an engine.

        Apply the configured pattern only while constructing discovered cases.

        Returns
        -------
        None
            No return value.
        """
        original = _METHOD_PATTERN.get()
        self._makeEngine().setMethodPattern("check*")
        self.assertIs(_METHOD_PATTERN.get(), original)

    def testWithoutPanelDisablesTheStartPanelAndReturnsSelf(self) -> None:
        """Disable the start panel and allow further chaining.

        Validates that embedded runs can suppress the decorative output.

        Returns
        -------
        None
            No return value.
        """
        engine = self._makeEngine()
        self.assertIs(engine.withoutPanel(), engine)
        self.assertIs(_engine_state(engine, "with_panel"), False)

    def testSettersCanBeChained(self) -> None:
        """Configure the engine through a single fluent expression.

        Validates that every setter returns the engine so calls compose
        naturally.

        Returns
        -------
        None
            Check the identity of ``configured``.
        """
        engine = self._makeEngine()
        configured = (
            engine.setVerbosity(1)
            .setFailFast(fail_fast=True)
            .setStartDir("tests")
            .setFilePattern("test_*.py")
            .setMethodPattern("test*")
            .withoutPanel()
        )
        self.assertIs(configured, engine)


class TestTestingEngineDiscovery(_EngineTestCase):
    """Test testing engine discovery."""

    def testDiscoverResolvesRelativePathsAgainstTheApplication(self) -> None:
        """Resolve relative discovery paths from the application root.

        Returns
        -------
        None
            No return value.
        """
        _write_module(self._suite_dir, "test_passing", _PASSING_SOURCE)
        engine = self._makeEngine({"testing.start_dir": _PACKAGE})
        self.assertEqual(engine.discover().countTestCases(), 1)

    async def testCustomMethodPatternRunsAsyncCases(self) -> None:
        """Execute custom-prefix async methods selected by configuration.

        Returns
        -------
        None
            No return value.
        """
        _write_module(self._suite_dir, "test_custom", _CUSTOM_METHOD_SOURCE)
        original = _METHOD_PATTERN.get()
        engine = self._makeEngine({"testing.method_pattern": "check*"})
        results = await engine.withoutPanel().run()
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].method, "checkGeneratedPasses")
        self.assertEqual(results[0].status, TestStatus.PASSED)
        self.assertIs(_METHOD_PATTERN.get(), original)

    def testDiscoverRejectsAnAbsentDirectory(self) -> None:
        """Raise a discovery error when the configured directory is absent.

        Returns
        -------
        None
            Fail unless the operation raises ``FileNotFoundError``.
        """
        engine = self._makeEngine().setStartDir(str(self._root / "absent"))
        with self.assertRaises(FileNotFoundError):
            engine.discover()

    def testDiscoverSelectsOneExplicitPythonFile(self) -> None:
        """Import only the selected file without inspecting sibling modules.

        Returns
        -------
        None
            No return value.
        """
        _write_module(self._suite_dir, "test_passing", _PASSING_SOURCE)
        _write_module(self._suite_dir, "test_broken", _BROKEN_SOURCE)
        engine = self._makeEngine().setStartDir(
            str(self._suite_dir / "test_passing.py"),
        )
        self.assertEqual(engine.discover().countTestCases(), 1)

    def testDiscoverRejectsANonPythonFile(self) -> None:
        """Reject an explicit discovery file with a non-Python extension.

        Returns
        -------
        None
            Fail unless the operation raises ``ValueError``.
        """
        path = self._suite_dir / "notes.txt"
        path.write_text("not a test module", encoding="utf-8")
        engine = self._makeEngine().setStartDir(str(path))
        with self.assertRaises(ValueError):
            engine.discover()

    def testDiscoveryFailureRestoresTheCallingPattern(self) -> None:
        """Restore the caller's method matcher after a failed module import.

        Returns
        -------
        None
            Fail unless the operation raises ``SyntaxError``.
        """
        _write_module(self._suite_dir, "test_broken", _BROKEN_SOURCE)
        original = _METHOD_PATTERN.get()
        engine = self._makeEngine({"testing.method_pattern": "check*"})
        with self.assertRaises(SyntaxError):
            engine.discover()
        self.assertIs(_METHOD_PATTERN.get(), original)

    def testDiscoverRejectsAnUnreadableSubdirectory(self) -> None:
        """Propagate traversal errors instead of dropping an unreadable branch.

        Returns
        -------
        None
            Fail unless the operation raises ``PermissionError``.
        """
        # Discovery canonicalizes its root, including Windows 8.3 aliases.
        blocked = (self._suite_dir / "blocked").resolve()
        blocked.mkdir()
        original = os.scandir

        def scandir(path: str) -> object:
            """Raise only for the controlled unreadable discovery directory.

            Parameters
            ----------
            path : str
                Directory requested by the native tree walker.

            Returns
            -------
            object
                Native directory iterator for accessible paths.

            Raises
            ------
            PermissionError
                If the walker reaches the controlled blocked branch.
            """
            if Path(path) == blocked:
                message = "Controlled discovery permission error."
                raise PermissionError(message)
            return original(path)

        with (
            patch("os.scandir", side_effect=scandir),
            self.assertRaises(PermissionError),
        ):
            self._makeEngine().discover()

    def testDiscoverRejectsModulesCachedFromAnotherProject(self) -> None:
        """Reject cached test modules originating in a different application.

        Returns
        -------
        None
            Fail unless the operation raises ``ImportError``.
        """
        _write_module(self._suite_dir, "test_passing", _PASSING_SOURCE)
        self._makeEngine().discover()
        other_root = self._root / "other"
        _write_module(other_root / _PACKAGE, "test_passing", _FAILING_SOURCE)
        engine = TestingEngine(_StubApp(other_root, self._storage))
        with self.assertRaises(ImportError):
            engine.discover()

    async def testDiscoverResolvesProjectAliases(self) -> None:
        """
        Import and run tests when the project root uses a filesystem alias.

        Returns
        -------
        None
            Assert discovery and execution through an aliased project root.
        """
        _write_module(self._suite_dir, "test_passing", _PASSING_SOURCE)
        try:
            alias = _project_alias(self._root)
        except OSError as error:
            self.skipTest(f"Filesystem aliases are unavailable: {error}")
        self.assertNotEqual(alias, alias.resolve())
        app = _StubApp(alias, self._storage)
        engine = TestingEngine(app)  # type: ignore[arg-type]
        results = await engine.withoutPanel().run()
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].status, TestStatus.PASSED)
        self.assertEqual(results[0].module, f"{_PACKAGE}.test_passing")

    def testDiscoverCollectsGeneratedTests(self) -> None:
        """Collect every test declared by a generated module.

        Validates the happy path of discovery over a controlled project
        tree.

        Returns
        -------
        None
            No return value.
        """
        _write_module(self._suite_dir, "test_passing", _PASSING_SOURCE)
        self.assertEqual(self._makeEngine().discover().countTestCases(), 1)

    def testDiscoverTraversesDirectoriesWithoutInitFiles(self) -> None:
        """Traverse nested folders that are not importable packages.

        Validates the manual directory walk that replaces the standard
        discovery mechanism.

        Returns
        -------
        None
            No return value.
        """
        _write_module(self._suite_dir, "test_passing", _PASSING_SOURCE)
        _write_module(self._suite_dir / "nested", "test_nested", _MIXED_SOURCE)
        self.assertEqual(self._makeEngine().discover().countTestCases(), 3)

    def testDiscoverIgnoresFilesOutsideThePattern(self) -> None:
        """Ignore modules whose file name does not match the pattern.

        Validates that helper modules living next to the tests are never
        executed.

        Returns
        -------
        None
            No return value.
        """
        _write_module(self._suite_dir, "helper_passing", _PASSING_SOURCE)
        self.assertEqual(self._makeEngine().discover().countTestCases(), 0)

    def testDiscoverFiltersMethodsByPattern(self) -> None:
        """Keep only the methods matching the configured method pattern.

        Validates that a run can be narrowed down to a single method
        family.

        Returns
        -------
        None
            No return value.
        """
        _write_module(self._suite_dir, "test_mixed", _MIXED_SOURCE)
        engine = self._makeEngine({"testing.method_pattern": "testAlpha*"})
        self.assertEqual(engine.discover().countTestCases(), 1)

    def testDiscoverRejectsModulesThatCannotBeImported(self) -> None:
        """
        Propagate syntax errors instead of silently omitting a test module.

        Returns
        -------
        None
            Assert propagation of syntax errors during module discovery.
        """
        _write_module(self._suite_dir, "test_passing", _PASSING_SOURCE)
        _write_module(self._suite_dir, "test_broken", _BROKEN_SOURCE)
        with self.assertRaises(SyntaxError):
            self._makeEngine().discover()

    async def testImportFailureSurvivesMethodFilter(self) -> None:
        """
        Report import failures even when no method matches the filter.

        Returns
        -------
        None
            Assert import failure reporting despite an unmatched method filter.
        """
        _write_module(
            self._suite_dir,
            "test_broken",
            "import _orionis_missing_test_dependency\n",
        )
        engine = self._makeEngine({"testing.method_pattern": "testOnlySelected*"})
        results = await engine.withoutPanel().run()
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].status, TestStatus.ERRORED)

    def testDiscoverReturnsEmptySuiteWhenNothingMatches(self) -> None:
        """Return an empty suite when the tree contains no test module.

        Validates that discovery degrades gracefully instead of raising.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(self._makeEngine().discover().countTestCases(), 0)

    def testDiscoverRegistersTheTopLevelDirectoryOnce(self) -> None:
        """Register the project root in the import path exactly once.

        Validates that repeated discovery never grows the interpreter
        search path.

        Returns
        -------
        None
            No return value.
        """
        _write_module(self._suite_dir, "test_passing", _PASSING_SOURCE)
        engine = self._makeEngine()
        engine.discover()
        engine.discover()
        top_level = self._root.resolve().as_posix()
        self.assertEqual(_count_import_entries(top_level), 1)

    def testDiscoverReturnsIndependentSuites(self) -> None:
        """Build a fresh suite on every discovery call.

        Validates that results of consecutive discoveries never
        accumulate in a shared container.

        Returns
        -------
        None
            No return value.
        """
        _write_module(self._suite_dir, "test_passing", _PASSING_SOURCE)
        engine = self._makeEngine()
        first = engine.discover()
        second = engine.discover()
        self.assertIsNot(first, second)
        self.assertEqual(first.countTestCases(), second.countTestCases())


class TestTestingEngineExecution(_EngineTestCase):
    """Test testing engine execution."""

    async def testRunPropagatesContextToNativeCases(self) -> None:
        """Preserve context variables while running native synchronous cases.

        Returns
        -------
        None
            No return value.
        """
        source = '''import unittest
from tests.test.core.test_engine import _RUN_CONTEXT

class GeneratedContextCase(unittest.TestCase):

    def testReadsContext(self) -> None:
        """Read the context inherited from the engine caller."""
        self.assertEqual(_RUN_CONTEXT.get(), "caller")
'''
        _write_module(self._suite_dir, "test_context", source)
        token = _RUN_CONTEXT.set("caller")
        try:
            results = await self._makeEngine().withoutPanel().run()
        finally:
            _RUN_CONTEXT.reset(token)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].status, TestStatus.PASSED)

    async def testCachedRunsInTheSameSecondRemainDistinct(self) -> None:
        """Retain both cached reports when runs share a clock timestamp.

        Returns
        -------
        None
            No return value.
        """
        _write_module(self._suite_dir, "test_passing", _PASSING_SOURCE)
        engine = self._makeEngine({"testing.cache_results": True}).withoutPanel()
        with patch("orionis.test.core.engine.time.time", return_value=1):
            await engine.run()
            await engine.run()
        reports = list(self._cacheFolder().glob("*.json"))
        self.assertEqual(len(reports), 2)
        for path in reports:
            payload = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(payload[0]["status"], TestStatus.PASSED)

    async def testRunReturnsResultsForPassingTests(self) -> None:
        """Report a passed result for every successful generated test.

        Validates the end to end execution path of the engine.

        Returns
        -------
        None
            No return value.
        """
        _write_module(self._suite_dir, "test_passing", _PASSING_SOURCE)
        results = await self._makeEngine().withoutPanel().run()
        self.assertEqual(len(results), 1)
        self.assertIsInstance(results[0], TestResult)
        self.assertEqual(results[0].status, TestStatus.PASSED)

    async def testRunReportsFailingTests(self) -> None:
        """Report a failed result for every unsuccessful generated test.

        Validates that assertion errors are captured instead of
        propagated to the caller.

        Returns
        -------
        None
            No return value.
        """
        _write_module(self._suite_dir, "test_failing", _FAILING_SOURCE)
        results = await self._makeEngine().withoutPanel().run()
        self.assertEqual(results[0].status, TestStatus.FAILED)
        self.assertIsNotNone(results[0].error_message)

    async def testRunReturnsEmptyListWhenNothingIsDiscovered(self) -> None:
        """Return an empty report when the tree contains no test.

        Validates that an empty run is a supported outcome rather than
        an error.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(await self._makeEngine().withoutPanel().run(), [])

    async def testRepeatedRunsDoNotAccumulateTests(self) -> None:
        """Execute the same amount of tests when a run is repeated.

        Validates that every run discovers a fresh suite instead of
        appending to the previously executed one.

        Returns
        -------
        None
            Check the value of ``len(second)`` against the expected result.
        """
        _write_module(self._suite_dir, "test_passing", _PASSING_SOURCE)
        engine = self._makeEngine().withoutPanel()
        first = await engine.run()
        second = await engine.run()
        self.assertEqual(len(second), len(first))

    async def testRunAppliesTheConfiguredVerbosity(self) -> None:
        """Render the console output demanded by the configured verbosity.

        Validates that the detail level travels with the run instead of
        being published as shared state.

        Returns
        -------
        None
            No return value.
        """
        _write_module(self._suite_dir, "test_passing", _PASSING_SOURCE)
        silent = io.StringIO()
        with contextlib.redirect_stdout(silent):
            await self._makeEngine({"testing.verbosity": 0}).withoutPanel().run()

        compact = io.StringIO()
        with contextlib.redirect_stdout(compact):
            await self._makeEngine({"testing.verbosity": 1}).withoutPanel().run()

        self.assertEqual(silent.getvalue(), "")
        self.assertIn("PASSED", compact.getvalue())

    async def testRunWithoutCacheWritesNoReport(self) -> None:
        """Skip report persistence when result caching is disabled.

        Validates that the storage directory stays untouched for a
        regular run.

        Returns
        -------
        None
            No return value.
        """
        _write_module(self._suite_dir, "test_passing", _PASSING_SOURCE)
        await self._makeEngine().withoutPanel().run()
        self.assertFalse(self._cacheFolder().exists())

    async def testRunWithCacheWritesJsonReport(self) -> None:
        """Persist the report as JSON when result caching is enabled.

        Validates that every executed test is exported with its name and
        status.

        Returns
        -------
        None
            No return value.
        """
        _write_module(self._suite_dir, "test_passing", _PASSING_SOURCE)
        engine = self._makeEngine({"testing.cache_results": True})
        await engine.withoutPanel().run()
        reports = list(self._cacheFolder().glob("*.json"))
        self.assertEqual(len(reports), 1)
        payload = json.loads(reports[0].read_text(encoding="utf-8"))
        self.assertEqual(payload[0]["status"], "PASSED")

    async def testRunWithCacheCreatesTheReportFolder(self) -> None:
        """Create the report folder when it does not exist yet.

        Validates that a first cached run does not require any manual
        preparation of the storage tree.

        Returns
        -------
        None
            No return value.
        """
        _write_module(self._suite_dir, "test_passing", _PASSING_SOURCE)
        engine = self._makeEngine({"testing.cache_results": True})
        await engine.withoutPanel().run()
        self.assertTrue(self._cacheFolder().is_dir())
