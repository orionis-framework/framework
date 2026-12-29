# ruff: noqa: FBT003, PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Keep established public and external protocol names and signatures.
"""Exercise ``orionis.test.executors.runner``."""

import asyncio
import io
import warnings
from rich.console import Console
from orionis.test import TestCase
from orionis.test.cases.case import TestCase as CoreTestCase
from orionis.test.enums.status import TestStatus
from orionis.test.executors.results import TestResultProcessor
from orionis.test.executors.runner import TestRunner

# Message raised by the suite double used to check cleanup handling.
_SUITE_FAILURE: str = "suite exploded"


def _probe_test(_self: object) -> None:
    """
    Provide a no-op test method for report metadata.

    Parameters
    ----------
    _self : object
        Unused instance receiving the probe test call.

    Returns
    -------
    None
        Complete without assertions or side effects.
    """


def _make_case() -> CoreTestCase:
    """
    Create a test case instance used as the subject of a report.

    Returns
    -------
    CoreTestCase
        Test case instance selecting the generated probe method.
    """
    probe = type("_ProbeCase", (CoreTestCase,), {"testProbe": _probe_test})
    return probe("testProbe")


def _bind_console(runner: TestRunner, width: int = 120) -> io.StringIO:
    """
    Redirect the runner console to an in-memory buffer.

    Parameters
    ----------
    runner : TestRunner
        Runner whose Rich console is redirected.
    width : int, optional
        Width of the captured Rich console.

    Returns
    -------
    io.StringIO
        Buffer receiving the runner's rendered output.
    """
    buffer = io.StringIO()
    runner._TestRunner__console = Console(file=buffer, width=width)
    return buffer


class _StubSuite:
    """Provide a suite double feeding predefined outcomes into a result object."""

    __slots__ = ("case", "statuses")

    def __init__(self, statuses: tuple[TestStatus, ...] = ()) -> None:
        """Prepare a suite that reports the supplied outcomes.

        Parameters
        ----------
        statuses : tuple[TestStatus, ...], optional
            Outcomes emitted when the suite is called.

        Returns
        -------
        None
            Initialize ``case`` and ``statuses`` on the instance.
        """
        self.case = _make_case()
        self.statuses = statuses

    def __call__(self, result: TestResultProcessor) -> None:
        """
        Report every predefined outcome to the given result object.

        Parameters
        ----------
        result : TestResultProcessor
            Processor receiving the predefined suite outcomes.

        Returns
        -------
        None
            Report each outcome between its start and stop notifications.
        """
        for status in self.statuses:
            result.startTest(self.case)
            self._report(result, status)
            result.stopTest(self.case)

    def _report(self, result: TestResultProcessor, status: TestStatus) -> None:
        """
        Publish a single outcome matching the requested status.

        Parameters
        ----------
        result : TestResultProcessor
            Processor receiving the selected probe outcome.
        status : TestStatus
            Outcome status to publish for the probe case.

        Returns
        -------
        None
            Record the requested success, skip, failure, or error.
        """
        if status is TestStatus.PASSED:
            result.addSuccess(self.case)
        elif status is TestStatus.SKIPPED:
            result.addSkip(self.case, "not applicable")
        else:
            try:
                raise RuntimeError(_SUITE_FAILURE)
            except RuntimeError as exc:
                info = (type(exc), exc, exc.__traceback__)
                if status is TestStatus.FAILED:
                    result.addFailure(self.case, info)
                else:
                    result.addError(self.case, info)


class _ExplodingSuite:
    """Provide a suite double raising while it is executed by the runner."""

    __slots__ = ()

    def __call__(self, _result: TestResultProcessor) -> None:
        """Raise unconditionally to exercise the cleanup path.

        Parameters
        ----------
        _result : TestResultProcessor
            Unused processor supplied by the runner.

        Returns
        -------
        None
            Raise ``RuntimeError`` instead of returning a value.

        Raises
        ------
        RuntimeError
            Always raised to exercise runner cleanup.
        """
        raise RuntimeError(_SUITE_FAILURE)


