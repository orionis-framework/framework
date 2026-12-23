"""Run the framework's tests against a temporary application."""

from pathlib import Path
from tempfile import TemporaryDirectory
from orionis import Application
from orionis.environment.core.dot_env import DotEnv
from orionis.test.contracts.engine import ITestingEngine

_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
"""Locate the test sources independently of the temporary application."""


async def run_tests(arguments: list[str]) -> int:
    """Dispatch the native test command with an isolated application root.

    Parameters
    ----------
    arguments : list of str
        Console program name, test command and its arguments.

    Returns
    -------
    int
        Exit status from the framework's console kernel.
    """
    with TemporaryDirectory(prefix="orionis-test-") as directory:
        root = Path(directory)
        DotEnv(str(root / ".env"))
        app = Application(base_path=root)
        app.withConfigApp(
            env="testing",
            debug=False,
            language_path=str(_REPOSITORY_ROOT / "tests" / "fixtures" / "lang"),
        )
        app.withConfigDatabase(
            default="sqlite",
            connections={"sqlite": {"database": ":memory:"}},
        )
        app.create()
        engine = await app.make(ITestingEngine)
        engine.setDiscoveryRoot(
            _REPOSITORY_ROOT,
            exclude_dirs=(Path("tests/real_database"),),
        )
        return await app.handleCommand(arguments)
