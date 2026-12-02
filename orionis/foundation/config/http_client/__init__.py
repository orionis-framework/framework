"""
Publish the outbound HTTP client configuration lazily.

Import the configuration entity when the application first requests its type.
"""

from typing import TYPE_CHECKING as _TYPE_CHECKING
from orionis._exports import resolve_export as _resolve_export

if _TYPE_CHECKING:
    from orionis.foundation.config.http_client.entities.http_client import (
        HttpClientConfig,
    )
    from orionis.foundation.config.http_client.entities.profile import HttpClientProfile

__all__ = ["HttpClientConfig", "HttpClientProfile"]
_EXPORTS = {
    "HttpClientConfig": (
        "orionis.foundation.config.http_client.entities.http_client",
        "HttpClientConfig",
    ),
    "HttpClientProfile": (
        "orionis.foundation.config.http_client.entities.profile",
        "HttpClientProfile",
    ),
}
"""
Locate each HTTP configuration class when its public name is first requested.
"""


def __getattr__(name: str) -> object:
    """
    Resolve the requested public configuration export.

    Parameters
    ----------
    name : str
        Public configuration attribute to resolve.

    Returns
    -------
    object
        Configuration type exported under the requested name.
    """
    return _resolve_export(globals(), _EXPORTS, name)


def __dir__() -> list[str]:
    """
    Return the advertised and loaded configuration attributes.

    Returns
    -------
    list[str]
        Sorted public names and attributes loaded into the package.
    """
    return sorted(globals().keys() | _EXPORTS.keys())
