"""
Classify built-in commands for the interactive Reactor session.

Keep confirmation, process isolation and reload decisions independent.
"""

_RESTART_AFTER_CHANGE = frozenset({"key:generate", "optimize:clear", "packages"})
"""
Review and isolate changes that can invalidate the running application.
"""

_DATABASE_WRITES = frozenset(
    {
        "auth:migrate",
        "cache:migrate",
        "db:seed",
        "db:wipe",
        "migrate",
        "migrate:fresh",
        "migrate:refresh",
        "migrate:reset",
        "migrate:rollback",
        "queue:migrate",
        "schedule:migrate",
        "seed",
        "session:migrate",
    },
)
"""
Run database changes with their own connections and native confirmation prompts.
"""

_REVIEW = (
    _DATABASE_WRITES
    | _RESTART_AFTER_CHANGE
    | {
        "clear:cache",
        "clear:logs",
        "clear:testing",
        "clear:views",
        "down",
        "inertia:stop-ssr",
        "queue:clear",
        "queue:forget",
        "queue:retry",
        "up",
    }
)
"""
Ask for a deliberate review before changing data, credentials or availability.
"""

_CHILD = (
    _DATABASE_WRITES
    | _RESTART_AFTER_CHANGE
    | {
        "inertia:start-ssr",
        "queue:work",
        "schedule:work",
        "serve",
        "test",
        "tests",
    }
)
"""
Give long-running commands and special CLI entry points a fresh process.
"""

_RELOAD = _RESTART_AFTER_CHANGE | {
    "make:console-command",
    "make:console-listener",
    "make:provider",
}
"""
Identify commands that can invalidate imported modules or startup settings.
"""


def is_destructive(signature: str) -> bool:
    """
    Check whether a built-in command requires an impact review.

    Parameters
    ----------
    signature : str
        Registered command name.

    Returns
    -------
    bool
        Whether to request confirmation in addition to any native prompts.
    """
    return signature in _REVIEW


def needs_process(signature: str) -> bool:
    """
    Select commands that need their own CLI lifecycle.

    Parameters
    ----------
    signature : str
        Registered command name.

    Returns
    -------
    bool
        Whether to run the command in a foreground child process.
    """
    return signature in _CHILD or signature.startswith("bootstrap:")


def needs_reload(signature: str) -> bool:
    """
    Identify commands that can change the active configuration or catalog.

    Parameters
    ----------
    signature : str
        Registered command name.

    Returns
    -------
    bool
        Whether to offer a session reload after successful execution.
    """
    return signature in _RELOAD or signature.startswith("bootstrap:")


def is_protocol(signature: str) -> bool:
    """
    Check whether a command requires dedicated protocol streams.

    Parameters
    ----------
    signature : str
        Registered command name.

    Returns
    -------
    bool
        Whether the session should show launch instructions instead of executing.
    """
    return signature == "mcp:start"
