# ruff: noqa: PT009, PT027
# Use the native TestCase assertions for scoped operations.
"""Verify the public Inertia facade and its request lifetime."""

from contextvars import copy_context
from unittest.mock import Mock

from orionis.container.context.manager import ScopeManager
from orionis.inertia import IInertia
from orionis.support.facades import Inertia
from orionis.test import TestCase


class TestInertiaFacade(TestCase):
    """Keep the page renderer local to the request that owns it."""

    async def testRejectsCallsWithoutAPage(self) -> None:
        """Reject page operations in a scope without an Inertia visit.

        Returns
        -------
        None
            Verify that neither a redirect nor resolution creates a renderer.
        """
        async with ScopeManager():
            with self.assertRaisesRegex(RuntimeError, "Inertia"):
                Inertia.redirect("/")
            with self.assertRaisesRegex(RuntimeError, "Inertia"):
                await Inertia.resolve()

    async def testClosingTheScopeRevokesInheritedAccess(self) -> None:
        """Prevent inherited contexts from retaining a pinned page renderer.

        Returns
        -------
        None
            Verify the injection key, scoped identity and lifetime boundary.
        """
        self.assertIs(Inertia.getFacadeAccessor(), IInertia)
        renderer = Mock(spec=IInertia)
        async with ScopeManager() as scope:
            scope[IInertia] = renderer
            await Inertia.pin()
            self.assertIs(await Inertia.resolve(), renderer)
            inherited = copy_context()

        with self.assertRaisesRegex(RuntimeError, "Inertia"):
            inherited.run(Inertia.scopedInstance)
        async with ScopeManager():
            with self.assertRaisesRegex(RuntimeError, "Inertia"):
                Inertia.flash("notice", "Saved")
