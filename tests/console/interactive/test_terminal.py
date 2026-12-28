# ruff: noqa: PT009
# Keep the native assertions of isolated asynchronous unittest cases.
"""
Exercise the Reactor screen and keyboard without dispatching any commands.

Cover resizing, keyboard navigation and confidential form fields.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import unittest
from unittest.mock import patch

from prompt_toolkit.application import create_app_session
from prompt_toolkit.data_structures import Size
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import ColorDepth, DummyOutput
from prompt_toolkit.utils import get_cwidth

from orionis.console.interactive.catalog import Catalog, Entry
from orionis.console.interactive.state import Explorer, Record
from orionis.console.interactive.terminal import Terminal
from orionis.console.interactive.view import render
from orionis.metadata import framework

_RELOAD = "\x1b[15~"
_EXIT = "\x04"


def _screen(
    state: Explorer,
    columns: int = 80,
    rows: int = 24,
    *,
    ascii_only: bool = False,
) -> str:
    """
    Read the actual display text without style information.

    Parameters
    ----------
    state : Explorer
        Current selection and form values.
    columns, rows : int, optional
        Simulated window dimensions.
    ascii_only : bool, optional
        Exercise the fallback for terminals without Unicode.

    Returns
    -------
    str
        Row text including display padding and explicit line breaks.
    """
    fragments = render(state, columns, rows, ascii_only=ascii_only)
    return "".join(text for _, text in fragments)


class TestReactorTerminal(unittest.IsolatedAsyncioTestCase):
    """
    Check terminal interaction with an in-memory input pipe and output sink.

    Inspect rendered text independently of terminal color support.
    """

    async def asyncSetUp(self) -> None:
        """
        Prepare a catalogue with a generator and a reviewed database command.

        Returns
        -------
        None
            Select the first entry without loading any application handlers.
        """
        controller = argparse.ArgumentParser()
        controller.add_argument("name", help="Controller name")
        controller.add_argument("--api", action="store_true")
        controller.add_argument("--token")
        database = argparse.ArgumentParser()
        database.add_argument("--database", "-d")
        names = ("db:wipe", "env", "make:http-controller", "route:list")
        catalog = Catalog(
            {name: Entry(name, "Command description", "core") for name in names},
            arguments={"make:http-controller": controller, "db:wipe": database},
        )
        self.state = Explorer(catalog, "Web", "production", "local")
        await self.state.refresh()

    async def testKeyboardAndReturnToExplorer(self) -> None:
        """
        Prepare a generator with Tab and Space, then reuse the terminal.

        Returns
        -------
        None
            Verify that Enter requests one run and Ctrl+D exits cleanly.
        """
        with (
            create_pipe_input() as pipe,
            create_app_session(input=pipe, output=DummyOutput()),
            patch.dict(os.environ, NO_COLOR="1"),
        ):
            terminal = Terminal(self.state)
            self.assertEqual(terminal.app.color_depth, ColorDepth.DEPTH_1_BIT)
            pipe.send_text("make:http\rOrder\t \r")
            self.assertEqual(await asyncio.wait_for(terminal.interact(), 10), "run")
            self.assertEqual(self.state.signature, "make:http-controller")
            self.assertEqual(self.state.form.tokens(), ["Order", "--api"])
            self.assertFalse(terminal.app.is_running)
            pipe.send_text("\r")
            self.assertTrue(await asyncio.wait_for(terminal.wait(), 10))
            await self.state.reset()
            pipe.send_text(_EXIT)
            self.assertEqual(await asyncio.wait_for(terminal.interact(), 10), "exit")
            self.assertFalse(terminal.app.is_running)
            pipe.send_text(_EXIT)
            self.assertFalse(await asyncio.wait_for(terminal.wait(), 10))

    async def testNavigationShortcutsAndBracketedPaste(self) -> None:
        """
        Navigate with arrow and function keys and paste one quoted invocation.

        Returns
        -------
        None
            Preserve the favorite and compact layout while editing quoted input.
        """
        with (
            create_pipe_input() as pipe,
            create_app_session(input=pipe, output=DummyOutput()),
        ):
            terminal = Terminal(self.state)
            # Down, F4, F2, F5.
            pipe.send_text("\x1b[B\x1bOS\x1bOQ" + _RELOAD)
            self.assertEqual(await asyncio.wait_for(terminal.interact(), 10), "reload")
            self.assertEqual(self.state.favorites, ["env"])
            self.assertTrue(self.state.compact)
            # Bracketed paste, Enter, F7, Enter.
            pipe.send_text(
                '\x1b[200~make:http-controller "Order Detail" --api\x1b[201~'
                "\r\x1b[18~\r",
            )
            self.assertEqual(await asyncio.wait_for(terminal.interact(), 10), "run")
            self.assertTrue(self.state.isolated)
            self.assertEqual(self.state.form.tokens(), ["Order Detail", "--api"])

    async def testExitDuringReview(self) -> None:
        """
        Close Reactor with Ctrl+D even while confirmation has focus.

        Returns
        -------
        None
            Exit without dispatching the selected destructive operation.
        """
        with (
            create_pipe_input() as pipe,
            create_app_session(input=pipe, output=DummyOutput()),
        ):
            terminal = Terminal(self.state)
            pipe.send_text("\r\r\t" + _EXIT)
            self.assertEqual(await asyncio.wait_for(terminal.interact(), 10), "exit")
            self.assertFalse(self.state.history)

    async def testReviewDefaultsToCancel(self) -> None:
        """
        Require an explicit selection to proceed from a destructive review.

        Returns
        -------
        None
            Demonstrate that pressing Enter alone cancels the confirmation.
        """
        with (
            create_pipe_input() as pipe,
            create_app_session(input=pipe, output=DummyOutput()),
        ):
            terminal = Terminal(self.state)
            pipe.send_text("\r\r\r" + _RELOAD)
            self.assertEqual(await asyncio.wait_for(terminal.interact(), 10), "reload")
            self.assertEqual(self.state.modal, "")
            self.assertTrue(self.state.edit)
            pipe.send_text("\r\t\r")
            self.assertEqual(await asyncio.wait_for(terminal.interact(), 10), "run")

    async def testSelectionWithoutColor(self) -> None:
        """
        Distinguish active filters and review choices in a text-only rendering.

        Returns
        -------
        None
            Keep the selected scope and confirmation choice visible without color.
        """
        state = self.state
        self.assertIn("[All 4]", _screen(state, ascii_only=True))
        await state.press("tab")
        self.assertEqual(state.scope, "core")
        self.assertEqual(len(state.rows), len(state.catalog.entries))
        self.assertIn("[Native 4]", _screen(state, ascii_only=True))
        await state.press("text", "db:wipe -d staging")
        await state.press("enter")
        await state.press("enter")
        self.assertEqual(state.modal, "danger")
        cancel = _screen(state, ascii_only=True)
        self.assertIn("Connection: staging", cancel)
        self.assertIn("[Cancel]", cancel)
        compact = _screen(state, 37, 12)
        self.assertIn("All tables, views and types", compact)
        self.assertIn("Connection: staging", compact)
        await state.press("tab")
        self.assertIn("[Continue]", _screen(state, ascii_only=True))

    async def testCannotConfirmWhileReviewIsHidden(self) -> None:
        """
        Block both confirmation shortcuts when resizing hides a review.

        Returns
        -------
        None
            Resume normal confirmation only after the review fits again.
        """
        state = self.state
        await state.press("enter")
        await state.press("enter")
        await state.press("tab")
        output = DummyOutput()
        with (
            create_pipe_input() as pipe,
            create_app_session(input=pipe, output=output),
        ):
            terminal = Terminal(state)
            with patch.object(
                output,
                "get_size",
                return_value=Size(rows=9, columns=32),
            ):
                # Enter and F8 must do nothing. F1 dismisses the review.
                pipe.send_text("\r\x1b[19~\x1bOP" + _EXIT)
                self.assertEqual(
                    await asyncio.wait_for(terminal.interact(), 10),
                    "exit",
                )
            await state.press("enter")
            self.assertEqual(state.modal, "danger")
            pipe.send_text("\x1b[19~")
            self.assertEqual(await asyncio.wait_for(terminal.interact(), 10), "run")

    def testReactorHeader(self) -> None:
        """
        Align the title and version without a decorative logo.

        Returns
        -------
        None
            Check the expanded, compact and narrow terminal headers.
        """
        detail = f"O R I O N I S   v{framework.VERSION}"
        header = _screen(self.state, 120, 30).splitlines()[:4]
        for line in header[:3]:
            self.assertTrue(line.startswith(" █"))
        self.assertEqual(header[3].rstrip(), " " + detail)
        self.state.compact = True
        self.assertTrue(_screen(self.state, 120, 30).startswith(" REACTOR " + detail))
        narrow = _screen(self.state, 37, 12).splitlines()[0]
        self.assertTrue(narrow.startswith(f" REACTOR v{framework.VERSION}"))
        self.assertIn("PRODUCTION", narrow)

    async def testResizePreservesSelectionAndEnvironment(self) -> None:
        """
        Keep the selected row and production label visible across breakpoints.

        Returns
        -------
        None
            Change the pane count without changing the effective command.
        """
        entries = {
            name: Entry(name, "Show a report", "core")
            for name in (f"report:{i:03}" for i in range(80))
        }
        state = Explorer(Catalog(entries), "A" * 140, "production", "local")
        await state.refresh("report:073")
        for columns, rows, dual in (
            (120, 30, True),
            (119, 30, False),
            (120, 29, False),
            (80, 24, False),
            (132, 42, True),
        ):
            with self.subTest(columns=columns, rows=rows):
                screen = _screen(state, columns, rows)
                self.assertIn("PRODUCTION", screen)
                self.assertIn("report:073", screen)
                self.assertEqual("DETAIL" in screen, dual)
                self.assertEqual(state.signature, "report:073")

    async def testWideTextAndTerminalControls(self) -> None:
        """
        Clip wide labels by display cells and discard terminal controls.

        Returns
        -------
        None
            Bound the number of lines and the width of every rendered row.
        """
        description = "東京" * 90 + "\x1b[31m\n\r\t\x07"
        entry = Entry("report", description, "application_class")
        state = Explorer(Catalog({"report": entry}), "東京\x07", "local", "sqlite")
        await state.refresh()
        row = next(line for line in _screen(state).splitlines() if "report" in line)
        self.assertIn("東京", row)
        self.assertIn("…", row)
        await state.press("text", "A\u0301☀\ufe0f")
        ascii_search = _screen(state, ascii_only=True).splitlines()[1]
        self.assertIn("A?|", ascii_search)
        self.assertEqual(len(ascii_search), 79)
        await state.press("clear")
        for columns, rows in ((120, 30), (80, 24), (37, 12), (32, 9), (2, 2)):
            for ascii_only in (False, True):
                with self.subTest(columns=columns, rows=rows, ascii_only=ascii_only):
                    screen = _screen(state, columns, rows, ascii_only=ascii_only)
                    if ascii_only:
                        self.assertTrue(screen.isascii())
                    lines = screen.split("\n")
                    self.assertLessEqual(len(lines), rows)
                    for line in lines:
                        self.assertTrue(line.isprintable())
                        self.assertLessEqual(get_cwidth(line), columns - 1)

    async def testHelpAndHistoryDoNotRevealArguments(self) -> None:
        """
        Inspect command details and previous status without showing credentials.

        Returns
        -------
        None
            Keep private arguments out of the search line and visible panels.
        """
        state = self.state
        value = "private-fixture-value"
        await state.press("text", f"make:http-controller Order --token {value}")
        self.assertNotIn(value, _screen(state))
        await state.press("enter")
        editable = _screen(state)
        self.assertIn("Order", editable)
        self.assertNotIn(value, editable)
        await state.press("help")
        help_text = _screen(state)
        self.assertIn("Controller name", help_text)
        self.assertNotIn(value, help_text)
        await state.press("esc")
        state.history.appendleft(Record("route:list", 2, 5.0))
        await state.press("history")
        history = _screen(state)
        self.assertIn("route:list", history)
        self.assertIn("[2]", history)
        self.assertNotIn(value, history)
