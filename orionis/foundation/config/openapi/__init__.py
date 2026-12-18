"""Expose OpenAPI configuration independently of the HTTP documentation tools."""

from typing import TYPE_CHECKING as _TYPE_CHECKING
from orionis._exports import resolve_export as _resolve_export

if _TYPE_CHECKING:
    from orionis.foundation.config.openapi.entities.openapi import (
        Contact,
        Info,
        License,
        OpenAPIConfig,
    )

__all__ = ["Contact", "Info", "License", "OpenAPIConfig"]
_EXPORTS = {
    name: ("orionis.foundation.config.openapi.entities.openapi", name)
    for name in __all__
}
"""Public configuration types and their defining module."""


def __getattr__(name: str) -> object:
    """Resolve and cache the requested configuration type.

    Parameters
    ----------
    name : str
        Public name requested from the package.

    Returns
    -------
    object
        Configuration class from its defining module.
    """
    return _resolve_export(globals(), _EXPORTS, name)


def __dir__() -> list[str]:
    """List loaded attributes and declared exports.

    Returns
    -------
    list[str]
        Sorted public and loaded names.
    """
    return sorted(globals().keys() | _EXPORTS.keys())
