# ruff: noqa: PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise temporary attribute replacement."""

from __future__ import annotations
from contextlib import contextmanager
from dataclasses import dataclass
from types import SimpleNamespace
from typing import TYPE_CHECKING, ClassVar
from orionis.http.adapters.request.asgi import ASGITransportAdapter
from orionis.test import TestCase

if TYPE_CHECKING:
    from collections.abc import Generator

_MISSING = object()


@contextmanager
def replace_attribute(target: object, name: str, value: object) -> Generator[None]:
    """
    Replace an attribute and restore its original ownership on exit.

    Parameters
    ----------
    target : object
        Object or class receiving the temporary attribute.
    name : str
        Attribute name to replace.
    value : object
        Value to expose inside the context.

    Yields
    ------
    None
        Control while the replacement is active.
    """
    try:
        original = vars(target).get(name, _MISSING)
    except TypeError:
        original = getattr(target, name, _MISSING)
    setattr(target, name, value)
    try:
        yield
    finally:
        if original is _MISSING:
            delattr(target, name)
        else:
            setattr(target, name, original)


def make_adapter(
    headers: list[tuple[bytes, bytes]],
    method: str = "GET",
) -> ASGITransportAdapter:
    """
    Create a request transport carrying the supplied raw headers.

    Parameters
    ----------
    headers : list[tuple[bytes, bytes]]
        Encoded request header names and values.
    method : str, optional
        HTTP method exposed by the request scope.

    Returns
    -------
    ASGITransportAdapter
        A concrete adapter for middleware assertions.
    """
    return ASGITransportAdapter(
        {
            "type": "http",
            "method": method,
            "path": "/",
            "headers": headers,
            "scheme": "http",
            "query_string": b"",
            "server": ("localhost", 80),
        },
    )


class _InheritedValue:
    """Expose a class-owned value for instance override checks."""

    value: ClassVar[int] = 1


class _DescriptorOwner:
    """Expose a descriptor whose original object must survive replacement."""

    @staticmethod
    def read() -> int:
        """Return the original descriptor result.

        Returns
        -------
        int
            The original descriptor's sentinel value of 1.
        """
        return 1


@dataclass(slots=True)
class _SlottedValue:
    """Store a replaceable value without an instance dictionary."""

    value: int = 1


class TestTemporaryAttributeReplacement(TestCase):
    """Verify restoration of attributes used to isolate HTTP collaborators."""

    def testRestoresAnOwnedAttributeIncludingNone(self) -> None:
        """Restore an existing value after the replacement context exits.

        Validates that None is retained as a real value rather than absence.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        target = SimpleNamespace(value=None)
        with replace_attribute(target, "value", 2):
            self.assertEqual(target.value, 2)
        self.assertIsNone(target.value)

    def testRemovesAnAttributeCreatedByTheContext(self) -> None:
        """Remove a temporary attribute that did not originally exist.

        Validates that a test cannot leave a new attribute on its collaborator.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        target = SimpleNamespace()
        with replace_attribute(target, "value", 2):
            self.assertEqual(target.value, 2)
        self.assertFalse(hasattr(target, "value"))

    def testRestoresInheritedAttributeOwnership(self) -> None:
        """Remove an instance override while retaining its inherited class value.

        Validates that restoration does not materialize inherited attributes.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        target = _InheritedValue()
        with replace_attribute(target, "value", 2):
            self.assertEqual(target.value, 2)
        self.assertEqual(target.value, 1)
        self.assertNotIn("value", vars(target))

    def testRestoresTheOriginalDescriptor(self) -> None:
        """Restore the descriptor itself after temporarily replacing a method.

        Validates that static binding semantics remain intact for later tests.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """

        def replacement() -> int:
            """Return the temporary descriptor result.

            Returns
            -------
            int
                The replacement descriptor's sentinel value of 2.
            """
            return 2

        original = vars(_DescriptorOwner)["read"]
        with replace_attribute(_DescriptorOwner, "read", staticmethod(replacement)):
            self.assertEqual(_DescriptorOwner.read(), 2)
        self.assertIs(vars(_DescriptorOwner)["read"], original)
        self.assertEqual(_DescriptorOwner().read(), 1)

    def testRestoresSlottedValues(self) -> None:
        """Restore a value on an object without an instance dictionary.

        Validates replacement of slotted transport and request collaborators.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        target = _SlottedValue()
        with replace_attribute(target, "value", 2):
            self.assertEqual(target.value, 2)
        self.assertEqual(target.value, 1)

    def testRestoresValuesAfterAnException(self) -> None:
        """Restore the original value when the tested operation raises.

        Validates that failed assertions or collaborators cannot leak overrides.

        Returns
        -------
        None
            Assertions verify the behavior described above.

        Raises
        ------
        ValueError
            Raised by this helper to exercise the failure path.
        """
        target = SimpleNamespace(value=1)
        with (
            self.assertRaises(ValueError),
            replace_attribute(target, "value", 2),
        ):
            error_msg = "The collaborator failed."
            raise ValueError(error_msg)
        self.assertEqual(target.value, 1)
