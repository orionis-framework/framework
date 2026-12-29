# ruff: noqa: PT009
# Use the framework's TestCase assertions for live debugger checks.
"""
Exercise HTTP breakpoints through debugpy's Debug Adapter Protocol.

Use loopback sockets to reproduce an editor session without starting an IDE.
"""

from __future__ import annotations

import asyncio
import json
import os
import socket
import subprocess
import sys
import time
from contextlib import closing
from http import HTTPStatus
from http.client import HTTPConnection, parse_headers
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING
from orionis.test import TestCase
from tests.console.commands.serve.test_live_reload import (
    read_worker,
    stop_tree,
    write_project,
)

if TYPE_CHECKING:
    from io import BufferedRWPair
    from typing import Any

_HOST = "127.0.0.1"
_REPO = Path(__file__).resolve().parents[4]


def _connect(process: subprocess.Popen, port: int, log: Path) -> socket.socket:
    """
    Wait for the debug adapter to accept the test client.

    Parameters
    ----------
    process : subprocess.Popen
        Isolated CLI process.
    port : int
        Debugger port on the loopback interface.
    log : Path
        Unbuffered console output signaling that debugpy has finished startup.

    Returns
    -------
    socket.socket
        Connected client with a bounded read timeout.

    Raises
    ------
    AssertionError
        If the server exits or never starts accepting connections.
    """
    deadline = time.monotonic() + 45
    while process.poll() is None and time.monotonic() < deadline:
        if b"Waiting for debugger" in log.read_bytes():
            return socket.create_connection((_HOST, port), timeout=20)
        time.sleep(0.1)
    tail = log.read_text(encoding="utf-8", errors="replace")[-1200:]
    message = f"Debugger unavailable on port {port}, exit {process.poll()}: {tail}"
    raise AssertionError(message)


def _send(stream: BufferedRWPair, seq: int, command: str, **arguments: object) -> None:
    """
    Send one framed debug adapter request.

    Parameters
    ----------
    stream : io.BufferedRWPair
        Connected adapter stream.
    seq : int
        Ascending request number.
    command : str
        Protocol command name.
    **arguments : object
        Command-specific parameters.

    Returns
    -------
    None
        Flush the complete request.
    """
    request = {
        "seq": seq,
        "type": "request",
        "command": command,
        "arguments": arguments,
    }
    payload = json.dumps(request).encode()
    stream.write(f"Content-Length: {len(payload)}\r\n\r\n".encode() + payload)
    stream.flush()


def _receive(stream: BufferedRWPair, name: str) -> dict[str, Any]:
    """
    Read the expected response or event, skipping unrelated notifications.

    Parameters
    ----------
    stream : io.BufferedRWPair
        Connected adapter stream.
    name : str
        Response command or event to await.

    Returns
    -------
    dict
        Message body supplied by the adapter.

    Raises
    ------
    AssertionError
        If a request fails or the expected message never arrives.
    """
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        length = parse_headers(stream).get("Content-Length")
        if not length:
            break
        packet = json.loads(stream.read(int(length)))
        if packet.get("success") is False:
            raise AssertionError(packet)
        if name in (packet.get("command"), packet.get("event")):
            return packet.get("body", {})
    message = f"Missing debugger message {name!r}"
    raise AssertionError(message)


