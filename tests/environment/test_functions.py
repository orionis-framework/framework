# ruff: noqa: PT009
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.environment.functions``."""

from unittest.mock import patch
from orionis.environment import functions as functions_module
from orionis.environment.functions import env
from orionis.test import TestCase

# ---------------------------------------------------------------------------
# Test doubles
# ---------------------------------------------------------------------------


class _RecordingEnv:
    """Provide an env facade double recording every lookup it receives."""

    __slots__ = ("calls", "value")

    def __init__(self, value: object = None) -> None:
        """Store the environment value returned by the stub.

        Parameters
        ----------
        value : object
            Preset result of environment lookups.

        Returns
        -------
        None
            No return value.
        """
        self.value: object = value
        self.calls: list[tuple[str, object]] = []

    def get(self, key: str, default: object | None = None) -> object:
        """Record the lookup and return the canned value.

        Parameters
        ----------
        key : str
            Variable name supplied to the environment lookup.
        default : object | None
            Fallback supplied for a missing variable.

        Returns
        -------
        object
            The preset value for the recorded environment lookup.
        """
        self.calls.append((key, default))
        return self.value


# ---------------------------------------------------------------------------
# TestEnvHelperDelegation
# ---------------------------------------------------------------------------


class TestEnvHelperDelegation(TestCase):
    """Test environment helper delegation."""

    def setUp(self) -> None:
        """Replace the Env facade with a controllable double.

        Keeps the helper isolated from the real ``.env`` file so the
        delegation contract can be asserted deterministically.

        Returns
        -------
        None
            No return value.
        """
        super().setUp()
        self._facade = _RecordingEnv("recorded")
        self.enterContext(patch.object(functions_module, "Env", self._facade))

    def testForwardsTheRequestedKey(self) -> None:
        """Forward the requested key to the facade unchanged.

        Validates that the helper performs no normalisation of its own
        before delegating the lookup.

        Returns
        -------
        None
            No return value.
        """
        env("APP_NAME")
        self.assertEqual(self._facade.calls, [("APP_NAME", None)])

    def testForwardsTheExplicitDefault(self) -> None:
        """Forward the caller-supplied default to the facade.

        Validates that fallback values reach ``Env.get`` untouched.

        Returns
        -------
        None
            No return value.
        """
        env("MISSING_KEY", "fallback")
        self.assertEqual(self._facade.calls, [("MISSING_KEY", "fallback")])

    def testReturnsTheFacadeResultUnchanged(self) -> None:
        """Return the exact object produced by the facade.

        Validates that the helper never copies or coerces the resolved
        value before handing it back to the caller.

        Returns
        -------
        None
            No return value.
        """
        expected = [1, 2, 3]
        self._facade.value = expected
        self.assertIs(env("LIST_KEY"), expected)

    def testReturnsNoneWhenTheFacadeResolvesNothing(self) -> None:
        """Return ``None`` when the facade resolves nothing.

        Validates that a missing variable without a default surfaces as a
        plain ``None`` instead of an exception.

        Returns
        -------
        None
            No return value.
        """
        self._facade.value = None
        self.assertIsNone(env("MISSING_KEY"))

    def testDelegatesExactlyOncePerCall(self) -> None:
        """Delegate exactly one lookup per helper invocation.

        Validates that the helper does not retry or pre-warm the facade,
        which would double the cost of every configuration read.

        Returns
        -------
        None
            No return value.
        """
        env("FIRST_KEY")
        env("SECOND_KEY")
        self.assertEqual(len(self._facade.calls), 2)
