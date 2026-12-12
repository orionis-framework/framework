"""Expose the session, personal access token and JWT guards."""

from typing import TYPE_CHECKING as _TYPE_CHECKING
from orionis._exports import resolve_export as _resolve_export

if _TYPE_CHECKING:
    from orionis.auth.guards.session_guard import SessionGuard
    from orionis.auth.guards.token_guard import TokenGuard
    from orionis.auth.guards.jwt_guard import JwtGuard

__all__ = [
    "JwtGuard",
    "SessionGuard",
    "TokenGuard",
]
"""List the supported guard implementations."""

_EXPORTS = {
    "SessionGuard": ("orionis.auth.guards.session_guard", "SessionGuard"),
    "TokenGuard": ("orionis.auth.guards.token_guard", "TokenGuard"),
    "JwtGuard": ("orionis.auth.guards.jwt_guard", "JwtGuard"),
}
"""Map public names to their defining modules and attributes."""


def __getattr__(name: str) -> object:
    """
    Resolve and cache a public package export.

    Parameters
    ----------
    name : str
        Public attribute requested from this package.

    Returns
    -------
    object
        Exported object from its defining module.

    Raises
    ------
    AttributeError
        If the requested attribute is not exported.
    """
    return _resolve_export(globals(), _EXPORTS, name)


def __dir__() -> list[str]:
    """
    List loaded attributes and declared public exports.

    Returns
    -------
    list[str]
        Sorted attribute names available on this package.
    """
    return sorted(globals().keys() | _EXPORTS.keys())
