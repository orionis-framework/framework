# ruff: noqa: PLC0415, SLF001, TC001
# Defer transport loading, use the native route hook, and expose runtime service types.
"""Own one compiled registry shared by native HTTP, STDIO, DI and the facade."""

from __future__ import annotations
import re
from typing import TYPE_CHECKING
import orionis.http as http_module
from orionis.foundation.contracts.application import IApplication
from orionis.http.routes.contracts.router import IRouter
from orionis.http.routes.functions import normalize_path, normalize_request_path
from orionis.http.routes.fluent import FluentRoute
from orionis.mcp.config import McpConfig
from orionis.mcp.contracts.event_bus import IMcpEventBus
from orionis.mcp.contracts.manager import IMcpManager
from orionis.mcp.server.compiler import (
    CompiledMcpServer,
    compile_server,
)
from orionis.mcp.server.primitives import Server

if TYPE_CHECKING:
    from orionis.mcp.transport.http import McpHttpTransport

_LOCAL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
"""Compiled pattern used to recognize local name."""


class McpManager(IMcpManager):
    """Own one compiled registry shared by native HTTP, STDIO, DI and the facade."""

    __slots__ = ("_app", "_bus", "_compiled", "_config", "_local", "_router", "_web")
    """Declare the instance attribute slots reserved by this class."""

    def __init__(
        self,
        app: IApplication,
        router: IRouter,
        config: McpConfig,
        bus: IMcpEventBus,
    ) -> None:
        """
        Capture application services without opening transports or performing I/O.

        Parameters
        ----------
        app : orionis.IApplication
            Application container supplying configuration and dependencies.
        router : orionis.http.routes.contracts.router.IRouter
            Application router that registers native MCP POST endpoints.
        config : orionis.mcp.config.McpConfig
            Validated configuration controlling this component.
        bus : orionis.mcp.contracts.event_bus.IMcpEventBus
            Shared event bus for server notifications.

        Returns
        -------
        None
            The manager retains the services needed for server registration.
        """
        self._app = app
        """Application container supplying configuration and dependencies."""
        self._router = router
        """Application router that registers native MCP POST endpoints."""
        self._config = config
        """Validated configuration controlling this component."""
        self._bus = bus
        """Shared event bus for server notifications."""
        self._compiled: dict[type[Server], CompiledMcpServer] = {}
        """Compiled server metadata indexed by the original server class."""
        self._web: dict[
            str,
            tuple[FluentRoute, CompiledMcpServer, McpHttpTransport],
        ] = {}
        """HTTP routes, compiled servers and transports indexed by endpoint path."""
        self._local: dict[str, CompiledMcpServer] = {}
        """Compiled servers indexed by their local STDIO registration names."""

    def _compile(self, server: type[Server]) -> CompiledMcpServer:
        """
        Validate and compile a server exactly once per application manager.

        Parameters
        ----------
        server : type[orionis.mcp.Server]
            Server class whose declarations are validated at startup.

        Returns
        -------
        orionis.mcp.server.compiler.CompiledMcpServer
            Result of the operation described above.
        """
        if not isinstance(server, type) or not issubclass(server, Server):
            message = "MCP server registration requires a Server subclass"
            raise TypeError(message)
        if server not in self._compiled:
            self._compiled[server] = compile_server(server)
        return self._compiled[server]

    def web(self, path: str, server: type[Server]) -> FluentRoute:
        """
        Register one native POST endpoint with API authentication semantics.

        Parameters
        ----------
        path : str
            Fixed endpoint path without URI parameters, query strings or fragments.
        server : type[orionis.mcp.Server]
            Server declaration to compile and bind to the endpoint.

        Returns
        -------
        orionis.http.routes.fluent.FluentRoute
            API POST route bound to the server's HTTP transport.

        Raises
        ------
        TypeError
            If the path is not a string or the declaration is not a Server subclass.
        ValueError
            If the endpoint is invalid, already registered or its metadata is invalid.
        """
        if not isinstance(path, str):
            message = "MCP endpoint paths must be strings"
            raise TypeError(message)
        if not path.strip() or any(character in path for character in "{}?#"):
            message = "MCP endpoint paths must be fixed paths without URI parameters"
            raise ValueError(message)
        path = normalize_path(path)
        self.finalizeRoutes()
        if path in self._web:
            message = f"An MCP HTTP server is already registered at {path!r}"
            raise ValueError(message)
        compiled = self._compile(server)

        from orionis.mcp.routing import McpController
        from orionis.mcp.transport.http import McpHttpTransport

        route = self._router.post(path, [McpController, "handle"])
        route._kind("api")
        transport = McpHttpTransport(self._app, compiled, self._config, self._bus)
        self._web[path] = (route, compiled, transport)
        return route

    def local(self, name: str, server: type[Server]) -> None:
        """
        Register an explicit handle without accepting dynamic module imports.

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
        if not isinstance(name, str):
            message = "MCP local handles must be strings"
            raise TypeError(message)
        if _LOCAL_NAME.fullmatch(name) is None:
            message = (
                "MCP local handles must use letters, digits, dots, "
                "underscores or hyphens"
            )
            raise ValueError(message)
        if name in self._local:
            message = f"An MCP local server is already registered as {name!r}"
            raise ValueError(message)
        self._local[name] = self._compile(server)

    def getWebServer(self, path: str) -> CompiledMcpServer:
        """
        Return compiled HTTP metadata by normalized native route path.

        Parameters
        ----------
        path : str
            HTTP route path assigned to the server.

        Returns
        -------
        orionis.mcp.server.compiler.CompiledMcpServer
            Compiled HTTP metadata by normalized native route path.
        """
        self.finalizeRoutes()
        return self._web[normalize_request_path(path)][1]

    def finalizeRoutes(self) -> None:
        """
        Index final fluent paths once at boot, preserving constant-time dispatch.

        Returns
        -------
        None
            HTTP lookups use the final paths after group prefixes apply.
        """
        indexed = {}
        for route, compiled, transport in self._web.values():
            path = normalize_request_path(route.path)
            if any(character in path for character in "{}?#"):
                message = "MCP endpoint prefixes must retain a fixed HTTP path"
                raise ValueError(message)
            if path in indexed:
                message = f"An MCP HTTP server is already registered at {path!r}"
                raise ValueError(message)
            indexed[path] = (route, compiled, transport)
        self._web = indexed

    def getLocalServer(self, name: str) -> CompiledMcpServer:
        """
        Return compiled local metadata by its configured handle.

        Parameters
        ----------
        name : str
            Local handle used to select the server over STDIO.

        Returns
        -------
        orionis.mcp.server.compiler.CompiledMcpServer
            Compiled local metadata by its configured handle.
        """
        return self._local[name]

    def servers(self) -> tuple[tuple[str, str, type[Server]], ...]:
        """
        Return an immutable transport/address/declaration inventory.

        Returns
        -------
        tuple[tuple[str, str, type[orionis.mcp.Server]], ``...``]
            An immutable transport/address/declaration inventory.
        """
        self.finalizeRoutes()
        return tuple(
            ("http", path, compiled.definition)
            for path, (_, compiled, _) in self._web.items()
        ) + tuple(
            ("stdio", name, compiled.definition)
            for name, compiled in self._local.items()
        )

    async def dispatchHttp(
        self,
        request: http_module.Request,
    ) -> http_module.Response:
        """
        Use the same server and invoker reached by its local registration.

        Parameters
        ----------
        request : orionis.http.Request
            Current request and its trusted execution context.

        Returns
        -------
        orionis.http.Response
            Result of the operation described above.
        """
        transport = self._web[normalize_request_path(request.path)][2]
        return await transport.handle(request)

    async def startLocal(self, name: str) -> None:
        """
        Serve only a configured local handle using native standard streams.

        Parameters
        ----------
        name : str
            Handle of an explicitly registered local server.

        Returns
        -------
        None
            Finish when the STDIO transport closes.

        Raises
        ------
        KeyError
            If no local server is registered under the handle.
        """
        compiled = self.getLocalServer(name)
        from orionis.mcp.transport.stdio import McpStdioTransport

        transport = McpStdioTransport(self._app, compiled, self._config, self._bus)
        await transport.runStandardStreams()

    async def toolsChanged(self, server: type[Server]) -> None:
        """
        Publish a catalog change without retaining the current identity.

        Parameters
        ----------
        server : type[orionis.mcp.Server]
            Registered server whose subscribers may receive the change.

        Returns
        -------
        None
            Subscribers are notified that the tool list may have changed.
        """
        await self._publish(server, "notifications/tools/list_changed")

    async def promptsChanged(self, server: type[Server]) -> None:
        """
        Publish a prompt catalog change to the matching server's listeners.

        Parameters
        ----------
        server : type[orionis.mcp.Server]
            Registered server whose subscribers may receive the change.

        Returns
        -------
        None
            Subscribers are notified that the prompt list may have changed.
        """
        await self._publish(server, "notifications/prompts/list_changed")

    async def resourcesChanged(self, server: type[Server]) -> None:
        """
        Publish a resource catalog change to the matching server's listeners.

        Parameters
        ----------
        server : type[orionis.mcp.Server]
            Registered server whose subscribers may receive the change.

        Returns
        -------
        None
            Subscribers are notified that the resource list may have changed.
        """
        await self._publish(server, "notifications/resources/list_changed")

    async def resourceUpdated(self, server: type[Server], uri: str) -> None:
        """
        Publish one changed URI without resolving its content or identity.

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
        if not isinstance(uri, str) or not uri:
            message = "A changed resource must have a nonempty URI"
            raise ValueError(message)
        await self._publish(server, "notifications/resources/updated", uri)

    async def _publish(
        self,
        server: type[Server],
        method: str,
        uri: str | None = None,
    ) -> None:
        """
        Scope events to a declaration already registered in this application.

        Parameters
        ----------
        server : type[orionis.mcp.Server]
            Registered server whose subscribers may receive the change.
        method : str
            MCP notification method published to subscribers.
        uri : str | None
            URI of the changed resource, when applicable.

        Returns
        -------
        None
            The event bus receives the change for the registered server.
        """
        if server not in self._compiled:
            message = "MCP change notifications require a registered server"
            raise ValueError(message)
        await self._bus.publish(server, method, uri)

    async def shutdown(self) -> None:
        """
        Wake subscriptions so their request owners can complete and clean up.

        Returns
        -------
        None
            Active subscribers wake so their owners can close the streams.
        """
        await self._bus.shutdown()
