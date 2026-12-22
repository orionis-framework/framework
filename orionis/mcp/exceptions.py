"""Provide mcp operations.

Includes ``McpProtocolException``, ``McpInvalidParams``,
``McpAuthorizationException``.
"""

import msgspec


class McpProtocolException(Exception):
    """Carry an explicitly safe JSON-RPC error and HTTP status."""

    __slots__ = ("code", "data", "message", "status")
    """Declare the instance attribute slots reserved by this class."""

    def __init__(
        self,
        code: int,
        message: str,
        *,
        status: int = 400,
        data: object = msgspec.UNSET,
    ) -> None:
        """
        Store safe public error details without exposing a cause.

        Parameters
        ----------
        code : int
            JSON-RPC error code sent to the client.
        message : str
            Public error description safe to include in the response.
        status : int
            HTTP status associated with the protocol error.
        data : object
            Optional public details included in the JSON-RPC error object.

        Returns
        -------
        None
            The exception retains the public error fields for serialization.
        """
        super().__init__(message)
        self.code = code
        """JSON-RPC error code sent to the client."""
        self.message = message
        """Public error description safe to include in the response."""
        self.status = status
        """HTTP status associated with the protocol error."""
        self.data = data
        """Optional public details included in the JSON-RPC error object."""


class McpInvalidParams(McpProtocolException):
    """Reject malformed method parameters."""

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    def __init__(
        self,
        message: str = "Invalid params",
        *,
        data: object = msgspec.UNSET,
    ) -> None:
        """
        Use the standard JSON-RPC invalid-params code.

        Parameters
        ----------
        message : str
            Public error description safe to include in the response.
        data : object
            Optional public details included in the JSON-RPC error object.

        Returns
        -------
        None
            The exception uses JSON-RPC error code -32602.
        """
        super().__init__(-32602, message, data=data)


class McpAuthorizationException(McpProtocolException):
    """Deny a primitive through its explicit authorization hook."""

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    def __init__(self) -> None:
        """
        Avoid revealing policy or identity details.

        Returns
        -------
        None
            The public response reports access denied with HTTP status 403.
        """
        super().__init__(-32602, "Access denied", status=403)
