# ruff: noqa: PT009
# Use unittest assertions and exercise internal contracts directly.
"""Pin the independent protocol fixtures and exercise their negative controls."""

import json
import unittest
from pathlib import Path

_SUITE = Path(__file__).resolve().parent


class ReferenceTests(unittest.TestCase):
    """Detect broken page envelopes without importing the implementation."""

    def testReference(self) -> None:
        """Reject malformed entries in the pinned captured exchanges.

        Returns
        -------
        None
            Verify the structure of the recorded page and conflict exchanges.
        """
        sample = json.loads((_SUITE / "fixtures/v3/reference.json").read_bytes())
        self.assertEqual(set(sample["cases"]), {f"P{i:02d}" for i in range(1, 40)})
        self.assertTrue(all(sample["cases"].values()))
        document, visit, conflict = (sample["http"][i] for i in (1, 3, 4))
        self.assertIn('data-page="app"', document)
        page = json.loads(visit.split("\n\n", 1)[1])
        self.assertIn(page["component"], document)
        self.assertIsInstance(page["props"]["errors"], dict)
        self.assertFalse(self._validPage(dict(page, props={"errors": []})))
        self.assertTrue(self._validPage(page))
        self.assertTrue(self._validConflict(conflict))
        self.assertFalse(self._validConflict(conflict + "\nX-Inertia: false"))

    def testClientLocksMatchTheProtocol(self) -> None:
        """Check each adapter against the version used by the protocol fixtures.

        Returns
        -------
        None
            Reject missing, duplicated or mismatched Inertia packages.
        """
        version = json.loads((_SUITE / "fixtures/v3/reference.json").read_bytes())[
            "inertia"
        ]
        clients = {"vue": "vue3", "react": "react", "svelte": "svelte"}
        for client, adapter in clients.items():
            lock = _SUITE / "browser" / client / "package-lock.json"
            packages = json.loads(lock.read_bytes())["packages"]
            for package in ("core", adapter, "vite"):
                with self.subTest(client=client, package=package):
                    suffix = f"node_modules/@inertiajs/{package}"
                    versions = [
                        item["version"]
                        for name, item in packages.items()
                        if name.endswith(suffix)
                    ]
                    self.assertEqual(versions, [version])

    @staticmethod
    def _validPage(page: dict) -> bool:
        """Check required page members without using production serializers.

        Parameters
        ----------
        page : dict
            Decoded page object from the captured exchange.

        Returns
        -------
        bool
            Whether the mandatory page properties have their expected types.
        """
        return all(
            isinstance(page.get(k), str) for k in ("component", "url", "version")
        ) and isinstance(page["props"].get("errors"), dict)

    @staticmethod
    def _validConflict(response: str) -> bool:
        """Recognize a version reload without misclassifying a JSON visit.

        Parameters
        ----------
        response : str
            Raw HTTP response from the conflict fixture.

        Returns
        -------
        bool
            Whether the HTTP response signals an Inertia version conflict.
        """
        headers = {line.partition(":")[0].lower() for line in response.splitlines()[1:]}
        return (
            response.startswith("HTTP/1.1 409 ")
            and "x-inertia" not in headers
            and {"x-inertia-location", "x-inertia-version"} <= headers
        )
