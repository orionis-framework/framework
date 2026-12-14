"""Dispatch CLI test commands for applications and framework checkouts."""

import sys
import tomllib
from pathlib import Path
from runpy import run_path
from orionis.aio import Loop
from orionis.console.bootstrap import run_application
from orionis.console.stdio import redirected_test_output


def _is_framework_checkout(root: Path) -> bool:
    """
    Identify the framework source tree by its CLI and project metadata.

    Parameters
    ----------
    root : pathlib.Path
        Candidate directory containing a repository test helper.

    Returns
    -------
    bool
        Whether the project declares the Orionis distribution.
    """
    if not (root / "orionis/console/cli.py").is_file():
        return False
    try:
        with (root / "pyproject.toml").open("rb") as stream:
            project = tomllib.load(stream).get("project")
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return False
    return isinstance(project, dict) and project.get("name") == "orionis"


def run_test_command(root: Path, arguments: list[str]) -> int:
    """
    Run the project's test command with redirected output safe for legacy pipes.

    Parameters
    ----------
    root : pathlib.Path
        Current project directory.
    arguments : list of str
        Reactor program name, test signature and original options.

    Returns
    -------
    int
        Command exit status, or two for a mismatched framework installation.
    """
    with redirected_test_output():
        helper = root / "tests" / "framework_cli.py"
        if not helper.is_file() or not _is_framework_checkout(root):
            return run_application(root, arguments)
        if root.resolve() != Path(__file__).resolve().parents[2]:
            sys.stderr.write(
                "The active Orionis installation comes from a different path. "
                "Run `uv sync --locked --extra jwt` in this checkout, then "
                "`uv run orionis tests`.\n",
            )
            return 2
        run_tests = run_path(str(helper))["run_tests"]
        return Loop.run(run_tests(arguments))
