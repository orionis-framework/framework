# ruff: noqa: PT009
"""Exercise driver bindings for local temporal values."""

from datetime import datetime, time
from unittest.mock import patch
from orionis.orm import DateTime, Time
from orionis.orm.temporal import DateTimeStorage
from orionis.support.facades import DateTime as Clock
from orionis.test import TestCase


class TestTemporalStorage(TestCase):
    """Check native parameter shapes for both occurrences of a repeated hour."""

    def testZonedParameterPreservesOffsetAndFold(self) -> None:
        """Retain both instants in a driver-ready datetime.

        Returns
        -------
        None
            Verify aware binds keep the selected offset across a DST transition.
        """
        storage = DateTimeStorage.forColumn(DateTime(timezone=True))
        with patch.object(Clock, "getTimezone", return_value="America/New_York"):
            for fold, offset in enumerate(("-04:00", "-05:00")):
                instant = f"2024-11-03T01:30:00{offset}"
                value = storage.bind(instant)
                self.assertIs(type(value), datetime)
                self.assertEqual(value.isoformat(), instant)
                self.assertEqual(value.fold, fold)

    def testCivilTimeKeepsClockFieldsForAnOffsetlessColumn(self) -> None:
        """Bind a supplied civil time to a native TIME column.

        Returns
        -------
        None
            Verify the driver receives the supplied clock fields without an offset.
        """
        storage = DateTimeStorage.forColumn(Time())
        clock = time.fromisoformat("14:30:18.123456+02:00")
        self.assertEqual(storage.bind(clock), time(14, 30, 18, 123456))
