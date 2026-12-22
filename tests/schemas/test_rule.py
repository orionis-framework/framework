# ruff: noqa: PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.schemas.rule``."""

import asyncio
from inspect import iscoroutinefunction
from typing import get_type_hints
from unittest.mock import patch
from orionis.schemas.contracts.constraint import IRule
from orionis.schemas.entities.failure import ValidationFailure
from orionis.schemas.rule import Rule
from orionis.test import TestCase

# ---------------------------------------------------------------------------
# Concrete Rule subclasses used to exercise the abstract base
# ---------------------------------------------------------------------------


class _AlwaysValidRule(Rule):
    """Provide a concrete Rule that always passes."""

    __code__ = "always_valid"
    __message__ = "Should not appear."

    async def enforce(
        self,
        _field: str,
        _value: object,
        _instance: object,
    ) -> bool:
        """
        Accept every value.

        Parameters
        ----------
        _field : str
            Field name associated with the value.
        _value : object
            Value under validation.
        _instance : object
            Owner of the field value.

        Returns
        -------
        bool
            Always ``True``.
        """
        return True


class _AlwaysInvalidRule(Rule):
    """Provide a concrete Rule that always fails."""

    __code__ = "always_invalid"
    __message__ = "Value is always invalid."

    async def enforce(
        self,
        _field: str,
        _value: object,
        _instance: object,
    ) -> bool:
        """
        Reject every value.

        Parameters
        ----------
        _field : str
            Field name associated with the value.
        _value : object
            Value under validation.
        _instance : object
            Owner of the field value.

        Returns
        -------
        bool
            Always ``False``.
        """
        return False


class _BareRule(Rule):
    """Provide a concrete Rule declaring neither ``__code__`` nor ``__message__``."""

    async def enforce(
        self,
        _field: str,
        _value: object,
        _instance: object,
    ) -> bool:
        """
        Reject every value.

        Parameters
        ----------
        _field : str
            Field name associated with the value.
        _value : object
            Value under validation.
        _instance : object
            Owner of the field value.

        Returns
        -------
        bool
            Always ``False``.
        """
        return False


class _DelegatingRule(Rule):
    """Provide a concrete Rule delegating ``enforce`` back to the abstract base."""

    async def enforce(
        self,
        field: str,
        value: object,
        instance: object,
    ) -> bool:
        """
        Delegate to the not-implemented base method.

        Parameters
        ----------
        field : str
            Field name associated with the value.
        value : object
            Value under validation.
        instance : object
            Owner of the field value.

        Returns
        -------
        bool
            Never returns; the base implementation raises.
        """
        return await super().enforce(field, value, instance)


class _NativeAsyncRule(Rule):
    """Require awaiting enforcement on the caller's event loop."""

    __code__ = "native_async"
    __message__ = "Value was rejected asynchronously."

    async def enforce(
        self,
        _field: str,
        value: object,
        _instance: object,
    ) -> bool:
        """
        Yield to the caller's loop before evaluating the value.

        Parameters
        ----------
        _field : str
            Unused name of the field under validation.
        value : object
            Candidate value checked after suspension.
        _instance : object
            Unused schema instance containing the field.

        Returns
        -------
        bool
            Whether the candidate equals the allowed sentinel.
        """
        await asyncio.sleep(0)
        return value == "allowed"


class TestRuleContract(TestCase):
    """Test rule contract."""

    def testRuntimeAnnotationsDescribeTheValidationContract(self) -> None:
        """Resolve public rule annotations for runtime dependency inspection.

        Returns
        -------
        None
            No return value.
        """
        for owner in (IRule, Rule):
            for name, result in (
                ("__init__", type(None)),
                ("enforce", bool),
                ("validate", ValidationFailure | None),
            ):
                with self.subTest(owner=owner.__name__, method=name):
                    self.assertEqual(
                        get_type_hints(getattr(owner, name))["return"],
                        result,
                    )

    def testEnforceIsAlwaysAsync(self) -> None:
        """
        Require coroutine enforcement in both the interface and base class.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(iscoroutinefunction(IRule.enforce))
        self.assertTrue(iscoroutinefunction(Rule.enforce))

    def testValidateIsAlwaysAsync(self) -> None:
        """
        Require asynchronous validation in the interface and implementation.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(iscoroutinefunction(IRule.validate))
        self.assertTrue(iscoroutinefunction(Rule.validate))

    def testRuleHasNoAlternateEntryPoint(self) -> None:
        """
        Keep custom rules on the same single validation API as schemas.

        Returns
        -------
        None
            No return value.
        """
        self.assertFalse(hasattr(Rule, "validateAsync"))
        self.assertFalse(hasattr(Rule, "enforceAsync"))

    def testSynchronousEnforcementIsRejectedAtClassDeclaration(self) -> None:
        """
        Reject a synchronous override before it can enter a schema plan.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaisesRegex(TypeError, r"\.enforce must.*async def"):

            class _SynchronousRule(Rule):
                """Implement ``Rule`` with ``enforce``."""

                def enforce(
                    self,
                    _field: str,
                    _value: object,
                    _instance: object,
                ) -> bool:
                    """
                    Declare an invalid synchronous predicate.

                    Parameters
                    ----------
                    _field : str
                        Unused name of the field under validation.
                    _value : object
                        Unused value of the field under validation.
                    _instance : object
                        Unused schema instance containing the field.

                    Returns
                    -------
                    bool
                        True if invoked; the enclosing class declaration is rejected.
                    """
                    return True

    def testAsyncEnforcementCanBeInherited(self) -> None:
        """
        Allow subclasses to reuse an already asynchronous implementation.

        Returns
        -------
        None
            No return value.
        """

        class _InheritedRule(_AlwaysValidRule):
            """Derive ``_InheritedRule`` from ``_AlwaysValidRule``."""


        self.assertTrue(iscoroutinefunction(_InheritedRule.enforce))

    def testRuleImplementsTheRuleInterface(self) -> None:
        """Confirm Rule implements the IRule contract.

        Validates that concrete rules satisfy the interface used by the
        rules executor when binding validators.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsInstance(_AlwaysValidRule(), IRule)

    def testRuleDeclaresSlots(self) -> None:
        """Confirm Rule stores its state in slots.

        Validates that the base class avoids per-instance dictionaries.

        Returns
        -------
        None
            No return value.
        """
        instance = Rule()
        self.assertFalse(hasattr(instance, "__dict__"))
        with self.assertRaises(AttributeError):
            instance.undeclared = "unsupported"


