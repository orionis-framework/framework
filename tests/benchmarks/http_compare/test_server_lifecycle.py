# ruff: noqa: PT009, PT027, SLF001
# Preserve native unittest assertions and exception checks.
# Exercise listener ownership and process cleanup at their internal boundaries.
"""
Check listener discovery, server readiness and worker cleanup.

Simulate process trees and server logs without starting external workers.
"""

import errno
import unittest
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Self
from unittest.mock import Mock, call, patch

from benchmarks.http_compare import run as compare_run


def _probe_connection() -> Mock:
    """
    Build a connection double with two persistent Hello World responses.

    Returns
    -------
    Mock
        Connection yielding two successful HTTP/1.1 text responses.
    """
    responses = []
    for _ in range(2):
        response = Mock(status=200, version=11, will_close=False)
        response.read.return_value = b"Hello World"
        response.getheader.return_value = "text/plain; charset=utf-8"
        responses.append(response)
    connection = Mock()
    connection.getresponse.side_effect = responses
    return connection


def _startup_log(
    directory: Path,
    pids: list[int],
    *,
    server: str = "granian",
    started: bool = True,
) -> Path:
    """
    Write fixture startup events for the selected server.

    Parameters
    ----------
    directory : Path
        Directory containing the generated server log.
    pids : list[int]
        Worker process identifiers to include in the log.
    server : str, optional
        Server whose native log format to use; default is ``granian``.
    started : bool, optional
        Include completed application startup events when true.

    Returns
    -------
    Path
        Path to the generated UTF-8 server log.
    """
    events = []
    for index, pid in enumerate(pids, 1):
        if server == "uvicorn":
            events.append(f"INFO:     Started server process [{pid}]\n")
            if started:
                events.append("INFO:     Application startup complete.\n")
        else:
            events.append(f"[INFO] Spawning worker-{index} with PID: {pid}\n")
            if started:
                events.append(f"[INFO] Started worker-{index}\n")
    path = directory / "server.log"
    path.write_text("".join(events), encoding="utf-8")
    return path


