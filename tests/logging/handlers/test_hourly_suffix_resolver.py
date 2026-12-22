# ruff: noqa: PT009
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.logging.handlers.hourly_suffix_resolver``."""

from datetime import UTC, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from orionis.logging.handlers.hourly_suffix_resolver import HourlySuffixResolver
from orionis.test import TestCase

# Fixed offset used to prove the resolver normalises the timezone.
_AHEAD = timezone(timedelta(hours=5))


def _make_resolver() -> HourlySuffixResolver:
    """Return an hourly resolver pinned to UTC.

    Returns
    -------
    HourlySuffixResolver
        A resolver that computes hourly rotation boundaries in UTC.
    """
    resolver = HourlySuffixResolver()
    resolver.tz = UTC
    return resolver


class TestHourlySuffixResolverSuffix(TestCase):
    """Test hourly suffix resolver suffix."""

    def testSuffixUsesTheHourlyPattern(self) -> None:
        """Build the suffix from the date and the hour of the given datetime.

        Validates the naming scheme applied to hourly log files.

        Returns
        -------
        None
            No return value.
        """
        moment = datetime(2025, 4, 9, 14, 30, 45, tzinfo=UTC)
        self.assertEqual(_make_resolver().getSuffix(dt=moment), "2025-04-09_14")

    def testSuffixDefaultsToTheCurrentHour(self) -> None:
        """Resolve the current hour when no datetime is supplied.

        Validates that the handler can request a suffix without tracking time
        by itself.

        Returns
        -------
        None
            No return value.
        """
        self.assertRegex(
            _make_resolver().getSuffix(),
            r"^\d{4}-\d{2}-\d{2}_\d{2}$",
        )

    def testSkippedAndRepeatedWallTimesUseTheSelectedFold(self) -> None:
        """Route naive readings on either side of both DST transitions.

        Returns
        -------
        None
            No return value.
        """
        resolver = HourlySuffixResolver()
        resolver.tz = ZoneInfo("America/New_York")
        readings = (
            ("2024-03-10T02:30", 0, "2024-03-10_01"),
            ("2024-03-10T02:30", 1, "2024-03-10_03"),
            ("2024-11-03T01:30", 0, "2024-11-03_01"),
            ("2024-11-03T01:30", 1, "2024-11-03_01_-0500"),
        )
        for wall, fold, suffix in readings:
            with self.subTest(wall=wall, fold=fold):
                value = datetime.fromisoformat(wall).replace(fold=fold)
                self.assertEqual(resolver.getSuffix(value), suffix)


class TestHourlySuffixResolverRotation(TestCase):
    """Test hourly suffix resolver rotation."""

    def testNextRotationIsTheStartOfTheFollowingHour(self) -> None:
        """Schedule the next rotation at the top of the next hour.

        Validates that minutes, seconds and microseconds are discarded.

        Returns
        -------
        None
            No return value.
        """
        current = datetime(2025, 4, 9, 14, 30, 45, tzinfo=UTC)
        self.assertEqual(
            _make_resolver().getNextRotationTime(current),
            datetime(2025, 4, 9, 15, 0, 0, tzinfo=UTC),
        )

    def testNextRotationCrossesTheDayBoundary(self) -> None:
        """Move to the next day when rotating during the last hour.

        Validates the boundary between two consecutive days.

        Returns
        -------
        None
            No return value.
        """
        current = datetime(2025, 4, 9, 23, 59, 59, tzinfo=UTC)
        self.assertEqual(
            _make_resolver().getNextRotationTime(current),
            datetime(2025, 4, 10, 0, 0, 0, tzinfo=UTC),
        )

    def testNextRotationPreservesTheInstantInTheResolverTimezone(self) -> None:
        """Express the next rotation in the timezone of the resolver.

        Convert the supplied instant before rounding to the next local hour.

        Returns
        -------
        None
            No return value.
        """
        current = datetime(2025, 4, 9, 14, 30, 0, tzinfo=_AHEAD)
        self.assertEqual(
            _make_resolver().getNextRotationTime(current),
            datetime(2025, 4, 9, 10, 0, 0, tzinfo=UTC),
        )
