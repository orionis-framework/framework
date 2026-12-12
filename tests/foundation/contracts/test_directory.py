# ruff: noqa: PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.foundation.contracts.directory``."""

from abc import ABC
from inspect import isabstract, signature
from orionis.foundation.contracts.directory import IDirectory
from orionis.foundation.core_paths import CORE_APP_PATHS
from orionis.test import TestCase


def _method_name(key: str) -> str:
    """Convert a configured snake_case key to a camelCase method name.

    Parameters
    ----------
    key : str
        Configured application path key.

    Returns
    -------
    str
        CamelCase directory accessor name.
    """
    head, *tail = key.split("_")
    return head + "".join(part.capitalize() for part in tail)


class TestIDirectoryContract(TestCase):
    """Test the application directory contract."""

    def testIsAnAbstractClass(self) -> None:
        """
        Verify that IDirectory is an abstract ABC.

        Returns
        -------
        None
            Assert that the directory contract is an abstract base class.
        """
        self.assertTrue(issubclass(IDirectory, ABC))
        self.assertTrue(isabstract(IDirectory))
        with self.assertRaises(TypeError):
            IDirectory()  # type: ignore[abstract]

    def testDeclaresEveryCorePathAccessor(self) -> None:
        """
        Verify that the contract mirrors CORE_APP_PATHS exactly.

        Returns
        -------
        None
            Assert an exact match between contract accessors and core paths.
        """
        expected = {"root", *(_method_name(key) for key in CORE_APP_PATHS)}
        self.assertEqual(IDirectory.__abstractmethods__, expected)

    def testDeclaresEmptySlots(self) -> None:
        """
        Verify that the contract does not add instance attributes.

        Returns
        -------
        None
            Assert that the contract declares empty slots.
        """
        self.assertEqual(IDirectory.__slots__, ())

    def testAccessorSignaturesAcceptOnlySelf(self) -> None:
        """
        Verify that each accessor has the expected method signature.

        Returns
        -------
        None
            Assert that every accessor accepts only the instance parameter.
        """
        for method_name in IDirectory.__abstractmethods__:
            self.assertEqual(
                list(signature(getattr(IDirectory, method_name)).parameters),
                ["self"],
            )
