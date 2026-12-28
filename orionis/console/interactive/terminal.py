"""
Give foreground commands exclusive use of the terminal between edits.

Suspend the full-screen interface before each invocation.
"""

from __future__ import annotations

import asyncio
import os
import sys
from typing import TYPE_CHECKING

from prompt_toolkit.application import Application
from prompt_toolkit.formatted_text import FormattedText
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.keys import Keys
from prompt_toolkit.layout import Layout, Window
from prompt_toolkit.layout.controls import FormattedTextControl
from prompt_toolkit.output import ColorDepth
from prompt_toolkit.shortcuts import PromptSession
from orionis.console.interactive.view import fits_screen, render

if TYPE_CHECKING:
    from prompt_toolkit.key_binding import KeyPressEvent
    from orionis.console.interactive.state import Explorer

_KEYS = {
    "up": "up",
    "down": "down",
    "left": "left",
    "right": "right",
    "pageup": "pageup",
    "pagedown": "pagedown",
    "home": "home",
    "end": "end",
    "c-a": "home",
    "c-e": "end",
    "c-u": "clear",
    "c-h": "backspace",
    "delete": "delete",
    "c-i": "tab",
    "s-tab": "backtab",
    "c-m": "enter",
    "c-j": "enter",
    "escape": "esc",
    "c-c": "cancel",
    "<sigint>": "cancel",
    "c-d": "exit",
    "f1": "help",
    "f2": "compact",
    "f4": "fav",
    "f5": "reload",
    "f6": "history",
    "f7": "isolate",
    "f8": "accept",
    " ": "space",
}
"""
Map terminal key sequences to editor and navigation actions.
"""


class Terminal:
    """
    Bind native console keys to serialized explorer events.

    Restore the terminal before returning a command to the dispatcher.
    """

    def __init__(self, state: Explorer) -> None:
        """
        Set up a lazy, full-screen application around the session state.

        Parameters
        ----------
        state : Explorer
            Shared catalog, actions and keyboard focus.

        Returns
        -------
        None
            Initialize the event queue, screen and keyboard bindings.
        """
        self.state = state
        """
        Share the active session across successive full-screen views.
        """
        self._events: asyncio.Queue[tuple[str, str]] = asyncio.Queue()
        """
        Queue keyboard input until the previous edit has completed.
        """
        self._ascii = not (sys.stdout.encoding or "").lower().startswith("utf")
        """
        Select portable symbols for non-Unicode output streams.
        """
        control = FormattedTextControl(self._screen, focusable=True, show_cursor=False)
        self.app: Application[str] = Application(
            layout=Layout(Window(control, wrap_lines=False, always_hide_cursor=True)),
            key_bindings=self._bindings(),
            full_screen=True,
            erase_when_done=True,
            color_depth=ColorDepth.DEPTH_1_BIT if "NO_COLOR" in os.environ else None,
        )
        """
        Own the full-screen application and its input bindings.
        """
        self.app.ttimeoutlen = 0.08
        self.app.timeoutlen = 0.18

    def _screen(self) -> FormattedText:
        """
        Adapt the view to the live terminal dimensions.

        Returns
        -------
        ``prompt_toolkit.formatted_text.FormattedText``
            Style and text fragments sized for the current terminal.
        """
        size = self.app.output.get_size()
        return FormattedText(
            render(self.state, size.columns, size.rows, ascii_only=self._ascii),
        )

    def _bindings(self) -> KeyBindings:
        """
        Queue key presses in input order, including bracketed pastes.

        Returns
        -------
        ``prompt_toolkit.key_binding.KeyBindings``
            Bindings that forward input to the event queue.
        """
        keys = KeyBindings()

        def receive(event: KeyPressEvent) -> None:
            """
            Translate a terminal event into an explorer action.

            Parameters
            ----------
            event : ``prompt_toolkit.key_binding.KeyPressEvent``
                Key or pasted text received by the terminal.

            Returns
            -------
            None
                Enqueue the mapped action and its original text.
            """
            key = event.key_sequence[-1].key
            action = _KEYS.get(key, "text")
            if event.data == "?" and not self.state.edit:
                action = "help"
            self._events.put_nowait((action, event.data))

        for key in (*_KEYS, Keys.Any, Keys.BracketedPaste):
            keys.add(key)(receive)
        return keys

    async def _dispatch(self) -> None:
        """
        Process one key at a time even when parser lookup is asynchronous.

        Returns
        -------
        None
            Redraw after edits or return control to the session.
        """
        while True:
            key, data = await self._events.get()
            if key in {"enter", "accept"}:
                size = self.app.output.get_size()
                if not fits_screen(size.columns, size.rows):
                    self.app.invalidate()
                    continue
            try:
                result = await self.state.press(key, data)
            except Exception as error:  # noqa: BLE001 - propagate through the UI task
                self.app.exit(exception=error)
                return
            if result:
                self.app.exit(result=result)
                return
            self.app.invalidate()

    def _start(self) -> None:
        """
        Start processing input under the application's task lifecycle.

        Returns
        -------
        None
            Schedule one dispatcher for the current screen.
        """
        self.app.create_background_task(self._dispatch())

    async def interact(self) -> str:
        """
        Take over the screen until a command, reload, or exit is requested.

        Returns
        -------
        str
            Action requested by the explorer.
        """
        self._events = asyncio.Queue()
        try:
            return await self.app.run_async(
                pre_run=self._start,
                set_exception_handler=False,
            )
        except EOFError, KeyboardInterrupt:
            return "exit"

    async def wait(self) -> bool:
        """
        Keep command output visible until the user returns to the explorer.

        Returns
        -------
        bool
            Whether to continue the interactive session.
        """
        message = self.state.text(
            "Press Enter to return to Reactor…",
            "Pulsa Enter para volver a Reactor…",
        )
        try:
            await PromptSession().prompt_async(message)
        except EOFError:
            return False
        except KeyboardInterrupt:
            return True
        return True
