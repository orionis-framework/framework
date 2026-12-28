# ruff: noqa: PT009
# Use the framework's TestCase assertions in synchronous and async methods.
"""
Check the Explorer life cycle without running commands against real projects.

Simulate terminal input and capture output at the CLI boundary.
"""

import argparse
import io
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch
from orionis.console._arguments import command_index, command_name
from orionis.console.interactive import launcher
from orionis.console.interactive.catalog import Catalog, Entry
from orionis.console.interactive.session import (
    _execute,
    _plain_select,
    _session,
    explore,
)
from orionis.console.interactive.state import Explorer
from orionis.console.kernel import KernelCLI
from orionis.test import TestCase


def _state() -> Explorer:
    """
    Construct both kinds of application commands alongside built-in signatures.

    Returns
    -------
    Explorer
        Interactive state with command metadata and no external services.
    """
    entries = {
        name: Entry(name, name, origin)
        for name, origin in (
            ("app:hello", "application_class"),
            ("demo:route", "application_route"),
            ("env", "core"),
            ("db:wipe", "core"),
            ("test", "core"),
            ("make:http-controller", "core"),
            ("mcp:start", "core"),
            ("reactor", "application_class"),
        )
    }
    make = argparse.ArgumentParser()
    make.add_argument("name")
    make.add_argument("--api", action="store_true")
    hello = argparse.ArgumentParser()
    hello.add_argument("--case", choices=["upper", "title"])
    hello.add_argument("--password")
    catalog_parsers: dict[str, object] = {
        "make:http-controller": make,
        "app:hello": hello,
    }
    catalog = Catalog(entries, arguments=catalog_parsers)
    return Explorer(catalog, "project", "development", "sqlite")


