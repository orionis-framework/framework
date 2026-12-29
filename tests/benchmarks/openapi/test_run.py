# ruff: noqa: PT009, PT027
# Keep the native unittest assertions used by the benchmark suites.
"""
Check OpenAPI benchmark output and route cache comparisons.

Exercise the runner with a small route table and a simulated cache mismatch.
"""

import math
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from benchmarks.openapi import run


class TestOpenAPIBenchmark(unittest.TestCase):
    """
    Verify measurements and document parity for the OpenAPI benchmark.

    Avoid timing thresholds that would depend on the test machine.
    """

    def testMeasureReportsOneRouteTable(self) -> None:
        """
        Compile a small table and validate the reported measurements.

        Returns
        -------
        None
            Check the route count and require finite, nonnegative measurements.
        """
        result = run.measure(2)
        self.assertEqual(result["routes"], 2)
        for field in ("compile_ms", "cached_lookup_us", "generate_ms", "peak_kib"):
            with self.subTest(field=field):
                self.assertTrue(math.isfinite(result[field]))
                self.assertGreaterEqual(result[field], 0)

    def testMeasureRejectsDifferentRestoredDocuments(self) -> None:
        """
        Reject a cached document that has lost a route.

        Returns
        -------
        None
            Require the comparison to fail before publishing any measurements.
        """
        fresh = SimpleNamespace(has_errors=False, document={"paths": {"/items": {}}})
        restored = SimpleNamespace(has_errors=False, document={"paths": {}})
        with (
            patch.object(run, "build_document", side_effect=[fresh, restored]),
            self.assertRaisesRegex(ValueError, "Restored and fresh inventories differ"),
        ):
            run.measure(1)
