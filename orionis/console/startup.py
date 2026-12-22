"""Provide startup feedback for console commands."""

from __future__ import annotations
import os
import sys
from contextlib import contextmanager
from threading import Event, Lock, Thread, current_thread
from typing import TYPE_CHECKING
from orionis.console._arguments import command_name
from orionis.console.bootstrap import bootstrap_recovery

if TYPE_CHECKING:
    from collections.abc import Generator, Iterable, Sequence
    from typing import BinaryIO, Self, TextIO

_LABEL = "Inicializando Orionis"
"""Display this label beside the startup spinner."""
_INTERVAL = 0.08
"""Wait this many seconds between animation frames."""
_TRAVEL = 10
"""Move the pulse this many columns before reversing direction."""


def _animation(columns: int, encoding: str) -> tuple[tuple[str, ...], int]:
    """Build one cycle of equal-width frames for an interactive terminal.

    Parameters
    ----------
    columns : int
        Available terminal columns.
    encoding : str
        Encoding of the original error stream.

    Returns
    -------
    tuple[tuple[str, ``...``], int]
        Frames and their visible width, excluding ANSI color sequences.
    """
    spinner, track, pulse = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏", "░", "▒▓█▓▒"
    try:
        (spinner + track + pulse).encode(encoding)
    except LookupError, UnicodeError:
        spinner, track, pulse = "-\\|/", ".", "-=#=-"

    width = len(_LABEL) + 2
    bar_width = _TRAVEL + len(pulse) + 2
    show_bar = width + bar_width < columns
    if show_bar:
        width += bar_width

    color = "NO_COLOR" not in os.environ and (
        os.name != "nt" or "WT_SESSION" in os.environ or "TERM" in os.environ
    )
    if color:
        pulse = f"\x1b[96m{pulse}\x1b[0m"
    frames = []
    for step in range(2 * _TRAVEL):
        symbol = spinner[step % len(spinner)]
        if color:
            symbol = f"\x1b[96m{symbol}\x1b[0m"
        frame = f"{symbol} {_LABEL}"
        if show_bar:
            offset = _TRAVEL - abs(_TRAVEL - step)
            frame += f"  {track * offset}{pulse}{track * (_TRAVEL - offset)}"
        frames.append(frame)
    return tuple(frames), width


class _OutputProxy:
    """Delegate output while retiring a startup message before its first write."""

    def __init__(
        self,
        stream: TextIO | BinaryIO,
        feedback: _StartupFeedback,
    ) -> None:
        """
        Initialize a stream proxy with shared startup feedback.

        Parameters
        ----------
        stream : typing.TextIO | typing.BinaryIO
            Wrapped stream that receives delegated operations.
        feedback : orionis.console.startup._StartupFeedback
            Controller that clears the startup message before output.

        Returns
        -------
        None
            Store the stream and controller without creating a buffer proxy.
        """
        self._stream = stream
        """Wrapped stream that receives delegated operations."""
        self.feedback = feedback
        """Controller that clears the startup message before output."""
        self._buffer_proxy: _OutputProxy | None = None
        """Binary-stream proxy corresponding to the text output wrapper."""

    def __getattr__(self, name: str) -> object:
        """
        Delegate an unresolved attribute to the wrapped stream.

        Parameters
        ----------
        name : str
            Attribute name to retrieve from the wrapped stream.

        Returns
        -------
        object
            Attribute value exposed by the wrapped stream.
        """
        return getattr(self._stream, name)

    @property
    def buffer(self) -> _OutputProxy:
        """
        Return a cached proxy for the wrapped stream's binary buffer.

        Returns
        -------
        orionis.console.startup._OutputProxy
            Binary buffer proxy sharing the same feedback controller.
        """
        if self._buffer_proxy is None:
            self._buffer_proxy = _OutputProxy(self._stream.buffer, self.feedback)
        return self._buffer_proxy

    def write(self, value: str | bytes | bytearray | memoryview) -> int:
        """
        Write data and retire feedback before nonempty output.

        Parameters
        ----------
        value : str | bytes | bytearray | memoryview
            Text or binary data; empty values leave feedback unchanged.

        Returns
        -------
        int
            Number of characters or bytes written by the wrapped stream.
        """
        if value and self.feedback.active:
            self.feedback.finish()
        return self._stream.write(value)

    def writelines(self, lines: Iterable[str | bytes]) -> None:
        """
        Write each line through the proxy without adding separators.

        Parameters
        ----------
        lines : collections.abc.Iterable[str | bytes]
            Text or binary lines to forward in iteration order.

        Returns
        -------
        None
            Forward each line through ``write`` to retire active feedback.
        """
        for line in lines:
            self.write(line)

    def __enter__(self) -> Self:
        """
        Enter the wrapped stream's context and return this proxy.

        Returns
        -------
        typing.Self
            This proxy after entering the wrapped stream's context.
        """
        self._stream.__enter__()
        return self

    def __exit__(self, *arguments: object) -> bool | None:
        """
        Exit the wrapped stream's context with its exception details.

        Parameters
        ----------
        *arguments : object
            Exception type, exception value, and traceback to forward.

        Returns
        -------
        bool | None
            Exception-suppression result returned by the wrapped stream.
        """
        return self._stream.__exit__(*arguments)


