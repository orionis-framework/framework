# ruff: noqa: N815, PYI021
# Keep public facade methods documented alongside their static signatures.
# Match the mixed-case property names exposed by the connection manager.
"""Declare the typed facade for the realtime connection manager."""

from typing import ClassVar
from orionis.container.facades.facade import Facade
from orionis.foundation.config.realtime.entities.realtime import RealtimeConfig
from orionis.realtime.clients import HubClients
from orionis.realtime.contracts.connection import RealtimeConnectionLike
from orionis.realtime.contracts.manager import IConnectionManager
from orionis.realtime.entities import BroadcastResult
from orionis.realtime.hub import Hub

class Realtime(Facade):
    """Manage Hub connections, group membership and broadcasts."""

    config: ClassVar[RealtimeConfig]
    connectionCount: ClassVar[int]
    groupCount: ClassVar[int]

    @classmethod
    def getFacadeAccessor(cls) -> type[IConnectionManager]:
        """Return the container key for the realtime connection manager.

        Returns
        -------
        type[IConnectionManager]
            The ``IConnectionManager`` interface registered with the application.
        """

    @classmethod
    async def resolve(cls, *args: object, **kwargs: object) -> IConnectionManager:
        """Resolve the realtime connection manager from the application container.

        Parameters
        ----------
        *args : object
            Positional arguments passed to the container when resolving the service.
        **kwargs : object
            Named arguments passed to the container when resolving the service.

        Returns
        -------
        IConnectionManager
            The realtime connection manager bound to the active application.
        """

    @classmethod
    def hub(cls, hub: type[Hub]) -> HubClients:
        """Create application-service client selectors for one Hub class.

        Parameters
        ----------
        hub : type[Hub]
            Hub class defining the recipient namespace.

        Returns
        -------
        HubClients
            Selectors without a connection-specific caller, suitable for services.
        """

    @classmethod
    def register(cls, connection: RealtimeConnectionLike) -> None:
        """Register a connection in its Hub namespace.

        Parameters
        ----------
        connection : RealtimeConnectionLike
            Connection with a valid identifier not already owned by this worker.

        Returns
        -------
        None
            Retain the connection and initialize its Hub and membership indexes.
        """

    @classmethod
    def unregister(cls, connection: RealtimeConnectionLike) -> None:
        """Remove a connection and its group memberships.

        Parameters
        ----------
        connection : RealtimeConnectionLike
            Exact registered instance. Ignore absent or replaced instances.

        Returns
        -------
        None
            Remove its registry and Hub entries and discard empty groups without
            affecting another instance that reused the identifier.
        """

    @classmethod
    def get(
        cls,
        connection_id: str,
        hub: type[Hub] | None = None,
    ) -> RealtimeConnectionLike | None:
        """Look up a connection, optionally within one Hub.

        Parameters
        ----------
        connection_id : str
            Registered connection identifier to resolve.
        hub : type[Hub] | None, optional
            Exact owning Hub class, or ``None`` to disable namespace filtering.

        Returns
        -------
        RealtimeConnectionLike | None
            Ready, nonclosing connection, or ``None`` for absent, unready, closing,
            or differently namespaced entries.
        """

    @classmethod
    def snapshot(cls) -> tuple[RealtimeConnectionLike, ...]:
        """Return the current connections.

        Returns
        -------
        tuple[RealtimeConnectionLike, ...]
            Registered connection references, including provisional and closing
            ones, at the time of the call.
        """

    @classmethod
    def connectionIds(cls, hub: type[Hub]) -> tuple[str, ...]:
        """Return the ready connections for a Hub.

        Parameters
        ----------
        hub : type[Hub]
            Exact owning Hub class whose recipients should be selected.

        Returns
        -------
        tuple[str, ...]
            Ready recipient IDs at the time of the call. An unknown Hub produces an
            empty tuple.
        """

    @classmethod
    def groupIds(cls, hub: type[Hub], group: str) -> tuple[str, ...]:
        """Return the members of a group within a Hub.

        Parameters
        ----------
        hub : type[Hub]
            Exact Hub class owning the requested group.
        group : str
            Group name within the selected Hub namespace.

        Returns
        -------
        tuple[str, ...]
            Ready member IDs at the time of the call, or an empty tuple for an
            unknown Hub or group.
        """

    @classmethod
    def join(cls, connection_id: str, group: str) -> None:
        """Add a connection to a group in its Hub.

        Parameters
        ----------
        connection_id : str
            Registered connection identifier, including provisional connections.
        group : str
            Group name within the connection's owning Hub namespace.

        Returns
        -------
        None
            Add membership, leaving repeated joins unchanged without using capacity.
        """

    @classmethod
    def leave(cls, connection_id: str, group: str) -> None:
        """Remove a connection from a group.

        Parameters
        ----------
        connection_id : str
            Connection whose membership should be removed, if still registered.
        group : str
            Valid group name in the connection's Hub namespace.

        Returns
        -------
        None
            Discard owned membership. Ignore absent IDs and repeated leaves.
        """

    @classmethod
    async def broadcast(
        cls,
        hub: type[Hub],
        connection_ids: tuple[str, ...],
        envelope: object,
    ) -> BroadcastResult:
        """Deliver an envelope to the selected connections.

        Parameters
        ----------
        hub : type[Hub]
            Exact Hub namespace restricting every recipient.
        connection_ids : tuple[str, ...]
            Recipient identifier occurrences to attempt, without deduplication.
        envelope : object
            Protocol envelope accepted by the selected connection codecs.

        Returns
        -------
        BroadcastResult
            Aggregate ``sent`` and ``failed`` counts, including unavailable
            recipients as failures. Empty input returns zero counts.
        """
