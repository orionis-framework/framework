# ruff: noqa: PT009, PT027
# Use unittest assertions and exercise internal contracts directly.
"""Verify strict DTO encoding, resource bounds and integer precision."""

import json
import math
from collections import defaultdict
from unittest import TestCase
from unittest.mock import MagicMock
from orionis.inertia.rendering.serialization import encode_page


class TestSerialization(TestCase):
    """Verify serialization independently of the framework's HTTP response readers."""

    def testSafeTypesAndBounds(self) -> None:
        """Keep the exact JSON shape and count bytes, including multibyte characters.

        Returns
        -------
        None
            Compare encoded JSON values and enforce the byte limit.
        """
        page = {
            "users": [{"name": "Á气", "score": 1.5, "active": False, "avatar": None}],
        }
        payload = encode_page(page)
        self.assertEqual(json.loads(payload), page)
        self.assertEqual(encode_page(page, max_bytes=len(payload)), payload)
        with self.assertRaises(ValueError):
            encode_page(page, max_bytes=len(payload) - 1)

    def testRejectInvalidTrees(self) -> None:
        """Reject opaque objects, non-finite values, cycles and prototype paths.

        Returns
        -------
        None
            Check rejection of unsafe values and recursive structures.
        """
        cycle = []
        cycle.append(cycle)
        deep = []
        for _ in range(80):
            deep = [deep]
        for bad in (
            cycle,
            deep,
            b"x",
            object(),
            {1: 2},
            {"__proto__": {}},
            math.inf,
            math.nan,
        ):
            with (
                self.subTest(kind=type(bad)),
                self.assertRaises((TypeError, ValueError)),
            ):
                encode_page({"data": bad})

    def testRequirePlainContainers(self) -> None:
        """Reject dictionary subclasses and objects impersonating JSON arrays.

        Returns
        -------
        None
            Verify that encoding never invokes a custom iterator.
        """
        sequence = MagicMock(spec=list)
        for value in (defaultdict(int), sequence):
            with self.subTest(kind=type(value)), self.assertRaises(TypeError):
                encode_page({"data": value})
        sequence.__iter__.assert_not_called()

    def testIntegerPolicy(self) -> None:
        """Preserve both limits and require explicit opt-in for larger values.

        Returns
        -------
        None
            Verify safe integer boundaries and opt-in handling of larger values.
        """
        limit = (1 << 53) - 1
        data = {"items": [-limit, limit, limit + 1, -limit - 1]}
        with self.assertRaises(ValueError):
            encode_page(data)
        output = json.loads(encode_page(data, preserve_big_integers=True))
        self.assertEqual(
            output["items"],
            [-limit, limit, {"$bigint": str(limit + 1)}, {"$bigint": str(-limit - 1)}],
        )
        self.assertIs(output["preserveBigIntegers"], True)  # noqa: FBT003
        self.assertNotIn("preserveBigIntegers", data)
        collision = {"item": {"$bigint": "120", "extra": True}}
        self.assertEqual(json.loads(encode_page(collision)), collision)
        with self.assertRaises(ValueError):
            encode_page(collision, preserve_big_integers=True)
