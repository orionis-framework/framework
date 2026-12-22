# ruff: noqa: PYI021
# Keep public facade methods documented alongside their static signatures.
"""Declare the typed facade for the MCP manager."""

import orionis.http as http_module
from orionis.container.facades.facade import Facade
from orionis.http.routes.fluent import FluentRoute
from orionis.mcp.contracts.manager import IMcpManager
from orionis.mcp.server.compiler import CompiledMcpServer
from orionis.mcp.server.primitives import Server

class Mcp(Facade):
    """Register MCP servers, dispatch requests and notify subscribers."""

    @classmethod
    def getFacadeAccessor(cls) -> type[IMcpManager]:
        """Return the container key for the MCP manager.

        Returns
        -------
        type[IMcpManager]
            The ``IMcpManager`` interface registered with the application.
        """

    @classmethod
    async def resolve(cls, *args: object, **kwargs: object) -> IMcpManager:
        """Resolve the MCP manager from the application container.

        Parameters
        ----------
        *args : object
            Positional arguments passed to the container when resolving the service.
        **kwargs : object
            Named arguments passed to the container when resolving the service.

        Returns
        -------
        IMcpManager
            The MCP manager bound to the active application.
        """

    @classmethod
    def web(cls, path: str, server: type[Server]) -> FluentRoute:
        """Register one native POST endpoint with API authentication semantics.

        Parameters
        ----------
        path : str
            Fixed endpoint path without URI parameters, query strings or fragments.
        server : type[Server]
            Server declaration to compile and bind to the endpoint.

        Returns
        -------
        FluentRoute
            API POST route bound to the server's HTTP transport.
        """

    @classmethod
    def local(cls, name: str, server: type[Server]) -> None:
        """Register a server under a local handle.

        Parameters
        ----------
        name : str
            Unique handle for the local server.
        server : type[Server]
            Server declaration exposed over standard input and output.

        Returns
        -------
        None
            The registered handle becomes available for local dispatch.
        """

    @classmethod
    def finalizeRoutes(cls) -> None:
        """Index the final paths of registered HTTP routes.

        Returns
        -------
        None
            HTTP lookups use the final paths with route groups applied.
        """

    @classmethod
    def getWebServer(cls, path: str) -> CompiledMcpServer:
        """Find the compiled server assigned to an HTTP route.

        Parameters
        ----------
        path : str
            HTTP route path assigned to the server.

        Returns
        -------
        CompiledMcpServer
            Compiled HTTP metadata by normalized native route path.
        """

    @classmethod
    def getLocalServer(cls, name: str) -> CompiledMcpServer:
        """Find the compiled server assigned to a local handle.

        Parameters
        ----------
        name : str
            Handle registered for local dispatch.

        Returns
        -------
        CompiledMcpServer
            Compiled local metadata by its configured handle.
        """

    @classmethod
    def servers(cls) -> tuple[tuple[str, str, type[Server]], ...]:
        """Return the transport, address, and server class for each registration.

        Returns
        -------
        tuple[tuple[str, str, type[Server]], ...]
            An immutable transport/address/declaration inventory.
        """

    @classmethod
    async def dispatchHttp(cls, request: http_module.Request) -> http_module.Response:
        """Dispatch a native request to its registered MCP server.

        Parameters
        ----------
        request : http_module.Request
            Current request and its trusted execution context.

        Returns
        -------
        http_module.Response
            HTTP response produced by the selected MCP server.
        """

    @classmethod
    async def startLocal(cls, name: str) -> None:
        """Serve a registered local server until EOF or cancellation.

        Parameters
        ----------
        name : str
            Handle of an explicitly registered local server.

        Returns
        -------
        None
            The coroutine completes when the standard I/O transport closes.
        """

    @classmethod
    async def toolsChanged(cls, server: type[Server]) -> None:
        """Publish a catalog change without retaining the current identity.

        Parameters
        ----------
        server : type[Server]
            Server declaration whose active clients receive the notification.

        Returns
        -------
        None
            The server publishes a list-change notification for tools.
        """

    @classmethod
    async def promptsChanged(cls, server: type[Server]) -> None:
        """Publish a prompt catalog change to the matching server's listeners.

        Parameters
        ----------
        server : type[Server]
            Server declaration whose active clients receive the notification.

        Returns
        -------
        None
            The server publishes a list-change notification for prompts.
        """

    @classmethod
    async def resourcesChanged(cls, server: type[Server]) -> None:
        """Publish a resource catalog change to the matching server's listeners.

        Parameters
        ----------
        server : type[Server]
            Server declaration whose active clients receive the notification.

        Returns
        -------
        None
            The server publishes a list-change notification for resources.
        """

    @classmethod
    async def resourceUpdated(cls, server: type[Server], uri: str) -> None:
        """Publish one changed URI without resolving its content or identity.

        Parameters
        ----------
        server : type[Server]
            Server declaration whose active clients receive the notification.
        uri : str
            URI identifying the resource that changed.

        Returns
        -------
        None
            Subscribed clients receive an update for the specified resource URI.
        """

    @classmethod
    async def shutdown(cls) -> None:
        """Wake event subscribers so their requests can finish.

        Returns
        -------
        None
            Active MCP transports release their resources.
        """
