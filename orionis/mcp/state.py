# ruff: noqa: TC001
# Runtime constructor annotations are consumed by Orionis' native DI container.
"""Seal state across workers sharing an application key and GCM cipher."""

import hashlib
import hmac
import time
import msgspec
from orionis.encrypter.contracts.encrypter import IEncrypter
from orionis.foundation.contracts.application import IApplication
from orionis.mcp.context import McpRequest, mutable_json
from orionis.mcp.exceptions import McpInvalidParams


class _State(msgspec.Struct, frozen=True):
    """Authenticate the complete structured envelope before exposing state."""

    purpose: str
    """Purpose restricting where protected request state may be reused."""
    expires: float
    """Expiration deadline for the cached or protected value."""
    principal: str
    """Authenticated principal to which the state value is bound."""
    request: str
    """Request identity to which the state value is bound."""
    value: object
    """Payload retained for subsequent resolution or restoration."""


_STATE_DECODER = msgspec.json.Decoder(_State)
"""State decoder used by ``state``."""
_INVALID_STATE = "Invalid request state"
"""Invalid state identifier: ``Invalid request state``."""


class McpState:
    """Seal state across workers sharing an application key and GCM cipher."""

    __slots__ = ("_encrypter",)
    """Declare the instance attribute slots reserved by this class."""

    def __init__(self, app: IApplication, encrypter: IEncrypter) -> None:
        """
        Require authenticated encryption rather than unauthenticated CBC.

        Parameters
        ----------
        app : orionis.IApplication
            Application container supplying configuration and dependencies.
        encrypter : orionis.encrypter.contracts.IEncrypter
            Authenticated cipher service used to protect continuation state.

        Returns
        -------
        None
            The state service retains an authenticated encryption backend.
        """
        if app.config("app.cipher") not in ("AES-128-GCM", "AES-256-GCM"):
            message = "MCP requestState requires app.cipher AES-128-GCM or AES-256-GCM"
            raise ValueError(message)
        self._encrypter = encrypter
        """Authenticated cipher service used to protect continuation state."""

    def seal(self, request: McpRequest, value: object, *, ttl: int = 300) -> str:
        """
        Encrypt data bound to its principal, arguments, method and expiry.

        Parameters
        ----------
        request : orionis.mcp.McpRequest
            Current request and its trusted execution context.
        value : object
            Value to inspect, transform or validate.
        ttl : int
            Positive lifetime of the sealed state in seconds.

        Returns
        -------
        str
            Result of the operation described above.
        """
        if type(ttl) is not int or ttl <= 0:
            message = "State TTL must be a positive integer"
            raise ValueError(message)
        payload = {
            "purpose": "orionis.mcp.mrtr",
            "expires": time.time() + ttl,
            "principal": _principal(request),
            "request": _fingerprint(request),
            "value": value,
        }
        return self._encrypter.encrypt(msgspec.json.encode(payload).decode("utf-8"))

    def open(self, request: McpRequest) -> object:
        """
        Authenticate and validate client-carried state before using its data.

        Parameters
        ----------
        request : orionis.mcp.McpRequest
            Current request and its trusted execution context.

        Returns
        -------
        object
            Result of the operation described above.
        """
        if not isinstance(request.request_state, str):
            raise McpInvalidParams(_INVALID_STATE)
        try:
            data = _STATE_DECODER.decode(self._encrypter.decrypt(request.request_state))
            valid = (
                data.purpose == "orionis.mcp.mrtr"
                and data.expires > time.time()
                and hmac.compare_digest(data.principal, _principal(request))
                and hmac.compare_digest(data.request, _fingerprint(request))
            )
            if valid:
                return data.value
        except (ValueError, TypeError, KeyError, AttributeError, RuntimeError) as exc:
            raise McpInvalidParams(_INVALID_STATE) from exc
        raise McpInvalidParams(_INVALID_STATE)


def _fingerprint(request: McpRequest) -> str:
    """
    Bind state to stable request parameters, excluding retry and trace fields.

    Parameters
    ----------
    request : orionis.mcp.McpRequest
        Current request and its trusted execution context.

    Returns
    -------
    str
        Result of the operation described above.
    """
    if not request.server_id:
        message = "MCP state requires a trusted server identifier"
        raise ValueError(message)
    data = {
        "server": request.server_id,
        "method": request.method,
        "uri": request.uri,
        "name": request.params.get("name"),
        "arguments": mutable_json(request.arguments),
    }
    encoded = msgspec.json.encode(data, order="deterministic")
    return hashlib.sha256(encoded).hexdigest()


def _principal(request: McpRequest) -> str:
    """
    Bind native guard, identity type, identifier and credential without coercion.

    Parameters
    ----------
    request : orionis.mcp.McpRequest
        Current request and its trusted execution context.

    Returns
    -------
    str
        Result of the operation described above.
    """
    authentication = request.authentication
    identity = authentication.identity
    data = {
        "guard": authentication.guard,
        "type": None
        if identity is None
        else (f"{type(identity).__module__}.{type(identity).__qualname__}"),
        "identifier": authentication.identifier(),
        "credential": authentication.credentialId,
        "abilities": None
        if authentication.abilities is None
        else (sorted(authentication.abilities)),
    }
    return hashlib.sha256(msgspec.json.encode(data, order="deterministic")).hexdigest()
