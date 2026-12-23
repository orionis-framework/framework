# ruff: noqa: PT009
# Use the framework's TestCase assertions.
"""Exercise conditional helpers through the public package."""

from orionis.support.helpers import ternary
from orionis.test import TestCase


class TestConditionalHelpers(TestCase):
    """Check conditional value selection."""

    def testTernaryReturnsSelectedObject(self) -> None:
        """Preserve falsy values and return callables without invoking them.

        Returns
        -------
        None
            No return value.
        """
        empty: list[str] = []
        for condition, expected in ((True, empty), (False, list)):
            with self.subTest(condition=condition):
                self.assertIs(ternary(condition, empty, list), expected)