class _StartupFeedback:
    """Animate startup independently of synchronous imports and the event loop."""

    def __init__(self, stdout: TextIO, stderr: TextIO, columns: int) -> None:
        """
        Initialize inactive startup feedback and its stream proxies.

        Parameters
        ----------
        stdout : typing.TextIO
            Original standard output stream to restore after feedback.
        stderr : typing.TextIO
            Original error stream used to display and clear the message.
        columns : int
            Available width of the interactive terminal.

        Returns
        -------
        None
            Store the streams and prepare their proxies and shared lock.
        """
        self.stdout = stdout
        """Original standard output stream to restore after feedback."""
        self.stderr = stderr
        """Original error stream used to display and clear the message."""
        encoding = getattr(stderr, "encoding", None) or "utf-8"
        self.frames, width = _animation(columns, encoding)
        """Cycle through frames sized for the original terminal."""
        self.erase = "\r" + " " * width + "\r"
        """Clear the indicator and return the cursor to the first column."""
        self.stopped = Event()
        """Signal the animation thread to stop before command output."""
        self.worker = Thread(target=self._animate, name="orionis-startup", daemon=True)
        """Refresh the indicator while the main thread loads the application."""
        self.active = False
        """Active flag used by ``_StartupFeedback``."""
        self.lock = Lock()
        """Serialize repaints and cleanup before command output."""
        self.stdout_proxy = _OutputProxy(stdout, self)
        """Stdout proxy produced by ``_OutputProxy``."""
        self.stderr_proxy = _OutputProxy(stderr, self)
        """Stderr proxy produced by ``_OutputProxy``."""

    def start(self) -> None:
        """
        Display the startup message and install temporary stream proxies.

        Returns
        -------
        None
            Activate feedback, replace both streams, and flush the message.
        """
        with self.lock:
            self.active = True
            sys.stdout = self.stdout_proxy
            sys.stderr = self.stderr_proxy
            self.stderr.write(self.frames[0])
            self.stderr.flush()
        try:
            self.worker.start()
        except RuntimeError:
            # Leave the first frame visible if threads are unavailable.
            self.stopped.set()

    def _animate(self) -> None:
        """Refresh the same line until output or cleanup retires the indicator.

        Returns
        -------
        None
            Stop rendering immediately when signalled or the terminal fails.
        """
        index = 0
        while not self.stopped.wait(_INTERVAL):
            with self.lock:
                if not self.active:
                    return
                if (
                    sys.stderr is not self.stderr_proxy
                    or sys.stdout is not self.stdout_proxy
                ):
                    continue
                index = (index + 1) % len(self.frames)
                try:
                    self.stderr.write("\r" + self.frames[index])
                    self.stderr.flush()
                except OSError, ValueError:
                    self.clear()
                    return

    def clear(self) -> None:
        """
        Clear active feedback and restore the original standard streams.

        Call while holding ``lock``. Suppress display I/O errors and restore
        only standard streams that still reference this controller's proxies.

        Returns
        -------
        None
            Deactivate feedback even if clearing the display fails.
        """
        if not self.active:
            return
        self.stopped.set()
        try:
            self.stderr.write(self.erase)
            self.stderr.flush()
        except OSError, ValueError, UnicodeError:  # NOSONAR
            # Feedback must never replace a command's error or exit status.
            pass
        finally:
            if sys.stdout is self.stdout_proxy:
                sys.stdout = self.stdout
            if sys.stderr is self.stderr_proxy:
                sys.stderr = self.stderr
            self.active = False

    def finish(self) -> None:
        """
        Retire startup feedback while holding its lock.

        Returns
        -------
        None
            Clear active feedback and restore the original streams.
        """
        with self.lock:
            self.clear()
        # A pending repaint can be waiting for the same lock.
        if self.worker is not current_thread() and self.worker.is_alive():
            self.worker.join()


