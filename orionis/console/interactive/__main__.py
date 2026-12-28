"""
Resume the interactive launcher after a requested clean restart.

Accept the handoff file created by the supervising interpreter.
"""

import sys
from pathlib import Path
from orionis.console.interactive.launcher import restart

if __name__ == "__main__":
    if len(sys.argv[1:]) != 1 or Path(sys.argv[1]).name != "resume.json":
        sys.exit("Start the interactive console with 'orionis reactor'.")
    sys.exit(restart(Path(sys.argv[1])))
