"""
Identify the command in a console invocation.

Distinguish the launcher token from a command named ``reactor``.
"""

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
"""
Identify leading launcher tokens accepted by the console kernel.
"""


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
    # A second "reactor" is the interactive command, not another launcher.
    index = 0
    launcher_seen = False
    while index < len(arguments):
        item = arguments[index]
        if item == "reactor" or (
            index == 0 and PurePosixPath(item.replace("\\", "/")).stem == "reactor"
        ):
            if launcher_seen:
                break
            launcher_seen = True
        elif item not in ignore_flags:
            break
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
