"""
Restart the CLI with fresh imports only on an explicit reload.

Transfer the current selection and preferences through a temporary file.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from orionis.console.bootstrap import run_application

# Only public catalog identifiers cross a reload. Never persist command lines,
# form values, output, environment settings, or a user's search text.
resume: dict[str, object] = {}
"""
Restore public preferences supplied by the previous interpreter.
"""
pending: dict[str, object] = {}
"""
Collect safe session preferences for the next requested reload.
"""
_RESTART = 75
"""
Signal that the supervisor should read the next handoff file.
"""


def launch(root: Path, arguments: list[str]) -> int:
    """
    Run one application lifecycle and supervise requested restarts.

    Parameters
    ----------
    root : Path
        Project directory selected by the command launcher.
    arguments : list[str]
        Original invocation including the launcher token.

    Returns
    -------
    int
        Exit code of the final application lifecycle.
    """
    # Keep the original environment so a changed .env is read from disk.
    environment = os.environ.copy()
    pending.clear()
    code = run_application(root, arguments)
    if not pending or code:
        return code

    with TemporaryDirectory(prefix="orionis-reactor-") as folder:
        handoff = Path(folder) / "resume.json"
        handoff.write_text(json.dumps(pending), encoding="utf-8")
        pending.clear()
        # Use one supervisor for any number of reloads, including on Windows.
        while True:
            with subprocess.Popen(  # noqa: S603
                [
                    sys.executable,
                    "-B",
                    "-m",
                    "orionis.console.interactive",
                    str(handoff),
                ],
                cwd=root,
                env=environment,
            ) as child:
                while True:
                    try:
                        code = child.wait()
                        break
                    except KeyboardInterrupt:
                        # The foreground child handles the same console signal.
                        continue
            request = handoff.with_name("next.json")
            if code != _RESTART or not request.exists():
                return code
            request.replace(handoff)


def restart(handoff: Path) -> int:
    """
    Resume a session in a fresh interpreter after graceful shutdown.

    Parameters
    ----------
    handoff : Path
        Private file containing only selection and favorite identifiers.

    Returns
    -------
    int
        Session status or a request to start another clean interpreter.
    """
    resume.update(json.loads(handoff.read_text(encoding="utf-8")))
    options = ["--plain"] if resume.get("plain") else []
    code = run_application(Path.cwd(), ["reactor", "reactor", *options])
    if not code and pending:
        with handoff.with_name("next.json").open("x", encoding="utf-8") as stream:
            json.dump(pending, stream)
        return _RESTART
    return code
