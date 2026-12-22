# ruff: noqa: PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.session.flash``."""

from __future__ import annotations
from types import MappingProxyType
from typing import Any
from orionis.session.flash import (
    ERRORS_KEY,
    OLD_INPUT_KEY,
    PREVIOUS_URL_KEY,
    SENSITIVE_INPUT_FIELDS,
    apply_flash,
    filter_input,
    normalize_errors,
    queue_bag,
)
from orionis.session.session import Session
from orionis.test import TestCase


class _FakeFailure:
    """Provide a minimal stand-in for a single validation failure."""

    def __init__(self, field: str | None, message: str | None) -> None:
        """Initialize the test double with its configured state.

        Parameters
        ----------
        field : str | None
            Field associated with the validation failure.
        message : str | None
            Validation message to expose through flash data.

        Returns
        -------
        None
            No return value.
        """
        self.field = field
        self.message = message


class _FakeValidationException(Exception):
    """Provide a Duck-typed validation exception exposing errors and/or failure."""

    def __init__(
        self,
        errors: object | None = None,
        failure: _FakeFailure | None = None,
    ) -> None:
        """Initialize the test double with its configured state.

        Parameters
        ----------
        errors : object | None
            Error collection supplied by the validation result.
        failure : _FakeFailure | None
            Individual failure exposed by the validation result.

        Returns
        -------
        None
            No return value.
        """
        super().__init__("invalid")
        if errors is not None:
            self.errors = errors
        if failure is not None:
            self.failure = failure


class TestFlashConstants(TestCase):
    """Test the reserved keys owned by the session layer."""

    def testReservedKeysAreDistinct(self) -> None:
        """Keep every reserved session key unique.

        Validates that the old-input, errors and previous-url bags can
        never overwrite one another inside the same payload.

        Returns
        -------
        None
            No return value.
        """
        keys = {OLD_INPUT_KEY, ERRORS_KEY, PREVIOUS_URL_KEY}
        self.assertEqual(len(keys), 3)

    def testSensitiveFieldsCoverCredentialInputs(self) -> None:
        """Blacklist every credential-like form field.

        Validates that passwords and CSRF tokens are declared as
        sensitive so they are never repopulated into a form.

        Returns
        -------
        None
            No return value.
        """
        for field in ("password", "password_confirmation", "csrf_token"):
            self.assertIn(field, SENSITIVE_INPUT_FIELDS)


