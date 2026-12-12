# ruff: noqa: PT009, PT027, TC001, TC003
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Schema annotations resolve these imports at runtime.

"""Exercise integration."""

from datetime import datetime
from inspect import iscoroutinefunction
from orionis.schemas import Schema
from orionis.schemas import constraints as constraints_module
from orionis.schemas import rules as rules_module
from orionis.schemas.exceptions.validation import ValidationException
from orionis.schemas.fields import Field
from orionis.schemas.rules.accepted import Accepted
from orionis.schemas.rules.after import After
from orionis.schemas.rules.between import Between
from orionis.schemas.rules.confirm_password import ConfirmPassword
from orionis.schemas.rules.greater_than_or_equal_field import GreaterThanOrEqualField
from orionis.schemas.rules.ip_address import IpAddress
from orionis.schemas.rules.uuid_string import Uuid
from orionis.schemas.validator import Schema as Validator
from orionis.test import TestCase


# Identifier reused by the schema exercised through the validator.
_UUID_V4 = "9f8c1e2a-4b3d-4c5e-8a9b-0c1d2e3f4a5b"


class _Registration(Schema):
    """Declare ``terms``, ``ident`` and ``host`` as schema fields."""

    terms: Field[str, Accepted()]
    ident: Field[str, Uuid(4)]
    host: Field[str, IpAddress()]
    quantity: Field[int, Between(1, 10)]
    minimum: int
    maximum: Field[int, GreaterThanOrEqualField("minimum")]
    password: str
    password_confirmation: Field[str, ConfirmPassword()]


class _Booking(Schema):
    """Declare ``start`` and ``end`` as schema fields."""

    start: datetime
    end: Field[datetime, After("start", message="End must follow start.")]


def _payload(**overrides: object) -> dict:
    """
    Build a valid registration payload with optional overrides.

    Parameters
    ----------
    **overrides : object
        Field values replacing the valid defaults.

    Returns
    -------
    dict
        Payload ready to be handed to the validator.
    """
    payload = {
        "terms": "yes",
        "ident": _UUID_V4,
        "host": "192.168.0.1",
        "quantity": 5,
        "minimum": 1,
        "maximum": 3,
        "password": "Secure1!",
        "password_confirmation": "Secure1!",
    }
    payload.update(overrides)
    return payload


class TestRulesThroughValidator(TestCase):
    """Test rules through validator."""

    async def testValidPayloadIsDecoded(self) -> None:
        """Return a typed instance when every custom rule passes.

        Validates that the rules do not reject a well-formed payload.

        Returns
        -------
        None
            No return value.
        """
        instance = await Validator.validate(_payload(), _Registration)
        self.assertEqual(instance.ident, _UUID_V4)
        self.assertEqual(instance.quantity, 5)

    async def testFailingRuleRaisesWithItsCode(self) -> None:
        """
        Verify that a failing rule exposes its code in validation errors.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(ValidationException) as ctx:
            await Validator.validate(_payload(terms="no"), _Registration)
        self.assertEqual(ctx.exception.failure.rule, "accepted")
        self.assertEqual(ctx.exception.failure.field, "terms")
        self.assertEqual(
            ctx.exception.errors["terms"],
            [
                {
                    "rule": "accepted",
                    "message": ctx.exception.failure.message,
                },
            ],
        )

    async def testEveryRuleIsEvaluatedOnItsField(self) -> None:
        """
        Verify the expected rule code for each failing field.

        Returns
        -------
        None
            No return value.
        """
        cases = (
            ({"ident": "not-a-uuid"}, "ident", "uuid"),
            ({"host": "::1"}, "host", "ip"),
            ({"quantity": 99}, "quantity", "between"),
            ({"maximum": 0}, "maximum", "gte"),
            (
                {"password_confirmation": "Other1!"},
                "password_confirmation",
                "confirm_password",
            ),
        )
        for overrides, field, code in cases:
            with self.assertRaises(ValidationException) as ctx:
                await Validator.validate(_payload(**overrides), _Registration)
            self.assertEqual(ctx.exception.failure.field, field)
            self.assertEqual(ctx.exception.failure.rule, code)
            self.assertEqual(
                ctx.exception.errors[field],
                [
                    {
                        "rule": code,
                        "message": ctx.exception.failure.message,
                    },
                ],
            )

    async def testCrossFieldRuleReadsTheDecodedInstance(self) -> None:
        """Compare a field against a sibling resolved on the instance.

        Validates that the schema instance reaches the rule at run time.

        Returns
        -------
        None
            No return value.
        """
        payload = {"start": "2024-01-01T00:00:00", "end": "2024-06-01T00:00:00"}
        self.assertIsNotNone(await Validator.validate(payload, _Booking))

    async def testCustomMessageOverridesTheDefault(self) -> None:
        """Report the message supplied when the rule was declared.

        Validates that per-instance messages reach the failure entity.

        Returns
        -------
        None
            No return value.
        """
        payload = {"start": "2024-06-01T00:00:00", "end": "2024-01-01T00:00:00"}
        with self.assertRaises(ValidationException) as ctx:
            await Validator.validate(payload, _Booking)
        self.assertEqual(ctx.exception.failure.message, "End must follow start.")


class TestRuleExports(TestCase):
    """Test rule exports."""

    def testEveryBundledRuleHasOnlyAsyncEnforcement(self) -> None:
        """
        Require the same single asynchronous contract for every public rule.

        Returns
        -------
        None
            No return value.
        """
        for name in rules_module.__all__:
            with self.subTest(rule=name):
                rule = getattr(rules_module, name)
                self.assertTrue(iscoroutinefunction(rule.enforce))
                self.assertFalse(hasattr(rule, "enforceAsync"))

    def testConstraintsReexportEveryRule(self) -> None:
        """Re-export every rule from the constraints module.

        Validates that both entry points expose the same objects.

        Returns
        -------
        None
            No return value.
        """
        for name in rules_module.__all__:
            self.assertIn(name, constraints_module.__all__)
            self.assertIs(
                getattr(constraints_module, name),
                getattr(rules_module, name),
            )
