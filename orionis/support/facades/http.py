"""
Resolve the application-scoped outbound HTTP manager.

The eager provider pins this facade during application startup.
"""

from orionis.container.facades.facade import Facade
from orionis.http.client.contracts.manager import IHttpManager


class Http(Facade):
    """
    Build and send outbound requests through the application container.

    Facade and dependency injection resolve the same manager.
    """

    __slots__ = ()
    """
    Delegate facade state to the application container.
    """

    @classmethod
    def getFacadeAccessor(cls) -> type[IHttpManager]:
        """
        Return the same contract used by dependency injection.

        Returns
        -------
        type[IHttpManager]
            Service contract registered by the outbound HTTP provider.
        """
        return IHttpManager
