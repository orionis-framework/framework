"""
Run one command while the interactive interface has yielded the terminal.

Return control only after the command or its child process has stopped.
"""

from __future__ import annotations
import asyncio
import os
import signal
import subprocess
import sys
from contextlib import ExitStack, contextmanager, suppress
from pathlib import Path
from threading import current_thread, main_thread
from typing import TYPE_CHECKING
from orionis.console.interactive.policy import is_protocol, needs_process
from orionis.support.concurrency import complete_on_cancel

if TYPE_CHECKING:
    from collections.abc import Callable, Generator
    from types import FrameType
    from orionis.console.core.contracts.reactor import IReactor

_INTERRUPTED = 128 + signal.SIGINT
"""
Report a terminal interruption using the conventional CLI status.
"""

_GRACE_SECONDS = 10.0
"""
Allow foreground workers to finish their shutdown hooks before escalation.
"""

_SIGNAL_INTERVAL = 0.1
"""
Bound signal delivery latency while the Windows proactor waits for I/O.
"""


@contextmanager
def _interrupts(stop: Callable[[], None]) -> Generator[None]:
    """
    Route terminal interrupts to the active command on the owning loop.

    Parameters
    ----------
    stop : collections.abc.Callable
        Callback requesting cancellation or child shutdown.

    Yields
    ------
    None
        Restore the previous signal handlers when control returns to the prompt.
    """
    if current_thread() is not main_thread():
        yield
        return
    loop = asyncio.get_running_loop()
    timer = None

    def interrupt(_number: int, _frame: FrameType | None) -> None:
        """
        Wake the event loop to interrupt its current command.

        Parameters
        ----------
        _number : int
            Received terminal signal.
        _frame : types.FrameType or None
            Frame interrupted by the signal.

        Returns
        -------
        None
            Schedule cancellation on the loop instead of in the signal handler.
        """
        loop.call_soon_threadsafe(stop)

    def tick() -> None:
        """
        Bound Windows I/O waits so Python can process pending signals.

        Returns
        -------
        None
            Keep a single timer active until command completion.
        """
        nonlocal timer
        timer = loop.call_later(_SIGNAL_INTERVAL, tick)

    with ExitStack() as cleanup:
        signals = (signal.SIGINT,)
        if os.name == "nt":
            signals = (*signals, signal.SIGBREAK)
        for signum in signals:
            previous = signal.signal(signum, interrupt)
            cleanup.callback(signal.signal, signum, previous)
        if os.name == "nt":
            tick()
        try:
            yield
        finally:
            if timer is not None:
                timer.cancel()


async def _invoke(reactor: IReactor, signature: str, tokens: list[str]) -> int:
    """
    Contain process exits inside the command task before they reach asyncio.

    Parameters
    ----------
    reactor : IReactor
        Reactor already bound to the running application.
    signature : str
        Registered command name.
    tokens : list[str]
        Unmodified argument tokens.

    Returns
    -------
    int
        Command, parser or interrupt exit code.
    """
    try:
        return await reactor.call(signature, list(tokens))
    # Convert command exits to status codes so the explorer can keep running.
    except SystemExit as error:  # NOSONAR(S5754)
        if error.code is None:
            return 0
        return error.code if isinstance(error.code, int) else 1
    except KeyboardInterrupt, asyncio.CancelledError:
        return _INTERRUPTED


async def _run_local(reactor: IReactor, signature: str, tokens: list[str]) -> int:
    """
    Cancel only the active invocation and await its scope cleanup.

    Parameters
    ----------
    reactor : IReactor
        Application command dispatcher.
    signature : str
        Registered command name.
    tokens : list[str]
        Command arguments.

    Returns
    -------
    int
        Exit status after the command's scope has closed.
    """

    def stop() -> None:
        """
        Request cancellation once and protect subsequent command cleanup.

        Returns
        -------
        None
            Allow the command task to unwind its scope.
        """
        if not task.cancelling():
            task.cancel()

    with _interrupts(stop):
        task = asyncio.create_task(_invoke(reactor, signature, tokens))
        return await complete_on_cancel(task, on_cancel=stop)


async def _wait(
    process: asyncio.subprocess.Process,
    event: asyncio.Event,
    grace: float | None = None,
) -> bool:
    """
    Wait for process exit or a terminal interrupt without leaving waiters.

    Parameters
    ----------
    process : asyncio.subprocess.Process
        Foreground command.
    event : asyncio.Event
        Shutdown or escalation request.
    grace : float or None, optional
        Maximum graceful shutdown time in seconds.

    Returns
    -------
    bool
        Whether the process has exited.
    """
    async with asyncio.TaskGroup() as tasks:
        exited = tasks.create_task(process.wait())
        interrupted = tasks.create_task(event.wait())
        _, pending = await asyncio.wait(
            (exited, interrupted),
            return_when=asyncio.FIRST_COMPLETED,
            timeout=grace,
        )
        for waiter in pending:
            waiter.cancel()
    return process.returncode is not None


