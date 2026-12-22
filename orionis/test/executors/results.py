"""Collect test outcomes and render configured console feedback."""

import inspect
import linecache
import time
import traceback
import unittest
from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from orionis.test.entities.result import TestResult
from orionis.test.enums.status import TestStatus

# Status-to-color mapping for Rich console output.
_STATUS_STYLE: dict[TestStatus, str] = {
    TestStatus.PASSED: "green",
    TestStatus.SKIPPED: "yellow",
    TestStatus.FAILED: "magenta",
    TestStatus.ERRORED: "red",
}
"""Status-to-color mapping for Rich console output."""

# Statuses that require detailed error rendering in verbosity=2 panels.
_FAILURE_STATUSES: frozenset[TestStatus] = frozenset(
    {
        TestStatus.ERRORED,
        TestStatus.FAILED,
    },
)
"""Statuses that require detailed error rendering in verbosity=2 panels."""

# Reusable Rich style strings for verbosity=2 panel content.
_V2_BOLD_WHITE: str = "bold bright_white"
"""Reusable Rich style strings for verbosity=2 panel content."""
_V2_DIM: str = "dim white"
"""V2 dim identifier: ``dim white``."""

_DETAILED_VERBOSITY = 2
"""Verbosity level rendering a complete result panel."""
_SOURCE_LINE_WIDTH = 73
"""Maximum displayed source width, including an ellipsis when truncated."""


