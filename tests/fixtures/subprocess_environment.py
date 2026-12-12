"""Provide test subprocesses with imports from the current framework checkout."""

import os
from pathlib import Path


def checkout_environment() -> dict[str, str]:
    """Prepend the checkout to the Python search path of a child process.

    Returns
    -------
    dict[str, str]
        Copy of the current environment with the checkout ahead of inherited
        Python paths, so the child can use its own working directory.
    """
    repository = Path(__file__).resolve().parents[2]
    inherited = os.environ.get("PYTHONPATH")
    module_path = str(repository)
    if inherited:
        module_path += os.pathsep + inherited
    return {**os.environ, "PYTHONPATH": module_path}
