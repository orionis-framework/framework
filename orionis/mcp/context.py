# ruff: noqa: TC001, UP037
# Runtime types stay resolvable; keep the HTTP forward reference deferred.
"""Hold only explicit input and native context for one independent call."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Literal
import msgspec
import orionis.http as http_module
from orionis.auth.contracts.authenticatable import IAuthenticatable
from orionis.auth.contracts.context import IAuthenticationContext
from orionis.auth.context.functions import current_auth_context
from orionis.schemas.fields import Nullable


def freeze_json(value: object) -> object:
    """
    Copy JSON containers into recursively immutable request snapshots.

    Parameters
    ----------
    value : object
        Value to inspect, transform or validate.

    Returns
    -------
    object
        Result of the operation described above.
    """
    if isinstance(value, Mapping):
        return MappingProxyType({key: freeze_json(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(freeze_json(item) for item in value)
    return value


def mutable_json(value: object) -> object:
    """
    Copy a request snapshot into standard containers for msgspec validation.

    Parameters
    ----------
    value : object
        Value to inspect, transform or validate.

    Returns
    -------
    object
        Result of the operation described above.
    """
    if isinstance(value, Mapping):
        return {key: mutable_json(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [mutable_json(item) for item in value]
    return value


@dataclass(frozen=True, slots=True, kw_only=True)
class McpRequest:
    """Hold only explicit input and native context for one independent call."""

    id: str | int
    """Identifier used to correlate or locate this protocol or storage record."""
    method: str
    """JSON-RPC method requested by the client."""
    server_id: str = ""
    """Server id identifier: ``''``."""
    meta: Mapping[str, object] = field(default_factory=dict)
    """Meta produced by ``field``."""
    arguments: Mapping[str, object] = field(default_factory=dict)
    """Command-line argument declarations accepted by this command."""
    params: Mapping[str, object] = field(default_factory=dict)
    """Parameters carried by the JSON-RPC message."""
    uri_variables: Mapping[str, object] = field(default_factory=dict)
    """Uri variables produced by ``field``."""
    uri: str | None = None
    """Resource URI identifying the requested or returned content."""
    input_responses: Mapping[str, object] = field(default_factory=dict)
    """Input responses produced by ``field``."""
    request_state: str | msgspec.UnsetType = msgspec.UNSET
    transport: Literal["http", "stdio", "test"] = "test"
    """Transport identifier: ``test``."""
    authentication: IAuthenticationContext = field(default_factory=current_auth_context)
    """Authentication produced by ``field``."""
    # Python 3.15 dataclasses resolve dotted string annotations during decoration.
    native_request: Nullable["http_module.Request"] = None
    """Underlying HTTP request when this call arrived over HTTP."""

    def __post_init__(self) -> None:
        """
        Detach client mappings and make every nested container read-only.

        Returns
        -------
        None
            Client mappings are stored as immutable snapshots.
        """
        for name in ("meta", "arguments", "params", "uri_variables", "input_responses"):
            object.__setattr__(self, name, freeze_json(getattr(self, name)))

    @property
    def identity(self) -> IAuthenticatable | None:
        """
        Read identity through Orionis' scoped authentication lifecycle.

        Returns
        -------
        orionis.auth.contracts.IAuthenticatable | None
            Result of the operation described above.
        """
        return self.authentication.identity

    @property
    def clientCapabilities(self) -> Mapping[str, object]:
        """
        Read capabilities declared on this request, never a previous call.

        Returns
        -------
        collections.abc.Mapping[str, object]
            Result of the operation described above.
        """
        value = self.meta.get("io.modelcontextprotocol/clientCapabilities", {})
        return value if isinstance(value, Mapping) else MappingProxyType({})


McpContext = McpRequest
