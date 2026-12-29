# ruff: noqa: PT009, PT027
# Preserve native unittest assertions and exception checks.
"""
Check benchmark orchestration and command-line behavior.

Replace load generation and server processes while exercising the runner.
"""

import json
import os
import unittest
from argparse import Namespace
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Self
from unittest.mock import Mock, patch

from benchmarks.http_compare import run as compare_run
from benchmarks.http_compare.client import parse_measurement
from benchmarks.http_compare.report import (
    METRICS,
    aggregate_samples,
    render_throughput_svg,
)

from tests.benchmarks.http_compare.fixtures import (
    chart_report,
    locked_server_versions,
    measurement,
    successful_runs,
)


def _complete_benchmark_case(
    _framework: compare_run.Framework,
    _workers: int,
    _args: Namespace,
    _oha: Path,
    _output: Path,
    _commands: list[dict[str, Any]],
    row: dict[str, Any],
) -> None:
    """
    Populate a benchmark row with successful fixture measurements.

    Parameters
    ----------
    _framework : compare_run.Framework
        Selected framework, unused by this test double.
    _workers : int
        Worker count, unused by this test double.
    _args : Namespace
        CLI settings, unused by this test double.
    _oha : Path
        Load-generator path, unused by this test double.
    _output : Path
        Output directory, unused by this test double.
    _commands : list[dict[str, Any]]
        Command log, unused by this test double.
    row : dict[str, Any]
        Result row to populate.

    Returns
    -------
    None
        Update the result row with aggregated successful measurements.
    """
    row.update(aggregate_samples(successful_runs()))


