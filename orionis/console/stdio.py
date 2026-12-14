"""Manage console streams for protocol traffic and redirected test output."""

from __future__ import annotations
import sys
from collections.abc import Generator, Sequence  # noqa: TC003 - runtime annotations
from contextlib import ExitStack, contextmanager, redirect_stdout
from contextvars import ContextVar
from io import TextIOWrapper
from typing import BinaryIO
from orionis.console._arguments import command_name

_PROTOCOL_STDOUT: ContextVar[BinaryIO | None] = ContextVar(
    "orionis_protocol_stdout",
)
"""Context-local protocol stdout isolated between asynchronous tasks."""


@contextmanager
def redirected_test_output() -> Generator[None]:
    """
    Escape test output that a redirected text stream cannot encode.

    Yields
    ------
    None
        Run the test command, then restore each stream's original error handler.
    """
    with ExitStack() as restore:
        for stream in (sys.stdout, sys.stderr):
            if (
                isinstance(stream, TextIOWrapper)
                and not stream.isatty()
                and stream.errors in {"strict", "surrogateescape"}
            ):
                restore.callback(stream.reconfigure, errors=stream.errors)
                stream.reconfigure(errors="backslashreplace")
        yield


def protocol_stdout(default: BinaryIO | None = None) -> BinaryIO | None:
    """
    Return the original protocol writer captured by the outermost command.

    Parameters
    ----------
    default : typing.BinaryIO or None, optional
        Writer to use when the caller is outside a protocol command.

    Returns
    -------
    typing.BinaryIO | None
        Captured binary output, or None when the captured stdout is text-only.
    """
    return _PROTOCOL_STDOUT.get(default)


@contextmanager
def protocol_stdio(arguments: Sequence[str] | None) -> Generator[None]:
    """
    Route MCP bootstrap, command, and shutdown diagnostics to STDERR.

    Nested application entry points retain the first binary protocol writer.
    Ordinary Reactor commands keep their existing output behavior.

    Parameters
    ----------
    arguments : collections.abc.Sequence[str] | None
        Arguments supplied for this operation.

    Yields
    ------
    None
        Yield control to the caller with the appropriate stdout routing.
    """
    if command_name(arguments) != "mcp:start":
        yield
        return
    stream = protocol_stdout(getattr(sys.stdout, "buffer", None))
    with _PROTOCOL_STDOUT.set(stream), redirect_stdout(sys.stderr):
        yield