class TestFilterInput(TestCase):
    """Test filter_input()."""

    def testDropsSensitiveFields(self) -> None:
        """Remove credential fields from the payload.

        Validates that a submitted password never reaches the flash bag.

        Returns
        -------
        None
            No return value.
        """
        result = filter_input({"email": "a@b.c", "password": "secret"})
        self.assertEqual(result, {"email": "a@b.c"})

    def testKeepsNonSensitiveFields(self) -> None:
        """Preserve every non-credential field verbatim.

        Validates that ordinary form values survive the filtering pass.

        Returns
        -------
        None
            No return value.
        """
        payload = {"email": "a@b.c", "remember": True}
        self.assertEqual(filter_input(payload), payload)

    def testReturnsIndependentCopy(self) -> None:
        """Do not alias the caller's mapping.

        Validates that mutating the result leaves the original payload
        untouched, both on the fast and the filtered path.

        Returns
        -------
        None
            No return value.
        """
        for credentials in ({}, {"password": "secret"}):
            for read_only in (False, True):
                with self.subTest(credentials=bool(credentials), read_only=read_only):
                    payload = {"email": "a@b.c", **credentials}
                    original = payload.copy()
                    values = MappingProxyType(payload) if read_only else payload
                    result = filter_input(values)
                    self.assertIsInstance(result, dict)
                    self.assertEqual(result, {"email": "a@b.c"})
                    result["email"] = "changed"
                    self.assertEqual(payload, original)

    def testDropsEverySensitiveField(self) -> None:
        """Remove all blacklisted fields at once.

        Validates that a payload made exclusively of credentials yields
        an empty mapping.

        Returns
        -------
        None
            No return value.
        """
        payload = dict.fromkeys(SENSITIVE_INPUT_FIELDS, "x")
        self.assertEqual(filter_input(payload), {})

    def testEmptyPayloadReturnsEmptyDict(self) -> None:
        """Handle an empty submission without failing.

        Validates that the disjoint fast path tolerates empty mappings.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(filter_input({}), {})

    def testAcceptsAnyMappingOnTheFastPath(self) -> None:
        """Copy a read-only mapping into a plain dictionary.

        Validates that the credential-free fast path does not assume the
        payload is a mutable dict.

        Returns
        -------
        None
            No return value.
        """
        payload = MappingProxyType({"email": "a@b.c"})
        result = filter_input(payload)
        self.assertEqual(result, {"email": "a@b.c"})
        self.assertIsInstance(result, dict)

    def testAcceptsAnyMappingOnTheFilteredPath(self) -> None:
        """Filter a read-only mapping containing credentials.

        Validates that the slow path also accepts non-dict mappings.

        Returns
        -------
        None
            No return value.
        """
        payload = MappingProxyType({"email": "a@b.c", "password": "x"})
        self.assertEqual(filter_input(payload), {"email": "a@b.c"})


class TestNormalizeErrors(TestCase):
    """Test normalize_errors()."""

    def testStructuredErrorsKeepOnlyMessagesForTemplates(self) -> None:
        """
        Verify that flash normalization extracts messages from structured errors.

        Returns
        -------
        None
            No return value.
        """
        errors = {
            "email": [
                {"rule": "min_length", "message": "Too short."},
                {"rule": "email", "message": "Invalid email."},
            ],
            "name": {"rule": "required", "message": "Name is required."},
        }
        self.assertEqual(
            normalize_errors(errors),
            {
                "email": ["Too short.", "Invalid email."],
                "name": ["Name is required."],
            },
        )
        self.assertEqual(errors["email"][0]["rule"], "min_length")

    def testStructuredExceptionErrorsAreNormalized(self) -> None:
        """
        Verify that exception errors retain every message in flashed forms.

        Returns
        -------
        None
            No return value.
        """
        exc = _FakeValidationException(
            errors={
                "quantity": [
                    {"rule": "ge", "message": "Quantity must be positive."},
                    {"rule": "multiple_of", "message": "Use multiples of five."},
                ],
            },
        )
        self.assertEqual(
            normalize_errors(exc),
            {
                "quantity": ["Quantity must be positive.", "Use multiples of five."],
            },
        )

    def testStringValueBecomesSingleItemList(self) -> None:
        """Wrap a single message into a list.

        Validates that the ``{field: [message]}`` shape is always
        produced regardless of the caller's input style.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(
            normalize_errors({"email": "required"}),
            {"email": ["required"]},
        )

    def testListValueIsStringified(self) -> None:
        """Coerce every item of a sequence to a string.

        Validates that non-string messages are rendered before storage.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(
            normalize_errors({"age": ["too small", 42]}),
            {"age": ["too small", "42"]},
        )

    def testTupleValueIsSupported(self) -> None:
        """Accept a tuple of messages.

        Validates that immutable sequences are treated like lists.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(
            normalize_errors({"a": ("x", "y")}),
            {"a": ["x", "y"]},
        )

    def testFrozensetValueIsSupported(self) -> None:
        """Accept a frozenset of messages.

        Validates that set-like containers are expanded instead of being
        stringified as a whole.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(normalize_errors({"a": frozenset({"x"})}), {"a": ["x"]})

    def testScalarValueIsStringified(self) -> None:
        """Render a non-sequence value as a single message.

        Validates that arbitrary objects still produce a valid bag.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(normalize_errors({"n": 10}), {"n": ["10"]})

    def testExceptionWithErrorsMappingIsPreferred(self) -> None:
        """Read the full error bag from a validation exception.

        Validates that every failing field is reported, not just the
        first one.

        Returns
        -------
        None
            No return value.
        """
        exc = _FakeValidationException(errors={"a": ["x"], "b": ["y", "z"]})
        self.assertEqual(normalize_errors(exc), {"a": ["x"], "b": ["y", "z"]})

    def testExceptionWithSingleFailureIsSupported(self) -> None:
        """Fall back to a single failure attribute.

        Validates compatibility with exceptions exposing only ``failure``.

        Returns
        -------
        None
            No return value.
        """
        exc = _FakeValidationException(failure=_FakeFailure("email", "invalid"))
        self.assertEqual(normalize_errors(exc), {"email": ["invalid"]})

    def testNonMappingErrorsAttributeFallsBackToFailure(self) -> None:
        """Ignore an ``errors`` attribute that is not a mapping.

        Validates that the failure attribute still drives the result
        when the richer bag is unusable.

        Returns
        -------
        None
            No return value.
        """
        exc = _FakeValidationException(
            errors=["not", "a", "mapping"],
            failure=_FakeFailure("email", "invalid"),
        )
        self.assertEqual(normalize_errors(exc), {"email": ["invalid"]})

    def testFailureWithoutFieldOrMessageYieldsEmptyStrings(self) -> None:
        """Tolerate a failure exposing empty attributes.

        Validates that ``None`` values are coerced to empty strings
        instead of leaking into the flash bag.

        Returns
        -------
        None
            No return value.
        """
        exc = _FakeValidationException(failure=_FakeFailure(None, None))
        self.assertEqual(normalize_errors(exc), {"": [""]})

    def testExceptionWithoutErrorBagRaisesTypeError(self) -> None:
        """Reject an exception carrying no error information.

        Validates that an unrelated exception cannot be flashed as if it
        were a validation failure.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(TypeError):
            normalize_errors(_FakeValidationException())

    def testUnsupportedPayloadRaisesTypeError(self) -> None:
        """Reject payloads that are neither mappings nor exceptions.

        Validates that misuse fails loudly instead of flashing garbage.

        Returns
        -------
        None
            No return value.
        """
        with self.assertRaises(TypeError):
            normalize_errors("boom")

    def testReadOnlyMappingIsSupported(self) -> None:
        """Accept any mapping implementation as the error bag.

        Validates that the normaliser never assumes a mutable dict.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(
            normalize_errors(MappingProxyType({"email": "required"})),
            {"email": ["required"]},
        )


