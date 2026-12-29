# ruff: noqa: PT009, PT027
# Preserve native unittest assertions and exception checks.
"""
Check benchmark reports and throughput charts.

Use synthetic measurements with fixed rates and controlled failures.
"""

import csv
import json
import math
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Self

from defusedxml import ElementTree

from benchmarks.http_compare.client import parse_measurement
from benchmarks.http_compare.report import (
    METRICS,
    aggregate_samples,
    render_throughput_svg,
    write_reports,
)

from tests.benchmarks.http_compare.fixtures import (
    chart_report,
    measurement,
    successful_runs,
)


class TestThroughputCharts(unittest.TestCase):
    """
    Verify comparable, ranked, accessible SVG charts without invented data.

    Reject invalid worker groups and check that framework names are escaped.
    """

    def testSvgUsesSortedThreeWorkerMedians(self: Self) -> None:
        """
        Verify SVG ranking, scaling, worker filtering, and numeric results.

        Returns
        -------
        None
            Check ranking, bar dimensions, labels, accessibility, and worker filters.
        """
        report = chart_report()
        report["results"].append(
            {
                **report["results"][0],
                "workers": 1,
                "requests_per_second": 999999,
            },
        )
        svg = render_throughput_svg(report, 3)
        root = ElementTree.fromstring(svg)
        namespace = {"svg": "http://www.w3.org/2000/svg"}
        groups = root.findall("svg:g", namespace)
        expected = [
            ("starlette", 29800),
            ("orionis-asgi", 21100),
            ("orionis-rsgi", 21050),
            ("litestar", 20900),
            ("fastapi", 17200),
        ]
        self.assertEqual(
            [group.attrib["data-framework"] for group in groups],
            [name for name, _ in expected],
        )
        for group, (_, rate) in zip(groups, expected, strict=True):
            bars = group.findall("svg:rect", namespace)
            self.assertEqual(len(bars), 1)
            self.assertAlmostEqual(
                float(bars[0].attrib["width"]),
                rate / 32000 * 620,
                places=2,
            )
            self.assertIn(f"{rate:,.2f}", "".join(group.itertext()))
        self.assertEqual(root.attrib["role"], "img")
        self.assertIn("Throughput with 3 workers", svg)
        self.assertIn("Successful HTTP 200 requests per second.", svg)
        self.assertIn(">32,000</text>", svg)
        for detail in ("warmup", "connections", "Python", "Granian", "2026-10-15"):
            self.assertNotIn(detail, svg)
        self.assertNotIn("999,999", svg)

    def testChartRequiresOnlyResultGroupsAndQuantities(self: Self) -> None:
        """
        Verify public results reproduce charts without runtime metadata.

        Returns
        -------
        None
            Confirm chart rendering depends only on result groups and quantities.
        """
        report = chart_report()
        report["settings"] = {"frameworks": report["settings"]["frameworks"]}
        report.pop("environment")
        svg = render_throughput_svg(report, 3)
        self.assertIn("29,800.00", svg)

    def testChartRejectsIncompleteFailedOrErroredResults(self: Self) -> None:
        """
        Verify that charts reject incomplete or failed comparison data.

        Returns
        -------
        None
            Confirm incomplete, duplicated, or failed comparisons cannot form charts.
        """
        for scenario in (
            "missing",
            "duplicate",
            "failed",
            "errors",
            "setup",
            "empty-setup",
        ):
            with self.subTest(scenario=scenario):
                report = chart_report()
                if scenario == "missing":
                    report["results"].pop()
                elif scenario == "duplicate":
                    report["results"].append(report["results"][0])
                elif scenario == "failed":
                    report["results"][0]["status"] = "failed"
                elif scenario == "errors":
                    report["results"][0]["errors"] = 1
                else:
                    report["error"] = (
                        "" if scenario == "empty-setup" else "Setup failed"
                    )
                with self.assertRaisesRegex(ValueError, "complete, error-free"):
                    render_throughput_svg(report, 3)
        report = chart_report()
        with self.assertRaisesRegex(ValueError, "complete, error-free"):
            render_throughput_svg(report, 4)

    def testChartRejectsInvalidRates(self: Self) -> None:
        """
        Verify that charts reject invalid numeric throughput rates.

        Returns
        -------
        None
            Check rejection of invalid throughput values.
        """
        for rate in (0, -1, math.nan, math.inf, -math.inf, True, "100"):
            with self.subTest(rate=rate):
                report = chart_report()
                report["results"][0]["requests_per_second"] = rate
                with self.assertRaisesRegex(ValueError, "finite and greater"):
                    render_throughput_svg(report, 3)

    def testChartEscapesLabelsAndOmitsEnvironment(self: Self) -> None:
        """
        Verify labels remain escaped text without exposing environment details.

        Returns
        -------
        None
            Check XML-safe labels and omission of environment details.
        """
        report = chart_report()
        label = 'Framework <preview> & "quoted"'
        report["settings"]["frameworks"][0] = label
        report["results"][0]["framework"] = label
        report["environment"]["python"] = "3.14.8 <preview> & build"
        root = ElementTree.fromstring(render_throughput_svg(report, 3))
        text = "".join(root.itertext())
        self.assertIn(label, text)
        self.assertNotIn("Python 3.14.8 <preview> & build", text)
        self.assertEqual(root.findall(".//preview"), [])


