# ruff: noqa: PYI021
# Keep public facade methods documented alongside their static signatures.
"""Declare the typed facade for the test engine."""

from unittest import TestSuite
from orionis.container.facades.facade import Facade
from orionis.test.contracts.engine import ITestingEngine
from orionis.test.entities.result import TestResult

class Test(Facade):
    """Configure discovery and run the selected test suite."""

    @classmethod
    def getFacadeAccessor(cls) -> type[ITestingEngine]:
        """Return the container key for the test engine.

        Returns
        -------
        type[ITestingEngine]
            The ``ITestingEngine`` interface registered with the application.
        """

    @classmethod
    async def resolve(cls, *args: object, **kwargs: object) -> ITestingEngine:
        """Resolve the test engine from the application container.

        Parameters
        ----------
        *args : object
            Positional arguments passed to the container when resolving the service.
        **kwargs : object
            Named arguments passed to the container when resolving the service.

        Returns
        -------
        ITestingEngine
            The test engine with the updated discovery or execution settings.
        """

    @classmethod
    def setVerbosity(cls, verbosity: int) -> ITestingEngine:
        """Set the verbosity level for the testing engine.

        Parameters
        ----------
        verbosity : int
            Verbosity level to set.

        Returns
        -------
        ITestingEngine
            The test engine with the updated discovery or execution settings.
        """

    @classmethod
    def setFailFast(cls, *, fail_fast: bool) -> ITestingEngine:
        """Set the fail-fast behavior for the testing engine.

        Parameters
        ----------
        fail_fast : bool
            Whether to stop on first failure.

        Returns
        -------
        ITestingEngine
            The test engine with the updated discovery or execution settings.
        """

    @classmethod
    def setStartDir(cls, start_dir: str) -> ITestingEngine:
        """Set the directory or Python file used for test discovery.

        Parameters
        ----------
        start_dir : str
            Directory or Python file, relative to the discovery root when not
            absolute. The default root is the application's base path.

        Returns
        -------
        ITestingEngine
            The test engine with the updated discovery or execution settings.
        """

    @classmethod
    def setFilePattern(cls, file_pattern: str) -> ITestingEngine:
        """Set the file pattern for test file discovery.

        Parameters
        ----------
        file_pattern : str
            Pattern to match test files.

        Returns
        -------
        ITestingEngine
            The test engine with the updated discovery or execution settings.
        """

    @classmethod
    def setMethodPattern(cls, method_pattern: str) -> ITestingEngine:
        """Set the method pattern for test method discovery.

        Parameters
        ----------
        method_pattern : str
            Pattern to match test methods.

        Returns
        -------
        ITestingEngine
            The test engine with the updated discovery or execution settings.
        """

    @classmethod
    def withoutPanel(cls) -> ITestingEngine:
        """Disable the start panel display for the testing engine.

        Returns
        -------
        ITestingEngine
            The test engine with the updated discovery or execution settings.
        """

    @classmethod
    def discover(cls) -> TestSuite:
        """Discover and filter tests using configuration parameters.

        Returns
        -------
        TestSuite
            Test suite containing filtered test cases.
        """

    @classmethod
    async def run(cls) -> list[TestResult]:
        """Run the discovered test suite asynchronously.

        Returns
        -------
        list[TestResult]
            List of TestResult objects containing test execution outcomes.
        """
