# ruff: noqa: TC001, TC003
# Resolve service annotations without artificial dependency namespaces.
"""Coalesce duplicate changes and close overloaded listeners gracefully."""

import asyncio
from collections import OrderedDict
from collections.abc import AsyncIterator
from orionis.mcp.contracts.event_bus import IMcpEventBus
from orionis.mcp.exceptions import McpProtocolException
from orionis.mcp.streams import AsyncClosable
from orionis.mcp.protocol.requests import SubscriptionFilter

type Change = tuple[str, str | None]
"""Type alias for ``tuple[str, str | None]``."""


class _Listener:
    """Retain only a server key, accepted filter and bounded pending changes."""

    __slots__ = ("closed", "filters", "pending", "ready", "server")
    """Declare the instance attribute slots reserved by this class."""

    def __init__(self, server: type, filters: SubscriptionFilter) -> None:
        """
        Create an empty process-local listener.

        Parameters
        ----------
        server : type
            Server declaration that scopes this subscription or notification.
        filters : orionis.mcp.protocol.requests.SubscriptionFilter
            Notification kinds and resource URIs requested by the client.

        Returns
        -------
        None
            The listener starts with an empty notification queue.
        """
        self.server = server
        """Server declaration that scopes this subscription or notification."""
        self.filters = filters
        """Notification kinds and resource URIs requested by the client."""
        self.pending: OrderedDict[Change, None] = OrderedDict()
        """Work that has been admitted and is awaiting completion."""
        self.ready = asyncio.Event()
        """Whether backend initialization has completed."""
        self.closed = False
        """Closed flag used by ``_Listener``."""

    def accepts(self, method: str, uri: str | None) -> bool:
        """
        Match only notification types explicitly requested by the client.

        Parameters
        ----------
        method : str
            MCP notification method to match against subscription filters.
        uri : str | None
            Updated resource URI, or None for a catalog change.

        Returns
        -------
        bool
            Result of the operation described above.
        """
        match method:
            case "notifications/tools/list_changed":
                return self.filters.toolsListChanged
            case "notifications/prompts/list_changed":
                return self.filters.promptsListChanged
            case "notifications/resources/list_changed":
                return self.filters.resourcesListChanged
            case "notifications/resources/updated":
                return uri in self.filters.resourceSubscriptions
            case _:
                return False


