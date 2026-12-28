# ruff: noqa: PT009, PT027, S603
# Use Orionis assertions and interrupt only disposable test consoles.
"""
Exercise command boundaries, cancellation and child process cleanup.

Use inert command doubles to observe interruption and cleanup.
"""

import asyncio
import os
import socket
import subprocess
import sys
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import dedent
from time import monotonic, sleep
from unittest.mock import AsyncMock, Mock, patch
from orionis.console.core.contracts.reactor import IReactor
from orionis.console.interactive.policy import (
    is_destructive,
    is_protocol,
    needs_process,
    needs_reload,
)
from orionis.console.interactive.runner import run_command
from orionis.test import TestCase
from tests.console.commands.serve.test_live_reload import stop_tree
from tests.console.commands.serve.test_serve_shutdown import interrupt_server
from tests.fixtures.subprocess_environment import checkout_environment

_SESSION = dedent("""
    import asyncio
    import signal
    import sys
    from pathlib import Path
    from orionis.aio import Loop
    from orionis.console.interactive.runner import run_command

    class Dispatcher:
        async def call(self, name, tokens):
            if name == "env":
                return 23
            Path("ready").touch()
            try:
                await asyncio.Future()
            finally:
                await asyncio.sleep(0)
                Path("closed").touch()

    async def main():
        before = signal.getsignal(signal.SIGINT)
        reactor = Dispatcher()
        name = sys.argv[1]
        code = await run_command(
            reactor,
            name,
            [],
            isolated=name == "app:isolated",
            native=not name.startswith("app:"),
        )
        if code != 130 or not Path("closed").is_file():
            return 1
        if signal.getsignal(signal.SIGINT) != before:
            return 2
        return await run_command(reactor, "env", [])

    raise SystemExit(Loop.run(main()))
""")

_SERVER = dedent("""
    import asyncio
    import signal
    import socket
    from pathlib import Path
    from orionis.console.commands.serve.supervisor import shutdown_signals

    class Application:
        async def handleCommand(self, arguments):
            stop, force = asyncio.Event(), asyncio.Event()
            if arguments[1] == "queue:work":
                signal.signal(signal.SIGINT, lambda *_: stop.set())
                Path("ready").touch()
                while not stop.is_set():
                    await asyncio.sleep(0.03)
                Path("closed").touch()
                return 0
            if arguments[1] in {"schedule:work", "app:isolated"}:
                Path("ready").touch()
                try:
                    await asyncio.Future()
                finally:
                    await asyncio.sleep(0)
                    Path("closed").touch()
            with shutdown_signals(stop, force), socket.socket() as listener:
                listener.bind(("127.0.0.1", 0))
                listener.listen()
                Path("port").write_text(str(listener.getsockname()[1]))
                Path("ready").touch()
                while not stop.is_set():
                    await asyncio.sleep(0.03)
            Path("closed").touch()
            return 0

    app = Application()
""")


class TestCommandPolicy(TestCase):
    """
    Verify process and confirmation boundaries for built-in commands.

    Check high-impact operations separately from long-running commands.
    """

    def testPolicies(self) -> None:
        """
        Keep ordinary commands warm and special CLI entry points isolated.

        Returns
        -------
        None
            Assert the expected policies for each command family.
        """
        for signature in ("env", "about", "route:list", "migrate:status", "make:test"):
            self.assertFalse(needs_process(signature))
            self.assertFalse(is_destructive(signature))
        for signature in (
            "test",
            "tests",
            "serve",
            "queue:work",
            "schedule:work",
            "inertia:start-ssr",
            "bootstrap:config",
            "packages",
            "optimize:clear",
        ):
            self.assertTrue(needs_process(signature))
        for signature in (
            "migrate",
            "migrate:fresh",
            "db:wipe",
            "queue:clear",
            "queue:forget",
            "key:generate",
            "down",
            "clear:logs",
        ):
            self.assertTrue(is_destructive(signature))
        self.assertTrue(needs_reload("bootstrap:console"))
        self.assertTrue(needs_reload("make:console-command"))
        self.assertFalse(needs_reload("env"))
        self.assertTrue(is_protocol("mcp:start"))
        self.assertFalse(is_protocol("mcp:list"))