def _stop_child(process: asyncio.subprocess.Process, *, force: bool = False) -> None:
    """
    Signal the owned process group without interrupting the parent session.

    Parameters
    ----------
    process : asyncio.subprocess.Process
        Isolated command started in its own group.
    force : bool, optional
        Escalate after another interrupt or an expired shutdown deadline.

    Returns
    -------
    None
        Request termination only while the process is still running.
    """
    if process.returncode is not None:
        return
    with suppress(ProcessLookupError):
        if os.name != "nt":
            os.killpg(process.pid, signal.SIGKILL if force else signal.SIGINT)
        elif force:
            process.kill()
        else:
            try:
                process.send_signal(signal.CTRL_BREAK_EVENT)
            except OSError:
                # A detached Windows console cannot deliver console events.
                process.terminate()


async def _supervise(
    argv: list[str],
    stop: asyncio.Event,
    force: asyncio.Event,
) -> int:
    """
    Launch the installed Orionis CLI with the original terminal streams.

    Parameters
    ----------
    argv : list[str]
        Interpreter, module and unexpanded command tokens.
    stop : asyncio.Event
        First interrupt or session shutdown.
    force : asyncio.Event
        Repeated interrupt requesting immediate termination.

    Returns
    -------
    int
        Child status or the conventional interruption status.
    """
    process = await asyncio.create_subprocess_exec(
        *argv,
        cwd=Path.cwd(),
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
        start_new_session=os.name != "nt",
    )
    try:
        if await _wait(process, stop):
            code = await process.wait()
            return code if code >= 0 else 128 - code
        _stop_child(process)
        await _wait(process, force, _GRACE_SECONDS)
        return _INTERRUPTED
    finally:
        if process.returncode is None:
            _stop_child(process, force=True)
            await process.wait()


async def _run_child(signature: str, tokens: list[str], *, native: bool) -> int:
    """
    Own process creation, foreground execution and reaping across cancellation.

    Parameters
    ----------
    signature : str
        Command selected in the current project.
    tokens : list[str]
        Arguments passed directly to the interpreter without a shell.
    native : bool
        Whether the project selected the built-in definition.

    Returns
    -------
    int
        Exit status after the child has been reaped.
    """
    module = "orionis.console.cli"
    if os.name == "nt" and (not native or signature in {"queue:work", "schedule:work"}):
        module = "orionis.console.interactive.runner"
    argv = [sys.executable, "-B", "-m", module, signature, *tokens]
    stop = asyncio.Event()
    force = asyncio.Event()

    def interrupt() -> None:
        """
        Escalate a second terminal interrupt during graceful shutdown.

        Returns
        -------
        None
            Wake the child supervisor even if process creation is still pending.
        """
        (force if stop.is_set() else stop).set()

    with _interrupts(interrupt):
        return await complete_on_cancel(
            _supervise(argv, stop, force),
            on_cancel=interrupt,
        )


async def run_command(
    reactor: IReactor,
    signature: str,
    tokens: list[str],
    *,
    isolated: bool = False,
    native: bool = True,
) -> int:
    """
    Execute one selected command and return control to the interactive session.

    Parameters
    ----------
    reactor : IReactor
        Application dispatcher used for in-process execution.
    signature : str
        Effective command signature, including any registered project override.
    tokens : list[str]
        Arguments in their original order, including empty values.
    isolated : bool, optional
        Request a fresh CLI process for this invocation.
    native : bool, optional
        Apply built-in policies only when the selected definition is native.

    Returns
    -------
    int
        Command status, 130 for interruption, 2 for unsupported dispatch, or
        1 for a failure outside the normal command error handler.
    """
    if native and is_protocol(signature):
        return 2
    try:
        if isolated or (native and needs_process(signature)):
            if signature == "reactor":
                return 2
            return await _run_child(signature, tokens, native=native)
        return await _run_local(reactor, signature, tokens)
    except Exception:  # noqa: BLE001 - Never echo exceptions containing user input.
        return 1


def _child_interrupt(_number: int, frame: FrameType | None) -> None:
    """
    Forward a targeted Windows break to the child's current Ctrl+C handler.

    Parameters
    ----------
    _number : int
        Control event received by the isolated command.
    frame : types.FrameType or None
        Interrupted frame supplied by the interpreter.

    Returns
    -------
    None
        Preserve command shutdown hooks or let asyncio cancel its main task.
    """
    handler = signal.getsignal(signal.SIGINT)
    if callable(handler):
        handler(signal.SIGINT, frame)


if __name__ == "__main__":
    from orionis.console.cli import main

    # Windows can target a process group with CTRL_BREAK_EVENT only. Install
    # the bridge before bootstrap so a command can still supply its own handler.
    if os.name == "nt":
        signal.signal(signal.SIGBREAK, _child_interrupt)
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(_INTERRUPTED) from None