class TestRuleEnforce(TestCase):
    """Test rule enforce."""

    async def testBaseEnforceRaisesNotImplementedError(self) -> None:
        """Raise NotImplementedError when the base enforce is reached.

        Validates that subclasses are required to provide their own
        implementation of the validation predicate.

        Returns
        -------
        None
            No return value.
        """
        rule = _DelegatingRule()
        with self.assertRaises(NotImplementedError):
            await rule.enforce("field", "value", object())


class TestRuleValidate(TestCase):
    """Test rule validate."""

    async def testNativeAsyncEnforcementIsAwaited(self) -> None:
        """
        Use native enforcement for both accepted and rejected values.

        Returns
        -------
        None
            No return value.
        """
        rule = _NativeAsyncRule(message="Custom async error.")
        self.assertIsNone(await rule.validate("field", "allowed", object()))
        failure = await rule.validate("field", "rejected", object())
        self.assertIsInstance(failure, ValidationFailure)
        self.assertEqual(failure.field, "field")
        self.assertEqual(failure.rule, "native_async")
        self.assertEqual(failure.message, "Custom async error.")

    async def testPureRulesDoNotUseWorkerThreads(self) -> None:
        """
        Await inexpensive pure predicates on the caller's thread.

        Returns
        -------
        None
            No return value.
        """
        with patch("asyncio.to_thread") as offload:
            self.assertIsNone(
                await _AlwaysValidRule().validate("field", "value", object()),
            )
        offload.assert_not_called()

    async def testNativeAsyncErrorsPropagate(self) -> None:
        """
        Do not turn an unexpected native I/O failure into validation success.

        Returns
        -------
        None
            No return value.
        """
        message = "Native service failed."
        with (
            patch.object(
                _NativeAsyncRule,
                "enforce",
                side_effect=RuntimeError(message),
            ),
            self.assertRaisesRegex(RuntimeError, message),
        ):
            await _NativeAsyncRule().validate("field", "value", object())

    async def testValidateReturnsNoneOnSuccess(self) -> None:
        """Return None when the rule accepts the value.

        Validates that a passing rule produces no failure entity.

        Returns
        -------
        None
            No return value.
        """
        rule = _AlwaysValidRule()
        self.assertIsNone(await rule.validate("field", "any_value", object()))

    async def testValidateReturnsFailureOnRejection(self) -> None:
        """Return a ValidationFailure when the rule rejects the value.

        Validates the failure field and rule code reported to the caller.

        Returns
        -------
        None
            No return value.
        """
        result = await _AlwaysInvalidRule().validate("age", 0, object())
        self.assertIsInstance(result, ValidationFailure)
        self.assertEqual(result.field, "age")
        self.assertEqual(result.rule, "always_invalid")

    async def testValidateUsesClassMessageByDefault(self) -> None:
        """Fall back to the class-level message when none is supplied.

        Validates the message resolution performed at construction time.

        Returns
        -------
        None
            No return value.
        """
        result = await _AlwaysInvalidRule().validate("field", "value", object())
        self.assertEqual(result.message, "Value is always invalid.")

    async def testValidateUsesConstructorMessageWhenProvided(self) -> None:
        """Prefer the constructor message over the class-level message.

        Validates that per-instance overrides reach the failure entity.

        Returns
        -------
        None
            No return value.
        """
        rule = _AlwaysInvalidRule(message="Custom error.")
        result = await rule.validate("field", "value", object())
        self.assertEqual(result.message, "Custom error.")

    async def testMessageDefaultsToNoneWithoutDeclaration(self) -> None:
        """Report a None message when the class declares no message.

        Validates that missing class attributes do not break resolution.

        Returns
        -------
        None
            No return value.
        """
        result = await _BareRule().validate("field", "value", object())
        self.assertIsNone(result.message)

    async def testCodeDefaultsToLowercasedClassName(self) -> None:
        """Derive the rule code from the class name when undeclared.

        Validates the fallback applied when ``__code__`` is missing.

        Returns
        -------
        None
            No return value.
        """
        result = await _BareRule().validate("field", "value", object())
        self.assertEqual(result.rule, "_barerule")