class _RunnerTestCase(TestCase):
    """Provide a base scenario running suite doubles through the runner."""

    def _run(self, runner: TestRunner, suite: object) -> TestResultProcessor:
        """
        Execute a suite double and return the produced result object.

        Parameters
        ----------
        runner : TestRunner
            Runner used to execute the suite double.
        suite : object
            Callable suite double reporting its predefined outcomes.

        Returns
        -------
        TestResultProcessor
            Result processor produced by the runner.
        """
        return runner.run(suite)  # type: ignore[arg-type]


class TestTestRunnerDefinition(_RunnerTestCase):
    """Test test runner definition."""

    def testDerivesFromTextTestRunner(self) -> None:
        """Derive from the textual runner of the standard library.

        Validates that the standard execution protocol is preserved.

        Returns
        -------
        None
            No return value.
        """
        ancestors = [base.__name__ for base in TestRunner.__mro__]
        self.assertIn("TextTestRunner", ancestors)

    def testUsesTheProcessorAsResultClass(self) -> None:
        """Collect results through the Orionis result processor.

        Validates that live reporting is enabled for every run.

        Returns
        -------
        None
            Check the identity of ``TestRunner.resultclass``.
        """
        self.assertIs(TestRunner.resultclass, TestResultProcessor)

    def testDefaultConfigurationIsSilent(self) -> None:
        """Default to silent output without early exit.

        Validates that detail printing is delegated to the result
        processor instead of the runner.

        Returns
        -------
        None
            No return value.
        """
        runner = TestRunner()
        self.assertEqual(runner.verbosity, 0)
        self.assertFalse(runner.failfast)
        self.assertFalse(runner.buffer)

    def testStartPanelIsEnabledByDefault(self) -> None:
        """Enable the start panel unless it is explicitly disabled.

        Validates the default presentation behaviour of the runner.

        Returns
        -------
        None
            No return value.
        """
        self.assertIs(TestRunner()._TestRunner__with_panel, True)

    def testExplicitConfigurationIsStored(self) -> None:
        """Store every option supplied at construction time.

        Validates that the engine can fully configure the underlying
        runner.

        Returns
        -------
        None
            No return value.
        """
        runner = TestRunner(
            verbosity=2,
            failfast=True,
            buffer=True,
            warnings="ignore",
            with_panel=False,
        )
        self.assertEqual(runner.verbosity, 2)
        self.assertTrue(runner.failfast)
        self.assertTrue(runner.buffer)
        self.assertEqual(runner.warnings, "ignore")
        self.assertIs(runner._TestRunner__with_panel, False)