class TestServeDebuggerIntegration(TestCase):
    """
    Drive a real debug adapter and a controller in an isolated application.

    Use the CLI's own HTTP server for both protocol checks.
    """

    async def testControllerBreakpointResumesHttpRequest(self) -> None:
        """
        Pause a controller and resume its HTTP response on both interfaces.

        Returns
        -------
        None
            Check each protocol against a fresh application and debug adapter.
        """
        if find_spec("debugpy") is None:
            self.skipTest("Install orionis[debugger] to test live breakpoints.")
        for interface in ("asgi", "rsgi"):
            with self.subTest(interface=interface):
                await asyncio.to_thread(self._exerciseServer, interface)

    def _exerciseServer(self, interface: str) -> None:
        """
        Launch an isolated application and attach before HTTP startup.

        Parameters
        ----------
        interface : str
            Granian HTTP interface.

        Returns
        -------
        None
            Stop the process tree after the breakpoint check.
        """
        with TemporaryDirectory(prefix="orionis debug ") as temporary:
            base = Path(temporary)
            root = base / "project"
            write_project(root, base / "watch", base / "value")
            with socket.socket() as http, socket.socket() as adapter:
                http.bind((_HOST, 0))
                adapter.bind((_HOST, 0))
                port, debug_port = http.getsockname()[1], adapter.getsockname()[1]

            argv = [
                sys.executable,
                "-B",
                "-m",
                "orionis.console.cli",
                "serve",
                "--debugger",
                "--debug-wait",
                "--debug-port",
                str(debug_port),
                "--interface",
                interface,
                "--host",
                _HOST,
                "--port",
                str(port),
            ]
            env = {
                **os.environ,
                "PYTHONPATH": str(_REPO),
                "PYTHONIOENCODING": "utf-8",
                "PYTHONUNBUFFERED": "1",
                "APP_ENV": "development",
                "APP_DEBUG": "true",
            }
            log = base / "server.log"
            with log.open("wb") as output:
                process = subprocess.Popen(  # noqa: S603 - launch the local CLI only
                    argv,
                    cwd=root,
                    env=env,
                    stdout=output,
                    stderr=subprocess.STDOUT,
                    start_new_session=os.name != "nt",
                )
            try:
                with (
                    _connect(process, debug_port, log) as client,
                    client.makefile("rwb") as stream,
                    socket.socket() as probe,
                ):
                    probe.settimeout(0.5)
                    self.assertNotEqual(probe.connect_ex((_HOST, port)), 0)
                    _send(
                        stream,
                        1,
                        "initialize",
                        adapterID="debugpy",
                        clientID="orionis",
                        linesStartAt1=True,
                        columnsStartAt1=True,
                        pathFormat="path",
                    )
                    _receive(stream, "initialize")
                    _send(
                        stream,
                        2,
                        "attach",
                        connect={"host": _HOST, "port": debug_port},
                    )
                    _receive(stream, "initialized")
                    _send(stream, 3, "configurationDone")
                    _receive(stream, "configurationDone")
                    pid = read_worker(process, port, ["initial", "single-initial"], log)
                    self._hitBreakpoint(stream, root / "routes/api.py", port, pid)
                    _send(stream, 7, "disconnect", terminateDebuggee=False)
                    _receive(stream, "disconnect")
            finally:
                stop_tree(process)

    def _hitBreakpoint(
        self,
        stream: BufferedRWPair,
        route: Path,
        port: int,
        pid: int,
    ) -> None:
        """
        Verify a controller breakpoint and resume the original request.

        Parameters
        ----------
        stream : io.BufferedRWPair
            Attached debug adapter stream.
        route : Path
            File defining the fixture's controller.
        port : int
            HTTP port of the development server.
        pid : int
            Process that answered the readiness probe.

        Returns
        -------
        None
            Verify the paused line, response status and worker identity.
        """
        lines = route.read_text(encoding="utf-8").splitlines()
        line = next(
            i for i, text in enumerate(lines, 1) if "return JSONResponse" in text
        )
        _send(
            stream,
            4,
            "setBreakpoints",
            source={"path": str(route)},
            breakpoints=[{"line": line}],
        )
        self.assertTrue(
            _receive(stream, "setBreakpoints")["breakpoints"][0]["verified"],
        )
        with closing(HTTPConnection(_HOST, port, timeout=20)) as http:
            http.request("GET", "/probe")
            stopped = _receive(stream, "stopped")
            self.assertEqual(stopped["reason"], "breakpoint")
            _send(stream, 5, "stackTrace", threadId=stopped["threadId"])
            frame = _receive(stream, "stackTrace")["stackFrames"][0]
            self.assertTrue(route.samefile(frame["source"]["path"]))
            self.assertEqual(frame["line"], line)
            _send(stream, 6, "continue", threadId=stopped["threadId"])
            _receive(stream, "continue")
            response = http.getresponse()
            self.assertEqual(response.status, HTTPStatus.OK)
            self.assertEqual(
                json.loads(response.read()),
                [pid, "initial", "single-initial"],
            )
