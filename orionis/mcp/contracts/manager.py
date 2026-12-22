# ruff: noqa: TC001
# Public service annotations must resolve without eagerly loading HTTP request parsing.
"""Share compiled servers, native routes, local transports, and change events."""

from abc import ABC, abstractmethod
import orionis.http as http_module
from orionis.http.routes.fluent import FluentRoute
from orionis.mcp.server.compiler import CompiledMcpServer
from orionis.mcp.server.primitives import Server


class IMcpManager(ABC):
    """Share compiled servers, native routes, local transports, and change events."""

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    @abstractmethod
    def web(self, path: str, server: type[Server]) -> FluentRoute:
        """
        Register a server on one native HTTP POST route.

        Parameters
        ----------
        path : str
            Fixed POST path for the MCP endpoint.
        server : type[orionis.mcp.Server]
            Server declaration associated with this registration.

        Returns
        -------
        orionis.http.routes.fluent.FluentRoute
            Result of the operation described above.
        """

    @abstractmethod
    def local(self, name: str, server: type[Server]) -> None:
        """
        Register a server for an explicit local CLI handle.

        Parameters
        ----------
        name : str
            Local handle used to select the server over STDIO.
        server : type[orionis.mcp.Server]
            Server declaration associated with this registration.

        Returns
        -------
        None
            The server is available under its configured local handle.
        """

    @abstractmethod
    def finalizeRoutes(self) -> None:
        """
        Index final native route paths after fluent prefixes and groups.

        Returns
        -------
        None
            HTTP lookups use the final paths after group prefixes apply.
        """

    @abstractmethod
    def getWebServer(self, path: str) -> CompiledMcpServer:
        """
        Find the compiled server assigned to an HTTP path.

        Parameters
        ----------
        path : str
            HTTP route path assigned to the server.

        Returns
        -------
        orionis.mcp.server.compiler.CompiledMcpServer
            Result of the operation described above.
        """

    @abstractmethod
    def getLocalServer(self, name: str) -> CompiledMcpServer:
        """
        Find the compiled server assigned to a local handle.

        Parameters
        ----------
        name : str
            Local handle used to select the server over STDIO.

        Returns
        -------
        orionis.mcp.server.compiler.CompiledMcpServer
            Result of the operation described above.
        """

    @abstractmethod
    def servers(self) -> tuple[tuple[str, str, type[Server]], ...]:
        """
        Describe registered transports without exposing mutable registries.

        Returns
        -------
        tuple[tuple[str, str, type[orionis.mcp.Server]], ``...``]
            Result of the operation described above.
        """

    @abstractmethod
    async def dispatchHttp(
        self,
        request: http_module.Request,
    ) -> http_module.Response:
        """
        Handle a request through the shared compiled server's HTTP transport.

        Parameters
        ----------
        request : orionis.http.Request
            Current request and its trusted execution context.

        Returns
        -------
        orionis.http.Response
            Result of the operation described above.
        """

    @abstractmethod
    async def startLocal(self, name: str) -> None:
        """
        Serve one registered local server until EOF or cancellation.

        Parameters
        ----------
        name : str
            Local handle used to select the server over STDIO.

        Returns
        -------
        None
            The call ends when the STDIO server stops.
        """

    @abstractmethod
    async def toolsChanged(self, server: type[Server]) -> None:
        """
        Publish that an authorized tool catalog may have changed.

        Parameters
        ----------
        server : type[orionis.mcp.Server]
            Registered server whose subscribers may receive the change.

        Returns
        -------
        None
            Subscribers are notified that the tool list may have changed.
        """

    @abstractmethod
    async def promptsChanged(self, server: type[Server]) -> None:
        """
        Publish that an authorized prompt catalog may have changed.

        Parameters
        ----------
        server : type[orionis.mcp.Server]
            Registered server whose subscribers may receive the change.

        Returns
        -------
        None
            Subscribers are notified that the prompt list may have changed.
        """

    @abstractmethod
    async def resourcesChanged(self, server: type[Server]) -> None:
        """
        Publish that an authorized resource catalog may have changed.

        Parameters
        ----------
        server : type[orionis.mcp.Server]
            Registered server whose subscribers may receive the change.

        Returns
        -------
        None
            Subscribers are notified that the resource list may have changed.
        """

    @abstractmethod
    async def resourceUpdated(self, server: type[Server], uri: str) -> None:
        """
        Publish a resource change to listeners that requested that URI.

        Parameters
        ----------
        server : type[orionis.mcp.Server]
            Registered server whose subscribers may receive the change.
        uri : str
            URI of the resource whose content changed.

        Returns
        -------
        None
            Matching subscriptions receive the changed resource URI.
        """

    @abstractmethod
    async def shutdown(self) -> None:
        """
        Wake active subscription streams for graceful completion.

        Returns
        -------
        None
            Active subscribers wake so their owners can close the streams.
        """
