"""Load the project's console application and scope bootstrap recovery."""

from __future__ import annotations
from collections.abc import Generator, Sequence  # noqa: TC003 - runtime annotations
from contextlib import contextmanager
from contextvars import ContextVar
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
from orionis.console._arguments import command_name

_APP_MODULE = "bootstrap.app"
"""Name the console entry point supplied by the current application."""
_CONTEXTS = frozenset({"api", "ai", "console", "web", "websocket"})
"""Contexts used by ``bootstrap``."""
_COMMANDS = _CONTEXTS | {"config", "lifespan"}
"""Commands used by ``bootstrap``."""
_RECOVERING: ContextVar[str | None] = ContextVar(
    "orionis_bootstrap_route",
    default=None,
)
"""Context-local recovering isolated between asynchronous tasks."""


def run_application(root: Path, arguments: list[str]) -> int:
    """
    Dispatch a command to the application in the selected project.

    Parameters
    ----------
    root : pathlib.Path
        Application directory at the front of the module search path.
    arguments : list of str
        Reactor program name followed by the original command arguments.

    Returns
    -------
    int
        Exit status from the application's console handler.

    Raises
    ------
    ModuleNotFoundError
        If the entry point cannot be resolved inside the project's bootstrap.
    """
    project = root / "bootstrap"
    package = find_spec("bootstrap")
    if package and str(project) in (package.submodule_search_locations or ()):
        entry = find_spec(_APP_MODULE)
        if entry and entry.origin and Path(entry.origin).is_relative_to(project):
            from orionis.aio import Loop  # noqa: PLC0415 - defer until dispatch

            application = import_module(_APP_MODULE).app
            return Loop.run(application.handleCommand(arguments))

    message = (
        "Could not load bootstrap.app from this project. Run from the application "
        "root or use orionis tests in the framework checkout."
    )
    raise ModuleNotFoundError(message, name=_APP_MODULE)


@contextmanager
def bootstrap_recovery(arguments: Sequence[str] | None) -> Generator[None]:
    """
    Enable missing route recovery only for an exact bootstrap invocation.

    Parameters
    ----------
    arguments : collections.abc.Sequence[str] | None
        CLI arguments, optionally preceded by the Reactor executable.

    Yields
    ------
    None
        Run application initialization and command execution in this context.
    """
    # Recognize only supported commands and exclude help invocations.
    arguments = arguments or ()
    context = None
    prefix, _, candidate = command_name(arguments).partition(":")
    if (
        prefix == "bootstrap"
        and candidate in _COMMANDS
        and not {"--help", "-h"}.intersection(arguments)
    ):
        context = candidate
    # Restore nested contexts even when application initialization fails.
    token = _RECOVERING.set(context)
    try:
        yield
    finally:
        _RECOVERING.reset(token)


def recovering_route(context: str) -> bool:
    """
    Return whether this particular context is being explicitly repaired.

    Parameters
    ----------
    context : str
        Routing context whose missing files would otherwise prevent startup.

    Returns
    -------
    bool
        Whether startup may retain missing paths for this context alone.
    """
    # Restrict missing-file recovery to the selected routing context.
    return context in _CONTEXTS and _RECOVERING.get() == context


def bootstrap_recovery_active() -> bool:
    """
    Return whether transient recovery configuration must bypass caches.

    Returns
    -------
    bool
        Whether a native route bootstrap command is currently initializing.
    """
    # Bypass compiled state for every supported bootstrap command.
    return _RECOVERING.get() is not None
