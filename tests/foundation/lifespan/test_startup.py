# ruff: noqa: PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``orionis.foundation.lifespan.startup``."""

import os
import time
from io import StringIO
from typing import TYPE_CHECKING, Never, cast
from unittest.mock import patch
from rich.console import Console
from orionis.console.debugging import debugger_status
from orionis.foundation.lifespan import startup
from orionis.test import TestCase

if TYPE_CHECKING:
    from orionis.foundation.contracts.application import IApplication


class _ImmediateConsole(Console):
    """Implement ``Console`` with ``screen``."""

    __slots__ = ()

    def screen(self, *_args: object, **_kwargs: object) -> Never:
        """
        Reject timed alternate-screen splash panels.

        Parameters
        ----------
        *_args : object
            Unused positional arguments.
        **_kwargs : object
            Unused keyword arguments.

        Returns
        -------
        Never
            Never enter an alternate-screen context.

        Raises
        ------
        AssertionError
            If a lifecycle panel attempts to use a timed splash screen.
        """
        message = "Lifecycle panels must remain visible while hooks run."
        raise AssertionError(message)


class _LifespanApplication:
    """Expose the environment flags used by the lifespan checks."""

    __slots__ = ("_debug", "_production", "_start_at")

    def __init__(self, *, debug: bool = True, production: bool = False) -> None:
        """Store the lifecycle display policy and startup timestamp.

        Parameters
        ----------
        debug : bool, optional
            Enable lifecycle display in non-production environments.
        production : bool, optional
            Suppress display in production.

        Returns
        -------
        None
            Initialize an independent display policy.
        """
        self._debug = debug
        self._production = production
        self._start_at = time.time_ns()

    def isDebug(self) -> bool:
        """Return the configured debug flag.

        Returns
        -------
        bool
            Whether debug display is enabled.
        """
        return self._debug

    def isProduction(self) -> bool:
        """Return the configured production flag.

        Returns
        -------
        bool
            Whether production display rules apply.
        """
        return self._production

    @property
    def startAt(self) -> int:
        """Return the recorded startup timestamp.

        Returns
        -------
        int
            Startup epoch in nanoseconds.
        """
        return self._start_at


