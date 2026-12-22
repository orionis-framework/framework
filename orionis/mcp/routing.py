# ruff: noqa: TC001
# Native controller injection and handler reflection resolve these concrete types.
"""Expose the HTTP handler after fresh startup or route cache restoration."""

from typing import ClassVar
from orionis.http.request import Request
from orionis.http.responses import Response
from orionis.mcp.contracts.manager import IMcpManager
from orionis.mcp.transport.policy import McpHttpPolicy


class McpController:
    """Expose the HTTP handler after fresh startup or route cache restoration."""

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""
    http_protocol_policy: ClassVar[type[McpHttpPolicy]] = McpHttpPolicy

    async def handle(self, request: Request, manager: IMcpManager) -> Response:
        """
        Delegate the complete MCP envelope to the registered transport.

        Parameters
        ----------
        request : orionis.http.Request
            Current request and its trusted execution context.
        manager : orionis.mcp.contracts.manager.IMcpManager
            MCP service that dispatches requests to registered HTTP servers.

        Returns
        -------
        orionis.http.Response
            Result of the operation described above.
        """
        return await manager.dispatchHttp(request)
