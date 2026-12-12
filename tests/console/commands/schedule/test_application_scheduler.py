# ruff: noqa: PT009
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Verify that an application can schedule its own registered command."""

from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock
from orionis.console.base import BaseScheduler
from orionis.console.core.commands import CORE_COMMANDS
from orionis.console.tasks.schedule import Schedule
from orionis.test import TestCase

if TYPE_CHECKING:
    from orionis.console.contracts import ISchedule


class _ApplicationScheduler(BaseScheduler):
    """Declare a recurring task for a command supplied by an application."""

    def tasks(self, schedule: ISchedule) -> None:
        """Schedule the fixture command every fifteen seconds.

        Parameters
        ----------
        schedule : ISchedule
            Registry of application tasks.

        Returns
        -------
        None
            Register the command and its interval.
        """
        schedule.command("fixture:notify").maxInstances(1).everySeconds(15)


class TestApplicationScheduler(TestCase):
    """Verify the project's scheduled commands resolve in the reactor."""

    async def testConfiguredTasksUseRegisteredCommands(self) -> None:
        """Validate the application task declarations against available commands.

        Returns
        -------
        None
            Assertions verify that the scheduler can describe every task.
        """
        reactor = MagicMock()
        reactor.info = AsyncMock(
            return_value=[
                {"signature": command.signature}
                for command in CORE_COMMANDS
            ] + [{"signature": "fixture:notify"}],
        )
        config = SimpleNamespace(
            store="memory",
            jitter=0,
            max_instances=1,
            misfire_grace_time=30,
            coalesce=True,
        )
        stores = SimpleNamespace(config=config)
        schedule = Schedule(reactor, MagicMock(), stores)

        _ApplicationScheduler().tasks(schedule)
        tasks = await schedule.info()

        self.assertEqual([task["signature"] for task in tasks], ["fixture:notify"])
        reactor.info.assert_awaited_once_with()