class InMemoryMcpEventBus(IMcpEventBus):
    """Coalesce duplicate changes and close overloaded listeners gracefully."""

    __slots__ = ("_closed", "_listeners", "_max_listeners", "_size")
    """Declare the instance attribute slots reserved by this class."""

    def __init__(self, buffer_size: int = 64, max_listeners: int = 1024) -> None:
        """
        Set finite listener and per-listener buffer budgets.

        Parameters
        ----------
        buffer_size : int
            Maximum number of distinct pending changes per listener.
        max_listeners : int
            Maximum number of simultaneous subscriptions.

        Returns
        -------
        None
            The bus starts with bounded queues and no active listeners.
        """
        if type(buffer_size) is not int or type(max_listeners) is not int:
            error = "Subscription limits must be integers"
            raise TypeError(error)
        if buffer_size < 1 or max_listeners < 1:
            error = "Subscription limits must be positive"
            raise ValueError(error)
        self._size = buffer_size
        """Maximum number of distinct pending changes per listener."""
        self._max_listeners = max_listeners
        """Maximum number of simultaneous subscriptions."""
        self._listeners: set[_Listener] = set()
        """Listeners produced by ``set``."""
        self._closed = False
        """Whether this resource has completed its close lifecycle."""

    @property
    def listenerCount(self) -> int:
        """
        Expose aggregate lifecycle diagnostics, without subscriber identity.

        Returns
        -------
        int
            Result of the operation described above.
        """
        return len(self._listeners)

    def listen(
        self,
        server: type,
        filters: SubscriptionFilter,
    ) -> AsyncIterator[Change]:
        """
        Register synchronously so publication cannot race acknowledgment.

        Parameters
        ----------
        server : type
            Server declaration that scopes this subscription or notification.
        filters : orionis.mcp.protocol.requests.SubscriptionFilter
            Notification kinds and resource URIs requested by the client.

        Returns
        -------
        collections.abc.AsyncIterator[orionis.mcp.subscriptions.event_bus.Change]
            Result of the operation described above.
        """
        if self._closed or len(self._listeners) >= self._max_listeners:
            raise McpProtocolException(
                -32603,
                "Subscription capacity unavailable",
                status=503,
            )
        listener = _Listener(server, filters)
        self._listeners.add(listener)
        return _Subscription(self, listener)

    async def publish(self, server: type, method: str, uri: str | None = None) -> None:
        """
        Publish without awaiting a slow client or creating producer tasks.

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
        change = (method, uri)
        for listener in self._listeners:
            if (
                listener.closed
                or listener.server is not server
                or not listener.accepts(method, uri)
            ):
                continue
            if change in listener.pending:
                continue
            if len(listener.pending) >= self._size:
                listener.closed = True
                listener.pending.clear()
            else:
                listener.pending[change] = None
            listener.ready.set()

    def remove(self, listener: _Listener) -> None:
        """
        Release an iterator even if it was closed before its first read.

        Parameters
        ----------
        listener : orionis.mcp.subscriptions.event_bus._Listener
            Subscription whose queue and registration must be released.

        Returns
        -------
        None
            The listener leaves the registry and its waiting reader wakes.
        """
        self._listeners.discard(listener)
        listener.pending.clear()
        listener.closed = True
        listener.ready.set()

    async def shutdown(self) -> None:
        """
        Stop admission and wake all consumers to send graceful completion.

        Returns
        -------
        None
            The bus stops admitting subscriptions and wakes active readers.
        """
        self._closed = True
        for listener in self._listeners:
            listener.closed = True
            listener.pending.clear()
            listener.ready.set()


class _Subscription(AsyncClosable):
    """Allow explicit closure before the first iteration."""

    __slots__ = ("_bus", "_listener")
    """Declare the instance attribute slots reserved by this class."""

    def __init__(self, bus: InMemoryMcpEventBus, listener: _Listener) -> None:
        """
        Own exactly one listener registration.

        Parameters
        ----------
        bus : orionis.mcp.subscriptions.event_bus.InMemoryMcpEventBus
            Event bus responsible for releasing the registration.
        listener : orionis.mcp.subscriptions.event_bus._Listener
            Listener registration owned by the subscription iterator.

        Returns
        -------
        None
            The iterator owns the registration until it closes.
        """
        self._bus = bus
        """Event bus responsible for releasing the registration."""
        self._listener = listener
        """Listener registration owned by the subscription iterator."""

    def __aiter__(self) -> AsyncIterator[Change]:
        """
        Return the subscription iterator.

        Returns
        -------
        collections.abc.AsyncIterator[orionis.mcp.subscriptions.event_bus.Change]
            The subscription iterator.
        """
        return self

    async def __anext__(self) -> Change:
        """
        Wait without losing wakeups; propagate cancellation after cleanup.

        Returns
        -------
        orionis.mcp.subscriptions.event_bus.Change
            Result of the operation described above.
        """
        listener = self._listener
        try:
            while not listener.closed:
                if listener.pending:
                    return listener.pending.popitem(last=False)[0]
                listener.ready.clear()
                await listener.ready.wait()
            self._bus.remove(listener)
            raise StopAsyncIteration
        except asyncio.CancelledError:
            self._bus.remove(listener)
            raise

    async def aclose(self) -> None:
        """
        Release request-owned resources immediately.

        Returns
        -------
        None
            The iterator releases its listener registration.
        """
        self._bus.remove(self._listener)