class TestReactorExplorer(TestCase):
    """
    Check session boundaries, keyboard actions and foreground dispatch.

    Keep project commands and built-in signatures in the same fixture.
    """

    def testArguments(self) -> None:
        """
        Consume the launcher only once, even with interpreter flags.

        Returns
        -------
        None
            Retain the explicit Reactor action and the existing script behavior.
        """
        for prefix in ("reactor", r"C:\demo\reactor.py", "/project/reactor"):
            args = [prefix, "-B", "-q", "reactor", "--help"]
            self.assertEqual(command_index(args), 3)
            self.assertEqual(command_name(args), "reactor")
        self.assertEqual(command_name(["reactor"]), "")
        self.assertEqual(command_name(["reactor", "tests", "--help"]), "tests")
        self.assertEqual(command_name(["-B", "reactor", "mcp:start"]), "mcp:start")

    async def testKernelRejectsUnexpectedArguments(self) -> None:
        """
        Reject a positional command after reactor without dispatching it.

        Returns
        -------
        None
            Verify that session help and usage errors exit before discovery.
        """
        kernel = KernelCLI()
        dispatch = AsyncMock()
        await kernel.boot(Mock(make=AsyncMock(return_value=dispatch)))
        with redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()) as output:
            self.assertEqual(await kernel.handle(["reactor", "reactor", "migrate"]), 2)
            self.assertEqual(await kernel.handle(["reactor", "reactor", "--help"]), 0)
        self.assertIn("--compact", output.getvalue())
        dispatch.call.assert_not_awaited()

    async def testNoTty(self) -> None:
        """
        List commands once without reading input or constructing a UI.

        Returns
        -------
        None
            Verify the behavior of redirected commands and custom reactors.
        """
        app = Mock()
        app.basePath = Path("project")
        app.config.return_value = "development"
        catalog = _state().catalog
        with (
            patch(
                "orionis.console.interactive.session.load_catalog",
                return_value=catalog,
            ),
            patch.object(Catalog, "parser") as parser,
            redirect_stdout(io.StringIO()) as stream,
            patch("builtins.input", side_effect=AssertionError),
        ):
            code = await explore(app, Mock(), [])
        self.assertEqual(code, 0)
        self.assertEqual(len(stream.getvalue().splitlines()), len(catalog.entries))
        self.assertIn("demo:route", stream.getvalue())
        self.assertNotIn("\x1b", stream.getvalue())
        parser.assert_not_awaited()

    async def testInterfaceLanguage(self) -> None:
        """
        Default to English while preserving each command's description.

        Returns
        -------
        None
            Verify the default and explicit prompts in a Spanish application.
        """
        app = Mock(basePath=Path("project"))
        app.config.side_effect = {
            "app.locale": "es",
            "app.env": "development",
            "database.default": "sqlite",
        }.get
        entry = Entry("app:hello", "Saluda al usuario.", "application_class")
        catalog = Catalog({entry.signature: entry})
        for options, prompt in (
            ([], "Number, command or :exit > "),
            (["--lang", "en"], "Number, command or :exit > "),
            (["--lang", "es"], "Número, comando o :exit > "),
        ):
            with (
                self.subTest(options=options),
                patch.dict(launcher.resume, clear=True),
                patch(
                    "orionis.console.interactive.session.load_catalog",
                    return_value=catalog,
                ),
                redirect_stdout(io.StringIO()) as stream,
                patch.object(stream, "isatty", return_value=True),
                patch("sys.stdin.isatty", return_value=True),
                patch("builtins.input", return_value=":exit") as read,
            ):
                self.assertEqual(await explore(app, Mock(), ["--plain", *options]), 0)
                read.assert_called_once_with(prompt)
                self.assertIn(entry.description, stream.getvalue())

    async def testToggleAndForm(self) -> None:
        """
        Prepare fields from a partial selection and discard their values.

        Returns
        -------
        None
            Only the selected name returns to favorites after editing.
        """
        state = _state()
        await state.press("text", "make:http")
        await state.press("fav")
        await state.press("enter")
        self.assertIsNone(await state.press("enter"))
        self.assertTrue(state.message)
        await state.press("text", "Order")
        await state.press("tab")
        await state.press("space", " ")
        self.assertEqual(state.form.tokens(), ["Order", "--api"])
        self.assertEqual(await state.press("enter"), "run")
        await state.reset()
        self.assertNotIn("Order", state.form.tokens())
        await state.press("esc")
        await state.press("backtab")
        self.assertEqual(state.scope, "favorites")
        self.assertEqual(len(state.rows), 1)
        self.assertEqual(state.signature, "make:http-controller")

    async def testProjectReviewAndHistory(self) -> None:
        """
        Review a custom signature, then recall it without sensitive values.

        Returns
        -------
        None
            Keep the result and duration while discarding the input line.
        """
        state = _state()
        cmd = "app:hello --case title --password " + str(id(state))
        await state.press("text", cmd)
        self.assertNotIn(str(id(state)), state.searchText)
        await state.press("enter")
        self.assertNotIn(str(id(state)), state.form.preview(state.signature))
        await state.press("enter")
        self.assertEqual(state.modal, "review")
        self.assertIsNone(await state.press("enter"))
        await state.press("enter")
        await state.press("tab")
        self.assertEqual(await state.press("enter"), "run")
        dispatcher = Mock()
        with (
            patch(
                "orionis.console.interactive.session.run_command",
                return_value=0,
            ) as run,
            redirect_stdout(io.StringIO()) as output,
        ):
            await _execute(state, dispatcher)
        run.assert_awaited_once_with(
            dispatcher,
            "app:hello",
            ["--case", "title", "--password", str(id(state))],
            isolated=False,
            native=False,
        )
        self.assertNotIn(str(id(state)), repr(state.history) + output.getvalue())
        self.assertEqual(state.query, "app:hello")
        await state.press("history")
        await state.press("enter")
        self.assertTrue(state.edit)
        self.assertEqual(state.form.tokens(), [])
        await state.press("right")
        self.assertEqual(state.form.tokens(), ["--case", "upper"])
        self.assertEqual(await state.press("enter"), "run")

    async def testImpactAndProtocol(self) -> None:
        """
        Keep high-impact confirmations and MCP transport boundaries explicit.

        Returns
        -------
        None
            Require a deliberate decision and block interactive protocol dispatch.
        """
        state = _state()
        await state.press("text", "db:wipe")
        await state.press("enter")
        await state.press("enter")
        self.assertEqual(state.modal, "danger")
        self.assertIsNone(await state.press("enter"))
        await state.press("enter")
        self.assertEqual(await state.press("accept"), "run")
        await state.press("esc")
        await state.press("clear")
        await state.press("text", "mcp:start")
        await state.press("enter")
        self.assertIsNone(await state.press("enter"))
        self.assertEqual(state.modal, "protocol")
        self.assertIsNone(await state.press("enter"))

    async def testDirectAliasesAndHelp(self) -> None:
        """
        Keep help, isolation, project collisions and test aliases distinct.

        Returns
        -------
        None
            Use explicit signatures and leave the session usable after help.
        """
        state = _state()
        await state.press("text", "tests -h")
        await state.press("enter")
        self.assertEqual(state.signature, "test")
        self.assertEqual(state.modal, "help")
        await state.press("esc")
        await state.press("clear")
        await state.press("text", ":isolated demo:route")
        await state.press("enter")
        self.assertTrue(state.isolated)
        await state.press("esc")
        await state.press("clear")
        await state.press("text", ":run reactor")
        await state.press("enter")
        self.assertEqual(state.signature, "reactor")
        self.assertFalse(state.isolated)

    async def testPlainMode(self) -> None:
        """
        Run exact commands sequentially without executing partial matches.

        Returns
        -------
        None
            Reuse the same dispatcher across success, failure and clean exit.
        """
        state = _state()
        dispatcher = Mock()
        await state.refresh()
        with (
            redirect_stdout(io.StringIO()),
            patch("builtins.input", side_effect=["env", "env", ":exit"]),
            patch(
                "orionis.console.interactive.session.run_command",
                side_effect=[1, 0],
            ) as run,
        ):
            self.assertFalse(await _plain_select(state, "en"))
            self.assertTrue(await _plain_select(state, "1"))
            await _session(state, dispatcher, plain=True)
        self.assertEqual(run.await_count, 2)
        self.assertEqual([item.code for item in state.history], [0, 1])
        for call in run.await_args_list:
            self.assertIs(call.args[0], dispatcher)
            self.assertEqual(call.args[1], "env")

    async def testReload(self) -> None:
        """
        Transfer only safe interface preferences across a clean restart.

        Returns
        -------
        None
            Exclude input, results and arguments when scheduling a new interpreter.
        """
        state = _state()
        await state.press("text", "app:hello --case upper")
        await state.press("fav")
        with (
            patch.dict(launcher.pending, clear=True),
            patch("orionis.console.interactive.session._plain", return_value="reload"),
        ):
            await _session(state, Mock(), plain=True)
            self.assertEqual(launcher.pending["favorites"], ["app:hello"])
            self.assertNotIn("upper", repr(launcher.pending))
