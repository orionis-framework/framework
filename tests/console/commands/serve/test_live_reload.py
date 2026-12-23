# ruff: noqa: PT009, S603
# Launch and terminate only the local server process created by this fixture.
"""
Exercise the Granian supervisor through the packaged CLI.

Read values cached by the worker at import time so a response proves a restart.
"""

from __future__ import annotations

import asyncio
import json
import os
import signal
import socket
import subprocess
import sys
import time
from http import HTTPStatus
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import dedent
from orionis.test import TestCase

_REPO = Path(__file__).resolve().parents[4]


def write_project(root: Path, directory: Path, single_file: Path) -> None:
    """Write a minimal application with independent directory and file watch targets.

    Parameters
    ----------
    root : Path
        Temporary project root.
    directory : Path
        External directory containing a watched value.
    single_file : Path
        External file watched independently of its parent directory.

    Returns
    -------
    None
        No return value.
    """
    (root / "bootstrap").mkdir(parents=True)
    (root / "routes").mkdir()
    (root / "public assets").mkdir()
    (root / "bootstrap/__init__.py").touch()
    (root / "routes/__init__.py").touch()
    (root / ".env").touch()
    (root / "public assets/hello world.txt").write_text("served", encoding="utf-8")
    directory.mkdir()
    (directory / "version.txt").write_text("initial", encoding="utf-8")
    single_file.write_text("single-initial", encoding="utf-8")
    (root / "bootstrap/app.py").write_text(
        dedent(f"""\
        from pathlib import Path
        from orionis import Application
        from orionis.environment.core.dot_env import DotEnv

        root = Path(__file__).resolve().parents[1]
        DotEnv(str(root / ".env"))
        app = Application(root)
        sources = ["routes", {str(directory)!r}, {str(single_file)!r}]
        app.compile(invalidation_paths=sources)
        app.withConfigApp(key=b"x" * 32, env="development")
        app.withRouting(api="routes/api.py")
        app.create()
        app.config("filesystems.disks.public.path", "public assets")
        app.config("filesystems.disks.public.url", "/static assets")
        """),
        encoding="utf-8",
    )
    (root / "routes/api.py").write_text(
        dedent(f"""\
        import os
        from pathlib import Path
        from orionis.http import JSONResponse
        from orionis.http.base import BaseController
        from orionis.support.facades import Route

        watched = Path({str(directory)!r}) / "version.txt"
        directory_value = watched.read_text(encoding="utf-8")
        single_value = Path({str(single_file)!r}).read_text(encoding="utf-8")

        class ProbeController(BaseController):
            async def get(self) -> JSONResponse:
                return JSONResponse([os.getpid(), directory_value, single_value])

        Route.get("/probe", [ProbeController, "get"])
        """),
        encoding="utf-8",
    )


def read_worker(
    process: subprocess.Popen,
    port: int,
    values: list[str],
    log: Path,
) -> int:
    """
    Wait for a worker that imported the requested configuration values.

    Parameters
    ----------
    process : subprocess.Popen
        Reactor launcher or Unix Granian supervisor.
    port : int
        Reserved loopback port.
    values : list[str]
        Values expected from the worker's module-level snapshot.
    log : Path
        Local supervisor output used to diagnose startup and reload failures.

    Returns
    -------
    int
        Process ID serving the matching response.
    """
    deadline = time.monotonic() + 90
    seen = None
    while process.poll() is None and time.monotonic() < deadline:
        connection = HTTPConnection("127.0.0.1", port, timeout=1)
        try:
            connection.request("GET", "/probe")
            response = connection.getresponse()
            body = response.read()
            seen = response.status, body[:160]
            if response.status == HTTPStatus.OK:
                pid, *snapshot = json.loads(body)
                if snapshot == values:
                    return pid
        except OSError, ValueError:
            pass
        finally:
            connection.close()
        time.sleep(0.1)
    tail = log.read_text(encoding="utf-8", errors="replace")[-3500:]
    message = f"Worker response {seen!r}, exit {process.poll()}: {tail}"
    raise AssertionError(message)


def stop_tree(process: subprocess.Popen) -> None:
    """Terminate the process tree created by this test and wait for its exit.

    Parameters
    ----------
    process : subprocess.Popen
        Fixture process owning the local Granian supervisor.

    Returns
    -------
    None
        No return value.
    """
    if process.poll() is not None:
        return
    if os.name == "nt":
        taskkill = Path(os.environ["SYSTEMROOT"]) / "System32" / "taskkill.exe"
        subprocess.run(
            [str(taskkill), "/T", "/F", "/PID", str(process.pid)],
            check=False,
            capture_output=True,
            timeout=10,
        )
    else:
        os.killpg(process.pid, signal.SIGTERM)
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        if os.name == "nt":
            process.kill()
        else:
            os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=5)


class TestLiveReload(TestCase):
    """
    Verify development serving under paths containing spaces and apostrophes.

    The probe boots a real application, reads static content and edits watched files.
    """

    async def testReactorReloadsExternalDirectoryAndFile(self) -> None:
        """
        Replace the worker after editing each watched filesystem target.

        Returns
        -------
        None
            Verify three worker identities, their imported data and the static route.
        """
        await asyncio.to_thread(self._exerciseServer)

    def _exerciseServer(self) -> None:
        """
        Drive a temporary server from a background test thread.

        Returns
        -------
        None
            Stop the server tree after the HTTP and filesystem assertions.
        """
        with TemporaryDirectory(prefix="orionis serve's ") as temporary:
            base = Path(temporary)
            root = base / "application root"
            watched = base / "watched directory"
            single = base / "isolated config.txt"
            write_project(root, watched, single)
            with socket.socket() as binding:
                binding.bind(("127.0.0.1", 0))
                port = binding.getsockname()[1]
            log = base / "supervisor.log"
            env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONPATH": str(_REPO)}
            with log.open("w", encoding="utf-8") as output:
                process = subprocess.Popen(
                    [
                        sys.executable,
                        "-B",
                        "-m",
                        "orionis.console.cli",
                        "serve",
                        "--port",
                        str(port),
                        "--log",
                    ],
                    cwd=root,
                    env=env,
                    stdout=output,
                    stderr=subprocess.STDOUT,
                    start_new_session=os.name != "nt",
                )
            try:
                first = read_worker(process, port, ["initial", "single-initial"], log)
                connection = HTTPConnection("127.0.0.1", port, timeout=3)
                try:
                    connection.request("GET", "/static%20assets/hello%20world.txt")
                    self.assertEqual(connection.getresponse().read(), b"served")
                finally:
                    connection.close()
                (watched / "version.txt").write_text("new directory", encoding="utf-8")
                second = read_worker(
                    process,
                    port,
                    ["new directory", "single-initial"],
                    log,
                )
                single.write_text("new file", encoding="utf-8")
                third = read_worker(process, port, ["new directory", "new file"], log)
                self.assertEqual(len({first, second, third}), 3)
            finally:
                stop_tree(process)
