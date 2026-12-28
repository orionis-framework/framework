"""
Dispatch Orionis commands from the project's working directory.

Select the interactive launcher only for an explicit Reactor session.
"""

import os
import sys
from pathlib import Path
from orionis.console._arguments import command_name
from orionis.console.bootstrap import run_application
from orionis.console.startup import startup_feedback
from orionis.console.stdio import protocol_stdio


def main() -> int:
    """
    Run the project's console command in the current interpreter.

    Disable bytecode writes for the application and its child interpreters.
    Commands use the current working directory as the project root.

    Returns
    -------
    int
        Exit status from the application or the framework checkout's test runner.
    """
    sys.dont_write_bytecode = True
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    root = Path.cwd()
    sys.path.insert(0, str(root))
    arguments = ["reactor", *sys.argv[1:]]

    with startup_feedback(arguments), protocol_stdio(arguments):
        signature = command_name(arguments)
        if signature == "reactor":
            from orionis.console.interactive.launcher import launch  # noqa: PLC0415

            return launch(root, arguments)
        if signature in {"test", "tests"}:
            from orionis.console._test_cli import run_test_command  # noqa: PLC0415

            return run_test_command(root, arguments)
        return run_application(root, arguments)


if __name__ == "__main__":
    sys.exit(main())