class TestQueueBag(TestCase):
    """Test queue_bag()."""

    def testCreatesBagWhenAbsent(self) -> None:
        """Create the reserved bag on first use.

        Validates that the stored bag is a copy of the supplied values.

        Returns
        -------
        None
            No return value.
        """
        pending: dict[str, Any] = {}
        values = {"email": "a@b.c"}
        queue_bag(pending, OLD_INPUT_KEY, values)
        self.assertEqual(pending[OLD_INPUT_KEY], values)
        self.assertIsNot(pending[OLD_INPUT_KEY], values)

    def testMergesIntoExistingBag(self) -> None:
        """Merge new entries into an already queued bag.

        Validates that successive calls accumulate instead of replacing.

        Returns
        -------
        None
            No return value.
        """
        pending: dict[str, Any] = {OLD_INPUT_KEY: {"a": 1}}
        queue_bag(pending, OLD_INPUT_KEY, {"b": 2})
        self.assertEqual(pending[OLD_INPUT_KEY], {"a": 1, "b": 2})

    def testReplacesNonDictValue(self) -> None:
        """Overwrite a previously stored non-mapping value.

        Validates that a corrupted slot is rebuilt as a proper bag.

        Returns
        -------
        None
            No return value.
        """
        pending: dict[str, Any] = {ERRORS_KEY: "oops"}
        queue_bag(pending, ERRORS_KEY, {"a": ["x"]})
        self.assertEqual(pending[ERRORS_KEY], {"a": ["x"]})


class TestApplyFlash(TestCase):
    """Test apply_flash()."""

    def testRoutesOldInputThroughFlashInput(self) -> None:
        """Send the reserved input bag through flashInput().

        Validates that sensitive fields are stripped even when the data
        arrives as a raw pending payload.

        Returns
        -------
        None
            No return value.
        """
        session = Session()
        apply_flash(
            session,
            {OLD_INPUT_KEY: {"email": "a@b.c", "password": "secret"}},
        )
        self.assertEqual(session.getOldInput("email"), "a@b.c")
        self.assertIsNone(session.getOldInput("password"))

    def testRoutesErrorsThroughFlashErrors(self) -> None:
        """Send the reserved errors bag through flashErrors().

        Validates that messages are normalised into lists.

        Returns
        -------
        None
            No return value.
        """
        session = Session()
        apply_flash(session, {ERRORS_KEY: {"email": "required"}})
        self.assertEqual(session.getErrors(), {"email": ["required"]})

    def testRoutesPlainKeysThroughFlash(self) -> None:
        """Flash ordinary keys unchanged.

        Validates that status messages keep their original value.

        Returns
        -------
        None
            No return value.
        """
        session = Session()
        apply_flash(session, {"success": "Saved"})
        self.assertEqual(session.getFlash("success"), "Saved")

    def testReservedBagsMergeWithExistingFlash(self) -> None:
        """Merge reserved bags instead of replacing them.

        Validates that a payload applied after a direct flashInput()
        call keeps both sets of fields.

        Returns
        -------
        None
            No return value.
        """
        session = Session()
        session.flashInput({"email": "a@b.c"})
        apply_flash(session, {OLD_INPUT_KEY: {"name": "Ada"}})
        self.assertEqual(session.getOldInput("email"), "a@b.c")
        self.assertEqual(session.getOldInput("name"), "Ada")

    def testEmptyPayloadLeavesSessionUntouched(self) -> None:
        """Ignore an empty pending payload.

        Validates that no write occurs and the session stays lazy.

        Returns
        -------
        None
            No return value.
        """
        session = Session()
        apply_flash(session, {})
        self.assertFalse(session.started)

    def testRoutesExceptionErrorsThroughFlashErrors(self) -> None:
        """Normalise a validation exception queued as the errors bag.

        Validates that responses may queue the raised exception itself
        instead of a pre-built mapping.

        Returns
        -------
        None
            No return value.
        """
        session = Session()
        apply_flash(
            session,
            {ERRORS_KEY: _FakeValidationException({"email": ["invalid"]})},
        )
        self.assertEqual(session.getErrors(), {"email": ["invalid"]})

    def testPreviousUrlKeyIsFlashedVerbatim(self) -> None:
        """Treat the previous-url key as an ordinary flash entry.

        Validates that only the input and error bags receive special
        routing.

        Returns
        -------
        None
            No return value.
        """
        session = Session()
        apply_flash(session, {PREVIOUS_URL_KEY: "http://orionis.test/login"})
        self.assertEqual(
            session.getFlash(PREVIOUS_URL_KEY),
            "http://orionis.test/login",
        )
