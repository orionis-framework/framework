"""Identify the command in a console invocation."""

from __future__ import annotations
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

LAUNCHER_TOKENS = frozenset(
    {
        "reactor",
        "-c",
        "-m",
        "-",
        "-i",
        "-q",
        "-B",
        "-O",
        "-OO",
        "-v",
        "-vv",
        "-d",
        "-x",
        "-E",
        "-s",
        "-S",
        "-u",
        "-I",
        "-W",
    },
)
"""Identify leading launcher tokens accepted by the console kernel."""


def command_index(
    arguments: Sequence[str],
    ignore_flags: frozenset[str] = LAUNCHER_TOKENS,
) -> int:
    """
    Locate the command after the optional Reactor script and interpreter flags.

    Parameters
    ----------
    arguments : collections.abc.Sequence[str]
        Original command-line tokens.
    ignore_flags : frozenset of str, optional
        Tokens to skip before the command.

    Returns
    -------
    int
        Index of the command, or the sequence length for an empty invocation.
    """
    if not arguments:
        return 0
    first = arguments[0]
    # Preserve one-letter command namespaces when parsing paths on Windows.
    index = int(
        first == "reactor" or PurePosixPath(first.replace("\\", "/")).stem == "reactor",
    )
    while index < len(arguments) and arguments[index] in ignore_flags:
        index += 1
    return index


def command_name(arguments: Sequence[str] | None) -> str:
    """
    Read the selected command without consuming the caller's arguments.

    Parameters
    ----------
    arguments : collections.abc.Sequence[str] or None
        Original command-line tokens.

    Returns
    -------
    str
        Command signature, or an empty string if only launcher tokens were given.
    """
    arguments = arguments or ()
    index = command_index(arguments)
    return arguments[index] if index < len(arguments) else ""
