# ruff: noqa: N804, N805, PLW0211, PT009
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Deliberately vary receiver names to test Python descriptor binding.
"""Preserve real parameters independently of conventional receiver names."""

from typing import get_type_hints
from orionis.container.container import Container
from orionis.introspection.dependencies.entities.argument import Argument
from orionis.introspection.dependencies.entities.signature import Signature
from orionis.introspection.dependencies.reflection import ReflectDependencies
from orionis.introspection.reflection import Reflection
from orionis.test import TestCase


def _named_parameters(self: int = 3, cls: int = 5) -> tuple[int, int]:
    """
    Return ordinary parameters named like conventional receivers.

    Parameters
    ----------
    self : int, optional
        First explicit value, independent of descriptor binding.
    cls : int, optional
        Second explicit value, independent of descriptor binding.

    Returns
    -------
    tuple[int, int]
        The two integer arguments in their original order.
    """
    return self, cls


class _UnusualReceiver:
    """Expose every ordinary descriptor with unconventional parameter names."""

    def __init__(receiver, self: int = 3, cls: int = 5) -> None:
        """
        Store the explicit constructor values.

        Parameters
        ----------
        receiver : _UnusualReceiver
            Instance bound by the descriptor.
        self : int, optional
            First explicit value, independent of descriptor binding.
        cls : int, optional
            Second explicit value, independent of descriptor binding.

        Returns
        -------
        None
            Store the supplied integers on the instance.
        """
        receiver.values = self, cls

    def handle(receiver, self: int = 3, cls: int = 5) -> tuple[int, int]:
        """
        Return the two explicit method values.

        Parameters
        ----------
        receiver : _UnusualReceiver
            Instance bound by the descriptor.
        self : int, optional
            First explicit value, independent of descriptor binding.
        cls : int, optional
            Second explicit value, independent of descriptor binding.

        Returns
        -------
        tuple[int, int]
            The two integers supplied after the instance receiver.
        """
        return self, cls

    @staticmethod
    def staticAction(self: int = 3, cls: int = 5) -> tuple[int, int]:
        """
        Preserve all parameters of a static method.

        Parameters
        ----------
        self : int, optional
            First explicit value, independent of descriptor binding.
        cls : int, optional
            Second explicit value, independent of descriptor binding.

        Returns
        -------
        tuple[int, int]
            Both explicit arguments in declaration order.
        """
        return self, cls

    @classmethod
    def classAction(receiver, self: int = 3, cls: int = 5) -> tuple[int, int]:
        """
        Exclude only the automatically bound class receiver.

        Parameters
        ----------
        receiver : type[_UnusualReceiver]
            Class bound by the descriptor.
        self : int, optional
            First explicit value, independent of descriptor binding.
        cls : int, optional
            Second explicit value, independent of descriptor binding.

        Returns
        -------
        tuple[int, int]
            The two integers supplied after the class receiver.
        """
        return self, cls


class TestBindingRegressions(TestCase):
    """Check reflection and injection against Python's actual binding rules."""

    def testReceiverNamesDoNotIdentifyDependencies(self) -> None:
        """Keep self and cls except where Python supplies the first receiver.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(
            tuple(ReflectDependencies(_named_parameters).callableSignature().ordered),
            ("self", "cls"),
        )
        for target in (_UnusualReceiver, _UnusualReceiver()):
            reflection = ReflectDependencies(target)
            with self.subTest(target=type(target).__name__, operation="constructor"):
                self.assertEqual(
                    tuple(reflection.constructorSignature().ordered),
                    ("self", "cls"),
                )
            for method in ("handle", "staticAction", "classAction"):
                with self.subTest(target=type(target).__name__, method=method):
                    self.assertEqual(
                        tuple(reflection.methodSignature(method).ordered),
                        ("self", "cls"),
                    )
        unbound = ReflectDependencies(_UnusualReceiver.handle).callableSignature()
        self.assertEqual(tuple(unbound.ordered), ("receiver", "self", "cls"))

    async def testContainerUsesOnlyTheExplicitDependencies(self) -> None:
        """Invoke free functions and construct classes with valid defaults.

        Returns
        -------
        None
            No return value.
        """
        container = Container()
        self.assertEqual(await container.invoke(_named_parameters), (3, 5))
        instance = await container.build(_UnusualReceiver)
        self.assertEqual(instance.values, (3, 5))
        self.assertEqual(await container.invoke(instance.handle), (3, 5))

    def testEntityAndFactoryAnnotationsResolveAtRuntime(self) -> None:
        """Expose usable public annotations on entities and reflection factories.

        Returns
        -------
        None
            No return value.
        """
        for entity in (Argument, Signature):
            with self.subTest(entity=entity.__name__):
                self.assertTrue(get_type_hints(entity))
        for name in ("abstract", "concrete", "instance", "callable", "module"):
            with self.subTest(factory=name):
                self.assertIn("return", get_type_hints(getattr(Reflection, name)))

    def testUnhashableCallablesRemainInspectable(self) -> None:
        """Treat cache eligibility independently of the callable contract.

        Returns
        -------
        None
            No return value.
        """
        function = type(
            "UnhashableCallable",
            (),
            {"__hash__": None, "__call__": _UnusualReceiver.handle},
        )()
        signature = ReflectDependencies(function).callableSignature()
        self.assertEqual(tuple(signature.ordered), ("self", "cls"))
        self.assertEqual(signature.ordered["self"].default, 3)
