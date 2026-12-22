# ruff: noqa: PT009
# Use unittest assertions and exercise internal contracts directly.
"""Pin the independent protocol fixtures and exercise their negative controls."""

import json
import unittest
from pathlib import Path


class ReferenceTests(unittest.TestCase):
    """Detect broken page envelopes without importing the implementation."""

    def testReference(self) -> None:
        """Reject malformed entries in the pinned captured exchanges."""
        sample = json.loads(
            (Path(__file__).parent / "fixtures/v3/reference.json").read_bytes(),
        )
        self.assertEqual(set(sample["cases"]), {f"P{i:02d}" for i in range(1, 40)})
        document, visit, conflict = (sample["http"][i] for i in (1, 3, 4))
        self.assertIn('data-page="app"', document)
        page = json.loads(visit.split("\n\n", 1)[1])
        self.assertIn(page["component"], document)
        self.assertIsInstance(page["props"]["errors"], dict)
        self.assertFalse(self._validPage(dict(page, props={"errors": []})))
        self.assertTrue(self._validPage(page))
        self.assertTrue(self._validConflict(conflict))
        self.assertFalse(self._validConflict(conflict + "\nX-Inertia: false"))

    @staticmethod
    def _validPage(page: dict) -> bool:
        """Check required page members without using production serializers."""
        return all(
            isinstance(page.get(k), str) for k in ("component", "url", "version")
        ) and isinstance(page["props"].get("errors"), dict)

    @staticmethod
    def _validConflict(response: str) -> bool:
        """Recognize a version reload without misclassifying a JSON visit."""
        headers = {line.partition(":")[0].lower() for line in response.splitlines()[1:]}
        return (
            response.startswith("HTTP/1.1 409 ")
            and "x-inertia" not in headers
            and {"x-inertia-location", "x-inertia-version"} <= headers
        )
