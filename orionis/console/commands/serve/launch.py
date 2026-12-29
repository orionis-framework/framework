"""
Resolve a Granian development launch into shell-independent arguments.

Process execution consumes an argument list. Shell quoting applies only to exports.
"""

from __future__ import annotations

import ipaddress
import os
import re
import shlex
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import unquote
from orionis.environment import Env
from orionis.metadata.framework import PYTHON_REQUIRES, VERSION

if TYPE_CHECKING:
    from orionis.foundation.contracts.application import IApplication

_POWERSHELL_QUOTES = str.maketrans(
    {mark: mark * 2 for mark in "'\u2018\u2019\u201a\u201b"},
)
"""Double PowerShell's single-quote delimiters inside literal arguments."""

_MAX_PORT = 65_535
"""Limit configured ports to the TCP port range."""

_APP_PORT_KEY = "app.port"
"""Identify the application setting that permits an ephemeral HTTP port."""


class ServeOptionError(ValueError):
    """Report invalid server settings without exposing environment values."""


def _environment(key: str) -> object:
    """Read a typed server setting and treat blank strings as absent.

    Parameters
    ----------
    key : str
        Environment key selected by the command.

    Returns
    -------
    object
        Parsed value or None for an unset or blank setting.
    """
    try:
        value = Env.get(key)
    except (TypeError, ValueError) as exc:
        message = f"Invalid value for {key}."
        raise ServeOptionError(message) from exc
    return (value.strip() or None) if isinstance(value, str) else value


def _environment_host() -> str | None:
    """Read a bind address without URL components or an embedded port.

    Returns
    -------
    str or None
        Configured hostname or IP address, or None for application defaults.
    """
    host = _environment("APP_HOST")
    if host is None:
        return None
    if isinstance(host, str):
        if re.fullmatch(r"\w[\w.-]*", host, flags=re.ASCII):
            return host
        try:
            return str(ipaddress.IPv6Address(host))
        except ValueError:
            pass
    message = "APP_HOST must be a hostname or an IP address without a port."
    raise ServeOptionError(message)


def _port(value: object, key: str) -> int | None:
    """Validate a TCP port without accepting booleans or truncating floats.

    Parameters
    ----------
    value : object
        Parsed option or None when omitted.
    key : str
        Name of the option, environment variable or application setting.

    Returns
    -------
    int or None
        Requested TCP port or None to use the existing fallback.
    """
    if value is None:
        return None
    if isinstance(value, str) and re.fullmatch(r"\d{1,5}", value, flags=re.ASCII):
        value = int(value)
    # Preserve ephemeral backend binds requested through existing interfaces.
    if key in ("--port", _APP_PORT_KEY) and type(value) is int and value == 0:
        return 0
    if type(value) is not int or not 1 <= value <= _MAX_PORT:
        message = f"{key} must be an integer between 1 and 65535."
        raise ServeOptionError(message)
    return value


def _debug_port(arguments: dict, http_port: int, vite_port: int | None) -> int | None:
    """
    Resolve the debugger listener independently of the application host.

    Parameters
    ----------
    arguments : dict
        Parsed serve arguments.
    http_port : int
        HTTP listener port after configuration overrides.
    vite_port : int or None
        Explicit Vite listener port, if requested.

    Returns
    -------
    int or None
        Validated port or None when debugging is disabled.

    Raises
    ------
    ServeOptionError
        If a flag requires the debugger or two listeners share a port.
    """
    port = _port(arguments.get("debug_port"), "--debug-port")
    if not arguments.get("debugger"):
        if port is not None or arguments.get("debug_wait"):
            message = "--debug-port and --debug-wait require --debugger."
            raise ServeOptionError(message)
        return None
    port = port or 5678
    if port == http_port:
        message = "--debug-port must differ from the Orionis port."
        raise ServeOptionError(message)
    if port == vite_port:
        message = "--debug-port must differ from the Vite port."
        raise ServeOptionError(message)
    return port


def watch_paths(app: IApplication, root: Path) -> tuple[Path, ...]:
    """
    Collect unique existing watch targets relative to the application root.

    Parameters
    ----------
    app : IApplication
        Application supplying its compiled invalidation files and directories.
    root : Path
        Resolved application root used for relative paths and fallback.

    Returns
    -------
    tuple
        Stable targets with descendants of watched directories omitted.
    """
    if not app.compiled:
        return (root,)
    candidates = {
        (root / path).resolve()
        for path in (
            *app.compiledInvalidationPathsDirs,
            *app.compiledInvalidationPathsFiles,
        )
    }
    selected: list[Path] = []
    for path in sorted(candidates, key=lambda value: (len(value.parts), value)):
        if (
            not any(path.is_relative_to(parent) for parent in selected)
            and path.exists()
        ):
            selected.append(path)
    return tuple(selected) or (root,)