class TestBenchmarkRunner(unittest.TestCase):
    """
    Check CLI options, version pins, measurement order and result persistence.

    Exercise successful comparisons, partial results and setup failures.
    """

    def testHelpOmitsInternalOptions(self: Self) -> None:
        """
        Verify hidden CLI options remain accepted with their defaults.

        Returns
        -------
        None
            Check help output and parsing of the internal warmup option.
        """
        parser = compare_run.build_parser()
        self.assertNotIn("warmup", parser.format_help().lower())
        self.assertEqual(parser.parse_args([]).warmup, 2)
        self.assertEqual(parser.parse_args(["--warmup", "0.5"]).warmup, 0.5)

    def testFailedPreparationNeverStartsLoad(self: Self) -> None:
        """
        Verify that failed preparation prevents load and cleans up the server.

        Returns
        -------
        None
            Check that preparation failure blocks load and stops the server.
        """
        error_msg = "server not ready"
        process = Mock()
        args = Namespace(warmup=2, duration=10, connections=100, repetitions=3)
        row = {"status": "pending"}
        with TemporaryDirectory() as temporary:
            output = Path(temporary)
            (output / "logs").mkdir()
            with (
                patch.object(compare_run.subprocess, "Popen", return_value=process),
                patch.object(
                    compare_run,
                    "wait_until_ready",
                    side_effect=TimeoutError(error_msg),
                ),
                patch.object(compare_run, "run_load") as load,
                patch.object(compare_run, "stop_server") as stop,
                self.assertRaisesRegex(TimeoutError, "server not ready"),
            ):
                compare_run.benchmark_case(
                    compare_run.FRAMEWORKS["orionis-rsgi"],
                    2,
                    args,
                    output / "oha",
                    output,
                    [],
                    row,
                )

        load.assert_not_called()
        stop.assert_called_once_with(process, {})
        self.assertNotIn("warmup", row)
        self.assertNotIn("samples", row)

    def testOtherFrameworksStartMeasurementsWithoutWarmup(self: Self) -> None:
        """
        Verify other frameworks run only the requested measurement load.

        Returns
        -------
        None
            Check measured runs, environment isolation, and cleanup without warmup.
        """
        args = Namespace(warmup=2, duration=10, connections=100, repetitions=3)
        sample = successful_runs()[0]
        for name in ("fastapi", "litestar", "starlette"):
            with self.subTest(framework=name), TemporaryDirectory() as temporary:
                process = Mock()
                row = {"status": "pending"}
                output = Path(temporary)
                (output / "logs").mkdir()
                (output / "raw").mkdir()
                with (
                    patch.dict(
                        os.environ,
                        {
                            "GRANIAN_PORT": "9000",
                            "UVICORN_PORT": "9001",
                        },
                    ),
                    patch.object(
                        compare_run.subprocess,
                        "Popen",
                        return_value=process,
                    ) as start,
                    patch.object(compare_run, "wait_until_ready") as prepare,
                    patch.object(compare_run, "_listening_port", return_value=8000),
                    patch.object(compare_run, "check_workers") as check,
                    patch.object(compare_run, "stop_server") as stop,
                    patch.object(
                        compare_run,
                        "run_load",
                        return_value=sample,
                    ) as load,
                ):
                    compare_run.benchmark_case(
                        compare_run.FRAMEWORKS[name],
                        1,
                        args,
                        output / "oha",
                        output,
                        [],
                        row,
                    )

                self.assertEqual(
                    [entry.args[2] for entry in load.call_args_list],
                    [10, 10, 10],
                )
                self.assertEqual(
                    prepare.call_args.kwargs["framework"],
                    compare_run.FRAMEWORKS[name],
                )
                self.assertFalse(
                    any(
                        key.startswith(("GRANIAN_", "UVICORN_"))
                        for key in start.call_args.kwargs["env"]
                    ),
                )
                self.assertNotIn("warmup", row)
                self.assertEqual(row["status"], "ok")
                self.assertEqual(row["samples"], [sample] * args.repetitions)
                self.assertEqual(check.call_count, args.repetitions)
                stop.assert_called_once_with(process, {})

    def testWarmupIsRetainedButExcludedFromMeasuredResults(self: Self) -> None:
        """
        Verify that retained warmup samples never affect measured results.

        Returns
        -------
        None
            Confirm warmup precedes measured runs without affecting their metrics.
        """
        self.assertEqual(compare_run.build_parser().parse_args([]).warmup, 2)
        # Make warmup much faster than measured runs to expose contamination.
        raw = measurement()
        raw["statusCodeDistribution"] = {"200": 1000000}
        raw["errorDistribution"] = {}
        raw["summary"]["total"] = 2
        warmup = parse_measurement(raw)
        measured = successful_runs()
        args = Namespace(warmup=2, duration=10, connections=100, repetitions=3)
        for name in ("orionis-rsgi", "orionis-asgi"):
            with self.subTest(framework=name), TemporaryDirectory() as temporary:
                process = Mock()
                process.poll.return_value = None
                row = {"status": "pending"}
                order = Mock()
                output = Path(temporary)
                (output / "logs").mkdir()
                (output / "raw").mkdir()
                with (
                    patch.object(
                        compare_run.subprocess,
                        "Popen",
                        return_value=process,
                    ),
                    patch.object(compare_run, "wait_until_ready") as prepare,
                    patch.object(compare_run, "_listening_port", return_value=8000),
                    patch.object(compare_run, "check_workers") as check,
                    patch.object(compare_run, "stop_server") as stop,
                    patch.object(
                        compare_run,
                        "run_load",
                        side_effect=[warmup, *measured],
                    ) as load,
                ):
                    order.attach_mock(prepare, "prepare")
                    order.attach_mock(load, "load")
                    compare_run.benchmark_case(
                        compare_run.FRAMEWORKS[name],
                        1,
                        args,
                        output / "oha",
                        output,
                        [],
                        row,
                    )

                self.assertEqual(
                    prepare.call_args.kwargs["framework"],
                    compare_run.FRAMEWORKS[name],
                )
                self.assertEqual(row["status"], "ok")
                self.assertEqual(row["warmup"]["requests"], 1000000)
                self.assertEqual(row["requests"], 1110)
                self.assertEqual(row["requests_per_second"], 100)
                self.assertEqual(row["samples"], measured)
                self.assertEqual(
                    [entry.args[2] for entry in load.call_args_list],
                    [2, 10, 10, 10],
                )
                self.assertEqual(
                    [entry[0] for entry in order.mock_calls],
                    ["prepare", "load", "load", "load", "load"],
                )
                self.assertEqual(check.call_count, 4)
                stop.assert_called_once_with(process, {})

    def testMainPreservesPartialSamplesAndContinues(self: Self) -> None:
        """
        Verify that partial failures retain samples and allow later cases.

        Returns
        -------
        None
            Check partial diagnostics, continued execution, and failure labeling.
        """
        # Keep actual CLI orchestration and artifact persistence under test.
        samples = successful_runs()
        environment = {
            "os": "CI test host",
            "python": "3.14.8",
            "versions": locked_server_versions(),
        }

        def benchmark(
            framework: compare_run.Framework,
            _workers: int,
            _args: Namespace,
            _oha: Path,
            _output: Path,
            _commands: list[dict[str, Any]],
            row: dict[str, Any],
        ) -> None:
            """
            Simulate a late FastAPI failure or aggregate healthy measurements.

            Parameters
            ----------
            framework : compare_run.Framework
                Framework selecting a failed or successful fixture result.
            _workers : int
                Worker count, unused by this test double.
            _args : Namespace
                Parsed settings, unused by this test double.
            _oha : Path
                Load-generator path, unused by this test double.
            _output : Path
                Output directory, unused by this test double.
            _commands : list[dict[str, Any]]
                Command log, unused by this test double.
            row : dict[str, Any]
                Result row populated with complete or partial measurements.

            Returns
            -------
            None
                Store complete aggregate metrics or a partial failed sample.

            Raises
            ------
            RuntimeError
                When FastAPI is selected, after recording the first sample.
            """
            # Leave partial metrics behind to exercise late-failure cleanup.
            if framework.name == "fastapi":
                row["samples"] = [samples[0]]
                row["requests_per_second"] = 1234
                error_msg = "worker exited during the second execution"
                raise RuntimeError(error_msg)
            row.update(aggregate_samples(samples))

        with TemporaryDirectory() as temporary:
            output = Path(temporary) / "results"
            with (
                patch.object(
                    compare_run,
                    "collect_environment",
                    return_value=environment,
                ),
                patch.object(
                    compare_run,
                    "resolve_oha",
                    return_value=Path(temporary) / "oha",
                ),
                patch.object(compare_run.random.Random, "shuffle"),
                patch.object(
                    compare_run,
                    "benchmark_case",
                    side_effect=benchmark,
                    autospec=True,
                ) as run,
                patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": ""}),
                redirect_stdout(StringIO()),
                redirect_stderr(StringIO()),
            ):
                exit_code = compare_run.main(
                    [
                        "--workers",
                        "1",
                        "--frameworks",
                        "fastapi",
                        "starlette",
                        "--output-dir",
                        str(output),
                    ],
                )
            saved = json.loads((output / "summary.json").read_text(encoding="utf-8"))
            diagnostics = json.loads(
                (output / "diagnostics.json").read_text(encoding="utf-8"),
            )
            markdown = (output / "summary.md").read_text(encoding="utf-8")
            charts = list(output.glob("throughput-*.svg"))

        self.assertEqual(exit_code, 1)
        self.assertEqual(charts, [])
        self.assertEqual(run.call_count, 2)
        self.assertEqual(diagnostics["settings"]["warmup_frameworks"], [])
        failed, successful = saved["results"]
        self.assertEqual(failed["framework"], "fastapi")
        self.assertEqual(failed["status"], "failed")
        self.assertEqual(diagnostics["results"][0]["samples"], [samples[0]])
        self.assertIn("worker exited", diagnostics["results"][0]["reason"])
        self.assertNotIn("samples", failed)
        self.assertNotIn("reason", failed)
        for metric in METRICS:
            self.assertNotIn(metric, failed)
        self.assertEqual(successful["framework"], "starlette")
        self.assertEqual(successful["status"], "ok")
        self.assertEqual(successful["requests_per_second"], 100)
        self.assertIn("| fastapi | asgi | 1 | failed | - | - | - | - | - |", markdown)
        self.assertIn("| starlette | asgi | 1 | ok | 100.00 |", markdown)

    def testMainKeepsFailureReportsForAllExitPaths(self: Self) -> None:
        """
        Verify failed exit paths retain diagnostic reports.

        Returns
        -------
        None
            Check setup failures, interruptions, unsupported cases, and chart gates.
        """
        error_msg = ""
        empty_error = RuntimeError(error_msg)
        error_msg = "Warmup failed during preparation"
        for scenario, setup_error, benchmark_error in (
            ("setup", RuntimeError(error_msg), None),
            ("setup-empty", empty_error, None),
            ("case", None, RuntimeError(error_msg)),
            ("interrupt", None, KeyboardInterrupt),
            ("unsupported", None, None),
        ):
            with self.subTest(scenario=scenario), TemporaryDirectory() as temporary:
                output = Path(temporary) / "results"
                with (
                    patch.object(compare_run.sys, "platform", "win32"),
                    patch.object(
                        compare_run,
                        "collect_environment",
                        return_value=chart_report()["environment"],
                    ),
                    patch.object(
                        compare_run,
                        "resolve_oha",
                        return_value=Path(temporary) / "oha",
                        side_effect=setup_error,
                    ),
                    patch.object(
                        compare_run,
                        "benchmark_case",
                        side_effect=benchmark_error,
                    ) as benchmark,
                    patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": ""}),
                    redirect_stdout(StringIO()) as stdout,
                    redirect_stderr(StringIO()) as stderr,
                ):
                    exit_code = compare_run.main(
                        [
                            "--workers",
                            "2" if scenario == "unsupported" else "1",
                            "--frameworks",
                            "orionis-asgi" if scenario == "unsupported" else "fastapi",
                            "--output-dir",
                            str(output),
                        ],
                    )
                report = json.loads(
                    (output / "summary.json").read_text(encoding="utf-8"),
                )
                diagnostics = json.loads(
                    (output / "diagnostics.json").read_text(encoding="utf-8"),
                )
                self.assertEqual(exit_code, 1)
                self.assertEqual(list(output.glob("throughput-*.svg")), [])
                self.assertTrue((output / "commands.json").is_file())
                public_output = stdout.getvalue()
                self.assertNotIn("warmup", public_output.lower())
                self.assertNotIn("preparation", public_output.lower())
                if scenario.startswith("setup") or scenario == "case":
                    self.assertIn("diagnostics.json", stderr.getvalue())
                if scenario in ("setup", "case"):
                    self.assertIn(error_msg, stderr.getvalue())
                if scenario.startswith("setup"):
                    benchmark.assert_not_called()
                    self.assertEqual(diagnostics["error"], str(setup_error))
                    self.assertIn("diagnostics.json", report["error"])
                    self.assertEqual(report["results"], [])
                else:
                    row = report["results"][0]
                    expected = "unsupported" if scenario == "unsupported" else "failed"
                    self.assertEqual(row["status"], expected)
                    for metric in METRICS:
                        self.assertNotIn(metric, row)
                    if scenario == "unsupported":
                        benchmark.assert_not_called()
                    else:
                        self.assertEqual(
                            diagnostics["results"][0]["reason"],
                            error_msg if scenario == "case" else "Interrupted by user",
                        )

    def testWindowsPreservesSingleWorkerComparisons(self: Self) -> None:
        """
        Verify Windows rejects unsupported multi-worker comparisons.

        Returns
        -------
        None
            Confirm unsupported cases skip execution and publish no metrics.
        """
        with TemporaryDirectory() as temporary:
            output = Path(temporary) / "results"
            with (
                patch.object(compare_run.sys, "platform", "win32"),
                patch.object(
                    compare_run,
                    "collect_environment",
                    return_value=chart_report()["environment"],
                ),
                patch.object(
                    compare_run,
                    "resolve_oha",
                    return_value=Path(temporary) / "oha",
                ),
                patch.object(
                    compare_run,
                    "benchmark_case",
                ) as benchmark,
                patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": ""}),
                redirect_stdout(StringIO()),
            ):
                exit_code = compare_run.main(
                    [
                        "--workers",
                        "2",
                        "3",
                        "4",
                        "--frameworks",
                        *compare_run.FRAMEWORKS,
                        "--output-dir",
                        str(output),
                    ],
                )
            report = json.loads((output / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(exit_code, 1)
        benchmark.assert_not_called()
        self.assertEqual(len(report["results"]), 15)
        self.assertTrue(
            all(row["status"] == "unsupported" for row in report["results"]),
        )

    def testLockedServerVersionsPassValidation(self: Self) -> None:
        """
        Accept the server versions installed by CI's locked dependency sync.

        Returns
        -------
        None
            Verify that every locked server version passes validation.
        """
        compare_run.check_server_versions(
            list(compare_run.FRAMEWORKS),
            locked_server_versions(),
        )

    def testServerVersionValidationFollowsDependencyUpdates(self: Self) -> None:
        """
        Use updated dependency pins and reject the previously installed server.

        Returns
        -------
        None
            Verify updated pins take effect without requiring unused servers.
        """
        for framework, server in (("orionis-asgi", "granian"), ("fastapi", "uvicorn")):
            with self.subTest(server=server), TemporaryDirectory() as temporary:
                directory = Path(temporary)
                (directory / "pyproject.toml").write_text(
                    f'[dependency-groups]\nbenchmark = ["{server}==9.8.7"]\n',
                    encoding="utf-8",
                )
                with patch.object(compare_run, "REPO", directory):
                    compare_run.check_server_versions([framework], {server: "9.8.7"})
                    with self.assertRaisesRegex(
                        RuntimeError,
                        rf"{server.capitalize()} 9\.8\.7 required; found 9\.8\.6",
                    ):
                        compare_run.check_server_versions(
                            [framework],
                            {server: "9.8.6"},
                        )

    def testSelectedServerRequiresAnExactDependencyPin(self: Self) -> None:
        """
        Reject missing or ranged server pins with a configuration diagnostic.

        Returns
        -------
        None
            Verify missing exact pins produce an actionable configuration error.
        """
        for requirement in ("", "granian>=2.8.8"):
            with (
                self.subTest(requirement=requirement),
                TemporaryDirectory() as temporary,
            ):
                directory = Path(temporary)
                (directory / "pyproject.toml").write_text(
                    f'[dependency-groups]\nbenchmark = ["{requirement}"]\n',
                    encoding="utf-8",
                )
                versions = locked_server_versions()
                with (
                    patch.object(compare_run, "REPO", directory),
                    self.assertRaisesRegex(RuntimeError, "Pin granian with =="),
                ):
                    compare_run.check_server_versions(
                        ["orionis-rsgi"],
                        versions,
                    )

    def testMainValidatesOnlySelectedServerVersions(self: Self) -> None:
        """
        Verify version checks require only the selected server.

        Returns
        -------
        None
            Check setup failures and independence from unused server dependencies.
        """
        for name, selected, unused in (
            ("orionis-asgi", "granian", "uvicorn"),
            ("fastapi", "uvicorn", "granian"),
        ):
            for missing in (selected, unused):
                with (
                    self.subTest(framework=name, missing=missing),
                    TemporaryDirectory() as temporary,
                ):
                    output = Path(temporary) / "results"
                    environment = chart_report()["environment"]
                    environment["versions"][missing] = "not installed"
                    with (
                        patch.object(
                            compare_run,
                            "collect_environment",
                            return_value=environment,
                        ),
                        patch.object(
                            compare_run,
                            "resolve_oha",
                            return_value=Path(temporary) / "oha",
                        ),
                        patch.object(
                            compare_run,
                            "benchmark_case",
                            side_effect=_complete_benchmark_case,
                        ) as benchmark,
                        patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": ""}),
                        redirect_stdout(StringIO()),
                        redirect_stderr(StringIO()) as stderr,
                    ):
                        exit_code = compare_run.main(
                            [
                                "--workers",
                                "1",
                                "--frameworks",
                                name,
                                "--output-dir",
                                str(output),
                            ],
                        )
                    diagnostics = json.loads(
                        (output / "diagnostics.json").read_text(encoding="utf-8"),
                    )
                    self.assertEqual(exit_code, int(missing == selected))
                    if missing == selected:
                        benchmark.assert_not_called()
                        self.assertIn(
                            f"{selected.capitalize()} "
                            f"{locked_server_versions()[selected]} required",
                            diagnostics["error"],
                        )
                        self.assertIn("found not installed", diagnostics["error"])
                        self.assertIn(diagnostics["error"], stderr.getvalue())
                    else:
                        benchmark.assert_called_once()

    def testSuccessfulMainWritesChartFromSavedReport(self: Self) -> None:
        """
        Verify that a successful run saves charts matching its saved report.

        Returns
        -------
        None
            Check saved settings and charts against the published result data.
        """
        with TemporaryDirectory() as temporary:
            output = Path(temporary) / "results"
            with (
                patch.object(compare_run.sys, "platform", "linux"),
                patch.object(
                    compare_run,
                    "collect_environment",
                    return_value=chart_report()["environment"],
                ),
                patch.object(
                    compare_run,
                    "resolve_oha",
                    return_value=Path(temporary) / "oha",
                ),
                patch.object(
                    compare_run,
                    "benchmark_case",
                    side_effect=_complete_benchmark_case,
                ),
                patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": ""}),
                redirect_stdout(StringIO()),
            ):
                exit_code = compare_run.main(
                    [
                        "--workers",
                        "1",
                        "2",
                        "3",
                        "4",
                        "--frameworks",
                        "orionis-rsgi",
                        "orionis-asgi",
                        "fastapi",
                        "litestar",
                        "starlette",
                        "--output-dir",
                        str(output),
                    ],
                )
            saved = json.loads((output / "summary.json").read_text(encoding="utf-8"))
            diagnostics = json.loads(
                (output / "diagnostics.json").read_text(encoding="utf-8"),
            )
            charts = {
                path.name: path.read_text(encoding="utf-8")
                for path in output.glob("throughput-*.svg")
            }

        self.assertEqual(exit_code, 0)
        self.assertEqual(saved["schema_version"], 2)
        self.assertEqual(set(saved["settings"]), {"frameworks", "workers"})
        self.assertEqual(diagnostics["settings"]["warmup_seconds"], 2)
        self.assertEqual(
            diagnostics["settings"]["readiness"],
            "native-server-workers-and-tcp",
        )
        self.assertTrue(diagnostics["settings"]["uvicorn_multi_worker_tcp_nodelay"])
        self.assertEqual(
            diagnostics["settings"]["servers"],
            {
                "orionis-rsgi": "granian",
                "orionis-asgi": "granian",
                "fastapi": "uvicorn",
                "litestar": "uvicorn",
                "starlette": "uvicorn",
            },
        )
        self.assertEqual(
            diagnostics["settings"]["warmup_frameworks"],
            ["orionis-rsgi", "orionis-asgi"],
        )
        self.assertEqual(
            set(charts),
            {f"throughput-{workers}-workers.svg" for workers in range(1, 5)},
        )
        for workers in range(1, 5):
            self.assertEqual(
                charts[f"throughput-{workers}-workers.svg"],
                render_throughput_svg(saved, workers),
            )
        self.assertIn(
            "Throughput with 1 worker</title>",
            charts["throughput-1-workers.svg"],
        )
        self.assertIn(
            "Throughput with 3 workers</title>",
            charts["throughput-3-workers.svg"],
        )