def _interactive_width(arguments: Sequence[str] | None) -> int | None:
    """
    Determine the available width for interactive startup feedback.

    Parameters
    ----------
    arguments : collections.abc.Sequence[str] | None
        Reactor arguments, including the optional executable token.

    Returns
    -------
    int | None
        Usable terminal columns. Return ``None``
        for CI, MCP, redirected streams, nested feedback, dumb terminals,
        or insufficient terminal width.
    """
    if command_name(arguments) == "mcp:start":
        return None
    if "CI" in os.environ or os.environ.get("TERM", "").lower() == "dumb":
        return None
    if isinstance(sys.stdout, _OutputProxy) or isinstance(sys.stderr, _OutputProxy):
        return None
    try:
        if not sys.stdout.isatty() or not sys.stderr.isatty():
            return None
    except AttributeError, OSError, ValueError:
        return None

    try:
        columns = os.get_terminal_size(sys.stderr.fileno()).columns
    except AttributeError, OSError, ValueError:
        try:
            columns = int(os.environ.get("COLUMNS", "80"))
        except ValueError:
            columns = 80
    # Filling the last column may wrap; in a narrow terminal omit the message.
    return columns if len(_LABEL) + 2 < columns else None


def stop_startup_feedback() -> None:
    """
    Retire active feedback before executing a resolved command.

    Call before command execution to protect subprocess or ``os.write`` output
    that bypasses the proxies. Do nothing when no proxy is active.

    Returns
    -------
    None
        Clear active feedback and restore the original streams.
    """
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, _OutputProxy):
            stream.feedback.finish()
            return


@contextmanager
def startup_feedback(arguments: Sequence[str] | None) -> Generator[None]:
    """
    Show transient feedback during interactive CLI startup.

    Animate a spinner and a moving bar when space permits. Clear them on the
    first nonempty text or binary write, or when the context exits. Call
    ``stop_startup_feedback`` before dispatching native output. Disable
    feedback for pipes, redirection, CI, MCP, dumb terminals, and insufficient
    terminal width.

    Parameters
    ----------
    arguments : collections.abc.Sequence[str] | None
        Reactor arguments, including the optional executable token.

    Yields
    ------
    None
        Control to application bootstrap and command execution.
    """
    # Keep missing-route recovery scoped to this CLI startup invocation.
    with bootstrap_recovery(arguments):
        columns = _interactive_width(arguments)
        if columns is None:
            yield
            return
        feedback = _StartupFeedback(sys.stdout, sys.stderr, columns)
        try:
            try:
                feedback.start()
            except OSError, ValueError, UnicodeError:  # NOSONAR
                feedback.finish()
            yield
        finally:
            feedback.finish()