class TestServerLifecycle(unittest.TestCase):
    """
    Verify that each server owns its listeners and workers throughout a run.

    Cover both Granian and Uvicorn startup records and process groups.
    """

    def testAssignedPortUsesOnlyLiveOwnedListeners(self: Self) -> None:
        """
        Resolve one owned listener without guessing among unrelated connections.

        Returns
        -------
        None
            Ignore retired processes and non-listening endpoints; reject ambiguity.
        """
        process = Mock(pid=10)
        listener = Mock(
            status=compare_run.psutil.CONN_LISTEN,
            laddr=Mock(ip="127.0.0.1", port=12345),
        )
        connected = Mock(
            status=compare_run.psutil.CONN_ESTABLISHED,
            laddr=Mock(ip="127.0.0.1", port=12346),
        )
        owned = Mock()
        owned.is_running.return_value = True
        owned.net_connections.return_value = [listener, connected]
        retired = Mock()
        retired.is_running.return_value = False
        known = {10: owned, 20: retired}
        with patch.object(compare_run, "track_children"):
            self.assertEqual(compare_run._listening_port(process, known), 12345)
            retired.net_connections.assert_not_called()
            owned.net_connections.return_value = []
            self.assertIsNone(compare_run._listening_port(process, known))
            second = Mock(
                status=compare_run.psutil.CONN_LISTEN,
                laddr=Mock(ip="127.0.0.1", port=12347),
            )
            owned.net_connections.return_value = [listener, second]
            with self.assertRaisesRegex(RuntimeError, "multiple loopback listeners"):
                compare_run._listening_port(process, known)

    def testOrionisPreparationUsesOnlyTwoRootRequests(self: Self) -> None:
        """
        Verify Orionis preparation sends only two root requests.

        Returns
        -------
        None
            Check worker readiness, persistent requests, and connection cleanup.
        """
        process = Mock()
        process.poll.return_value = None
        variants = ("orionis-asgi", "orionis-rsgi")
        for name, workers in product(variants, range(1, 5)):
            with (
                self.subTest(framework=name, workers=workers),
                TemporaryDirectory() as temporary,
            ):
                pids = list(range(5678, 5678 + workers))
                log_path = _startup_log(Path(temporary), pids)
                connection = _probe_connection()
                with (
                    patch.object(compare_run, "track_children"),
                    patch.object(compare_run, "check_workers"),
                    patch.object(
                        compare_run.http.client,
                        "HTTPConnection",
                        return_value=connection,
                    ) as connect,
                    patch.object(compare_run.time, "sleep"),
                ):
                    result = compare_run.wait_until_ready(
                        process,
                        8000,
                        log_path,
                        workers,
                        {},
                        framework=compare_run.FRAMEWORKS[name],
                    )

                self.assertEqual(result, set(pids))
                connect.assert_called_once_with("127.0.0.1", 8000, timeout=1)
                self.assertEqual(
                    connection.request.call_args_list,
                    [
                        call("GET", "/"),
                        call("GET", "/"),
                    ],
                )
                self.assertEqual(connection.getresponse.call_count, 2)
                connection.close.assert_called_once_with()

    def testStartupWithoutWarmupNeverSendsHttpRequests(self: Self) -> None:
        """
        Verify other frameworks become ready without HTTP preparation.

        Returns
        -------
        None
            Confirm readiness uses TCP checks without sending HTTP requests.
        """
        process = Mock()
        process.poll.return_value = None
        variants = ("fastapi", "litestar", "starlette")
        for name, workers in product(variants, range(1, 5)):
            with (
                self.subTest(framework=name, workers=workers),
                TemporaryDirectory() as temporary,
            ):
                pids = list(range(5678, 5678 + workers))
                log_path = _startup_log(Path(temporary), pids, server="uvicorn")
                with (
                    patch.object(compare_run, "track_children"),
                    patch.object(compare_run, "check_workers") as check,
                    patch.object(
                        compare_run.http.client,
                        "HTTPConnection",
                    ) as connect,
                    patch.object(
                        compare_run.socket,
                        "create_connection",
                    ) as tcp,
                ):
                    result = compare_run.wait_until_ready(
                        process,
                        8000,
                        log_path,
                        workers,
                        {},
                        framework=compare_run.FRAMEWORKS[name],
                    )

                self.assertEqual(result, set(pids))
                self.assertEqual(
                    check.call_args_list,
                    [
                        call(process, set(pids), {}),
                        call(process, set(pids), {}),
                    ],
                )
                tcp.assert_called_once_with(("127.0.0.1", 8000), timeout=1)
                tcp.return_value.close.assert_called_once_with()
                connect.assert_not_called()

    def testStartupWithoutWarmupStillWaitsForWorkers(self: Self) -> None:
        """
        Verify skipping warmup does not bypass worker startup checks.

        Returns
        -------
        None
            Confirm incomplete worker startup blocks measurements until timeout.
        """
        process = Mock()
        process.poll.return_value = None
        with TemporaryDirectory() as temporary:
            log_path = _startup_log(Path(temporary), [5678], server="uvicorn")
            with (
                patch.object(compare_run, "track_children"),
                patch.object(compare_run, "check_workers") as check,
                patch.object(compare_run.http.client, "HTTPConnection") as connect,
                patch.object(compare_run.socket, "create_connection") as tcp,
                patch.object(compare_run.time, "sleep") as pause,
                patch.object(
                    compare_run.time,
                    "monotonic",
                    side_effect=[0, 0, 61],
                ),
                self.assertRaisesRegex(TimeoutError, "2 ready workers"),
            ):
                compare_run.wait_until_ready(
                    process,
                    8000,
                    log_path,
                    2,
                    {},
                    framework=compare_run.FRAMEWORKS["fastapi"],
                )

        check.assert_not_called()
        connect.assert_not_called()
        tcp.assert_not_called()
        pause.assert_called_once_with(0.1)

    def testUnstartedWorkerTimesOutBeforeMeasurements(self: Self) -> None:
        """
        Verify spawned workers require completed application startup.

        Returns
        -------
        None
            Confirm incomplete startup times out without opening HTTP connections.
        """
        process = Mock()
        process.poll.return_value = None
        with TemporaryDirectory() as temporary:
            log_path = _startup_log(
                Path(temporary),
                [5678, 5679],
                started=False,
            )
            with (
                patch.object(compare_run, "track_children"),
                patch.object(compare_run, "check_workers"),
                patch.object(
                    compare_run.http.client,
                    "HTTPConnection",
                ) as connect,
                patch.object(compare_run.time, "sleep"),
                patch.object(
                    compare_run.time,
                    "monotonic",
                    side_effect=[0, 0, 61],
                ),
                self.assertRaisesRegex(TimeoutError, "2 ready workers"),
            ):
                compare_run.wait_until_ready(
                    process,
                    8000,
                    log_path,
                    2,
                    {},
                    framework=compare_run.FRAMEWORKS["orionis-rsgi"],
                )

        connect.assert_not_called()

    def testUvicornWaitsForEveryApplicationStartup(self: Self) -> None:
        """
        Verify Uvicorn waits for every worker's application startup.

        Returns
        -------
        None
            Check that partial startup logs cannot admit a ready server.
        """
        process = Mock()
        process.poll.return_value = None
        for completed in (0, 1):
            with self.subTest(completed=completed), TemporaryDirectory() as temporary:
                log_path = _startup_log(
                    Path(temporary),
                    [5678, 5679],
                    server="uvicorn",
                    started=False,
                )
                with log_path.open("a", encoding="utf-8") as log:
                    log.write("INFO:     Application startup complete.\n" * completed)
                with (
                    patch.object(compare_run, "track_children"),
                    patch.object(compare_run, "check_workers") as check,
                    patch.object(compare_run.socket, "create_connection") as tcp,
                    patch.object(compare_run.time, "sleep"),
                    patch.object(
                        compare_run.time,
                        "monotonic",
                        side_effect=[0, 0, 61],
                    ),
                    self.assertRaisesRegex(TimeoutError, "Uvicorn.*2 ready workers"),
                ):
                    compare_run.wait_until_ready(
                        process,
                        8000,
                        log_path,
                        2,
                        {},
                        framework=compare_run.FRAMEWORKS["fastapi"],
                    )
                check.assert_not_called()
                tcp.assert_not_called()

    def testReadinessRejectsAnUnownedNativeWorker(self: Self) -> None:
        """
        Verify readiness rejects worker processes without ownership.

        Returns
        -------
        None
            Confirm foreign worker identifiers block HTTP preparation.
        """
        process = Mock()
        process.poll.return_value = None
        with TemporaryDirectory() as temporary:
            log_path = _startup_log(Path(temporary), [9999])
            with (
                patch.object(compare_run, "track_children"),
                patch.object(
                    compare_run.http.client,
                    "HTTPConnection",
                ) as connect,
                self.assertRaisesRegex(RuntimeError, "9999"),
            ):
                compare_run.wait_until_ready(
                    process,
                    8000,
                    log_path,
                    1,
                    {},
                    framework=compare_run.FRAMEWORKS["orionis-rsgi"],
                )

        connect.assert_not_called()

    def testPreparationRejectsInvalidHttpResponses(self: Self) -> None:
        """
        Verify probe status, payload, media type, and keep-alive checks.

        Returns
        -------
        None
            Confirm invalid payloads, statuses, media types, or keep-alive fail.
        """
        for status, body, content_type, version, will_close in (
            (500, b"Hello World", "text/plain", 11, False),
            (200, b"Hello World\n", "text/plain", 11, False),
            (200, b"Hello World", "application/json", 11, False),
            (200, b"Hello World", "text/plain", 10, False),
            (200, b"Hello World", "text/plain", 11, True),
        ):
            with self.subTest(
                status=status,
                body=body,
                content_type=content_type,
                version=version,
                will_close=will_close,
            ):
                response = Mock(
                    status=status,
                    version=version,
                    will_close=will_close,
                )
                response.read.return_value = body
                response.getheader.return_value = content_type
                connection = Mock()
                connection.getresponse.return_value = response
                with self.assertRaises(RuntimeError):
                    compare_run._probe_response(connection)
                response.read.assert_called_once_with()

    def testCleanupConfirmsExitingDarwinGroupDisappears(self: Self) -> None:
        """
        Verify that Darwin cleanup accepts only confirmed group removal.

        Returns
        -------
        None
            Check that a transient denial leads to signal-free probes.
        """
        process = Mock(pid=1234)
        process.poll.return_value = 0
        denied = PermissionError(errno.EPERM, "No signalable members")
        with (
            patch.object(compare_run.sys, "platform", "darwin"),
            patch.object(compare_run.signal, "SIGKILL", 9, create=True),
            patch.object(
                compare_run.os,
                "killpg",
                side_effect=[None, denied, denied, ProcessLookupError()],
                create=True,
            ) as send,
            patch.object(compare_run.time, "sleep"),
        ):
            compare_run.stop_server(process)
        self.assertEqual(
            send.call_args_list,
            [
                call(1234, compare_run.signal.SIGTERM),
                call(1234, 9),
                call(1234, 0),
                call(1234, 0),
            ],
        )

    def testCleanupPropagatesUnresolvedGroupDenials(self: Self) -> None:
        """
        Keep genuine process group permission failures visible.

        Returns
        -------
        None
            Check live supervisors, inaccessible groups and other platforms.
        """
        for platform, status, code, probe in (
            ("darwin", None, errno.EPERM, None),
            ("darwin", 0, errno.EACCES, None),
            ("darwin", 0, errno.EPERM, None),
            ("darwin", 0, errno.EPERM, PermissionError(errno.EPERM, "Denied")),
            ("linux", 0, errno.EPERM, None),
        ):
            process = Mock(pid=1234)
            process.poll.return_value = status
            denied = PermissionError(code, "Denied")
            with (
                self.subTest(platform=platform, status=status, code=code, probe=probe),
                patch.object(compare_run.sys, "platform", platform),
                patch.object(compare_run.signal, "SIGKILL", 9, create=True),
                patch.object(
                    compare_run.os,
                    "killpg",
                    side_effect=[denied, *([probe] * 20)],
                    create=True,
                ),
                patch.object(compare_run.time, "sleep"),
                self.assertRaises(PermissionError) as caught,
            ):
                compare_run._kill_server_group(process)
            self.assertIs(caught.exception, denied)

    def testCleanupStopsKnownWorkersAfterSupervisorHasExited(self: Self) -> None:
        """
        Verify cleanup and kill escalation for an orphaned Windows worker.

        Returns
        -------
        None
            Check owned worker termination and escalation after supervisor exit.
        """
        # Model an orphan that survives graceful termination and requires a kill.
        process = Mock(pid=1234)
        worker = Mock(pid=5678)
        known = {worker.pid: worker}
        with (
            patch.object(compare_run.sys, "platform", "win32"),
            patch.object(
                compare_run.psutil,
                "Process",
                side_effect=compare_run.psutil.NoSuchProcess(process.pid),
            ),
            patch.object(
                compare_run.psutil,
                "wait_procs",
                side_effect=[([], [worker]), ([worker], [])],
            ) as wait,
        ):
            compare_run.stop_server(process, known)

        worker.terminate.assert_called_once_with()
        worker.kill.assert_called_once_with()
        self.assertEqual(wait.call_args_list[0].args[0], [worker])
        self.assertEqual(wait.call_args_list[1].args[0], [worker])
        process.wait.assert_called_once_with(timeout=5)

    def testCleanupTerminatesEachOwnedProcessOnce(self: Self) -> None:
        """
        Verify cleanup terminates each owned process only once.

        Returns
        -------
        None
            Check supervisor and worker termination without redundant kills.
        """
        process = Mock(pid=1234)
        parent = Mock(pid=1234)
        worker = Mock(pid=5678)
        with (
            patch.object(compare_run.sys, "platform", "win32"),
            patch.object(compare_run, "track_children"),
            patch.object(compare_run.psutil, "Process", return_value=parent),
            patch.object(compare_run.psutil, "wait_procs", return_value=([], [])),
        ):
            compare_run.stop_server(process, {worker.pid: worker})

        parent.terminate.assert_called_once_with()
        worker.terminate.assert_called_once_with()
        parent.kill.assert_not_called()
        worker.kill.assert_not_called()
        process.wait.assert_called_once_with(timeout=5)

    def testNativeWorkersRequireALivingOwnedProcess(self: Self) -> None:
        """
        Verify dead, foreign, and zombie workers fail health checks.

        Returns
        -------
        None
            Confirm only living owned workers satisfy native readiness checks.
        """
        for scenario, pid in (
            ("dead", 5678),
            ("foreign", 9999),
            ("zombie", 5678),
        ):
            with self.subTest(scenario=scenario):
                process = Mock(pid=1234)
                process.poll.return_value = None
                worker = Mock(pid=5678)
                worker.is_running.return_value = scenario != "dead"
                worker.status.return_value = (
                    compare_run.psutil.STATUS_ZOMBIE
                    if scenario == "zombie"
                    else compare_run.psutil.STATUS_RUNNING
                )
                parent = Mock()
                parent.children.return_value = [worker]
                with (
                    patch.object(compare_run.psutil, "Process", return_value=parent),
                    self.assertRaisesRegex(RuntimeError, str(pid)),
                ):
                    compare_run.check_workers(process, {pid}, {})

    def testUvicornSingleWorkerIsTheServerProcess(self: Self) -> None:
        """
        Verify Uvicorn's main process counts as a living single worker.

        Returns
        -------
        None
            Check main-process ownership and rejection of dead or zombie states.
        """
        for status in ("running", "dead", "zombie"):
            with self.subTest(status=status):
                process = Mock(pid=1234)
                process.poll.return_value = None
                owner = Mock(pid=1234)
                owner.children.return_value = []
                owner.is_running.return_value = status != "dead"
                owner.status.return_value = (
                    compare_run.psutil.STATUS_ZOMBIE
                    if status == "zombie"
                    else compare_run.psutil.STATUS_RUNNING
                )
                with patch.object(
                    compare_run.psutil,
                    "Process",
                    return_value=owner,
                ):
                    if status == "running":
                        compare_run.check_workers(process, {1234}, {})
                    else:
                        with self.assertRaisesRegex(RuntimeError, "1234"):
                            compare_run.check_workers(process, {1234}, {})
