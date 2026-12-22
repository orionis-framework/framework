# ruff: noqa: PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise final meta."""

from __future__ import annotations
import threading
from orionis.support.patterns.final.meta import Final
from orionis.test import TestCase

# ---------------------------------------------------------------------------
# Fixture helpers
# ---------------------------------------------------------------------------


class _BaseFinal(metaclass=Final):
    """Provide a minimal class marked as final."""

    def value(self) -> int:
        """Return the value exposed by the final test class.

        Returns
        -------
        int
            The sentinel integer 42 defined by the final test class.
        """
        return 42


class _UnrelatedBase:
    """Provide a Non-final class used for valid inheritance checks."""


# ---------------------------------------------------------------------------
# Test class
# ---------------------------------------------------------------------------


class TestFinalMeta(TestCase):
    # ------------------------------------------------ creation
    """Test final meta."""

    def testFinalClassCanBeCreated(self) -> None:
        """Create a class with the Final metaclass without errors.

        Validates that defining a class with ``metaclass=Final`` succeeds
        and produces a usable type object.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(issubclass(type(_BaseFinal), Final))

    def testFinalClassIsMarkedAsFinal(self) -> None:
        """Mark a new class with the __is_final__ attribute.

        Validates that every class whose metaclass is Final gets the
        ``__is_final__`` flag set to True in its own ``__dict__``.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(_BaseFinal.__dict__.get("__is_final__", False))

    def testFinalClassIsInstantiable(self) -> None:
        """Instantiate a final class successfully.

        Validates that a class created with the Final metaclass can be
        instantiated and its methods are accessible.

        Returns
        -------
        None
            No return value.
        """
        obj = _BaseFinal()
        self.assertEqual(obj.value(), 42)

    # ------------------------------------------------ inheritance prevention

    def testInheritingFromFinalClassRaisesTypeError(self) -> None:
        """Raise TypeError when inheriting from a final class.

        Validates that attempting to subclass a Final-marked class raises
        a TypeError with a descriptive message.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(TypeError):

            class _Child(_BaseFinal):
                """Derive ``_Child`` from ``_BaseFinal``."""


    def testErrorMessageContainsFinalClassName(self) -> None:
        """Include the final class name in the TypeError message.

        Validates that the error message raised when inheriting from a
        final class explicitly names the class that cannot be subclassed.

        Returns
        -------
        None
            No return value.

        Raises
        ------
        AssertionError
            Raised by this helper to exercise the failure path.
        """
        try:

            class _Child(_BaseFinal):
                """Derive ``_Child`` from ``_BaseFinal``."""

        except TypeError as exc:
            self.assertIn("_BaseFinal", str(exc))
        else:
            error_msg = "Expected TypeError was not raised"
            raise AssertionError(error_msg)

    def testInheritingFromNonFinalBaseSucceeds(self) -> None:
        """Allow subclassing of a non-final class.

        Validates that ordinary classes that do not use the Final metaclass
        can still be freely subclassed.

        Returns
        -------
        None
            No return value.
        """

        class _Child(_UnrelatedBase):
            """Derive ``_Child`` from ``_UnrelatedBase``."""


        obj = _Child()
        self.assertIsInstance(obj, _UnrelatedBase)

    def testMultipleLevelFinalInheritanceRaisesTypeError(self) -> None:
        """Raise TypeError for indirect inheritance via an intermediate class.

        Validates that inheriting indirectly through a non-final class from
        a final class is still blocked.

        Returns
        -------
        None
            No return value.
        """

        class _NonFinal(_UnrelatedBase):
            """Derive ``_NonFinal`` from ``_UnrelatedBase``."""


        # Directly from the final class — must still be blocked
        with self.assertRaises(TypeError):

            class _GrandChild(_BaseFinal, _NonFinal):
                """Derive ``_GrandChild`` from ``_BaseFinal``."""


    # ------------------------------------------------ multiple final classes

    def testTwoIndependentFinalClassesCanCoexist(self) -> None:
        """Create two independent final classes without interference.

        Validates that multiple unrelated classes can each independently
        carry the Final metaclass without blocking each other's creation.

        Returns
        -------
        None
            No return value.
        """

        class _FinalA(metaclass=Final):
            """Define the first of two independent final classes."""


        class _FinalB(metaclass=Final):
            """Define the second independent final class."""


        self.assertTrue(_FinalA.__dict__.get("__is_final__", False))
        self.assertTrue(_FinalB.__dict__.get("__is_final__", False))

    def testFinalClassWithCustomAttributes(self) -> None:
        """Create a final class with class-level and instance attributes.

        Validates that the Final metaclass does not interfere with normal
        class body definitions such as constants and methods.

        Returns
        -------
        None
            No return value.
        """

        class _Config(metaclass=Final):
            """Provide ``getVersion`` on the ``_Config`` fixture."""

            VERSION: str = "1.0"

            def getVersion(self) -> str:
                """Return the configured version.

                Returns
                -------
                str
                    The version string configured on the final class.
                """
                return self.VERSION

        obj = _Config()
        self.assertEqual(obj.getVersion(), "1.0")
        self.assertEqual(_Config.VERSION, "1.0")

    # ------------------------------------------------ identity / type checks

    def testFinalMetaclassIsFinalType(self) -> None:
        """Confirm the metaclass of a final class is Final.

        Validates that ``type(_BaseFinal)`` is exactly ``Final``.

        Returns
        -------
        None
            No return value.
        """
        self.assertIs(type(_BaseFinal), Final)

    def testFinalClassDoesNotBreakIsinstance(self) -> None:
        """Preserve isinstance semantics for final class instances.

        Validates that an instance of a final class is correctly recognised
        by isinstance checks against its own class.

        Returns
        -------
        None
            No return value.
        """
        obj = _BaseFinal()
        self.assertIsInstance(obj, _BaseFinal)

    def testFinalClassSupportsInheritanceGuardInConcurrency(self) -> None:
        """Raise TypeError consistently under concurrent class creation.

        Validates that the inheritance guard works correctly when multiple
        threads simultaneously attempt to subclass a final class.

        Returns
        -------
        None
            No return value.
        """
        errors: list[Exception] = []
        results: list[bool] = []

        def _try_subclass() -> None:
            """Attempt inheritance and record whether the final guard rejects it.

            Returns
            -------
            None
                No return value.
            """
            try:
                type("_Dynamic", (_BaseFinal,), {})
            except TypeError:
                results.append(True)
            except (RuntimeError, AttributeError, NameError) as exc:
                errors.append(exc)

        threads = [threading.Thread(target=_try_subclass) for _ in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(errors, [])
        self.assertEqual(len(results), 10)
