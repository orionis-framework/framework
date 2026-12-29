"""
Build the Orionis application shared by the ASGI and RSGI benchmarks.

Load the route from the isolated working directory prepared by the runner.
"""

from pathlib import Path
from orionis import Application


def create_application() -> Application:
    """
    Load the API routes staged in the benchmark working directory.

    Returns
    -------
    Application
        Orionis application in production mode with debugging and maintenance
        disabled.
    """
    return (
        Application(base_path=Path.cwd())
        .withRouting(api="_http_compare_routes.py")
        .withConfigApp(env="production", debug=False, maintenance=False)
        .create()
    )