class TestInteractiveRunner(TestCase):
    """
    Exercise the runner with a fresh dispatcher for each test.

    Track the arguments and lifetime of each local or isolated invocation.
    """

    async def testLocalTokensAndProjectOverrides(self) -> None:
        """
        Give a project override an independent list without entering the CLI.

        Returns
        -------
        None
            Check exact arguments, project precedence and command statuses.
        """
        reactor = Mock(spec=IReactor)
        reactor.call.return_value = 17
        tokens = ["", "two words", "--force", "línea", r"C:\my files", "$(env)"]
        for signature in ("serve", "mcp:start", "tests", "reactor"):
            status = await run_command(reactor, signature, tokens, native=False)
            self.assertEqual(status, 17)
            reactor.call.assert_awaited_with(signature, tokens)
            self.assertIsNot(reactor.call.await_args.args[1], tokens)

    async def testCommandFailuresStayInsideTheSession(self) -> None:
        """
        Contain help exits, malformed input and command failures.

        Returns
        -------
        None
            Ensure another invocation succeeds without disclosing error text.
        """
        reactor = Mock(spec=IReactor)
        reactor.call.side_effect = [
            SystemExit(),
            SystemExit(2),
            SystemExit("private argument"),
            RuntimeError("private argument"),
            KeyboardInterrupt(),
            7,
        ]
        stream = StringIO()
        with redirect_stderr(stream), redirect_stdout(stream):
            codes = [await run_command(reactor, "env", []) for _ in range(6)]
        self.assertEqual(codes, [0, 2, 1, 1, 130, 7])
        self.assertEqual(stream.getvalue(), "")

    async def testChildArgumentsAndStreams(self) -> None:
        """
        Forward tokens and original streams through the installed CLI.

        Returns
        -------
        None
            Verify native aliases, manual isolation and unchanged arguments.
        """
        reactor = Mock(spec=IReactor)
        tokens = ["--path", r"C:\my files", "", "a | b", "$HOME", "ñ"]
        with patch("asyncio.create_subprocess_exec") as spawn:
            spawn.return_value.returncode = 19
            spawn.return_value.wait = AsyncMock(return_value=19)
            for name in ("tests", "app:example"):
                result = await run_command(
                    reactor,
                    name,
                    tokens,
                    isolated=name == "app:example",
                )
                self.assertEqual(result, 19)
                invocation = spawn.await_args_list[-1]
                self.assertEqual(
                    invocation.args,
                    (sys.executable, "-B", "-m", "orionis.console.cli", name, *tokens),
                )
                self.assertEqual(invocation.kwargs["cwd"], Path.cwd())
                self.assertFalse(invocation.kwargs.get("shell", False))
                for channel in ("stdin", "stdout", "stderr"):
                    self.assertIsNone(invocation.kwargs.get(channel))
        reactor.call.assert_not_awaited()

    async def testProtocolAndRecursionStayOutsideTheSession(self) -> None:
        """
        Reserve protocol traffic and reject recursive isolated sessions.

        Returns
        -------
        None
            Verify neither request can invoke a handler or start a child.
        """
        reactor = Mock(spec=IReactor)
        with patch("asyncio.create_subprocess_exec") as spawn:
            for signature in ("mcp:start", "reactor"):
                result = await run_command(reactor, signature, [], isolated=True)
                self.assertEqual(result, 2)
            spawn.assert_not_awaited()
        reactor.call.assert_not_awaited()

    async def testSessionCancellationWaitsForLocalCleanup(self) -> None:
        """
        Propagate outer cancellation after the local command finishes cleanup.

        Returns
        -------
        None
            Verify a command cannot keep running after the session exits.
        """
        ready = asyncio.Event()
        closed = asyncio.Event()

        async def wait_for_stop(_name: str, _tokens: list[str]) -> None:
            """
            Suspend the command until its owner requests cancellation.

            Parameters
            ----------
            _name : str
                Ignored command signature.
            _tokens : list[str]
                Ignored command arguments.

            Returns
            -------
            None
                Record when asynchronous cleanup completes.
            """
            ready.set()
            try:
                await asyncio.Future()
            finally:
                await asyncio.sleep(0)
                closed.set()

        reactor = Mock(spec=IReactor)
        reactor.call.side_effect = wait_for_stop
        command = asyncio.create_task(run_command(reactor, "app:wait", []))
        async with asyncio.timeout(5):
            await ready.wait()
            command.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await command
        self.assertTrue(closed.is_set())

    async def testCancellationWhileStartingChild(self) -> None:
        """
        Reap a child even when the session closes before launch returns.

        Returns
        -------
        None
            Check that the launch finishes and shutdown precedes cancellation.
        """
        started = asyncio.Event()
        release = asyncio.Event()
        exited = asyncio.Event()
        process = Mock(returncode=None)
        process.wait = AsyncMock(side_effect=exited.wait)

        async def spawn(*_args: str, **_kwargs: object) -> Mock:
            """
            Pause simulated process creation while the session closes.

            Parameters
            ----------
            *_args : str
                Interpreter and command arguments.
            **_kwargs : object
                Process launch options.

            Returns
            -------
            Mock
                Child whose shutdown the runner must still supervise.
            """
            started.set()
            await release.wait()
            return process

        def stop(child: Mock) -> None:
            """
            Complete the simulated child after a shutdown request.

            Parameters
            ----------
            child : Mock
                Process awaiting termination.

            Returns
            -------
            None
                Release the process waiters with a successful status.
            """
            child.returncode = 0
            exited.set()

        with (
            patch("asyncio.create_subprocess_exec", side_effect=spawn),
            patch(
                "orionis.console.interactive.runner._stop_child",
                side_effect=stop,
            ) as shutdown,
        ):
            task = asyncio.create_task(run_command(Mock(spec=IReactor), "test", []))
            async with asyncio.timeout(5):
                await started.wait()
                task.cancel()
                await asyncio.sleep(0)
                self.assertFalse(task.done())
                release.set()
                with self.assertRaises(asyncio.CancelledError):
                    await task
            shutdown.assert_called_once_with(process)
            self.assertTrue(exited.is_set())
            process.wait.assert_awaited()

    async def testForegroundInterrupt(self) -> None:
        """
        Interrupt local and isolated commands in separate test consoles.

        Returns
        -------
        None
            Verify the session runs another command after cleanup and port release.
        """
        for name in (
            "app:wait",
            "app:isolated",
            "serve",
            "queue:work",
            "schedule:work",
        ):
            with self.subTest(name=name), TemporaryDirectory() as folder:
                root = Path(folder)
                bootstrap = root / "bootstrap"
                bootstrap.mkdir()
                (bootstrap / "__init__.py").touch()
                (bootstrap / "app.py").write_text(_SERVER, encoding="utf-8")
                await asyncio.to_thread(self._interrupt, root, name)
                if name == "serve":
                    port = int((root / "port").read_text(encoding="utf-8"))
                    with socket.socket() as listener:
                        listener.bind(("127.0.0.1", port))

    def _interrupt(self, root: Path, name: str) -> None:
        """
        Send Ctrl+C only to the running fixture's isolated console.

        Parameters
        ----------
        root : pathlib.Path
            Temporary project directory.
        name : str
            Command to interrupt after its startup marker appears.

        Returns
        -------
        None
            Check the next invocation's status and reap any failed fixture.
        """
        startup = None
        if os.name == "nt":
            startup = subprocess.STARTUPINFO()
            startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startup.wShowWindow = subprocess.SW_HIDE
        with subprocess.Popen(
            [sys.executable, "-B", "-c", _SESSION, name],
            cwd=root,
            env=checkout_environment(),
            start_new_session=os.name != "nt",
            creationflags=subprocess.CREATE_NEW_CONSOLE if os.name == "nt" else 0,
            startupinfo=startup,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ) as process:
            try:
                deadline = monotonic() + 40
                while not (root / "ready").exists():
                    self.assertIsNone(process.poll())
                    self.assertLess(monotonic(), deadline)
                    sleep(0.05)
                interrupt_server(process.pid)
                self.assertEqual(process.wait(timeout=20), 23)
            finally:
                stop_tree(process)
