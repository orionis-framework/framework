# ruff: noqa: PT009
# Use the assertions provided by unittest's isolated asynchronous cases.
"""
Check Reactor selection, interruption and reload boundaries.

Use temporary handoff files and simulated commands to isolate each test.
"""

from __future__ import annotations

import asyncio
import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import AsyncMock, Mock, call, patch

from orionis.console.core.contracts.reactor import IReactor
from orionis.console.interactive import launcher, runner, session
from orionis.console.interactive.catalog import Catalog, Entry
from orionis.console.interactive.runner import _supervise
from orionis.console.interactive.session import _execute, _plain_select, _session
from orionis.console.interactive.state import Explorer
from tests.console.core.test_reactor import _make_mock_command, _make_reactor

_REPORT = "route:list"


class TestReactorLifecycle(unittest.IsolatedAsyncioTestCase):
    """
    Exercise repeated actions in a running Reactor session.

    Isolate each test in its own event loop and command catalog.
    """

    async def asyncSetUp(self) -> None:
        """
        Prepare a catalog with a destructive command before a harmless report.

        Returns
        -------
        None
            Select the first row without dispatching a handler.
        """
        entries = {
            name: Entry(name, name, "core") for name in ("db:wipe", "env", _REPORT)
        }
        self.state = Explorer(Catalog(entries), "project", "development", "sqlite")
        await self.state.refresh()

    async def testFilteredSelection(self) -> None:
        """
        Resolve a number against the last list shown in the text interface.

        Returns
        -------
        None
            Verify that a filtered row cannot select an unrelated command.
        """
        with redirect_stdout(io.StringIO()) as stream:
            self.assertFalse(await _plain_select(self.state, "rou"))
            self.assertIn(_REPORT, stream.getvalue())
            self.assertNotIn("db:wipe", stream.getvalue())
            self.assertTrue(await _plain_select(self.state, "1"))
        self.assertEqual(self.state.signature, _REPORT)

    async def testMissingSelection(self) -> None:
        """
        Reject numbers outside a filtered or empty list.

        Returns
        -------
        None
            Recover all commands when the user clears the filter.
        """
        with redirect_stdout(io.StringIO()):
            for search, number in (("rou", "2"), ("absent", "1")):
                with self.subTest(search=search):
                    self.assertFalse(await _plain_select(self.state, search))
                    self.assertFalse(await _plain_select(self.state, number))
            self.assertFalse(await _plain_select(self.state, ""))
            self.assertFalse(await _plain_select(self.state, "1" * 5000))
            self.assertTrue(await _plain_select(self.state, "2"))
        self.assertEqual(self.state.signature, "env")

    async def testPlainReviewRestoresList(self) -> None:
        """
        Keep the displayed selection numbers after help or cancelled review.

        Returns
        -------
        None
            Dispatch only the visible report after returning to a filtered list.
        """
        reactor = Mock(spec=IReactor)
        for replies in (("env --help",), ("db:wipe", "")):
            with (
                self.subTest(replies=replies),
                redirect_stdout(io.StringIO()),
                patch("builtins.input", side_effect=["rou", *replies, "1", EOFError]),
                patch.object(session, "run_command", return_value=0) as run,
            ):
                await _session(self.state, reactor, plain=True)
                run.assert_awaited_once_with(
                    reactor,
                    _REPORT,
                    [],
                    isolated=False,
                    native=True,
                )

    async def testHistoryBoundary(self) -> None:
        """
        Expire old records and clear form values between successive commands.

        Returns
        -------
        None
            Keep only the latest hundred outcomes without their arguments.
        """
        state = self.state
        reactor = Mock(spec=IReactor)
        argument = "private-fixture-value"
        with (
            redirect_stdout(io.StringIO()) as output,
            patch.object(session, "run_command", side_effect=range(101)),
        ):
            for _ in range(101):
                await state.press("clear")
                await state.press("text", f"env --token {argument}")
                await state.press("enter")
                self.assertEqual(await state.press("enter"), "run")
                await _execute(state, reactor)
                self.assertFalse(state.edit)
                self.assertEqual(state.query, "env")
                self.assertEqual(state.form.tokens(), [])
        self.assertNotIn(argument, output.getvalue())
        self.assertNotIn(argument, repr(state.history))
        self.assertEqual([r.code for r in state.history], list(range(100, 0, -1)))

    async def testPaddedActions(self) -> None:
        """
        Interpret leading spaces consistently in pasted session actions.

        Returns
        -------
        None
            Reject unknown targets and preserve an explicit isolation request.
        """
        state = self.state
        await state.press("text", "  :run absent")
        self.assertIsNone(await state.press("enter"))
        self.assertFalse(state.edit)
        await state.press("clear")
        await state.press("text", "  :isolated env")
        await state.press("enter")
        self.assertEqual(state.signature, "env")
        self.assertTrue(state.isolated)
        await state.press("esc")
        await state.press("clear")
        await state.press("text", "  :exit")
        self.assertEqual(await state.press("enter"), "exit")

    async def testSignalSetupFailure(self) -> None:
        """
        Prevent unsupervised command execution when signal setup fails.

        Returns
        -------
        None
            Check the next loop turn and reuse the dispatcher after recovery.
        """
        reactor = Mock(spec=IReactor)
        reactor.call.return_value = 0
        with patch.object(runner, "_interrupts", side_effect=OSError):
            self.assertEqual(await runner.run_command(reactor, "env", []), 1)
        await asyncio.sleep(0)
        reactor.call.assert_not_awaited()
        self.assertEqual(await runner.run_command(reactor, "env", []), 0)
        reactor.call.assert_awaited_once_with("env", [])

    async def testInterruptedCommandCleanup(self) -> None:
        """
        Close the timer and scope before returning from an interrupted command.

        Returns
        -------
        None
            Retain the original status and start each later invocation cleanly.
        """
        reactor, app, loader, *_, counter = _make_reactor()
        command = _make_mock_command(timestamps=False)
        loader.get.return_value = command
        app.call.side_effect = [
            SystemExit(2),
            KeyboardInterrupt(),
            asyncio.CancelledError(),
            0,
        ]
        # A secondary timer failure must not replace the command's exit code.
        counter.astop.side_effect = [RuntimeError, None, None, None]
        scope = app.beginScope.return_value
        for count, status in enumerate((2, 130, 130, 0), start=1):
            with self.subTest(count=count):
                code = await runner.run_command(reactor, command.signature, [])
                self.assertEqual(code, status)
                self.assertEqual(counter.astart.await_count, count)
                self.assertEqual(counter.astop.await_count, count)
                self.assertEqual(scope.__aenter__.await_count, count)
                self.assertEqual(scope.__aexit__.await_count, count)

    async def testChildEscalation(self) -> None:
        """
        Reap an unresponsive child after a deadline or repeated interrupt.

        Returns
        -------
        None
            Verify graceful shutdown precedes forced termination in both cases.
        """
        for repeat in (False, True):
            stop = asyncio.Event()
            stop.set()
            force = asyncio.Event()
            if repeat:
                force.set()
            killed, exited = asyncio.Event(), asyncio.Event()
            child = Mock(returncode=None)
            child.wait = AsyncMock(side_effect=exited.wait)
            with (
                self.subTest(repeat=repeat),
                patch("asyncio.create_subprocess_exec", return_value=child),
                patch.object(runner, "_GRACE_SECONDS", 30 if repeat else 0),
                patch.object(runner, "_stop_child") as shutdown,
            ):
                shutdown.side_effect = lambda _child, *, force=False, done=killed: (
                    done.set() if force else None
                )
                async with asyncio.TaskGroup() as group:
                    task = group.create_task(_supervise(["test"], stop, force))
                    try:
                        await asyncio.wait_for(killed.wait(), 3)
                        self.assertFalse(task.done())
                    finally:
                        exited.set()
                self.assertEqual(task.result(), 130)
                self.assertEqual(
                    shutdown.call_args_list,
                    [call(child), call(child, force=True)],
                )
                child.wait.assert_awaited()

    async def testRemovedCommandsAfterReload(self) -> None:
        """
        Discard removed commands when restoring a session from a clean reload.

        Returns
        -------
        None
            Preserve surviving favorites and interface options without dispatch.
        """
        saved = {
            "scope": "favorites",
            "favorites": ["removed", _REPORT],
            "signature": "removed",
            "spanish": True,
            "compact": True,
        }
        app = Mock(basePath=Path("project"))
        app.config.return_value = "development"
        reactor = Mock(spec=IReactor)
        with (
            patch.dict(launcher.resume, saved, clear=True),
            patch.object(session, "load_catalog", return_value=self.state.catalog),
            patch.object(session, "_session", return_value=None) as opened,
            patch("sys.stdin.isatty", return_value=True),
            patch("sys.stdout.isatty", return_value=True),
        ):
            self.assertEqual(await session.explore(app, reactor, []), 0)
        opened.assert_awaited_once()
        state = opened.await_args_list[0].args[0]
        self.assertEqual(state.favorites, [_REPORT])
        self.assertEqual(state.signature, _REPORT)
        self.assertTrue(state.spanish)
        self.assertTrue(state.compact)
        self.assertFalse(state.edit)
        reactor.call.assert_not_awaited()

    def testRepeatedReload(self) -> None:
        """
        Supervise repeated reloads and remove temporary handoff files on exit.

        Returns
        -------
        None
            Preserve the final exit code even after interrupting a child wait.
        """

        def request_reload(_root: Path, _arguments: list[str]) -> int:
            """
            Request a reload when leaving the original session.

            Parameters
            ----------
            _root : pathlib.Path
                Ignored application path.
            _arguments : list[str]
                Ignored launcher arguments.

            Returns
            -------
            int
                Successful shutdown status.
            """
            launcher.pending.update(signature="env")
            return 0

        with (
            patch.dict(launcher.pending, clear=True),
            patch.object(launcher, "run_application", side_effect=request_reload),
            patch("subprocess.Popen") as spawn,
        ):
            child = spawn.return_value.__enter__.return_value

            def finish() -> int:
                """
                Request another reload from the first child only.

                Returns
                -------
                int
                    Restart code or final status from the simulated interpreter.

                Raises
                ------
                KeyboardInterrupt
                    Simulate a terminal interrupt while the first child runs.
                """
                if child.wait.call_count == 1:
                    raise KeyboardInterrupt
                handoff = Path(spawn.call_args.args[0][-1])
                saved = json.loads(handoff.read_text(encoding="utf-8"))
                if spawn.call_count == 1:
                    self.assertEqual(saved["signature"], "env")
                    handoff.with_name("next.json").write_text(
                        json.dumps({"signature": _REPORT}),
                        encoding="utf-8",
                    )
                    return 75
                self.assertEqual(saved["signature"], _REPORT)
                return 23

            child.wait.side_effect = finish
            code = launcher.launch(Path.cwd(), ["reactor", "reactor"])
            self.assertEqual(code, 23)
            self.assertEqual(spawn.call_count, 2)
            self.assertFalse(Path(spawn.call_args.args[0][-1]).exists())
