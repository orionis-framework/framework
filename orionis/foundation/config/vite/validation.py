"""Validate relative Vite paths in configuration and browser manifests."""

import re

_INVALID_PATH = re.compile(r"[\x00-\x1f\x7f\ud800-\udfff\\:%?#]")
"""Reject controls, unpaired Unicode surrogates and ambiguous URL delimiters."""


def is_relative_path(value: object) -> bool:
    """
    Check whether a Vite path contains only unambiguous relative segments.

    Parameters
    ----------
    value : object
        Candidate path relative to the application or build directory.

    Returns
    -------
    bool
        True for a relative POSIX path without traversal or URL controls.
    """
    return (
        isinstance(value, str)
        and not _INVALID_PATH.search(value)
        and all(
            part not in ("", ".", "..") and not part.endswith((" ", "."))
            for part in value.split("/")
        )
    )
