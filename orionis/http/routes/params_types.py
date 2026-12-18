"""Define params types for http routes."""

import re
import uuid
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterator

_PARAM_RE = re.compile(r"\{(\w+)(?::(\w+))?\}")
"""Match route placeholders and their optional converter names."""

PARAM_TYPES = {
    "str": {
        "pattern": r"[^/]+",
        "converter": str,
    },
    "slug": {
        "pattern": r"[a-z0-9-]+",
        "converter": str,
    },
    "int": {
        "pattern": r"\d+",
        "converter": int,
    },
    "uuid": {
        "pattern": (
            r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
        ),
        "converter": uuid.UUID,
    },
}
"""Param types definitions used by ``params_types``."""


def path_tokens(path: str) -> Iterator[re.Match[str]]:
    """Read route placeholders without losing converter names or literal spans.

    Parameters
    ----------
    path : str
        Registered path after group prefixes have been applied.

    Returns
    -------
    collections.abc.Iterator[re.Match[str]]
        Matches in path order with the name and optional converter as groups.
    """
    return _PARAM_RE.finditer(path)
