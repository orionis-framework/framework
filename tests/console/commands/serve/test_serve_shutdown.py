# ruff: noqa: PT009, S603
# Launch only local Python entry points and signal their isolated test consoles.
"""
Verify that interrupting the development server completes both application lifespans.

Use an isolated console or session so other processes never receive the interrupt.
"""

from __future__ import annotations

import asyncio
import json
import os
import signal
import socket
import subprocess
import sys
from contextlib import closing
from http import HTTPStatus
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import dedent
from orionis.console.commands.serve.launch import ServeOptions, child_environment
from orionis.foundation.contracts.application import IApplication  # noqa: TC001
from orionis.test import TestCase
from tests.console.commands.serve.test_live_reload import (
    read_worker,
    stop_tree,
    write_project,
)

_REPO = Path(__file__).resolve().parents[4]

# A disposable sender joins the server's console. The test runner stays attached
# to its own console, even if a parallel test also sends a control event.
_WINDOWS_INTERRUPT = dedent("""\
    import ctypes
    import os
    import signal
    import sys

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.FreeConsole()
    if not kernel.AttachConsole(int(sys.argv[1])):
        raise ctypes.WinError(ctypes.get_last_error())
    if not kernel.SetConsoleCtrlHandler(None, True):
        raise ctypes.WinError(ctypes.get_last_error())
    os.kill(0, signal.CTRL_C_EVENT)
    """)


def interrupt_server(pid: int) -> None:
    """Send a terminal interrupt to the isolated foreground server.

    Parameters
    ----------
    pid : int
        Process owning the private Windows console or POSIX session.

    Returns
    -------
    None
        No return value.
    """
    if os.name == "nt":
        subprocess.run(
            [sys.executable, "-c", _WINDOWS_INTERRUPT, str(pid)],
            check=True,
            capture_output=True,
            timeout=10,
        )
    else:
        os.killpg(pid, signal.SIGINT)


