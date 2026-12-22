# ruff: noqa: PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.test.enums.status``."""

from orionis.test import TestCase
from orionis.test.enums.status import TestStatus

# Canonical catalogue of statuses published by the enumeration.
_EXPECTED_MEMBERS: frozenset[str] = frozenset(
    {
        "PASSED",
        "FAILED",
        "ERRORED",
        "SKIPPED",
    },
)


class TestTestStatusMembers(TestCase):
    """Test test status members."""

    def testEnumerationExposesExactlyFourMembers(self) -> None:
        """Confirm the enumeration publishes exactly four members.

        Validates that no undocumented status has been added to the
        public contract consumed by the result processor.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(set(TestStatus.__members__), _EXPECTED_MEMBERS)


class TestTestStatusValues(TestCase):
    """Test test status values."""

    def testMemberNamesMatchValues(self) -> None:
        """Confirm every member name equals its underlying string value.

        Validates the naming contract relied upon when statuses are
        serialised into cached JSON reports.

        Returns
        -------
        None
            Check the value of ``member.name`` against the expected result.
        """
        for member in TestStatus:
            with self.subTest(member=member):
                self.assertEqual(member.name, member.value)

    def testMembersAreStringInstances(self) -> None:
        """Confirm every member is also a plain string instance.

        Validates that TestStatus derives from StrEnum so members can be
        rendered directly by the console reporter.

        Returns
        -------
        None
            Check that ``member`` is an instance of ``str``.
        """
        for member in TestStatus:
            with self.subTest(member=member):
                self.assertIsInstance(member, str)

    def testMemberComparesEqualToPlainString(self) -> None:
        """Compare a member with its equivalent plain string successfully.

        Validates the StrEnum equality contract used by dictionary
        lookups keyed by status.

        Returns
        -------
        None
            Check the value of ``TestStatus.PASSED`` against the expected result.
        """
        self.assertEqual(TestStatus.PASSED, "PASSED")

    def testMemberRendersAsPlainString(self) -> None:
        """Render a member as its bare value when converted to text.

        Validates that formatting a status never leaks the enumeration
        prefix into console output.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(f"{TestStatus.ERRORED}", "ERRORED")

    def testMemberSupportsStringMethods(self) -> None:
        """Apply a string method directly to an enumeration member.

        Validates that members behave like strings, which the reporter
        relies on when centring status labels.

        Returns
        -------
        None
            No return value.
        """
        self.assertEqual(TestStatus.FAILED.center(8), " FAILED ")


class TestTestStatusLookup(TestCase):
    """Test test status lookup."""

    def testLookupByValueReturnsMember(self) -> None:
        """Retrieve a member from its string value.

        Validates the standard enumeration value lookup used when
        rebuilding statuses from persisted reports.

        Returns
        -------
        None
            No return value.
        """
        self.assertIs(TestStatus("FAILED"), TestStatus.FAILED)

    def testLookupByUnknownValueRaisesValueError(self) -> None:
        """Raise ValueError when the requested value is unknown.

        Validates that an unsupported status cannot be silently
        materialised from arbitrary text.

        Returns
        -------
        None
            Fail unless the operation raises ``ValueError``.
        """
        with self.assertRaises(ValueError):
            TestStatus("UNKNOWN")

    def testLookupByNameReturnsMember(self) -> None:
        """Retrieve a member through the name-based access syntax.

        Validates that statuses can be resolved by identifier as well as
        by value.

        Returns
        -------
        None
            No return value.
        """
        self.assertIs(TestStatus["SKIPPED"], TestStatus.SKIPPED)

    def testLookupByUnknownNameRaisesKeyError(self) -> None:
        """Raise KeyError when the requested member name is unknown.

        Validates that name-based access does not fabricate members for
        undefined identifiers.

        Returns
        -------
        None
            Fail unless the operation raises ``KeyError``.
        """
        with self.assertRaises(KeyError):
            TestStatus["UNKNOWN"]

    def testMembersUsableAsDictionaryKeys(self) -> None:
        """Use members as dictionary keys interchangeably with strings.

        Validates the hashing contract exploited by the summary panel,
        which counts results in a status-keyed dictionary.

        Returns
        -------
        None
            No return value.
        """
        counters: dict[str, int] = {TestStatus.PASSED: 1}
        self.assertEqual(counters["PASSED"], 1)
