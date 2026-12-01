"""
Expose the asynchronous outbound HTTP client.

Public types are loaded on demand when imported from this package.
"""

from typing import TYPE_CHECKING

from orionis._exports import resolve_export

if TYPE_CHECKING:
    from orionis.http.client.contracts.manager import IHttpManager
    from orionis.http.client.manager import HttpManager
    from orionis.http.client.pending import PendingRequest
    from orionis.http.client.response import ClientResponse

__all__ = ["ClientResponse", "HttpManager", "IHttpManager", "PendingRequest"]

_EXPORTS = {
    "ClientResponse": ("orionis.http.client.response", "ClientResponse"),
    "HttpManager": ("orionis.http.client.manager", "HttpManager"),
    "IHttpManager": ("orionis.http.client.contracts.manager", "IHttpManager"),
    "PendingRequest": ("orionis.http.client.pending", "PendingRequest"),
}
"""
Map public HTTP client types to the modules that define them.
"""


def __getattr__(name: str) -> object:
    """
    Resolve public types without initializing the HTTP stack.

    Parameters
    ----------
    name : str
        Public name requested from this package.

    Returns
    -------
    object
        Resolved public object.
    """
    return resolve_export(globals(), _EXPORTS, name)


def __dir__() -> list[str]:
    """
    Include deferred public types in package discovery.

    Returns
    -------
    list[str]
        Available public and loaded names.
    """
    return sorted(globals().keys() | _EXPORTS.keys())
