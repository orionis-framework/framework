"""
Define serializable configuration for outbound HTTP integrations.

The configuration is validated before it reaches an HTTP transport.
"""

from dataclasses import dataclass, field, fields
from orionis.environment import Env
from orionis.foundation.config.http_client.entities.profile import HttpClientProfile
from orionis.foundation.config.validation import (
    validate_integer,
    validate_name,
    validate_seconds,
)
from orionis.http.client.exceptions import (
    HttpClientException,
    HttpConfigurationException,
)
from orionis.http.client.request import user_headers
from orionis.http.client.urls import base_url, origin, origin_of_url
from orionis.support.entities.base import BaseEntity

_PHASES = (
    "connect_timeout",
    "read_timeout",
    "write_timeout",
    "pool_timeout",
    "deadline",
)
"""
List the timeout and deadline fields shared by global and named policies.
"""
_SIZES = ("max_request_bytes", "max_response_bytes")
"""
Identify the request and response byte limits that a profile can tighten.
"""
_PROFILE_KEYS = frozenset(item.name for item in fields(HttpClientProfile))
"""
Declare the settings accepted in a named integration profile.
"""


@dataclass(frozen=True, kw_only=True, init=False)
class HttpClientConfig(BaseEntity):
    """
    Validate the application policy before any outbound connection can open.

    Named integrations inherit limits from this application policy.
    """

    allowed_origins: tuple[str, ...] | list[str] = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_ALLOWED_ORIGINS", ()),
        metadata={
            "description": "HTTP and HTTPS origins authorized for outbound requests.",
            "default": tuple,
        },
    )
    """
    Authorize the scheme, host and port of each configured URL.
    """
    clients: dict[str, HttpClientProfile | dict[str, object]] = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_CLIENTS", {}),
        metadata={
            "description": "Named integrations and their operation limits.",
            "default": dict,
        },
    )
    """
    Map integration names to typed profiles or equivalent configuration dictionaries.
    """
    connect_timeout: float = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_CONNECT_TIMEOUT", 5.0),
        metadata={
            "description": "Maximum connection timeout in seconds.",
            "default": 5.0,
        },
    )
    """
    Set the maximum connection timeout in seconds.
    """
    read_timeout: float = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_READ_TIMEOUT", 5.0),
        metadata={"description": "Maximum read inactivity in seconds.", "default": 5.0},
    )
    """
    Set the maximum read inactivity in seconds.
    """
    write_timeout: float = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_WRITE_TIMEOUT", 5.0),
        metadata={
            "description": "Maximum write inactivity in seconds.",
            "default": 5.0,
        },
    )
    """
    Set the maximum write inactivity in seconds.
    """
    pool_timeout: float = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_POOL_TIMEOUT", 2.0),
        metadata={"description": "Maximum pool wait in seconds.", "default": 2.0},
    )
    """
    Limit how long an operation can wait for a connection, in seconds.
    """
    deadline: float = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_DEADLINE", 15.0),
        metadata={"description": "Total operation budget in seconds.", "default": 15.0},
    )
    """
    Limit the entire operation to this number of seconds.
    """
    max_request_bytes: int = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_MAX_REQUEST_BYTES", 1_048_576),
        metadata={
            "description": "Maximum encoded request body size.",
            "default": 1_048_576,
        },
    )
    """
    Limit the encoded request body size in bytes.
    """
    max_response_bytes: int = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_MAX_RESPONSE_BYTES", 4_194_304),
        metadata={
            "description": "Maximum buffered response body size.",
            "default": 4_194_304,
        },
    )
    """
    Limit the buffered response body size in bytes.
    """
    max_connections: int = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_MAX_CONNECTIONS", 32),
        metadata={
            "description": "Maximum connections per execution loop.",
            "default": 32,
        },
    )
    """
    Limit the number of connections per event loop.
    """
    max_keepalive_connections: int = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_MAX_KEEPALIVE_CONNECTIONS", 16),
        metadata={
            "description": "Maximum idle connections retained in the pool.",
            "default": 16,
        },
    )
    """
    Limit the number of idle connections retained in the pool.
    """
    keepalive_expiry: float = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_KEEPALIVE_EXPIRY", 5.0),
        metadata={
            "description": "Maximum idle keep-alive lifetime in seconds.",
            "default": 5.0,
        },
    )
    """
    Limit how long an idle connection may be reused, in seconds.
    """
    max_in_flight: int = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_MAX_IN_FLIGHT", 32),
        metadata={
            "description": "Maximum active operations per execution loop.",
            "default": 32,
        },
    )
    """
    Limit the number of active operations per event loop.
    """
    max_pending: int = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_MAX_PENDING", 64),
        metadata={
            "description": "Maximum number of operations waiting for admission.",
            "default": 64,
        },
    )
    """
    Limit the number of operations waiting for admission.
    """

    def __post_init__(self) -> None:
        """
        Normalize independent, serializable origins and connection profiles.

        Returns
        -------
        None
            Retain policy values owned by this configuration instance.

        Raises
        ------
        HttpConfigurationException
            If any field or profile violates the outbound policy.
        """
        super().__post_init__()
        try:
            if vars(self).keys() - {item.name for item in fields(self)}:
                message = "Unknown HTTP client configuration option."
                raise ValueError(message)
            for name in (*_PHASES, "keepalive_expiry"):
                validate_seconds(getattr(self, name), name, positive=True)
            for name in (*_SIZES, "max_connections", "max_in_flight"):
                validate_integer(getattr(self, name), name, minimum=1)
            validate_integer(self.max_pending, "max_pending")
            validate_integer(
                self.max_keepalive_connections,
                "max_keepalive_connections",
                maximum=self.max_connections,
            )
            if not isinstance(self.allowed_origins, (tuple, list)):
                message = "allowed_origins must be a list or tuple of HTTP(S) origins."
                raise TypeError(message)
            origins = tuple(
                dict.fromkeys(origin(item) for item in self.allowed_origins),
            )
            object.__setattr__(self, "allowed_origins", origins)
            if not isinstance(self.clients, dict):
                message = "clients must be a dictionary of named profiles."
                raise TypeError(message)
            profiles = {}
            for name, profile in self.clients.items():
                validate_name(name, "client name")
                profiles[name] = self._normalizeProfile(profile)
            object.__setattr__(self, "clients", profiles)
        except HttpClientException, TypeError, ValueError, OverflowError:
            # Invalid settings can contain secrets. Do not chain their raw values.
            message = "Invalid HTTP client configuration. Check origins and limits."
        else:
            return
        raise HttpConfigurationException(message)

    def _normalizeProfile(self, raw: object) -> dict[str, object]:
        """
        Copy one profile and validate its policy against the global ceilings.

        Parameters
        ----------
        raw : object
            Integration definition from application configuration.

        Returns
        -------
        dict[str, object]
            Independent settings with a canonical base URL on an authorized origin.
        """
        if isinstance(raw, HttpClientProfile):
            raw = {
                key: value
                for key in _PROFILE_KEYS
                if (value := getattr(raw, key)) is not None
            }
        if not isinstance(raw, dict) or raw.keys() - _PROFILE_KEYS:
            message = "Invalid HTTP client profile settings."
            raise ValueError(message)
        base = base_url(raw.get("base_url"))
        if origin_of_url(base) not in self.allowed_origins:
            message = "An HTTP client must use an authorized origin."
            raise ValueError(message)
        profile: dict[str, object] = {"base_url": base}
        if "headers" in raw:
            profile["headers"] = dict(user_headers(raw["headers"], bound=True))
        for name in (*_PHASES, *_SIZES):
            if name not in raw:
                continue
            value = raw[name]
            if name in _SIZES:
                validate_integer(value, name, minimum=1)
            else:
                validate_seconds(value, name, positive=True)
            if value > getattr(self, name):
                message = "An HTTP client profile exceeds a global limit."
                raise ValueError(message)
            profile[name] = value
        return profile
