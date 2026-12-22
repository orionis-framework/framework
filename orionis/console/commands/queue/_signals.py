"""Install temporary worker shutdown handlers on the main thread."""

import asyncio
import signal
from contextlib import suppress
from functools import partial
from threading import current_thread, main_thread
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from types import FrameType
    from orionis.queues.contracts.worker import IWorker


def _stop_worker(worker: IWorker, _signal: int, _frame: FrameType | None) -> None:
    """
    Request graceful draining after a process termination signal.

    Parameters
    ----------
    worker : orionis.queues.contracts.worker.IWorker
        Active worker that should stop reserving jobs.
    _signal : int
        Delivered process signal.
    _frame : types.FrameType | None
        Interrupted interpreter frame.

    Returns
    -------
    None
        The worker stops accepting reservations and drains active jobs.
    """
    worker.stop()


class WorkerSignals:
    """Install temporary worker shutdown handlers on the main thread."""

    __slots__ = ("_handlers", "_loop", "_worker")
    """Declare the instance attribute slots reserved by this class."""

    def __init__(self, worker: IWorker) -> None:
        """
        Store the worker and currently running event loop.

        Parameters
        ----------
        worker : orionis.queues.contracts.worker.IWorker
            Worker receiving graceful shutdown requests.

        Returns
        -------
        None
            The signal manager retains the worker and its running event loop.
        """
        self._worker = worker
        """Worker receiving graceful shutdown requests."""
        self._loop = asyncio.get_running_loop()
        """Loop produced by ``asyncio.get_running_loop``."""
        self._handlers: dict[int, object] = {}
        """Handlers retained for dispatch or restoration during cleanup."""

    def __enter__(self) -> None:
        """
        Install portable signal callbacks without replacing thread handlers.

        Returns
        -------
        None
            Supported termination signals request a graceful worker stop.
        """
        if current_thread() is not main_thread():
            return
        for signum in (signal.SIGINT, signal.SIGTERM):
            self._handlers[signum] = signal.getsignal(signum)
            try:
                self._loop.add_signal_handler(signum, self._worker.stop)
            except NotImplementedError:
                signal.signal(signum, partial(_stop_worker, self._worker))

    def __exit__(self, *_exception: object) -> None:
        """
        Restore the application's previous signal handlers.

        Parameters
        ----------
        _exception : object
            Exception details from the context manager.

        Returns
        -------
        None
            The previous signal handlers are restored.
        """
        for signum, handler in self._handlers.items():
            with suppress(NotImplementedError):
                self._loop.remove_signal_handler(signum)
            signal.signal(signum, handler)
