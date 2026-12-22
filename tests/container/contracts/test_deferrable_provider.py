# ruff: noqa: PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.container.contracts.deferrable_provider``."""

from __future__ import annotations
from abc import ABC
from orionis.container.contracts.deferrable_provider import IDeferrableProvider
from orionis.test import TestCase


class _ConcreteProvider(IDeferrableProvider):
    """Provide a minimal IDeferrableProvider implementation for structural tests."""

    @classmethod
    def provides(cls) -> list[type | str]:
        """Return the services published by this provider.

        Returns
        -------
        list[type | str]
            The integer service type and its probe alias.
        """
        return [int, "x-orionis-probe"]


class TestIDeferrableProvider(TestCase):
    """Test ``IDeferrableProvider``."""

    def testContractIsAnAbstractBaseClass(self) -> None:
        """
        Declare IDeferrableProvider as an ABC that cannot be instantiated.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(issubclass(IDeferrableProvider, ABC))
        with self.assertRaises(TypeError):
            IDeferrableProvider()  # type: ignore[abstract]

    def testContractDeclaresExactlyTheProvidesMethod(self) -> None:
        """
        Declare provides() as the single abstract member of the contract.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(
            IDeferrableProvider.__abstractmethods__,
            frozenset({"provides"}),
        )

    def testConcreteSubclassPublishesItsDeclaredServices(self) -> None:
        """
        Instantiate a concrete subclass and read back its published services.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsInstance(_ConcreteProvider(), IDeferrableProvider)
        self.assertEqual(
            _ConcreteProvider.provides(),
            [int, "x-orionis-probe"],
        )
