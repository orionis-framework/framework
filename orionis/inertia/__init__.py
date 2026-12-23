"""Load the requested page API without importing any optional transports."""

from typing import TYPE_CHECKING as _TYPE_CHECKING
from orionis._exports import resolve_export as _resolve_export

if _TYPE_CHECKING:
    from orionis.inertia.contracts import IInertia
    from orionis.inertia.properties.listeners import live
    from orionis.inertia.properties.declarations import (
        always,
        deep_merge as deepMerge,  # noqa: N812 - fluent public alias
        defer,
        merge,
        once,
        optional,
        scroll,
    )
    from orionis.inertia.inertia import Inertia

__all__ = [
    "IInertia",
    "Inertia",
    "always",
    "deepMerge",
    "defer",
    "live",
    "merge",
    "once",
    "optional",
    "scroll",
]

_EXPORTS = {
    "IInertia": ("orionis.inertia.contracts", "IInertia"),
    "Inertia": ("orionis.inertia.inertia", "Inertia"),
    "live": ("orionis.inertia.properties.listeners", "live"),
    "deepMerge": ("orionis.inertia.properties.declarations", "deep_merge"),
    **{
        name: ("orionis.inertia.properties.declarations", name)
        for name in ("always", "defer", "merge", "once", "optional", "scroll")
    },
}
"""Public names and their deferred implementation modules."""


def __getattr__(name: str) -> object:
    """
    Resolve explicit exports once per Python interpreter.

    Parameters
    ----------
    name : str
        Public Inertia symbol requested by the importer.

    Returns
    -------
    object
        Public page service or property helper requested by name.
    """
    return _resolve_export(globals(), _EXPORTS, name)


def __dir__() -> list[str]:
    """List both loaded and lazy symbols.

    Returns
    -------
    list[str]
        Sorted names available for module introspection.
    """
    return sorted(globals().keys() | _EXPORTS.keys())
