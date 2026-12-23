"""Constrain Vite reads and writes to trusted project directories."""

from __future__ import annotations

import stat
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


def inside_project(root: Path, path: Path) -> Path:
    """Check each project path component before following any redirects.

    Parameters
    ----------
    root : pathlib.Path
        Canonical application or client directory.
    path : pathlib.Path
        Candidate absolute path, including any missing components.

    Returns
    -------
    pathlib.Path
        Original path under the trusted root.

    Raises
    ------
    ValueError
        If the path escapes the root or traverses a symlink or junction.
    """
    message = f"Vite paths must stay inside the application: {path}"
    if not path.is_relative_to(root) or ".." in path.parts:
        raise ValueError(message)
    current = root
    for part in path.relative_to(root).parts:
        current /= part
        if current.is_symlink() or current.is_junction():
            raise ValueError(message)
    return path


def control_file(root: Path, path: Path) -> Path:
    """Validate a private file before writing or locking it.

    Parameters
    ----------
    root : pathlib.Path
        Trusted directory for the control file.
    path : pathlib.Path
        Existing or proposed file path.

    Returns
    -------
    pathlib.Path
        Missing file or regular file with a single name.

    Raises
    ------
    ValueError
        If an existing path redirects writes or refers to a special file.
    """
    inside_project(root, path)
    try:
        details = path.stat(follow_symlinks=False)
    except FileNotFoundError:
        return path
    if not stat.S_ISREG(details.st_mode) or details.st_nlink != 1:
        message = "Vite control files must be regular files without links."
        raise ValueError(message)
    return path