class TestStartupDisplay(TestCase):
    """Test startup display."""

    def setUp(self) -> None:
        """Capture lifecycle output without entering an alternate screen.

        Returns
        -------
        None
            Install an independent recording console.
        """
        self.output = StringIO()
        self.original_console = startup._console
        startup._console = _ImmediateConsole(file=self.output, width=100)

    def tearDown(self) -> None:
        """Restore the process console after each test.

        Returns
        -------
        None
            Leave the runtime console unchanged for other tests.
        """
        startup._console = self.original_console

    def testStartupPanelRemainsVisibleWithoutATimedScreen(self) -> None:
        """Print the initial panel directly to the lifecycle console.

        Returns
        -------
        None
            The startup message is present without using a splash screen.
        """
        startup.before_startup_orionis_generator()
        self.assertIn("Starting the Orionis server", self.output.getvalue())

    def testGeneratorPreservesBothDisplayPhases(self) -> None:
        """Display the initial message before yielding and readiness afterward.

        Returns
        -------
        None
            Display order remains paired with the lifecycle generator.
        """
        app = cast("IApplication", _LifespanApplication())
        generator = startup.startup_orionis_generator(app)
        self.assertIsNone(next(generator))
        self.assertIn("Starting the Orionis server", self.output.getvalue())
        self.assertNotIn("has started successfully", self.output.getvalue())
        with self.assertRaises(StopIteration):
            next(generator)
        self.assertIn("has started successfully", self.output.getvalue())

    def testServerOriginMatchesListener(self) -> None:
        """Display the exact browser origin selected by the server launcher.

        Returns
        -------
        None
            Keep loopback hosts distinct and bracket IPv6 literals once.
        """
        for host, authority in (
            ("127.0.0.1", "127.0.0.1"),
            ("127.0.0.2", "127.0.0.2"),
            ("127.0.0.3", "127.0.0.3"),
            ("localhost", "localhost"),
            ("::1", "[::1]"),
            ("[::1]", "[::1]"),
            ("0.0.0.0", "localhost"),  # noqa: S104
        ):
            with (
                self.subTest(host=host),
                patch.dict(os.environ, GRANIAN_HOST=host, GRANIAN_PORT="8001"),
            ):
                self.output.seek(0)
                self.output.truncate()
                startup.after_startup_orionis_generator("example.test", 8000)
                self.assertIn(f"http://{authority}:8001", self.output.getvalue())

    def testLocalDebuggerInStatusPanel(self) -> None:
        """
        Show the active debugger endpoint only during its serving context.

        Returns
        -------
        None
            Preserve the address and reload policy after the terminal is cleared.
        """
        with debugger_status.set("127.0.0.1:5680"):
            startup.after_startup_orionis_generator("localhost", 8000)
        self.assertIn("127.0.0.1:5680", self.output.getvalue())
        self.assertIn("Python reload disabled", self.output.getvalue())
        self.output.seek(0)
        self.output.truncate()
        startup.after_startup_orionis_generator("localhost", 8000)
        self.assertNotIn("Python Debugger", self.output.getvalue())

    def testManagedViteOriginInStatusPanel(self) -> None:
        """Show the active Vite origin directly below the application address.

        Returns
        -------
        None
            Display the selected port once, even when a different default exists.
        """
        with patch.dict(
            os.environ,
            GRANIAN_HOST="127.0.0.2",
            GRANIAN_PORT="8002",
            VITE_PORT="5173",
            ORIONIS_SERVE_VITE_ORIGIN="http://127.0.0.1:5175",
        ):
            startup.after_startup_orionis_generator("example.test", 8000)
        output = self.output.getvalue()
        lines = output.splitlines()
        service = next(
            i
            for i, line in enumerate(lines)
            if "Service running at: http://127.0.0.2:8002" in line
        )
        self.assertIn("Vite HMR: http://127.0.0.1:5175/", lines[service + 1])
        self.assertIn("Started at", lines[service + 2])
        self.assertEqual(output.count("Vite HMR"), 1)

    def testOmitUnmanagedOrInvalidViteOrigins(self) -> None:
        """Keep untrusted values and inactive Vite settings out of the panel.

        Returns
        -------
        None
            Omit the Vite line without a valid managed loopback origin.
        """
        for value in (
            None,
            "https://example.org:5174",
            "http://private@127.0.0.1:5174",
            "http://127.0.0.1:5174/?token=private",
            "http://127.0.0.1:5174\nprivate",
        ):
            environment = dict(os.environ, VITE_PORT="5174")
            if value is None:
                environment.pop("ORIONIS_SERVE_VITE_ORIGIN", None)
            else:
                environment["ORIONIS_SERVE_VITE_ORIGIN"] = value
            with (
                self.subTest(origin=value),
                patch.dict(os.environ, environment, clear=True),
            ):
                self.output.seek(0)
                self.output.truncate()
                startup.after_startup_orionis_generator("127.0.0.1", 8000)
                output = self.output.getvalue()
                self.assertNotIn("Vite", output)
                self.assertNotIn("private", output)

    def testProductionAndDisabledDebugRemainSilent(self) -> None:
        """Suppress both panels when runtime policy disables lifecycle display.

        Returns
        -------
        None
            Production and non-debug startup produce no console output.
        """
        for app in (
            _LifespanApplication(debug=False),
            _LifespanApplication(production=True),
        ):
            generator = startup.startup_orionis_generator(cast("IApplication", app))
            next(generator)
            with self.assertRaises(StopIteration):
                next(generator)
        self.assertEqual(self.output.getvalue(), "")
