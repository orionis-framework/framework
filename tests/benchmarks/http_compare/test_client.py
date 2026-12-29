# ruff: noqa: PT009, PT027
# Preserve native unittest assertions and exception checks.
"""
Check load generation, metric normalization and sampling failures.

Use captured output and subprocess doubles in place of an installed oha binary.
"""

import json
import math
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING, Self, TypedDict, Unpack
from unittest.mock import patch

from benchmarks.http_compare import run as compare_run
from benchmarks.http_compare.client import parse_measurement
from benchmarks.http_compare.report import METRICS, aggregate_samples

from tests.benchmarks.http_compare.fixtures import (
    measurement,
    successful_runs,
)

if TYPE_CHECKING:
    from io import TextIOWrapper


class TestMeasurements(unittest.TestCase):
    """
    Verify successful throughput, latency units, and independent samples.

    Include failed responses and runs of different durations.
    """

    def testSuccessThroughputAndLatencyUnits(self: Self) -> None:
        """
        Verify HTTP 200 throughput, error counts, and millisecond latencies.

        Returns
        -------
        None
            Check successful request counts, errors, throughput, and latency units.
        """
        # Compare the complete shape so missing or additional metrics are visible.
        self.assertEqual(
            parse_measurement(measurement()),
            {
                "requests": 100,
                "errors": 16,
                "elapsed_seconds": 2.5,
                "requests_per_second": 40,
                "mean_latency_ms": 12,
                "p50_latency_ms": 8,
                "p95_latency_ms": 30,
                "p99_latency_ms": 50,
            },
        )

    def testMeasurementRejectsAbsentSuccessesOrZeroElapsed(self: Self) -> None:
        """
        Verify that missing successes or zero elapsed time invalidate a run.

        Returns
        -------
        None
            Confirm that invalid rate denominators and success counts are rejected.
        """
        # Keep one rate component valid while invalidating the other.
        for statuses, elapsed in (
            ({}, 2.5),
            ({"201": 100}, 2.5),
            ({"200": 0}, 2.5),
            ({"200": 100}, 0),
        ):
            with self.subTest(statuses=statuses, elapsed=elapsed):
                raw = measurement()
                raw["statusCodeDistribution"] = statuses
                raw["summary"]["total"] = elapsed
                with self.assertRaises(ValueError):
                    parse_measurement(raw)

    def testMeasurementRejectsInvalidNumbers(self: Self) -> None:
        """
        Verify that measurements reject invalid counts and timings.

        Returns
        -------
        None
            Check numeric validation across counts, durations, and percentiles.
        """
        # Cover every numeric payload field, not only successful-request counts.
        fields = (
            ("statusCodeDistribution", "200"),
            ("statusCodeDistribution", "500"),
            ("errorDistribution", "timeout"),
            ("summary", "total"),
            ("summary", "average"),
            ("latencyPercentiles", "p50"),
            ("latencyPercentiles", "p95"),
            ("latencyPercentiles", "p99"),
        )
        for section, field in fields:
            for value in (-1, math.nan, math.inf, -math.inf, True, "1"):
                with self.subTest(section=section, field=field, value=value):
                    raw = measurement()
                    raw[section][field] = value
                    with self.assertRaises(ValueError):
                        parse_measurement(raw)
        # Timings may be fractional, but status and error counts must be integral.
        for section, field in fields[:3]:
            with self.subTest(section=section, field=field, value=1.5):
                raw = measurement()
                raw[section][field] = 1.5
                with self.assertRaises(ValueError):
                    parse_measurement(raw)

    def testStatisticsAreMediansOfIndividualRuns(self: Self) -> None:
        """
        Verify equally weighted per-run medians and accumulated totals.

        Returns
        -------
        None
            Confirm independent sample medians and accumulated request totals.
        """
        result = aggregate_samples(successful_runs())

        # The arithmetic mean of the rates is 103.33; pooled throughput is 158.57.
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["requests_per_second"], 100)
        self.assertEqual(result["mean_latency_ms"], 10)
        self.assertEqual(result["p50_latency_ms"], 5)
        self.assertEqual(result["p95_latency_ms"], 20)
        self.assertEqual(result["p99_latency_ms"], 30)
        self.assertEqual(result["requests"], 1110)
        self.assertEqual(result["errors"], 0)
        self.assertEqual(len(result["samples"]), 3)

    def testOneFailingRunInvalidatesComparativeMetrics(self: Self) -> None:
        """
        Verify that one failing run suppresses all comparative metrics.

        Returns
        -------
        None
            Confirm that failed samples suppress comparative metrics.
        """
        # Mix healthy and errored samples to prevent cherry-picking valid runs.
        runs = successful_runs()
        runs[1] = parse_measurement(measurement())
        result = aggregate_samples(runs)

        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["requests"], 210)
        self.assertEqual(result["errors"], 16)
        self.assertEqual(result["samples"][1]["requests_per_second"], 40)
        self.assertIn("errors", result["reason"])
        for metric in METRICS:
            self.assertNotIn(metric, result)

    def testEmptyMeasurementsCannotPublishAResult(self: Self) -> None:
        """
        Verify that aggregation rejects an empty sample sequence.

        Returns
        -------
        None
            Confirm that an empty sample sequence cannot produce a result.
        """
        # An empty run must fail rather than publish a success-shaped result.
        with self.assertRaises(ValueError):
            aggregate_samples([])


class _LoadOptions(TypedDict):
    """
    Describe the subprocess options used by the load runner.

    The stream handles capture the raw measurements and diagnostic output.
    """

    stdout: TextIOWrapper
    stderr: TextIOWrapper
    timeout: float
    check: bool
    creationflags: int