class TestServeShutdown(TestCase):
    """
    Exercise the full HTTP and CLI lifespans during an interactive shutdown.

    Observe callbacks from an application running in a separate process.
    """

    async def testInterruptDrainsRsgiWithReload(self) -> None:
        """
        Complete RSGI and CLI shutdown with the development watcher enabled.

        Returns
        -------
        None
            Verify worker and launcher callback order after Ctrl+C.
        """
        await asyncio.to_thread(self._exerciseShutdown, "rsgi", [])

    async def testInterruptDrainsAsgiWithoutReload(self) -> None:
        """
        Complete ASGI and CLI shutdown with the development watcher disabled.

        Returns
        -------
        None
            Verify worker and launcher callback order after Ctrl+C.
        """
        await asyncio.to_thread(self._exerciseShutdown, "asgi", ["--no-reload"])

    async def testWindowsControlPipeLeavesStdinAvailable(
        self,
        app: IApplication,
    ) -> None:
        """
        Keep the CRT stdin descriptor available until the supervisor stops the worker.

        Parameters
        ----------
        app : IApplication
            Application supplying metadata for the normal worker environment.

        Returns
        -------
        None
            Check HTTP progress with the pipe open and shutdown on a byte or EOF.
        """
        if os.name != "nt":
            self.skipTest("The embedded worker uses its control pipe on Windows.")
        for signal_byte in (b"x", b""):
            with self.subTest(signal_byte=signal_byte):
                await asyncio.to_thread(self._exerciseControlPipe, app, signal_byte)

    def _exerciseControlPipe(self, app: IApplication, signal_byte: bytes) -> None:
        """
        Drive the embedded worker over HTTP while keeping its control pipe open.

        Parameters
        ----------
        app : IApplication
            Application supplying worker launch metadata.
        signal_byte : bytes
            Byte to stop the worker, or empty bytes to close the writer instead.

        Returns
        -------
        None
            Check the response, worker exit status and HTTP shutdown callback.
        """
        with TemporaryDirectory(prefix="orionis control pipe ") as temporary:
            base = Path(temporary)
            root = base / "project"
            write_project(root, base / "watch", base / "value")
            with (root / "routes/api.py").open("a", encoding="utf-8") as routes:
                routes.write(
                    dedent("""
                    class DescriptorController(BaseController):
                        async def get(self) -> JSONResponse:
                            with os.fdopen(os.dup(0), "rb", buffering=0) as stdin:
                                return JSONResponse(stdin.seekable())

                    Route.get("/descriptor", [DescriptorController, "get"])
                    """),
                )
            with (root / "bootstrap/app.py").open("a", encoding="utf-8") as bootstrap:
                bootstrap.write(
                    dedent("""
                    from orionis.foundation.enums.lifespan import Lifespan
                    from orionis.foundation.enums.runtimes import Runtime

                    async def record_shutdown():
                        (root / "stopped").touch()

                    app.on(Lifespan.SHUTDOWN, record_shutdown, runtime=Runtime.HTTP)
                    """),
                )
            with socket.socket() as binding:
                binding.bind(("127.0.0.1", 0))
                port = binding.getsockname()[1]
            options = ServeOptions(
                root=root,
                host="127.0.0.1",
                port=port,
                interface="rsgi",
                log_level=None,
                mount=None,
                route="/static",
                production=False,
            )
            env = {**child_environment(app, options, ()), "PYTHONPATH": str(_REPO)}
            log = base / "worker.log"
            with (
                log.open("wb") as output,
                subprocess.Popen(
                    [
                        sys.executable,
                        "-B",
                        "-m",
                        "orionis.console.commands.serve.worker",
                        "bootstrap.app:app",
                    ],
                    cwd=root,
                    env=env,
                    stdin=subprocess.PIPE,
                    stdout=output,
                    stderr=subprocess.STDOUT,
                ) as process,
            ):
                try:
                    # The worker starts its control thread before it can serve HTTP.
                    read_worker(process, port, ["initial", "single-initial"], log)
                    with closing(HTTPConnection("127.0.0.1", port, timeout=5)) as http:
                        http.request("GET", "/descriptor")
                        response = http.getresponse()
                        self.assertEqual(response.status, HTTPStatus.OK)
                        self.assertIsInstance(json.loads(response.read()), bool)
                    if signal_byte:
                        process.stdin.write(signal_byte)
                        process.stdin.flush()
                    else:
                        process.stdin.close()
                    self.assertEqual(process.wait(timeout=15), 0)
                    self.assertTrue((root / "stopped").is_file())
                finally:
                    if process.poll() is None:
                        process.kill()
                        process.wait(timeout=10)
            self.assertNotIn("Traceback", log.read_text(encoding="utf-8"))

    def _exerciseShutdown(self, interface: str, options: list[str]) -> None:
        """Interrupt a serving application and inspect its completed async callbacks.

        Parameters
        ----------
        interface : str
            Granian HTTP interface used by this application.
        options : list of str
            Additional arguments for the development server.

        Returns
        -------
        None
            No return value.
        """
        with TemporaryDirectory(prefix="orionis shutdown ") as temporary:
            base = Path(temporary)
            root = base / "application root"
            write_project(root, base / "watch", base / "setting.txt")
            events = base / "events.txt"
            with (root / "bootstrap/app.py").open("a", encoding="utf-8") as bootstrap:
                bootstrap.write(
                    dedent(f"""
                    import asyncio
                    import os
                    from orionis.foundation.enums.lifespan import Lifespan
                    from orionis.foundation.enums.runtimes import Runtime

                    events = Path({str(events)!r})
                    def record(runtime, event):
                        async def callback():
                            await asyncio.sleep(0.05)
                            with events.open("a", encoding="utf-8") as log:
                                print(runtime, event.name, os.getpid(), file=log)
                        return callback

                    for runtime in Runtime:
                        for event in Lifespan:
                            app.on(event, record(runtime.value, event), runtime=runtime)
                    for event in Lifespan:
                        app.on(event, record("any", event))
                    """),
                )
            with socket.socket() as binding:
                binding.bind(("127.0.0.1", 0))
                port = binding.getsockname()[1]

            log = base / "server.log"
            env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONPATH": str(_REPO)}
            command = [
                sys.executable,
                "-B",
                "-c",
                "from orionis.console.cli import main; raise SystemExit(main())",
                "serve",
                "--interface",
                interface,
                "--port",
                str(port),
                *options,
            ]
            startup = None
            if os.name == "nt":
                startup = subprocess.STARTUPINFO()
                startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startup.wShowWindow = subprocess.SW_HIDE
            with log.open("w", encoding="utf-8") as output:
                process = subprocess.Popen(
                    command,
                    cwd=root,
                    env=env,
                    stdout=output,
                    stderr=subprocess.STDOUT,
                    start_new_session=os.name != "nt",
                    creationflags=(
                        subprocess.CREATE_NEW_CONSOLE if os.name == "nt" else 0
                    ),
                    startupinfo=startup,
                )
            try:
                worker = read_worker(process, port, ["initial", "single-initial"], log)
                interrupt_server(process.pid)
                status = process.wait(timeout=30)
            finally:
                stop_tree(process)
            output_text = log.read_text(encoding="utf-8", errors="replace")
            self.assertEqual(status, 0, output_text)
            self.assertNotIn("Traceback (most recent call last)", output_text)
            shared, scoped = [], []
            for line in events.read_text(encoding="utf-8").splitlines():
                (shared if line.startswith("any ") else scoped).append(line)
            launcher = scoped[0].split()[-1]
            self.assertEqual(
                scoped,
                [
                    f"cli STARTUP {launcher}",
                    f"http STARTUP {worker}",
                    f"http SHUTDOWN {worker}",
                    f"cli SHUTDOWN {launcher}",
                ],
            )
            self.assertCountEqual(
                shared,
                [
                    f"any STARTUP {launcher}",
                    f"any SHUTDOWN {launcher}",
                    f"any STARTUP {worker}",
                    f"any SHUTDOWN {worker}",
                ],
            )
