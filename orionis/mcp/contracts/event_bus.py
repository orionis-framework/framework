# ruff: noqa: TC001, TC003
# Keep the public service contract resolvable by runtime reflection.
"""Publish server changes without retaining identities or requests."""

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from orionis.mcp.protocol.requests import SubscriptionFilter


class IMcpEventBus(ABC):
    """Publish server changes without retaining identities or requests."""

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    @abstractmethod
    def listen(
        self,
        server: type,
        filters: SubscriptionFilter,
    ) -> AsyncIterator[tuple[str, str | None]]:
        """
        Open a bounded subscription, releasing it on iterator close.

        Parameters
        ----------
        server : type
            Server declaration that scopes this subscription or notification.
        filters : orionis.mcp.protocol.requests.SubscriptionFilter
            Notification kinds and resource URIs requested by the client.

        Returns
        -------
        collections.abc.AsyncIterator[tuple[str, str | None]]
            Result of the operation described above.
        """

    @abstractmethod
    async def publish(self, server: type, method: str, uri: str | None = None) -> None:
        """
        Publish a notification kind to the corresponding server.

        Parameters
        ----------
        server : type
            Server declaration whose listeners receive the notification.
        method : str
            MCP notification method to match against subscription filters.
        uri : str | None
            Updated resource URI, or None for a catalog change.

        Returns
        -------
        None
            Only matching listeners are eligible for the notification.
        """

    @abstractmethod
    async def shutdown(self) -> None:
        """
        Wake subscribers for a graceful end.

        Returns
        -------
        None
            The bus stops admitting subscriptions and wakes active readers.
        """