class TestComparisonReports(unittest.TestCase):
    """
    Verify that every artifact publishes the same comparative results.

    Compare published metrics with diagnostics held in the output directory.
    """

    def testPublicReportsOmitPreparationDetails(self: Self) -> None:
        """
        Verify public formats omit warmup and unmeasured request counts.

        Returns
        -------
        None
            Check consistent omission across Markdown, JSON, CSV, and SVG.
        """
        report = chart_report()
        orionis = next(
            row for row in report["results"] if row["framework"] == "orionis-asgi"
        )
        orionis["warmup"] = {**successful_runs()[0], "requests": 1000000}
        with TemporaryDirectory() as temporary:
            output = Path(temporary)
            markdown = write_reports(output, report)
            rendered = {
                "Markdown": markdown,
                "JSON": (output / "summary.json").read_text(encoding="utf-8"),
                "CSV": (output / "summary.csv").read_text(encoding="utf-8"),
                "SVG": render_throughput_svg(report, 3),
            }

        for name, text in rendered.items():
            with self.subTest(format=name):
                self.assertNotIn("warmup", text.lower())
                self.assertNotIn("1000000", text)

    def testArtifactsPreserveValidDataAndLabelFailures(self: Self) -> None:
        """
        Verify consistent report artifacts and explicit failure placeholders.

        Returns
        -------
        None
            Check report consistency, diagnostic preservation, and failure labels.
        """
        # Pair a valid row with an errored row to expose invented failure metrics.
        good = {
            "framework": "orionis-asgi",
            "interface": "asgi",
            "workers": 1,
            "warmup": {**successful_runs()[0], "requests": 1000000},
            **aggregate_samples(successful_runs()),
        }
        failed = {
            "framework": "fastapi",
            "interface": "asgi",
            "workers": 2,
            **aggregate_samples([parse_measurement(measurement())]),
        }
        report = {
            "settings": {
                "frameworks": ["orionis-asgi", "fastapi"],
                "workers": [1, 2],
                "connections": 100,
                "warmup_seconds": 2,
                "warmup_frameworks": ["orionis-asgi"],
                "repetitions": 3,
                "duration_seconds": 10,
            },
            "environment": {
                "os": "Ubuntu CI",
                "cpu": "CI CPU",
                "logical_cpus": 4,
                "python": "3.14.8",
                "commit": "abc123",
                "dirty": False,
                "run_url": "https://example.org/runs/123",
                "versions": {"granian": "2.8.4", "oha": "1.16.0"},
            },
            "results": [good, failed],
        }

        # Read every artifact before the temporary workspace is released.
        with TemporaryDirectory() as temporary:
            output = Path(temporary)
            rendered = write_reports(output, report)
            saved_report = json.loads(
                (output / "summary.json").read_text(encoding="utf-8"),
            )
            saved_environment = json.loads(
                (output / "environment.json").read_text(encoding="utf-8"),
            )
            diagnostics = json.loads(
                (output / "diagnostics.json").read_text(encoding="utf-8"),
            )
            markdown = (output / "summary.md").read_text(encoding="utf-8")
            with (output / "summary.csv").open(encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))

        self.assertEqual(
            saved_report,
            {
                "schema_version": 2,
                "settings": {
                    "frameworks": ["orionis-asgi", "fastapi"],
                    "workers": [1, 2],
                },
                "results": [
                    {
                        "framework": "orionis-asgi",
                        "interface": "asgi",
                        "workers": 1,
                        "status": "ok",
                        "requests": 1110,
                        "errors": 0,
                        "requests_per_second": 100,
                        "mean_latency_ms": 10,
                        "p50_latency_ms": 5,
                        "p95_latency_ms": 20,
                        "p99_latency_ms": 30,
                    },
                    {
                        "framework": "fastapi",
                        "interface": "asgi",
                        "workers": 2,
                        "status": "failed",
                        "requests": 100,
                        "errors": 16,
                    },
                ],
            },
        )
        self.assertEqual(diagnostics, report)
        self.assertEqual(saved_environment, report["environment"])
        self.assertEqual(markdown, rendered)
        for detail in ("warmup", "## Environment", "CI CPU", "- commit:", "- granian:"):
            self.assertNotIn(detail, markdown)
        self.assertEqual(rows[0]["status"], "ok")
        self.assertEqual(float(rows[0]["requests_per_second"]), 100)
        self.assertEqual(float(rows[0]["p99_latency_ms"]), 30)
        self.assertEqual(rows[1]["status"], "failed")
        self.assertEqual(rows[1]["errors"], "16")
        self.assertNotIn("reason", rows[1])
        for column in METRICS:
            self.assertEqual(rows[1][column], "")
        self.assertIn(
            "| orionis-asgi | asgi | 1 | ok | 100.00 | 10.00 | "
            "5.00 | 20.00 | 30.00 | 0 |",
            markdown,
        )
        self.assertIn(
            "| fastapi | asgi | 2 | failed | - | - | - | - | - | 16 |",
            markdown,
        )
        self.assertNotIn(failed["reason"], markdown)
        self.assertIn("Comparison failed or incomplete", markdown)

    def testSetupFailureDetailsStayInDiagnostics(self: Self) -> None:
        """
        Verify setup failure details remain confined to diagnostics.

        Returns
        -------
        None
            Check explicit public failure labels without leaking preparation details.
        """
        report = chart_report()
        report["error"] = "Warmup failed during preparation"
        with TemporaryDirectory() as temporary:
            output = Path(temporary)
            markdown = write_reports(output, report)
            public = (output / "summary.json").read_text(encoding="utf-8")
            diagnostics = json.loads(
                (output / "diagnostics.json").read_text(encoding="utf-8"),
            )

        self.assertNotIn("warmup", markdown.lower())
        self.assertNotIn("warmup", public.lower())
        self.assertIn("Comparison failed or incomplete", markdown)
        self.assertIn("diagnostics.json", json.loads(public)["error"])
        self.assertEqual(diagnostics["error"], report["error"])
