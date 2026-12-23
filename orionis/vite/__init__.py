"""Expose native Vite services without importing the renderer at startup."""

from typing import TYPE_CHECKING as _TYPE_CHECKING
from orionis._exports import resolve_export as _resolve_export

if _TYPE_CHECKING:
    from orionis.foundation.config.vite import ViteConfig
    from orionis.vite.assets.manifest import ViteError
    from orionis.vite.assets.paths import VitePaths
    from orionis.vite.contracts.vite import IVite
    from orionis.vite.vite import Vite

__all__ = ["IVite", "Vite", "ViteConfig", "ViteError", "VitePaths"]

_EXPORTS = {
    "IVite": ("orionis.vite.contracts.vite", "IVite"),
    "Vite": ("orionis.vite.vite", "Vite"),
    "ViteConfig": ("orionis.foundation.config.vite", "ViteConfig"),
    "ViteError": ("orionis.vite.assets.manifest", "ViteError"),
    "VitePaths": ("orionis.vite.assets.paths", "VitePaths"),
}
"""Resolve native Vite services only on demand."""


def __getattr__(name: str) -> object:
    """
    Resolve explicit exports once per Python interpreter.

    Parameters
    ----------
    name : str
        Public Vite symbol requested by the importer.

    Returns
    -------
    object
        Public Vite service or settings type requested by name.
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
