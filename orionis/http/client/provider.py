"""
Register the outbound HTTP manager.

Boot pins the same instance for facade access and dependency injection.
"""

from orionis.container.providers.service_provider import ServiceProvider
from orionis.http.client.contracts.manager import IHttpManager
from orionis.http.client.manager import HttpManager
from orionis.support.facades.http import Http


class HttpClientProvider(ServiceProvider):
    """
    Pin fluent facade entries without allocating any network resources.

    The transport is initialized lazily on the loop that opens it.
    """

    __slots__ = ()
    """
    Reuse the state supplied by the base service provider.
    """

    def register(self) -> None:
        """
        Bind the outbound manager singleton independently of the HTTP kernel.

        Returns
        -------
        None
            Register one shared manager in the application container.
        """
        self.app.singleton(IHttpManager, HttpManager)

    async def boot(self) -> None:
        """
        Make fluent facade entries synchronous after runtime startup.

        Returns
        -------
        None
            Pin the resolved manager for subsequent facade calls.
        """
        await Http.pin()