class TestResultProcessor(unittest.TestResult):
    """Collect test outcomes and render configured console feedback."""

    def __init__(
        self,
        stream: object = None,
        descriptions: object = None,
        verbosity: int | None = None,
        **kwargs: object,
    ) -> None:
        """
        Initialize the TestResultProcessor instance.

        Parameters
        ----------
        stream : object, optional
            Output stream forwarded to the superclass, by default None.
        descriptions : object, optional
            Description flag forwarded to the superclass, by default None.
        verbosity : int | None, optional
            Detail level used to print every recorded outcome: 1 prints one
            compact line per test and 2 prints a detailed panel. Any other
            value, including None, prints nothing. Supplied by the runner
            through ``unittest.TextTestRunner._makeResult``, by default None.
        **kwargs : object
            Additional keyword arguments forwarded to the superclass.

        Returns
        -------
        None
            No return value.
        """
        super().__init__(stream, descriptions, verbosity, **kwargs)

        # Instance-scoped verbosity: concurrent runs never share this value.
        self.__print_verbosity: int | None = verbosity
        """
        Detail level used to print every recorded outcome: 1 prints one compact line
        per test and 2 prints a detailed panel. Any other value, including None,
        prints nothing. Supplied by the runner through
        ``unittest.TextTestRunner._makeResult``, by default None.
        """
        self.__test_results: list[TestResult] = []
        """Structured outcomes collected during the current test run."""
        self.__console = Console()
        """Console produced by ``Console``."""
        self.__max_width = self.__console.width * 0.8
        """Maximum width used when rendering test-result panels."""
        self.__start_time: float | None = None
        """Start time of the active test, or None between test methods."""

    def startTest(self, test: unittest.case.TestCase) -> None:
        """
        Start timing for a test case execution.

        Parameters
        ----------
        test : unittest.TestCase
            The test case instance being started.

        Returns
        -------
        None
            No return value.
        """
        self.__start_time = time.perf_counter()
        super().startTest(test)

    def stopTest(self, test: unittest.case.TestCase) -> None:
        """Clear the active timer after completing a test.

        Parameters
        ----------
        test : unittest.TestCase
            Test whose execution has finished.

        Returns
        -------
        None
            No return value.
        """
        self.__start_time = None
        super().stopTest(test)

    def addSuccess(self, test: unittest.case.TestCase) -> None:
        """
        Record a successful test result and print it.

        Parameters
        ----------
        test : unittest.TestCase
            The test case instance that succeeded.

        Returns
        -------
        None
            No return value.
        """
        result = self.__createTestResult(test, TestStatus.PASSED)
        self.__test_results.append(result)
        self.__printTestResult(result)
        super().addSuccess(test)

    def addFailure(
        self,
        test: unittest.case.TestCase,
        err: tuple[type[BaseException], BaseException, object],
    ) -> None:
        """
        Record a failed test result and print it.

        Parameters
        ----------
        test : unittest.TestCase
            The test case instance that failed.
        err : tuple[type[BaseException], BaseException, object]
            The exception info tuple for the failure.

        Returns
        -------
        None
            No return value.
        """
        result = self.__createTestResult(test, TestStatus.FAILED, err)
        self.__test_results.append(result)
        self.__printTestResult(result)
        super().addFailure(test, err)

    def addError(
        self,
        test: unittest.case.TestCase,
        err: tuple[type[BaseException], BaseException, object],
    ) -> None:
        """
        Record an errored test result and print it.

        Parameters
        ----------
        test : unittest.TestCase
            The test case instance that errored.
        err : tuple[type[BaseException], BaseException, object]
            The exception info tuple for the error.

        Returns
        -------
        None
            No return value.
        """
        result = self.__createTestResult(test, TestStatus.ERRORED, err)
        self.__test_results.append(result)
        self.__printTestResult(result)
        super().addError(test, err)

    def addSkip(
        self,
        test: unittest.case.TestCase,
        reason: str,
    ) -> None:
        """
        Record a skipped test result and print it.

        Parameters
        ----------
        test : unittest.TestCase
            The test case instance that was skipped.
        reason : str
            The reason for skipping the test.

        Returns
        -------
        None
            No return value.
        """
        result = self.__createTestResult(test, TestStatus.SKIPPED)
        self.__test_results.append(result)
        self.__printTestResult(result)
        super().addSkip(test, reason)

    def addSubTest(
        self,
        test: unittest.case.TestCase,
        subtest: unittest.case.TestCase,
        err: tuple[type[BaseException], BaseException, object] | None,
    ) -> None:
        """
        Record a failed subtest in both native and exported results.

        Parameters
        ----------
        test : unittest.TestCase
            Parent test providing source and method metadata.
        subtest : unittest.TestCase
            Subtest providing its parameterized identifier.
        err : tuple or None
            Exception details, or None when the subtest passed.

        Returns
        -------
        None
            Append and display a result only when the subtest fails or raises an error.
        """
        super().addSubTest(test, subtest, err)
        if err is None:
            return
        status = (
            TestStatus.FAILED
            if issubclass(err[0], test.failureException)
            else TestStatus.ERRORED
        )
        result = self.__createTestResult(test, status, err, subtest=subtest)
        self.__test_results.append(result)
        self.__printTestResult(result)

    def addExpectedFailure(
        self,
        test: unittest.case.TestCase,
        err: tuple[type[BaseException], BaseException, object],
    ) -> None:
        """
        Report an expected failure as a skipped outcome.

        Parameters
        ----------
        test : unittest.TestCase
            Test marked as an expected failure.
        err : tuple
            Exception details retained for diagnostics.

        Returns
        -------
        None
            Record and display the expected failure as a skipped test.
        """
        super().addExpectedFailure(test, err)
        result = self.__createTestResult(test, TestStatus.SKIPPED, err)
        self.__test_results.append(result)
        self.__printTestResult(result)

    def addUnexpectedSuccess(self, test: unittest.case.TestCase) -> None:
        """
        Report an unexpected success as a failed outcome.

        Parameters
        ----------
        test : unittest.TestCase
            Test that passed despite its expected-failure marker.

        Returns
        -------
        None
            Record and display the unexpected pass as a failed assertion.
        """
        super().addUnexpectedSuccess(test)
        error = AssertionError(
            "Test passed despite being marked as an expected failure.",
        )
        result = self.__createTestResult(
            test,
            TestStatus.FAILED,
            (AssertionError, error, None),
        )
        self.__test_results.append(result)
        self.__printTestResult(result)

    def __printTestResult(self, result: TestResult) -> None:
        """
        Print a test outcome at the configured verbosity.

        Parameters
        ----------
        result : orionis.test.entities.result.TestResult
            The test result instance to display.

        Returns
        -------
        None
            No return value.
        """
        # Resolve status style and format status label centered in a fixed-width cell.
        status_style: str = _STATUS_STYLE.get(result.status, "white")
        status_text: str = result.status.center(9)
        test_id: str = result.name
        exec_time_text: str = f"~ {result.execution_time:.3f}s"

        # Select the rendering detail requested by this processor.
        verbosity: int | None = self.__print_verbosity

        # Compact single-line output with dot-filler alignment.
        if verbosity == 1:
            # Calculate filler length for formatting.
            max_width: int = int(self.__max_width)
            status_len: int = len(status_text)
            test_id_len: int = len(test_id)
            exec_time_len: int = len(exec_time_text)

            # Length for separators and spaces.
            separator_len: int = 6

            # Compute dot-filler length so the line fits within max_width.
            natural_filler: int = (
                max_width - status_len - test_id_len - exec_time_len - separator_len
            )

            if natural_filler < 0:
                # Truncate test name to fit within max width, leaving room for "...".
                max_test_id_len = max(
                    0,
                    max_width - status_len - exec_time_len - separator_len - 3,
                )
                test_id = test_id[:max_test_id_len] + "..."
                filler_length = 0
            else:
                filler_length = natural_filler

            filler: str = "." * filler_length

            # Assemble the styled segments of the result line.
            formatted_text: Text = Text.assemble(
                (status_text, f"bold white on {status_style}"),
                (" • ", "dim"),
                (test_id, "white"),
                (" ", "dim"),
                (filler, "dim"),
                (" • ", "dim"),
                (exec_time_text, "cyan"),
            )

            # Output formatted test result to console.
            self.__console.print(formatted_text)

        elif verbosity == _DETAILED_VERBOSITY:
            # Build the path segment; failures append the line number.
            text_path = Text(f"📄 Path: {result.file_path}")
            other_texts: list[Text] = []
            if result.status in _FAILURE_STATUSES:
                icon = "❌" if result.status == TestStatus.FAILED else "💥"
                text_path = Text(
                    f"📄 Path: {result.file_path}:{result.line_no}",
                    style="cyan",
                )
                other_texts.append(
                    Text(
                        f"\n{icon} {result.exception}: {result.error_message}\n",
                        style="red",
                    ),
                )
                for line_no, code_line in result.source_code:
                    display_line = (
                        code_line[:70] + "..."
                        if len(code_line) > _SOURCE_LINE_WIDTH
                        else code_line
                    )
                    if line_no == result.line_no:
                        other_texts.append(
                            Text(
                                f"\n *| {line_no}: {display_line}",
                                style="white on grey23",
                            ),
                        )
                    else:
                        other_texts.append(
                            Text(
                                f"\n  | {line_no}: {display_line}",
                                style="dim white",
                            ),
                        )

            # Render a detailed panel with test metadata and optional error context.
            panel = Panel(
                Text.assemble(
                    ("🔑 ", ""),
                    ("ID: ", _V2_BOLD_WHITE),
                    (f"{result.id}", _V2_DIM),
                    (" | ", _V2_DIM),
                    ("📌 ", ""),
                    ("Name: ", _V2_BOLD_WHITE),
                    (f"{result.name}", _V2_DIM),
                    ("\n", ""),
                    ("📁 ", ""),
                    ("Class: ", _V2_BOLD_WHITE),
                    (f"{result.class_name}", _V2_DIM),
                    (" | ", _V2_DIM),
                    ("🔧 ", ""),
                    ("Method: ", _V2_BOLD_WHITE),
                    (f"{result.method}", _V2_DIM),
                    (" | ", _V2_DIM),
                    ("📦 ", ""),
                    ("Module: ", _V2_BOLD_WHITE),
                    (f"{result.module}", _V2_DIM),
                    ("\n", ""),
                    text_path,
                    *other_texts,
                ),
                title=result.status,
                title_align="left",
                subtitle=exec_time_text,
                subtitle_align="right",
                border_style=f"bright_{status_style}",
                width=int(self.__max_width * 0.85),
                padding=(0, 1),
            )
            self.__console.print(panel)

    def __extractTraceInfo(
        self,
        exc_info: tuple[type[BaseException], BaseException, object],
        file_path: str | None,
    ) -> tuple[list[str], list[tuple[int, str]], int | None]:
        """
        Extract formatted traceback and highlighted source lines for a test failure.

        Parameters
        ----------
        exc_info : tuple
            Exception info tuple as returned by sys.exc_info().
        file_path : str or None
            Absolute path of the test source file used to filter stack frames.

        Returns
        -------
        tuple
            A three-element tuple of (traceback_lines, source_code_pairs, line_no).
        """
        # Format the full exception traceback as a list of strings.
        _traceback: list[str] = traceback.format_exception(*exc_info)
        _code: list[tuple[int, str]] = []
        line_no: int | None = None

        # Use the supplied traceback even after its except block has exited.
        if file_path:
            for frame, lineno in traceback.walk_tb(exc_info[2]):
                filename = frame.f_code.co_filename
                if file_path == filename:
                    start = max(1, lineno - 2)
                    end = lineno + 1
                    line_no = lineno
                    for i in range(start, end + 1):
                        code_line = linecache.getline(filename, i).rstrip()
                        _code.append((i, code_line))

        return _traceback, _code, line_no

    def __createTestResult(
        self,
        test: unittest.case.TestCase,
        status: TestStatus,
        exc_info: tuple[type[BaseException], BaseException, object] | None = None,
        *,
        subtest: unittest.case.TestCase | None = None,
    ) -> TestResult:
        """
        Create and return a TestResult instance for the given test.

        Parameters
        ----------
        test : unittest.TestCase
            The test case instance being processed.
        status : orionis.test.enums.status.TestStatus
            The status of the test (e.g., PASSED, FAILED).
        exc_info : tuple[type[BaseException], BaseException, object] or None, optional
            Exception info tuple as returned by sys.exc_info(), by default None.
        subtest : unittest.TestCase or None, optional
            Subtest whose identity replaces the parent identity in the report.

        Returns
        -------
        orionis.test.entities.result.TestResult
            The constructed TestResult object containing test outcome details.
        """
        # Measure elapsed time and extract class metadata from the test instance.
        elapsed = (
            time.perf_counter() - self.__start_time
            if self.__start_time is not None
            else 0.0
        )
        cls = type(test)
        method_name: str | None = getattr(test, "_testMethodName", None)

        # Resolve the source file associated with the test class.
        try:
            file_path: str | None = inspect.getfile(cls)
        except TypeError, OSError:
            file_path = None

        # Delegate traceback extraction to a focused helper to contain complexity.
        _traceback = None
        _code: list[tuple[int, str]] = []
        line_no: int | None = None
        if exc_info:
            _traceback, _code, line_no = self.__extractTraceInfo(exc_info, file_path)

        # Retrieve the actual test method docstring from the class.
        test_method_fn = getattr(cls, method_name, None) if method_name else None
        doc_string: str | None = (
            inspect.getdoc(test_method_fn) if test_method_fn is not None else None
        )

        # Preserve parent source metadata and parameterized subtest identities.
        identity = test if subtest is None else subtest
        return TestResult(
            id=id(identity),
            name=identity.id(),
            status=status,
            execution_time=elapsed,
            error_message=str(exc_info[1]) if exc_info else None,
            traceback=_traceback,
            class_name=cls.__name__,
            method=method_name,
            module=cls.__module__,
            file_path=file_path,
            doc_string=doc_string,
            exception=exc_info[0].__name__ if exc_info else None,
            line_no=line_no,
            source_code=_code,
        )

    def getTestResults(self) -> list[TestResult]:
        """
        Retrieve the list of test results collected during execution.

        Returns
        -------
        list[orionis.test.entities.result.TestResult]
            A list of TestResult instances representing the outcomes of
            executed tests.
        """
        return self.__test_results
