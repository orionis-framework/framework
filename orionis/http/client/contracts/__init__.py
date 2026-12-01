"""
Publish outbound HTTP contracts on demand.

Services can import the manager or transport independently of HTTPX.
"""

from typing import TYPE_CHECKING as _TYPE_CHECKING
from orionis._exports import resolve_export as _resolve_export

if _TYPE_CHECKING:
    from orionis.http.client.contracts.manager import IHttpManager
    from orionis.http.client.contracts.transport import IHttpTransport

__all__ = ["IHttpManager", "IHttpTransport"]
_EXPORTS = {
    "IHttpManager": ("orionis.http.client.contracts.manager", "IHttpManager"),
    "IHttpTransport": ("orionis.http.client.contracts.transport", "IHttpTransport"),
}
"""
Map contract names to their defining modules for deferred imports.
"""


def __getattr__(name: str) -> object:
    """
    Resolve the requested public contract.

    Parameters
    ----------
    name : str
        Public name requested from this package.

    Returns
    -------
    object
        Resolved public object.
    """
    return _resolve_export(globals(), _EXPORTS, name)


def __dir__() -> list[str]:
    """
    Return the advertised and loaded contracts.

    Returns
    -------
    list[str]
        Available public and loaded names.
    """
    return sorted(globals().keys() | _EXPORTS.keys())
