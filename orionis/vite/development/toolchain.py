"""Resolve trusted Node tools and limit inherited process variables."""

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Literal

_HOST = frozenset(
    {
        "COMSPEC",
        "HOME",
        "LANG",
        "LC_ALL",
        "LOCALAPPDATA",
        "PATH",
        "PATHEXT",
        "SYSTEMDRIVE",
        "SYSTEMROOT",
        "TEMP",
        "TMP",
        "TMPDIR",
        "TZ",
        "USERPROFILE",
        "WINDIR",
    },
)
"""Keep the operating system settings needed to run Node and npm."""

_REGISTRY = frozenset(
    {
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "NO_PROXY",
        "NODE_EXTRA_CA_CERTS",
        "NPM_CONFIG_CACHE",
        "NPM_CONFIG_CAFILE",
        "NPM_CONFIG_OFFLINE",
        "NPM_CONFIG_PREFER_OFFLINE",
        "NPM_CONFIG_REGISTRY",
        "NPM_CONFIG_USERCONFIG",
        "NPM_TOKEN",
        "NODE_AUTH_TOKEN",
    },
)
"""Restrict registry access settings to the installation process."""


def find_tool(name: str) -> str:
    """Resolve a fixed frontend tool without searching the working directory.

    Parameters
    ----------
    name : str
        Node or npm executable name.

    Returns
    -------
    str
        Absolute executable selected from explicit PATH directories.

    Raises
    ------
    ValueError
        If the caller supplies an unknown tool name.
    RuntimeError
        If the tool is missing from the system search path.
    """
    if name not in {"node", "npm"}:
        message = "Unknown frontend tool."
        raise ValueError(message)
    filename = name
    if os.name == "nt":
        filename += ".cmd" if name == "npm" else ".exe"
    for directory in os.get_exec_path():
        folder = Path(directory.strip('"'))
        if folder.is_absolute() and (tool := shutil.which(str(folder / filename))):
            return tool
    message = f"Install Node.js with npm to run the Vite client ({name})."
    raise RuntimeError(message)


def tool_environment(tool: Literal["npm", "vite", "hot", "ssr"]) -> dict[str, str]:
    """Limit inherited settings to the needs of each frontend process.

    Parameters
    ----------
    tool : str
        Dependency installer, browser compiler, dev server or SSR renderer.

    Returns
    -------
    dict[str, str]
        Fresh environment without implicit backend settings or Node flags.
    """
    allowed = _HOST
    if tool == "npm":
        allowed |= _REGISTRY
    elif tool == "vite":
        # Reactor must resolve the same browser directory as the parent.
        allowed |= {"PUBLIC_PATH", "ORIONIS_VITE_BUILD_DIRECTORY"}
    public = tool in ("vite", "hot")
    env = {
        key: value
        for key, value in os.environ.items()
        if key.upper() in allowed or (public and key.startswith("VITE_"))
    }
    if public and sys.prefix != sys.base_prefix:
        env["VIRTUAL_ENV"] = sys.prefix
    if tool != "npm":
        env["NODE_ENV"] = "development" if tool == "hot" else "production"
    return env


def run_tool(client: Path, name: str, *args: str) -> None:
    """Run a fixed npm or Node invocation in the selected project directory.

    Parameters
    ----------
    client : pathlib.Path
        Trusted client directory.
    name : str
        Local tool to resolve.
    *args : str
        Separate command arguments supplied by the launcher.

    Returns
    -------
    None
        Wait for completion before starting the development server.

    Raises
    ------
    RuntimeError
        If the required frontend tool is missing or exits unsuccessfully.
    """
    executable = find_tool(name)
    try:
        # Resolve a fixed tool and pass each argument separately without a shell.
        subprocess.run(  # noqa: S603
            [executable, *args],
            cwd=client,
            env=tool_environment("npm" if name == "npm" else "vite"),
            stdin=subprocess.DEVNULL,
            check=True,
        )
    except subprocess.CalledProcessError as error:
        message = f"Vite client preparation failed ({name}, exit {error.returncode})."
        raise RuntimeError(message) from error