@dataclass(frozen=True, slots=True)
class ServeOptions:
    """
    Share resolved socket, logging and static settings across server strategies.

    An optional public disk is mounted when its directory exists.

    Attributes
    ----------
    root : pathlib.Path
        Absolute application directory used to launch Granian.
    host : str
        Address on which the server listens.
    port : int
        TCP port on which the server listens.
    interface : str
        Application protocol requested by the launcher.
    log_level : str or None
        Minimum Granian log level, or None to disable server logging.
    mount : pathlib.Path or None
        Existing directory from which Granian serves the public disk.
    route : str
        Decoded URL path under which the public disk is mounted.
    production : bool
        Whether to apply the production worker and reload settings.
    vite_port : int or None
        Fixed Vite port for hot reload or None for automatic selection.
    debug_port : int or None
        Local debugger listener port or None for a normal launch.
    """

    root: Path
    host: str
    port: int
    interface: str
    log_level: str | None
    mount: Path | None
    route: str
    production: bool
    vite_port: int | None = None
    debug_port: int | None = None

    @classmethod
    def resolve(cls, app: IApplication, arguments: dict) -> ServeOptions:
        """
        Read application settings and apply explicit command arguments.

        Parameters
        ----------
        app : IApplication
            Configured application to serve.
        arguments : dict
            Parsed CLI overrides including host, port and interface.

        Returns
        -------
        ServeOptions
            Effective options for both native and embedded Granian servers.
        """
        root = Path(app.basePath).resolve()
        production = app.isProduction()
        host = (
            arguments.get("host")
            or _environment_host()
            or app.config("app.host")
            or ("0.0.0.0" if production else "127.0.0.1")  # noqa: S104
        )
        if not isinstance(host, str):
            message = "The Orionis host must be a string."
            raise ServeOptionError(message)
        port = _port(arguments.get("port"), "--port")
        if port is None:
            port = _port(_environment("APP_PORT"), "APP_PORT")
        if port is None:
            port = _port(app.config(_APP_PORT_KEY), _APP_PORT_KEY)
        if port is None:
            port = 8000
        vite_port = None
        if arguments.get("hot"):
            vite_port = _port(arguments.get("vite_port"), "--vite-port") or _port(
                _environment("VITE_PORT"),
                "VITE_PORT",
            )
        filesystems = app.config("filesystems")
        disks = filesystems.get("disks", {}) if isinstance(filesystems, Mapping) else {}
        disk = disks.get("public", {})
        mount = (root / disk.get("path", "storage/app/public")).resolve()
        route = "/" + "/".join(
            filter(None, disk.get("url", "/static").strip().split("/")),
        )
        log_level = "error" if production else None
        if arguments.get("log_enabled"):
            log_level = "info"
        return cls(
            root=root,
            host=host,
            port=port,
            interface=arguments.get("interface") or "rsgi",
            log_level=log_level,
            mount=mount if mount.is_dir() else None,
            route=unquote(route),
            production=production,
            vite_port=vite_port,
            debug_port=_debug_port(arguments, port, vite_port),
        )


def _reload_arguments(app: IApplication, targets: tuple[Path, ...]) -> list[str]:
    """
    Build watcher options using absolute application paths.

    Parameters
    ----------
    app : IApplication
        Application declaring source and generated storage locations.
    targets : tuple
        Effective filesystem targets, empty when reload is disabled.

    Returns
    -------
    list[str]
        Flags and individual path arguments ready for Granian.
    """
    if not targets:
        return ["--no-reload"]
    flags = ["--reload"]
    for path in targets:
        flags.extend(["--reload-paths", str(path)])
    for key in ("storage_framework", "storage_logs"):
        flags.extend(["--reload-ignore-paths", str(app.path(key))])
    return flags


