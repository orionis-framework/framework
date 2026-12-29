# ruff: noqa: ANN001, ANN201, ANN202, PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.console.fluent.task``."""

from copy import copy
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch
from zoneinfo import ZoneInfo
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger
from orionis.console.base.listener import BaseTaskListener
from orionis.console.entities.task import Task as TaskEntity
from orionis.console.enums.events import TaskEvent
from orionis.console.fluent.task import Task
from orionis.support.facades.datetime import DateTime
from orionis.test import TestCase


def _make_task(signature="test:sig", args=None, purpose=None):
    """Create a Task instance with minimal required arguments.

    Parameters
    ----------
    signature : object
        Command signature to schedule.
    args : object
        Arguments supplied to the scheduled command.
    purpose : object
        Description of the task's purpose.

    Returns
    -------
    object
        A scheduled task with the requested signature, arguments, and purpose.
    """
    return Task(signature=signature, args=args, purpose=purpose)


class _ConcreteListener(BaseTaskListener):
    """Provide a minimal concrete listener for testing registerListener."""


class TestTask(TestCase):
    """
    Verify schedules produced by the fluent task builder.

    Inspect trigger instants, timing boundaries, and options on task entities.
    """

    def testExplicitLocalTimesHandleGapsAndFolds(self) -> None:
        """Verify how explicit task times handle clock transitions.

        A spring gap raises ValueError. An autumn overlap selects its first instant.

        Returns
        -------
        None
            Fail unless the operation raises ``ValueError``.
        """
        zone = ZoneInfo("America/New_York")
        with patch.object(DateTime, "getZoneInfo", return_value=zone):
            for method in ("startDate", "endDate", "onceAt"):
                with (
                    self.subTest(method=method),
                    self.assertRaisesRegex(
                        ValueError,
                        "does not exist",
                    ),
                ):
                    getattr(_make_task(), method)(2026, 3, 8, 2, 30)
            task = _make_task()
            task.onceAt(2026, 11, 1, 1, 30)
        self.assertEqual(
            task.entity().trigger.run_date.astimezone(UTC),
            datetime(2026, 11, 1, 5, 30, tzinfo=UTC),
        )

    def testCalendarRunsOncePerExistingLocalTime(self) -> None:
        """Verify that a calendar trigger fires once for each valid local match.

        Check the spring gap and a scheduler restart during the second autumn hour.

        Returns
        -------
        None
            No return value.
        """
        zone = ZoneInfo("America/New_York")
        with patch.object(DateTime, "getZoneInfo", return_value=zone):
            task = _make_task()
            task.cron(hour="2,3", minute="15")
            spring = task.entity().trigger
            task.dailyAt(1, 30)
            autumn = task.entity().trigger
        mar8 = datetime(2026, 3, 8, 0, tzinfo=zone)
        self.assertEqual(
            spring.get_next_fire_time(None, mar8),
            mar8.replace(hour=3, minute=15),
        )
        nov1 = datetime(2026, 11, 1, 0, tzinfo=zone)
        first = autumn.get_next_fire_time(None, nov1)
        self.assertEqual(
            first.astimezone(UTC),
            datetime(2026, 11, 1, 5, 30, tzinfo=UTC),
        )
        expected = datetime(2026, 11, 2, 1, 30, tzinfo=zone)
        self.assertEqual(copy(autumn).get_next_fire_time(first, first), expected)
        restarting = datetime(2026, 11, 1, 1, 0, tzinfo=zone, fold=1)
        self.assertEqual(autumn.get_next_fire_time(None, restarting), expected)

    def testElapsedDaysAcrossDaylightSavingRemain24Hours(self) -> None:
        """Check the elapsed duration of a daily interval across a clock change.

        The local firing hour advances while consecutive instants stay one day apart.

        Returns
        -------
        None
            No return value.
        """
        zone = ZoneInfo("America/New_York")
        with patch.object(DateTime, "getZoneInfo", return_value=zone):
            task = _make_task()
            task.startDate(2026, 3, 7, 12)
            task.everyDays(1)
        trigger = task.entity().trigger
        first = trigger.start_date
        second = trigger.get_next_fire_time(first, first)
        self.assertEqual(second.hour, 13)
        self.assertEqual(
            second.astimezone(UTC) - first.astimezone(UTC),
            timedelta(days=1),
        )

    def testCalendarEndIncludesTheLastRealMatchFollowingAGap(self) -> None:
        """Verify that a calendar end date includes a match just after a gap.

        The trigger expires after it reaches that matching instant.

        Returns
        -------
        None
            No return value.
        """
        zone = ZoneInfo("America/New_York")
        with patch.object(DateTime, "getZoneInfo", return_value=zone):
            task = _make_task()
            task.startDate(2026, 3, 8, 0)
            task.endDate(2026, 3, 8, 3, 15)
            task.cron(hour="2,3", minute="15,30")
        trigger = task.entity().trigger
        match = trigger.get_next_fire_time(None, trigger.start_date)
        self.assertEqual(match, trigger.end_date)
        self.assertIsNone(trigger.get_next_fire_time(match, match))

    def testSchedulerJitterDefaultsAffectIndependentTriggerSnapshots(self) -> None:
        """
        Apply inherited jitter to firing times without changing retained entities.

        Returns
        -------
        None
            Preserve each trigger's configured delay across later entity creation.
        """
        task = _make_task()
        task.everySeconds(1)
        task.dailyAt(0)
        first = task.entity(random_delay=5)
        second = task.entity(random_delay=9)
        now = datetime(2030, 1, 1, tzinfo=first.trigger.timezone)
        with patch("apscheduler.triggers.base.random.uniform", return_value=4):
            self.assertEqual(
                first.trigger.get_next_fire_time(None, now),
                now + timedelta(seconds=4),
            )
        self.assertEqual(first.trigger.jitter, 5)
        self.assertEqual(second.trigger.jitter, 9)

    def testExactSchedulesDoNotInheritJitter(self) -> None:
        """
        Preserve exact schedules and reject conflicting explicit delays.

        Returns
        -------
        None
            Keep exact trigger times unchanged by scheduler defaults.
        """
        cases = (
            ("onceAt", (2030, 1, 1)),
            ("everySeconds", (5,)),
            ("everyMinuteAt", (10,)),
            ("everyMinutesAt", (5, 10)),
            ("hourlyAt", (10,)),
            ("everyHoursAt", (2, 10)),
        )
        for method, arguments in cases:
            with self.subTest(method=method):
                task = _make_task()
                getattr(task, method)(*arguments)
                base = task.entity(random_delay=0)
                inherited = task.entity(random_delay=20)
                now = (
                    datetime(2030, 1, 1, tzinfo=inherited.start_date.tzinfo)
                    if (method == "onceAt")
                    else datetime(2030, 1, 1, tzinfo=inherited.trigger.timezone)
                )
                with patch("apscheduler.triggers.base.random.uniform", return_value=4):
                    self.assertEqual(
                        inherited.trigger.get_next_fire_time(None, now),
                        base.trigger.get_next_fire_time(None, now),
                    )
                self.assertEqual(inherited.random_delay, 0)
                with (
                    patch(
                        "orionis.console.fluent.task.secrets.randbelow",
                        return_value=4,
                    ),
                    self.assertRaises(ValueError),
                ):
                    task.randomDelay(10)

    def testExplicitZeroJitterOverridesSchedulerDefault(self) -> None:
        """
        Keep an explicit zero delay effective when a scheduler default is positive.

        Returns
        -------
        None
            Fire at the configured time without applying inherited jitter.
        """
        task = _make_task()
        task.randomDelay(0)
        task.dailyAt(0)
        entity = task.entity(random_delay=20)
        now = datetime(2030, 1, 1, tzinfo=entity.trigger.timezone)
        self.assertEqual(entity.trigger.get_next_fire_time(None, now), now)
        self.assertEqual(entity.random_delay, 0)

    # -------------------------------------------------------------------------#
    # __init__                                                                 #
    # -------------------------------------------------------------------------#

    def testInitStoresSignature(self):
        """Test that __init__ stores the given signature.

        Calling entity() after configuring a trigger should produce a TaskEntity
        whose signature matches the one passed at construction time.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task(signature="my:cmd")
        task.everySeconds(1)
        entity = task.entity()
        self.assertEqual(entity.signature, "my:cmd")

    def testInitWithNoneArgsDefaultsToEmptyList(self):
        """Test that passing None as args initialises the internal list to empty.

        Ensures that the TaskEntity receives an empty list rather than None
        when no arguments are provided.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task(args=None)
        task.everySeconds(1)
        entity = task.entity()
        self.assertEqual(entity.args, [])

    def testInitWithExplicitArgsList(self):
        """Test that an explicit args list is preserved through to the entity.

        Verifies that arguments passed to the constructor are stored and later
        accessible via entity().

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task(args=["--verbose", "--output=json"])
        task.everySeconds(1)
        entity = task.entity()
        self.assertEqual(entity.args, ["--verbose", "--output=json"])

    def testInitWithPurpose(self):
        """Test that a purpose string passed at construction is stored correctly.

        Verifies the initial purpose value appears in the resulting TaskEntity.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task(purpose="My task purpose")
        task.everySeconds(1)
        entity = task.entity()
        self.assertEqual(entity.purpose, "My task purpose")

    def testInitDefaultCoalesceIsTrue(self):
        """Test that coalesce defaults to True on initialisation.

        Ensures the default coalesce value is propagated to the TaskEntity.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.everySeconds(1)
        entity = task.entity()
        self.assertTrue(entity.coalesce)

    def testInitDefaultMaxInstancesIsOne(self):
        """Test that max_instances defaults to 1 on initialisation.

        Verifies the default concurrency limit is preserved in the TaskEntity.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.everySeconds(1)
        entity = task.entity()
        self.assertEqual(entity.max_instances, 1)

    # -------------------------------------------------------------------------#
    # entity                                                                   #
    # -------------------------------------------------------------------------#

    def testEntityRaisesValueErrorWithoutTrigger(self):
        """Test that entity() raises ValueError when no trigger has been set.

        Ensures that a task without a scheduling trigger cannot produce a
        valid TaskEntity.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.entity()

    def testEntityRaisesValueErrorWithEmptySignature(self):
        """Test that entity() raises ValueError when the signature is an empty string.

        An empty signature is falsy and should prevent the entity from being built.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task(signature="")
        task.everySeconds(5)
        with self.assertRaises(ValueError):
            task.entity()

    def testEntityReturnsTaskEntityInstance(self):
        """Test that entity() returns a TaskEntity after a trigger has been configured.

        Verifies the return type when both signature and trigger are present.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task(signature="run:cmd")
        task.everySeconds(10)
        entity = task.entity()
        self.assertIsInstance(entity, TaskEntity)

    # -------------------------------------------------------------------------#
    # coalesce                                                                 #
    # -------------------------------------------------------------------------#

    def testCoalesceDefaultIsTrueInEntity(self):
        """Test that coalesce is True by default in the produced TaskEntity.

        Ensures baseline behaviour without calling coalesce() explicitly.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.everySeconds(1)
        self.assertTrue(task.entity().coalesce)

    def testCoalesceSetFalse(self):
        """Test that coalesce(False) correctly sets the coalesce flag to False.

        Verifies that the TaskEntity reflects the updated coalesce configuration.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.everySeconds(1)
        task.coalesce(coalesce=False)
        self.assertFalse(task.entity().coalesce)

    def testCoalesceReturnsSelf(self):
        """Test that coalesce() returns the Task instance for method chaining.

        Ensures the fluent interface is maintained.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.coalesce(coalesce=True)
        self.assertIs(result, task)

    # -------------------------------------------------------------------------#
    # misfireGraceTime                                                         #
    # -------------------------------------------------------------------------#

    def testMisfireGraceTimeValidSeconds(self):
        """Test that misfireGraceTime() accepts a valid positive integer.

        Verifies that the grace period is stored and reflected in the entity.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.misfireGraceTime(120)
        task.everySeconds(1)
        entity = task.entity()
        self.assertEqual(entity.misfire_grace_time, 120)

    def testMisfireGraceTimeInvalidZeroRaisesError(self):
        """Test that misfireGraceTime(0) raises a ValueError.

        Zero is not a positive integer and must be rejected.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.misfireGraceTime(0)

    def testMisfireGraceTimeNegativeRaisesError(self):
        """Test that a negative value for misfireGraceTime raises a ValueError.

        Negative integers are invalid for a grace period.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.misfireGraceTime(-5)

    def testMisfireGraceTimeNonIntegerRaisesError(self):
        """Test that a non-integer value for misfireGraceTime raises a ValueError.

        Only integer types are accepted for the misfire grace period.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.misfireGraceTime(30.5)

    def testMisfireGraceTimeReturnsSelf(self):
        """Test that misfireGraceTime() returns the Task instance for chaining.

        Ensures the fluent builder interface is correctly maintained.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.misfireGraceTime(60)
        self.assertIs(result, task)

    # -------------------------------------------------------------------------#
    # purpose                                                                  #
    # -------------------------------------------------------------------------#

    def testPurposeValidString(self):
        """Test that purpose() accepts a valid non-empty string.

        Verifies the purpose is stored and reflected in the TaskEntity.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.purpose("Runs nightly cleanup")
        task.everySeconds(1)
        entity = task.entity()
        self.assertEqual(entity.purpose, "Runs nightly cleanup")

    def testPurposeStripsWhitespace(self):
        """Test that purpose() strips surrounding whitespace from the value.

        Ensures the stored purpose is a clean string.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.purpose("  Runs cleanup  ")
        task.everySeconds(1)
        entity = task.entity()
        self.assertEqual(entity.purpose, "Runs cleanup")

    def testPurposeEmptyStringRaisesError(self):
        """Test that purpose() raises ValueError for an empty string.

        An empty or blank purpose is not meaningful and must be rejected.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.purpose("")

    def testPurposeWhitespaceOnlyRaisesError(self):
        """Test that purpose() raises ValueError for a whitespace-only string.

        A string consisting only of spaces does not constitute a valid purpose.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.purpose("   ")

    def testPurposeNonStringRaisesError(self):
        """Test that purpose() raises ValueError for a non-string argument.

        Only strings are valid for the purpose field.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.purpose(123)

    def testPurposeReturnsSelf(self):
        """Test that purpose() returns the Task instance for method chaining.

        Ensures the fluent builder interface is correctly maintained.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.purpose("Testing")
        self.assertIs(result, task)

    # -------------------------------------------------------------------------#
    # startDate   / endDate                                                    #
    # -------------------------------------------------------------------------#

    def testStartDateValidComponentsStoresDatetime(self):
        """Test that startDate() accepts valid integer components and stores a datetime.

        Verifies the resulting entity's start_date matches all given components.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.startDate(2030, 6, 15, 8, 30, 0)
        task.everySeconds(1)
        entity = task.entity()
        self.assertIsInstance(entity.start_date, datetime)
        self.assertEqual(entity.start_date.year, 2030)
        self.assertEqual(entity.start_date.month, 6)
        self.assertEqual(entity.start_date.day, 15)
        self.assertEqual(entity.start_date.hour, 8)
        self.assertEqual(entity.start_date.minute, 30)
        self.assertEqual(entity.start_date.second, 0)

    def testStartDateDefaultsOptionalComponentsToZero(self):
        """Test that startDate() defaults hour, minute, and second to zero.

        When only year, month, and day are supplied, the time components
        should each default to zero.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.startDate(2030, 1, 1)
        task.everySeconds(1)
        entity = task.entity()
        self.assertEqual(entity.start_date.hour, 0)
        self.assertEqual(entity.start_date.minute, 0)
        self.assertEqual(entity.start_date.second, 0)

    def testStartDateInvalidYearTypeRaisesTypeError(self):
        """Test that startDate() raises TypeError when year is not an integer.

        Non-integer year values must be rejected.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(TypeError):
            task.startDate("2030", 1, 1)

    def testStartDateInvalidHourRaisesValueError(self):
        """Test that startDate() raises ValueError for hour outside [0, 23].

        An hour of 24 is not valid.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.startDate(2030, 1, 1, hour=24)

    def testStartDateInvalidMinuteRaisesValueError(self):
        """Test that startDate() raises ValueError for minute outside [0, 59].

        A minute of 60 is not valid.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.startDate(2030, 1, 1, minute=60)

    def testStartDateInvalidSecondRaisesValueError(self):
        """Test that startDate() raises ValueError for second outside [0, 59].

        A second of 60 is not valid.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.startDate(2030, 1, 1, second=60)

    def testStartDateReturnsSelf(self):
        """Test that startDate() returns the Task instance for chaining.

        Ensures the fluent builder interface is correctly maintained.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.startDate(2030, 1, 1)
        self.assertIs(result, task)

    def testEndDateValidComponentsStoresDatetime(self):
        """Test that endDate() accepts valid integer components and stores a datetime.

        Verifies the resulting entity's end_date matches all given components.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.endDate(2030, 12, 31, 23, 59, 59)
        task.everySeconds(1)
        entity = task.entity()
        self.assertIsInstance(entity.end_date, datetime)
        self.assertEqual(entity.end_date.year, 2030)
        self.assertEqual(entity.end_date.month, 12)
        self.assertEqual(entity.end_date.day, 31)
        self.assertEqual(entity.end_date.hour, 23)
        self.assertEqual(entity.end_date.minute, 59)
        self.assertEqual(entity.end_date.second, 59)

    def testEndDateDefaultsOptionalComponentsToZero(self):
        """Test that endDate() defaults hour, minute, and second to zero.

        When only year, month, and day are supplied, the time components
        should each default to zero.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.endDate(2030, 12, 31)
        task.everySeconds(1)
        entity = task.entity()
        self.assertEqual(entity.end_date.hour, 0)
        self.assertEqual(entity.end_date.minute, 0)
        self.assertEqual(entity.end_date.second, 0)

    def testEndDateInvalidMonthTypeRaisesTypeError(self):
        """Test that endDate() raises TypeError when month is not an integer.

        Non-integer month values must be rejected.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(TypeError):
            task.endDate(2030, "12", 31)

    def testEndDateInvalidHourRaisesValueError(self):
        """Test that endDate() raises ValueError for hour outside [0, 23].

        An hour of 24 is not valid.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.endDate(2030, 12, 31, hour=24)

    def testEndDateInvalidMinuteRaisesValueError(self):
        """Test that endDate() raises ValueError for minute outside [0, 59].

        A minute of 60 is not valid.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.endDate(2030, 12, 31, minute=60)

    def testEndDateInvalidSecondRaisesValueError(self):
        """Test that endDate() raises ValueError for second outside [0, 59].

        A second of 60 is not valid.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.endDate(2030, 12, 31, second=60)

    def testEndDateReturnsSelf(self):
        """Test that endDate() returns the Task instance for chaining.

        Ensures the fluent builder interface is correctly maintained.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.endDate(2030, 12, 31)
        self.assertIs(result, task)

    # -------------------------------------------------------------------------#
    # randomDelay                                                              #
    # -------------------------------------------------------------------------#

    def testRandomDelayZeroDisablesJitter(self):
        """Test that randomDelay(0) sets the internal delay to zero.

        Verifies that zero is accepted and the entity reflects no jitter.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.randomDelay(0)
        task.everyMinutes(1)
        entity = task.entity()
        self.assertEqual(entity.random_delay, 0)

    def testRandomDelayValidPositiveInt(self):
        """Test that randomDelay() accepts a value between 1 and 120.

        Ensures a random delay in range is stored (as a value ≥ 1).

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.randomDelay(60)
        self.assertIs(result, task)

    def testRandomDelayNegativeRaisesError(self):
        """Test that randomDelay() raises ValueError for a negative value.

        Negative values are outside the valid [0, 120] range.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.randomDelay(-1)

    def testRandomDelayAbove120RaisesError(self):
        """Test that randomDelay() raises ValueError for values above 120.

        Values greater than 120 are outside the permitted range.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.randomDelay(121)

    def testRandomDelayNonIntegerRaisesError(self):
        """Test that randomDelay() raises ValueError for non-integer types.

        Floats and other non-integer types must be rejected.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.randomDelay(10.5)

    def testRandomDelayReturnsSelf(self):
        """Test that randomDelay() returns the Task instance for chaining.

        Ensures the fluent builder interface is correctly maintained.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.randomDelay(10)
        self.assertIs(result, task)

    # -------------------------------------------------------------------------#
    # maxInstances                                                             #
    # -------------------------------------------------------------------------#

    def testMaxInstancesValidPositiveInt(self):
        """Test that maxInstances() accepts a positive integer.

        Verifies the value is stored and accessible through the TaskEntity.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.maxInstances(3)
        task.everySeconds(1)
        entity = task.entity()
        self.assertEqual(entity.max_instances, 3)

    def testMaxInstancesZeroRaisesError(self):
        """Test that maxInstances(0) raises a ValueError.

        Zero concurrent instances is invalid.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.maxInstances(0)

    def testMaxInstancesNegativeRaisesError(self):
        """Test that a negative maxInstances value raises a ValueError.

        Negative instance counts are not meaningful.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.maxInstances(-2)

    def testMaxInstancesReturnsSelf(self):
        """Test that maxInstances() returns the Task instance for chaining.

        Ensures the fluent builder interface is correctly maintained.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.maxInstances(5)
        self.assertIs(result, task)

    # -------------------------------------------------------------------------#
    # on                                                                       #
    # -------------------------------------------------------------------------#

    def testOnRegistersCallbackForEvent(self):
        """Test that on() registers a callback for a given TaskEvent.

        Verifies that after calling on(), the listener is present in the entity.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        callback = MagicMock()
        task.on(TaskEvent.ADDED, callback)
        task.everySeconds(1)
        entity = task.entity()
        registered_callbacks = [cb for _, cb in entity.listeners]
        self.assertIn(callback, registered_callbacks)

    def testOnInvalidEventRaisesTypeError(self):
        """Test that on() raises TypeError when the event is not a TaskEvent.

        Passing a string or integer instead of a TaskEvent must be rejected.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(TypeError):
            task.on("added", lambda: None)

    def testOnNonCallableCallbackRaisesTypeError(self):
        """Test that on() raises TypeError when the callback is not callable.

        A non-callable value such as a string must be rejected.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(TypeError):
            task.on(TaskEvent.EXECUTED, "not_a_callable")

    def testOnReturnsSelf(self):
        """Test that on() returns the Task instance for method chaining.

        Ensures the fluent builder interface is correctly maintained.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.on(TaskEvent.ERROR, lambda: None)
        self.assertIs(result, task)

    def testOnMultipleEventsRegistered(self):
        """Test that multiple calls to on() accumulate all registered listeners.

        Verifies that each registered (event, callback) pair is preserved.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        cb1, cb2 = MagicMock(), MagicMock()
        task.on(TaskEvent.ADDED, cb1)
        task.on(TaskEvent.EXECUTED, cb2)
        task.everySeconds(1)
        entity = task.entity()
        self.assertEqual(len(entity.listeners), 2)

    # -------------------------------------------------------------------------#
    # registerListener                                                         #
    # -------------------------------------------------------------------------#

    def testRegisterListenerWithInstanceReturnsSelf(self):
        """Test that registerListener() accepts a BaseTaskListener subclass instance.

        Verifies the method does not raise and returns self for chaining.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        listener = _ConcreteListener()
        result = task.registerListener(listener)
        self.assertIs(result, task)

    def testRegisterListenerInvalidTypeRaisesTypeError(self):
        """Test that registerListener() raises TypeError for non-BaseTaskListener types.

        Passing an arbitrary object must be rejected with a TypeError.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(TypeError):
            task.registerListener(object())

    def testRegisterListenerClassDirectlyRaisesTypeError(self):
        """Test that registerListener() raises TypeError when passed a class directly.

        The reverted implementation only accepts instances of BaseTaskListener;
        passing the class itself must be rejected.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(TypeError):
            task.registerListener(_ConcreteListener)

    def testRegisterListenerRegistersCallableMethods(self):
        """Test that registerListener() registers callable listener methods as handlers.

        Verifies that a listener method (e.g., onTaskAdded) is mapped to its
        corresponding TaskEvent and added to the internal listeners collection.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """

        class _CountingListener(BaseTaskListener):
            """Accept task-added and task-executed events."""

            def onTaskAdded(self, event):
                """Accept the task-added event in the test listener.

                Parameters
                ----------
                event : object
                    Notification emitted when a task is added.

                Returns
                -------
                None
                    No return value.
                """

        task = _make_task()
        listener = _CountingListener()
        task.registerListener(listener)
        task.everySeconds(1)
        entity = task.entity()
        registered_events = [ev for ev, _ in entity.listeners]
        self.assertIn(TaskEvent.ADDED, registered_events)

    def testRegisterListenerRegistersAllMappedEvents(self):
        """Test that registerListener() registers all overridden listener methods.

        A listener that overrides multiple handler methods should have each
        method mapped to its corresponding TaskEvent in the entity's listeners.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """

        class _FullListener(BaseTaskListener):
            """Accept task-added and task-executed events."""

            def onTaskAdded(self, event):
                """Accept the task-added event in the test listener.

                Parameters
                ----------
                event : object
                    Notification emitted when a task is added.

                Returns
                -------
                None
                    No return value.
                """

            def onTaskExecuted(self, event):
                """Accept the task-executed event in the test listener.

                Parameters
                ----------
                event : object
                    Notification emitted after the scheduled task runs.

                Returns
                -------
                None
                    No return value.
                """

            def onTaskError(self, event):
                """Accept the task-error event in the test listener.

                Parameters
                ----------
                event : object
                    Notification containing the task execution error.

                Returns
                -------
                None
                    No return value.
                """

        task = _make_task()
        task.registerListener(_FullListener())
        task.everySeconds(1)
        entity = task.entity()
        registered_events = [ev for ev, _ in entity.listeners]
        self.assertIn(TaskEvent.ADDED, registered_events)
        self.assertIn(TaskEvent.EXECUTED, registered_events)
        self.assertIn(TaskEvent.ERROR, registered_events)

    def testRegisterListenerNonBaseListenerInstanceRaisesTypeError(self):
        """Test that registerListener() rejects non-base task listeners.

        Even a duck-typed object with the right methods must be rejected
        if it does not inherit from BaseTaskListener.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """

        class _FakeListener:
            """Provide ``onTaskAdded`` on the ``_FakeListener`` fixture."""

            def onTaskAdded(self, event):
                """Accept the task-added event in the test listener.

                Parameters
                ----------
                event : object
                    Notification emitted when a task is added.

                Returns
                -------
                None
                    No return value.
                """

        task = _make_task()
        with self.assertRaises(TypeError):
            task.registerListener(_FakeListener())

    # -------------------------------------------------------------------------#
    # onceAt                                                                   #
    # -------------------------------------------------------------------------#

    def testOnceAtValidComponentsReturnsTrue(self):
        """Test that onceAt() with valid integer components returns True.

        Verifies the basic success path for one-time task scheduling.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.onceAt(2030, 6, 15, 10, 30, 0)
        self.assertTrue(result)

    def testOnceAtSetsDateTrigger(self):
        """Test that onceAt() configures a DateTrigger in the resulting entity.

        Verifies the correct trigger type is used for one-time execution.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.onceAt(2030, 6, 15, 10, 0, 0)
        entity = task.entity()
        self.assertIsInstance(entity.trigger, DateTrigger)

    def testOnceAtSetsMaxInstancesToOne(self):
        """Test that onceAt() forces max_instances to 1.

        Ensures a one-time task can only have a single concurrent instance.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.maxInstances(5)
        task.onceAt(2030, 6, 15, 10, 0, 0)
        entity = task.entity()
        self.assertEqual(entity.max_instances, 1)

    def testOnceAtSetsStartAndEndDateToSameValue(self):
        """Test that onceAt() sets start_date and end_date to the same datetime.

        A one-time execution has identical start and end boundaries.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.onceAt(2030, 6, 15, 10, 0, 0)
        entity = task.entity()
        self.assertEqual(entity.start_date, entity.end_date)

    def testOnceAtDefaultsOptionalComponentsToZero(self):
        """Test that onceAt() defaults hour, minute, and second to zero.

        When only year, month, and day are given, the time defaults to midnight.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.onceAt(2030, 1, 1)
        entity = task.entity()
        self.assertEqual(entity.start_date.hour, 0)
        self.assertEqual(entity.start_date.minute, 0)
        self.assertEqual(entity.start_date.second, 0)

    def testOnceAtInvalidYearTypeRaisesTypeError(self):
        """Test that onceAt() raises TypeError when year is not an integer.

        Non-integer date components must be rejected.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(TypeError):
            task.onceAt("2030", 1, 1)

    def testOnceAtInvalidHourRaisesValueError(self):
        """Test that onceAt() raises ValueError for hour outside [0, 23].

        An hour of 24 is not valid.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.onceAt(2030, 1, 1, hour=24)

    def testOnceAtWithRandomDelayRaisesValueError(self):
        """Test that onceAt() raises ValueError when a random delay has been set.

        A one-time execution cannot use jitter since it has a fixed run date.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        # Force a non-zero random delay directly to avoid flakiness
        # (randomDelay(n) uses secrets.randbelow which can return 0)
        task._Task__random_delay = 5  # type: ignore[attr-defined]
        with self.assertRaises(ValueError):
            task.onceAt(2030, 6, 15, 10, 0, 0)

    # -------------------------------------------------------------------------#
    # everySeconds                                                             #
    # -------------------------------------------------------------------------#

    def testEverySecondsValidReturnsTrue(self):
        """Test that everySeconds() with a positive integer returns True.

        Verifies the success path for seconds-based interval scheduling.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.everySeconds(30)
        self.assertTrue(result)

    def testEverySecondsSetsIntervalTrigger(self):
        """Test that everySeconds() configures an IntervalTrigger.

        Ensures the correct trigger type is used for seconds-based intervals.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.everySeconds(10)
        entity = task.entity()
        self.assertIsInstance(entity.trigger, IntervalTrigger)

    def testEverySecondsOneSetsDetailsCorrectly(self):
        """Test that everySeconds(1) sets the details to 'Every second'.

        Verifies the singular form is used when interval is exactly one second.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.everySeconds(1)
        entity = task.entity()
        self.assertEqual(entity.details, "Every second")

    def testEverySecondsMultipleSetsDetailsCorrectly(self):
        """Test that everySeconds(N) sets the details to 'Every N seconds'.

        Verifies the plural form is used when the interval is more than one second.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.everySeconds(15)
        entity = task.entity()
        self.assertEqual(entity.details, "Every 15 seconds")

    def testEverySecondsZeroRaisesValueError(self):
        """Test that everySeconds(0) raises a ValueError.

        Zero is not a positive integer and must be rejected.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.everySeconds(0)

    def testEverySecondsNegativeRaisesValueError(self):
        """Test that a negative value for everySeconds raises a ValueError.

        Negative intervals are not valid.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.everySeconds(-5)

    def testEverySecondsWithRandomDelayRaisesValueError(self):
        """Test that everySeconds() raises ValueError when random delay is active.

        Second-based intervals do not support jitter and must reject the combination.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with patch(
            "orionis.console.fluent.task.secrets.randbelow",
            return_value=5,
        ):
            task.randomDelay(5)
        with self.assertRaises(ValueError):
            task.everySeconds(10)

    # -------------------------------------------------------------------------#
    # Delegation helpers (everyFiveSeconds, everyTenSeconds …)                 #
    # -------------------------------------------------------------------------#

    def testEveryFiveSecondsDelegatesToEverySeconds(self):
        """Test that everyFiveSeconds() results in a 5-second IntervalTrigger.

        Verifies the delegation produces the expected trigger and returns True.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.everyFiveSeconds()
        self.assertTrue(result)
        entity = task.entity()
        self.assertIsInstance(entity.trigger, IntervalTrigger)

    def testEveryFiftyFiveSecondsDelegatesToEverySeconds(self):
        """Test that everyFiftyFiveSeconds() results in a 55-second IntervalTrigger.

        Verifies the upper-bound delegation helper works correctly.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.everyFiftyFiveSeconds()
        self.assertTrue(result)
        entity = task.entity()
        self.assertEqual(entity.details, "Every 55 seconds")

    # -------------------------------------------------------------------------#
    # everyMinutes   / everyMinuteAt   / everyMinutesAt                        #
    # -------------------------------------------------------------------------#

    def testEveryMinutesValidReturnsTrue(self):
        """Test that everyMinutes() with a positive integer returns True.

        Verifies the basic success path for minutes-based interval scheduling.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.everyMinutes(5)
        self.assertTrue(result)

    def testEveryMinutesZeroRaisesValueError(self):
        """Test that everyMinutes(0) raises a ValueError.

        Zero is not a positive integer and must be rejected.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.everyMinutes(0)

    def testEveryMinuteAtValidSecondReturnsTrue(self):
        """Test that everyMinuteAt() with a valid second (0-59) returns True.

        Verifies the basic success path for per-minute cron-based scheduling.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.everyMinuteAt(30)
        self.assertTrue(result)

    def testEveryMinuteAtSetsCronTrigger(self):
        """Test that everyMinuteAt() configures a CronTrigger.

        Verifies the correct trigger type is selected for this schedule type.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.everyMinuteAt(0)
        entity = task.entity()
        self.assertIsInstance(entity.trigger, CronTrigger)

    def testEveryMinuteAtInvalidSecondRaisesValueError(self):
        """Test that everyMinuteAt() raises ValueError for second outside [0, 59].

        60 is not a valid second value and must be rejected.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.everyMinuteAt(60)

    def testEveryMinutesAtValidReturnsTrue(self):
        """Test that everyMinutesAt() with valid minutes and seconds returns True.

        Verifies the success path for the every-N-minutes at specific-second schedule.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.everyMinutesAt(10, 30)
        self.assertTrue(result)

    def testEveryMinutesAtInvalidMinutesRaisesValueError(self):
        """Test that everyMinutesAt() raises ValueError for non-positive minutes.

        Zero and negatives are invalid interval values.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.everyMinutesAt(0, 0)

    def testEveryMinutesAtInvalidSecondsRaisesValueError(self):
        """Test that everyMinutesAt() raises ValueError for seconds outside [0, 59].

        60 is not a valid second value.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.everyMinutesAt(5, 60)

    # -------------------------------------------------------------------------#
    # hourly   / hourlyAt                                                      #
    # -------------------------------------------------------------------------#

    def testHourlyReturnsTrue(self):
        """Test that hourly() returns True.

        Verifies the basic success path for hourly scheduling.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.hourly()
        self.assertTrue(result)

    def testHourlySetsIntervalTrigger(self):
        """Test that hourly() configures an IntervalTrigger.

        Verifies the correct trigger type is used for hourly execution.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.hourly()
        entity = task.entity()
        self.assertIsInstance(entity.trigger, IntervalTrigger)

    def testHourlyAtValidMinuteSecondReturnsTrue(self):
        """Test that hourlyAt() with valid minute and second returns True.

        Verifies the success path for scheduling at a specific time within the hour.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.hourlyAt(30, 0)
        self.assertTrue(result)

    def testHourlyAtSetsCronTrigger(self):
        """Test that hourlyAt() configures a CronTrigger.

        IntervalTrigger does not accept minute/second positioning, so a
        CronTrigger is used to fire at the correct minute:second each hour.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.hourlyAt(15, 30)
        entity = task.entity()
        self.assertIsInstance(entity.trigger, CronTrigger)

    def testHourlyAtInvalidMinuteRaisesValueError(self):
        """Test that hourlyAt() raises ValueError for minute outside [0, 59].

        60 is not a valid minute value.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.hourlyAt(60)

    def testHourlyAtInvalidSecondRaisesValueError(self):
        """Test that hourlyAt() raises ValueError for second outside [0, 59].

        60 is not a valid second value.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.hourlyAt(0, 60)

    def testHourlyAtNonIntegerRaisesTypeError(self):
        """Test that hourlyAt() raises TypeError when minute is not an integer.

        Only integer types are accepted for minute and second parameters.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(TypeError):
            task.hourlyAt(30.5)

    # -------------------------------------------------------------------------#
    # everyHours   / everyHoursAt                                              #
    # -------------------------------------------------------------------------#

    def testEveryHoursValidReturnsTrue(self):
        """Test that everyHours() with a positive integer returns True.

        Verifies the basic success path for multi-hour interval scheduling.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.everyHours(6)
        self.assertTrue(result)

    def testEveryHoursZeroRaisesValueError(self):
        """Test that everyHours(0) raises a ValueError.

        Zero is not a positive integer and must be rejected.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.everyHours(0)

    def testEveryHoursAtValidReturnsTrue(self):
        """Test that everyHoursAt() with valid parameters returns True.

        Verifies the success path for scheduling every N hours at a given time.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.everyHoursAt(4, 30, 0)
        self.assertTrue(result)

    def testEveryHoursAtSetsCronTrigger(self):
        """Test that everyHoursAt() configures a CronTrigger.

        CronTrigger is used instead of IntervalTrigger because the latter
        does not accept minute/second positioning parameters.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.everyHoursAt(2, 45, 0)
        entity = task.entity()
        self.assertIsInstance(entity.trigger, CronTrigger)

    def testEveryHoursAtInvalidHourRaisesValueError(self):
        """Test that everyHoursAt() raises ValueError for non-positive hours.

        Zero hours is invalid.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.everyHoursAt(0, 0)

    def testEveryHoursAtInvalidMinuteRaisesValueError(self):
        """Test that everyHoursAt() raises ValueError for minute outside [0, 59].

        60 is not a valid minute value.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.everyHoursAt(1, 60)

    def testEveryOddHoursSetsCronTrigger(self):
        """Test that everyOddHours() configures a CronTrigger for odd hours.

        Verifies the correct trigger type and that the method returns True.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.everyOddHours()
        self.assertTrue(result)
        entity = task.entity()
        self.assertIsInstance(entity.trigger, CronTrigger)

    def testEveryEvenHoursSetsCronTrigger(self):
        """Test that everyEvenHours() configures a CronTrigger for even hours.

        Verifies the correct trigger type and that the method returns True.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.everyEvenHours()
        self.assertTrue(result)
        entity = task.entity()
        self.assertIsInstance(entity.trigger, CronTrigger)

    # -------------------------------------------------------------------------#
    # daily   / dailyAt                                                        #
    # -------------------------------------------------------------------------#

    def testDailyReturnsTrue(self):
        """Test that daily() returns True.

        Verifies the basic success path for daily scheduling.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.daily()
        self.assertTrue(result)

    def testDailySetsCronTrigger(self):
        """Test that daily() configures a CronTrigger.

        Verifies midnight-based daily scheduling uses the correct trigger type.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.daily()
        entity = task.entity()
        self.assertIsInstance(entity.trigger, CronTrigger)

    def testDailyAtValidHourReturnsTrue(self):
        """Test that dailyAt() with a valid hour returns True.

        Verifies the success path for daily scheduling at a specific time.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.dailyAt(9, 30, 0)
        self.assertTrue(result)

    def testDailyAtInvalidHourRaisesValueError(self):
        """Test that dailyAt() raises ValueError for hour outside [0, 23].

        24 is not a valid hour value.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.dailyAt(24)

    def testDailyAtInvalidMinuteRaisesValueError(self):
        """Test that dailyAt() raises ValueError for minute outside [0, 59].

        60 is not a valid minute value.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.dailyAt(10, 60)

    # -------------------------------------------------------------------------#
    # everyDays   / everyDaysAt                                                #
    # -------------------------------------------------------------------------#

    def testEveryDaysValidReturnsTrue(self):
        """Test that everyDays() with a positive integer returns True.

        Verifies the success path for multi-day interval scheduling.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.everyDays(3)
        self.assertTrue(result)

    def testEveryDaysZeroRaisesValueError(self):
        """Test that everyDays(0) raises a ValueError.

        Zero is not a positive integer and must be rejected.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.everyDays(0)

    def testEveryDaysAtValidReturnsTrue(self):
        """Test that everyDaysAt() with valid parameters returns True.

        Verifies the success path for scheduling every N days at a specific time.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.everyDaysAt(2, 8, 0, 0)
        self.assertTrue(result)

    # -------------------------------------------------------------------------#
    # Day-of-week scheduling                                                   #
    # -------------------------------------------------------------------------#

    def testWeeklyClockValidation(self) -> None:
        """
        Apply the same clock limits to each weekday before trigger creation.

        Returns
        -------
        None
            Check both boundary times and reject noninteger clock fields.
        """
        days = (
            "Monday",
            "Tuesday",
            "Wednesday",
            "Thursday",
            "Friday",
            "Saturday",
            "Sunday",
        )
        for day in days:
            for clock in ((0, 0, 0), (23, 59, 59)):
                with self.subTest(day=day, clock=clock):
                    self.assertTrue(getattr(_make_task(), f"every{day}At")(*clock))
            for index, upper in enumerate((24, 60, 60)):
                for value in (-1, upper, True, False, "9", None, 1.5):
                    fields = [0, 0, 0]
                    fields[index] = value
                    with (
                        self.subTest(day=day, fields=fields),
                        self.assertRaises(ValueError),
                    ):
                        getattr(_make_task(), f"every{day}At")(*fields)

    def testIntervalRejectsBooleans(self) -> None:
        """
        Reject booleans even when another interval field is positive.

        Returns
        -------
        None
            Validate the general interval and its unit-specific shortcuts.
        """
        for unit in ("seconds", "minutes", "hours", "days", "weeks"):
            for flag in (True, False):
                with self.subTest(unit=unit, flag=flag):
                    with self.assertRaises(ValueError):
                        getattr(_make_task(), f"every{unit.capitalize()}")(flag)
                    with self.assertRaises(ValueError):
                        _make_task().every(**{"weeks": 1, "days": 1, unit: flag})

    def testEveryMondayAtValidReturnsTrue(self):
        """Test that everyMondayAt() with a valid hour returns True.

        Verifies the success path for Monday-specific cron scheduling.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.everyMondayAt(9)
        self.assertTrue(result)

    def testEveryMondayAtInvalidHourRaisesValueError(self):
        """Test that everyMondayAt() raises ValueError for hour outside [0, 23].

        24 is invalid and must be rejected.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.everyMondayAt(24)

    def testEverySundayAtSetsCronTrigger(self):
        """Test that everySundayAt() configures a CronTrigger.

        Verifies that day-specific scheduling uses the correct trigger type.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.everySundayAt(12)
        entity = task.entity()
        self.assertIsInstance(entity.trigger, CronTrigger)

    # -------------------------------------------------------------------------#
    # weekly   / everyWeeks                                                    #
    # -------------------------------------------------------------------------#

    def testWeeklyReturnsTrue(self):
        """Test that weekly() returns True.

        Verifies the basic success path for weekly scheduling.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.weekly()
        self.assertTrue(result)

    def testWeeklySetsCronTrigger(self):
        """Test that weekly() configures a CronTrigger.

        Verifies weekly scheduling (every Sunday) uses the correct trigger type.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.weekly()
        entity = task.entity()
        self.assertIsInstance(entity.trigger, CronTrigger)

    def testEveryWeeksValidReturnsTrue(self):
        """Test that everyWeeks() with a positive integer returns True.

        Verifies the success path for multi-week interval scheduling.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.everyWeeks(2)
        self.assertTrue(result)

    def testEveryWeeksZeroRaisesValueError(self):
        """Test that everyWeeks(0) raises a ValueError.

        Zero is not a positive integer and must be rejected.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.everyWeeks(0)

    # -------------------------------------------------------------------------#
    # every                                                                    #
    # -------------------------------------------------------------------------#

    def testEveryAllZeroRaisesValueError(self):
        """Test that every() raises ValueError when all interval parameters are zero.

        At least one parameter must be greater than zero.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.every(weeks=0, days=0, hours=0, minutes=0, seconds=0)

    def testEveryWithSecondsOnlyReturnsTrue(self):
        """Test that every() returns True when only seconds are specified.

        Verifies the success path for a simple every-N-seconds custom interval.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.every(seconds=45)
        self.assertTrue(result)

    def testEveryWithMultipleIntervalsReturnsTrue(self):
        """Test that every() returns True with multiple non-zero interval parameters.

        Verifies the composite interval schedule is configured correctly.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.every(days=1, hours=2, minutes=30)
        self.assertTrue(result)

    def testEveryWithNegativeValueRaisesValueError(self):
        """Test that every() raises ValueError when any parameter is negative.

        Negative interval values are not valid.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.every(seconds=-10)

    def testEverySetsIntervalTrigger(self):
        """Test that every() configures an IntervalTrigger.

        Verifies the correct trigger type is used for custom intervals.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.every(minutes=15)
        entity = task.entity()
        self.assertIsInstance(entity.trigger, IntervalTrigger)

    # -------------------------------------------------------------------------#
    # cron                                                                     #
    # -------------------------------------------------------------------------#

    def testCronWithHourFieldReturnsTrue(self):
        """Test that cron() with a valid hour field returns True.

        Verifies the success path for cron-based scheduling with a single field.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.cron(hour="9")
        self.assertTrue(result)

    def testCronSetsCronTrigger(self):
        """Test that cron() configures a CronTrigger.

        Verifies the correct trigger type is used for cron-expression scheduling.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        task.cron(hour="0", minute="30")
        entity = task.entity()
        self.assertIsInstance(entity.trigger, CronTrigger)

    def testCronAllNoneRaisesValueError(self):
        """Test that cron() raises ValueError when all fields are None.

        At least one cron field must be provided.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        with self.assertRaises(ValueError):
            task.cron()

    def testCronWithDayOfWeekFieldReturnsTrue(self):
        """Test that cron() with only day_of_week specified returns True.

        Verifies that a single field is sufficient for a valid cron schedule.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = _make_task()
        result = task.cron(day_of_week="mon-fri")
        self.assertTrue(result)

    # -------------------------------------------------------------------------#
    # Method chaining end-to-end                                               #
    # -------------------------------------------------------------------------#

    def testFluentChainConfiguresEntityCorrectly(self):
        """Test a full fluent chain produces a correctly configured TaskEntity.

        Verifies that multiple builder methods can be chained and all
        configured values appear in the resulting TaskEntity.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        task = (
            _make_task(signature="chain:test")
            .purpose("Chained task")
            .coalesce(coalesce=False)
            .misfireGraceTime(30)
            .maxInstances(2)
            .startDate(2030, 6, 1, 8, 0, 0)
            .endDate(2030, 12, 31, 23, 59, 59)
        )
        task.daily()
        entity = task.entity()

        self.assertEqual(entity.signature, "chain:test")
        self.assertEqual(entity.purpose, "Chained task")
        self.assertFalse(entity.coalesce)
        self.assertEqual(entity.misfire_grace_time, 30)
        self.assertEqual(entity.max_instances, 2)
        self.assertIsNotNone(entity.start_date)
        self.assertEqual(entity.start_date.year, 2030)
        self.assertEqual(entity.start_date.month, 6)
        self.assertIsNotNone(entity.end_date)
        self.assertEqual(entity.end_date.year, 2030)
        self.assertEqual(entity.end_date.month, 12)
        self.assertIsInstance(entity.trigger, CronTrigger)