class TestLoadGenerator(unittest.TestCase):
    """
    Verify measurements and raw evidence survive subprocess failures.

    Preserve both output streams on nonzero exit and timeout.
    """

    def testLoadPreservesOutputAndMeasurementShape(self: Self) -> None:
        """
        Verify successful load retains both streams and normalized metrics.

        Returns
        -------
        None
            Check output files, command records, timeout, and parsed measurements.
        """
        raw = json.dumps(measurement())
        diagnostic = "load diagnostic\n"
        script = (
            f"import sys; sys.stdout.write({raw!r}); sys.stderr.write({diagnostic!r})"
        )
        execute = compare_run.subprocess.run

        def run(
            _command: list[str],
            **kwargs: Unpack[_LoadOptions],
        ) -> compare_run.subprocess.CompletedProcess[bytes]:
            """
            Run a Python stand-in with the original subprocess options.

            Parameters
            ----------
            _command : list[str]
                Original load command, unused by this double.
            **kwargs : Unpack[_LoadOptions]
                Stream, timeout, and execution options to forward.

            Returns
            -------
            CompletedProcess[bytes]
                Result of the stand-in process that emits fixture measurements.
            """
            return execute([compare_run.sys.executable, "-B", "-c", script], **kwargs)

        with TemporaryDirectory() as temporary:
            output = Path(temporary) / "load.json"
            commands = []
            with patch.object(compare_run.subprocess, "run", side_effect=run) as load:
                measured = compare_run.run_load(
                    Path("oha"),
                    "http://127.0.0.1:8000/",
                    1,
                    10,
                    output,
                    commands,
                )
            self.assertEqual(measured, parse_measurement(json.loads(raw)))
            self.assertEqual(output.read_text(encoding="utf-8"), raw)
            self.assertEqual(
                output.with_suffix(".stderr.log").read_text(encoding="utf-8"),
                diagnostic,
            )
            self.assertEqual(
                commands,
                [
                    {
                        "kind": "oha",
                        "argv": load.call_args.args[0],
                        "output": str(output),
                    },
                ],
            )
            self.assertEqual(load.call_args.kwargs["timeout"], 31)

    def testLoadPreservesOutputOnProcessFailure(self: Self) -> None:
        """
        Verify failed load retains diagnostics without parsing partial output.

        Returns
        -------
        None
            Check the native exit code and retained stdout and stderr.
        """
        execute = compare_run.subprocess.run

        def run(
            _command: list[str],
            **kwargs: Unpack[_LoadOptions],
        ) -> compare_run.subprocess.CompletedProcess[bytes]:
            """
            Emit partial output and fail through a real subprocess.

            Parameters
            ----------
            _command : list[str]
                Original load command, unused by this double.
            **kwargs : Unpack[_LoadOptions]
                Stream, timeout, and execution options to forward.

            Returns
            -------
            CompletedProcess[bytes]
                Result when the caller permits a nonzero exit code.

            Raises
            ------
            CalledProcessError
                If the forwarded options require a successful exit.
            """
            return execute(
                [
                    compare_run.sys.executable,
                    "-B",
                    "-c",
                    (
                        "import sys; sys.stdout.write('{'); "
                        "sys.stderr.write('load failed'); sys.exit(7)"
                    ),
                ],
                **kwargs,
            )

        with TemporaryDirectory() as temporary:
            output = Path(temporary) / "load.json"
            with (
                patch.object(compare_run.subprocess, "run", side_effect=run),
                self.assertRaises(compare_run.subprocess.CalledProcessError) as raised,
            ):
                compare_run.run_load(
                    Path("oha"),
                    "http://127.0.0.1:8000/",
                    1,
                    10,
                    output,
                    [],
                )
            self.assertEqual(raised.exception.returncode, 7)
            self.assertEqual(output.read_text(encoding="utf-8"), "{")
            self.assertEqual(
                output.with_suffix(".stderr.log").read_text(encoding="utf-8"),
                "load failed",
            )

    def testLoadPreservesOutputOnTimeout(self: Self) -> None:
        """
        Verify timed-out load retains flushed partial output.

        Returns
        -------
        None
            Check timeout propagation and retained diagnostic streams.
        """
        execute = compare_run.subprocess.run

        def run(
            _command: list[str],
            **kwargs: Unpack[_LoadOptions],
        ) -> compare_run.subprocess.CompletedProcess[bytes]:
            """
            Run a Python subprocess with a short timeout.

            Parameters
            ----------
            _command : list[str]
                Original load command, unused by this double.
            **kwargs : Unpack[_LoadOptions]
                Execution options whose timeout is reduced for this test.

            Returns
            -------
            CompletedProcess[bytes]
                Process result if execution finishes before the deadline.

            Raises
            ------
            TimeoutExpired
                When the subprocess exceeds the shortened timeout.
            """
            kwargs["timeout"] = 1
            return execute(
                [
                    compare_run.sys.executable,
                    "-I",
                    "-S",
                    "-B",
                    "-c",
                    (
                        "import sys, time; sys.stdout.write('{'); sys.stdout.flush(); "
                        "sys.stderr.write('unfinished'); sys.stderr.flush(); "
                        "time.sleep(10)"
                    ),
                ],
                **kwargs,
            )

        with TemporaryDirectory() as temporary:
            output = Path(temporary) / "load.json"
            with (
                patch.object(compare_run.subprocess, "run", side_effect=run),
                self.assertRaises(compare_run.subprocess.TimeoutExpired),
            ):
                compare_run.run_load(
                    Path("oha"),
                    "http://127.0.0.1:8000/",
                    1,
                    10,
                    output,
                    [],
                )
            self.assertEqual(output.read_text(encoding="utf-8"), "{")
            self.assertEqual(
                output.with_suffix(".stderr.log").read_text(encoding="utf-8"),
                "unfinished",
            )