def child_environment(
    app: IApplication,
    options: ServeOptions,
    targets: tuple[Path, ...],
) -> dict[str, str]:
    """
    Publish effective launcher settings to the supervisor and its workers.

    Parameters
    ----------
    app : IApplication
        Application supplying its name and bootstrap timestamp.
    options : ServeOptions
        Resolved configuration for this invocation.
    targets : tuple
        Paths passed individually on the command line and as a native path list
        in the environment.

    Returns
    -------
    dict[str, str]
        Copy of the parent environment with matching Orionis and Granian settings.
    """
    workers = (
        (os.process_cpu_count() or 1) if options.production and os.name != "nt" else 1
    )
    loop = "auto" if os.name == "nt" else "uvloop"
    name = str(app.config("app.name") or "").lower().replace(" ", "-")
    name = "".join(c for c in name if c.isalnum() or c in "_-")[:64].lstrip("_-")
    return {
        **os.environ,
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "ORIONIS_FRAMEWORK_VERSION": VERSION,
        "ORIONIS_PYTHON_VERSION_REQUIRED": ".".join(map(str, PYTHON_REQUIRES[:2])),
        "ORIONIS_BUILD_TIMESTAMP_NS": str(app.startAt),
        "ORIONIS_APP_ROOT_PATH": str(options.root),
        "PWD": str(options.root),
        "GRANIAN_HOST": options.host,
        "GRANIAN_PORT": str(options.port),
        "GRANIAN_INTERFACE": options.interface,
        "GRANIAN_WORKERS": str(workers),
        "GRANIAN_LOOP": loop,
        "GRANIAN_PROCESS_NAME": name or "orionis-app",
        "GRANIAN_LOG_ENABLED": str(int(options.log_level is not None)),
        "GRANIAN_LOG_LEVEL": options.log_level or "warning",
        "GRANIAN_RELOAD": str(int(bool(targets))),
        "GRANIAN_RELOAD_PATHS": os.pathsep.join(map(str, targets)),
        "GRANIAN_STATIC_PATH_MOUNT": str(options.mount or ""),
        "GRANIAN_STATIC_PATH_ROUTE": options.route,
        "GRANIAN_STATIC_PATH_DIR_TO_FILE": "index.html",
    }


def entry_point_for(app: IApplication) -> str:
    """
    Resolve the application imported by a fresh HTTP worker.

    Parameters
    ----------
    app : IApplication
        Created application supplying its module and attribute.

    Returns
    -------
    str
        Import target shared by Granian and the Windows worker.
    """
    entry_point = app.entryPoint
    if not entry_point:
        message = "Granian requires a created application's import entry point."
        raise ValueError(message)
    return entry_point


def build_launch(
    app: IApplication,
    options: ServeOptions,
    *,
    reload: bool,
) -> tuple[list[str], dict[str, str]]:
    """
    Prepare native Granian arguments and an isolated child environment.

    Parameters
    ----------
    app : IApplication
        Application supplying worker metadata, entry point and invalidation paths.
    options : ServeOptions
        Settings shared with the embedded server.
    reload : bool
        Whether to watch the development sources for changes.

    Returns
    -------
    tuple[list[str], dict[str, str]]
        Ordered process arguments and the environment for the supervisor.
    """
    targets = watch_paths(app, options.root) if reload else ()
    env = child_environment(app, options, targets)
    argv = [
        sys.executable,
        "-B",
        "-m",
        "granian",
        "--working-dir",
        str(options.root),
        "--host",
        options.host,
        "--port",
        str(options.port),
        "--interface",
        options.interface,
        "--workers",
        env["GRANIAN_WORKERS"],
        "--loop",
        env["GRANIAN_LOOP"],
        "--process-name",
        env["GRANIAN_PROCESS_NAME"],
    ]
    argv.extend(
        ["--log-level", options.log_level] if options.log_level else ["--no-log"],
    )
    if options.mount is not None:
        argv.extend(
            [
                "--static-path-mount",
                str(options.mount),
                "--static-path-route",
                options.route,
                "--static-path-dir-to-file",
                "index.html",
            ],
        )
    argv.extend(_reload_arguments(app, targets))
    argv.append(entry_point_for(app))
    return argv, env


def shell_command(argv: list[str], *, windows: bool) -> str:
    """
    Quote a displayed command for PowerShell or a POSIX shell.

    Parameters
    ----------
    argv : list[str]
        Exact arguments passed to Granian.
    windows : bool
        Select PowerShell syntax for Windows.

    Returns
    -------
    str
        Copyable invocation preserving spaces, apostrophes and shell metacharacters.
    """
    if not windows:
        return shlex.join(argv)
    return "& " + " ".join(
        arg
        if re.fullmatch(r"[\w:./\\-]+", arg)
        else "'" + arg.translate(_POWERSHELL_QUOTES) + "'"
        for arg in argv
    )