class TestTestRunnerExecution(_RunnerTestCase):
    """Test test runner execution."""

    def testRunReturnsTheResultProcessor(self) -> None:
        """Return the processor holding every recorded outcome.

        Validates the contract consumed by the testing engine.

        Returns
        -------
        None
            No return value.
        """
        runner = TestRunner(with_panel=False)
        result = self._run(runner, _StubSuite((TestStatus.PASSED,)))
        self.assertIsInstance(result, TestResultProcessor)
        self.assertEqual(len(result.getTestResults()), 1)

    def testRunHandsItsVerbosityToTheResultProcessor(self) -> None:
        """Publish the runner verbosity on the processor it builds.

        Validates that the reporting detail is scoped to a single run
        instead of being shared by every processor of the process.

        Returns
        -------
        None
            No return value.
        """
        quiet = TestRunner(with_panel=False)
        verbose = TestRunner(verbosity=2, with_panel=False)
        self.assertEqual(
            quiet._makeResult()._TestResultProcessor__print_verbosity,
            0,
        )
        self.assertEqual(
            verbose._makeResult()._TestResultProcessor__print_verbosity,
            2,
        )

    def testRunPropagatesRunnerConfigurationToTheResult(self) -> None:
        """Publish the runner configuration on the result object.

        Validates that fail fast and output buffering reach the
        collector.

        Returns
        -------
        None
            No return value.
        """
        runner = TestRunner(failfast=True, buffer=True, with_panel=False)
        result = self._run(runner, _StubSuite())
        self.assertTrue(result.failfast)
        self.assertTrue(result.buffer)

    def testRunAcceptsAWarningFilter(self) -> None:
        """Execute the suite under the configured warning filter.

        Validates that the optional warning policy does not disturb the
        execution flow.

        Returns
        -------
        None
            No return value.
        """
        runner = TestRunner(warnings="ignore", with_panel=False)
        result = self._run(runner, _StubSuite((TestStatus.PASSED,)))
        self.assertEqual(len(result.getTestResults()), 1)

    def testRunWithoutPanelsRendersNothing(self) -> None:
        """Render no decorative output when panels are disabled.

        Validates that embedded runs keep the console untouched.

        Returns
        -------
        None
            No return value.
        """
        runner = TestRunner(with_panel=False)
        buffer = _bind_console(runner)
        self._run(runner, _StubSuite((TestStatus.PASSED,)))
        self.assertEqual(buffer.getvalue(), "")

    def testRunPropagatesSuiteFailures(self) -> None:
        """Propagate an exception raised while the suite executes.

        Validates that infrastructure errors are never swallowed by the
        runner.

        Returns
        -------
        None
            Fail unless the operation raises ``RuntimeError``.
        """
        runner = TestRunner(with_panel=False)
        with self.assertRaises(RuntimeError):
            self._run(runner, _ExplodingSuite())


class TestTestRunnerPanels(_RunnerTestCase):
    """Test test runner panels."""

    async def testStartPanelDescribesTheSession(self) -> None:
        """
        Show the process and the active event loop in the session banner.

        Returns
        -------
        None
            No return value.
        """
        runner = TestRunner()
        buffer = _bind_console(runner)
        with warnings.catch_warnings():
            warnings.simplefilter("error", DeprecationWarning)
            self._run(runner, _StubSuite())
        output = buffer.getvalue()
        self.assertIn("Orionis TestSuite", output)
        self.assertIn("PID:", output)
        self.assertIn(type(asyncio.get_running_loop()).__name__, output)

    async def testStartPanelWithoutRunningLoop(self) -> None:
        """
        Render the session banner in a worker thread without an event loop.

        Returns
        -------
        None
            Verify that the panel reports the absence of a running loop.
        """
        runner = TestRunner()
        buffer = _bind_console(runner)
        await asyncio.to_thread(self._run, runner, _StubSuite())
        self.assertIn("No running loop", buffer.getvalue())

    def testSummaryPanelCountsEveryStatus(self) -> None:
        """Summarise the outcome of the whole suite once it finishes.

        Validates that each status is counted separately in the final
        table.

        Returns
        -------
        None
            No return value.
        """
        runner = TestRunner()
        buffer = _bind_console(runner)
        self._run(
            runner,
            _StubSuite(
                (
                    TestStatus.PASSED,
                    TestStatus.FAILED,
                    TestStatus.ERRORED,
                    TestStatus.SKIPPED,
                ),
            ),
        )
        output = buffer.getvalue()
        self.assertIn("Total", output)
        self.assertIn("Passed", output)
        self.assertIn("Skipped", output)
        self.assertIn("Total execution time", output)

    def testSummaryPanelHandlesAnEmptySuite(self) -> None:
        """Summarise a run that executed no test at all.

        Validates that the final table degrades gracefully instead of
        raising.

        Returns
        -------
        None
            No return value.
        """
        runner = TestRunner()
        buffer = _bind_console(runner)
        self._run(runner, _StubSuite())
        self.assertIn("Total execution time", buffer.getvalue())
