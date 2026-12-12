# ruff: noqa: PLC0415
# Keep runtime reflection annotations and intentionally deferred imports.
"""Dispatch Orionis commands from the project's working directory."""

import os
import sys
from contextlib import ExitStack
from importlib import import_module
from io import TextIOWrapper
from pathlib import Path
from orionis.console.startup import startup_feedback
from orionis.console.stdio import protocol_stdio


def _escape_redirected_test_output(restore: ExitStack) -> None:
    """Keep test reports writable on pipes with a limited character set.

    Parameters
    ----------
    restore : contextlib.ExitStack
        Restore the original error handlers after the command returns.

    Returns
    -------
    None
        Escape characters that the redirected test stream cannot encode.
    """
    for stream in (sys.stdout, sys.stderr):
        if (
            isinstance(stream, TextIOWrapper)
            and not stream.isatty()
            and stream.errors in {"strict", "surrogateescape"}
        ):
            restore.callback(stream.reconfigure, errors=stream.errors)
            stream.reconfigure(errors="backslashreplace")


def _declares_framework_project(root: Path) -> bool:
    """Identify a source checkout whose CLI comes from another installation.

    Parameters
    ----------
    root : pathlib.Path
        Candidate containing the framework CLI and its repository test helper.

    Returns
    -------
    bool
        Whether the project declares the Orionis distribution.
    """
    import tomllib

    try:
        with (root / "pyproject.toml").open("rb") as stream:
            project = tomllib.load(stream).get("project")
    except (FileNotFoundError, tomllib.TOMLDecodeError):
        return False
    return isinstance(project, dict) and project.get("name") == "orionis"


def main() -> int:
    """
    Run framework checkout tests or dispatch a local application command.

    Run ``test`` and ``tests`` in the framework checkout using its temporary
    test application. Load the consumer's ``bootstrap.app`` for application
    commands. Disable bytecode writes in this process and child
    interpreters, preserving command arguments, standard streams, and the
    application's command lifecycle.

    Returns
    -------
    int
        Exit code returned by the application's console handler.

    Notes
    -----
    Console-script imports happen before this function runs. To prevent their
    bytecode caches too, set ``PYTHONDONTWRITEBYTECODE=1`` before starting Python.
    """
    sys.dont_write_bytecode = True
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    root = Path.cwd()
    sys.path.insert(0, str(root))
    arguments = ["reactor", *sys.argv[1:]]

    with startup_feedback(arguments), protocol_stdio(arguments), ExitStack() as restore:
        from orionis.aio import Loop

        source_cli = root / "orionis" / "console" / "cli.py"
        checkout_tests = root / "tests" / "framework_cli.py"
        testing = len(arguments) > 1 and arguments[1] in {"test", "tests"}
        if testing:
            _escape_redirected_test_output(restore)
        if testing and source_cli.is_file() and checkout_tests.is_file():
            if root.resolve() == Path(__file__).resolve().parents[2]:
                from runpy import run_path

                run_tests = run_path(str(checkout_tests))["run_tests"]
                arguments[1] = "test"
                return Loop.run(run_tests(arguments))
            if _declares_framework_project(root):
                sys.stderr.write(
                    "The active Orionis installation comes from a different path. "
                    "Run `uv sync --locked --extra jwt` in this checkout, then "
                    "`uv run orionis tests`.\n",
                )
                return 2

        try:
            application = import_module("bootstrap.app").app
        except ModuleNotFoundError as error:
            if (
                error.name in {"bootstrap", "bootstrap.app"}
                and not (root / "bootstrap" / "app.py").is_file()
            ):
                error.add_note(
                    "Run this command from the application root containing "
                    "bootstrap/app.py. In the framework checkout, run orionis tests.",
                )
            raise
        return Loop.run(application.handleCommand(arguments))


if __name__ == "__main__":
    sys.exit(main())
