from dataclasses import dataclass, field
from orionis.environment import Env
from orionis.foundation.config.http_client import HttpClientConfig, HttpClientProfile

@dataclass(frozen=True, kw_only=True)
class BootstrapHttpClient(HttpClientConfig):

    # ----------------------------------------------------------------------------------
    # allowed_origins : tuple[str, ...] | list[str], optional
    # --- Exact HTTPS origins the application trusts, including non-default ports.
    # --- Start with no authorized origins. Configure destinations before sending.
    # ----------------------------------------------------------------------------------
    allowed_origins: tuple[str, ...] | list[str] = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_ALLOWED_ORIGINS", ()),
    )

    # ----------------------------------------------------------------------------------
    # clients : dict[str, HttpClientProfile | dict[str, object]], optional
    # --- Map each name to an HttpClientProfile with a base_url in allowed_origins.
    # --- Omitted limits inherit global values. The .env setting accepts dictionaries.
    # ----------------------------------------------------------------------------------
    clients: dict[str, HttpClientProfile | dict[str, object]] = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_CLIENTS", {}),
    )

    # ----------------------------------------------------------------------------------
    # connect_timeout : float, optional
    # --- Maximum seconds allowed to establish a connection.
    # ----------------------------------------------------------------------------------
    connect_timeout: float = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_CONNECT_TIMEOUT", 5.0),
    )

    # ----------------------------------------------------------------------------------
    # read_timeout : float, optional
    # --- Maximum seconds between incoming response chunks.
    # ----------------------------------------------------------------------------------
    read_timeout: float = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_READ_TIMEOUT", 5.0),
    )

    # ----------------------------------------------------------------------------------
    # write_timeout : float, optional
    # --- Maximum seconds without progress while writing a request.
    # ----------------------------------------------------------------------------------
    write_timeout: float = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_WRITE_TIMEOUT", 5.0),
    )

    # ----------------------------------------------------------------------------------
    # pool_timeout : float, optional
    # --- Maximum seconds spent waiting for an available pooled connection.
    # ----------------------------------------------------------------------------------
    pool_timeout: float = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_POOL_TIMEOUT", 2.0),
    )

    # ----------------------------------------------------------------------------------
    # deadline : float, optional
    # --- Total seconds allowed for admission, connection, sending and response reading.
    # ----------------------------------------------------------------------------------
    deadline: float = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_DEADLINE", 15.0),
    )

    # ----------------------------------------------------------------------------------
    # max_request_bytes : int, optional
    # --- Maximum encoded request size in bytes. The default is 1 MiB.
    # ----------------------------------------------------------------------------------
    max_request_bytes: int = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_MAX_REQUEST_BYTES", 1_048_576),
    )

    # ----------------------------------------------------------------------------------
    # max_response_bytes : int, optional
    # --- Maximum buffered response size in bytes. The default is 4 MiB.
    # ----------------------------------------------------------------------------------
    max_response_bytes: int = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_MAX_RESPONSE_BYTES", 4_194_304),
    )

    # ----------------------------------------------------------------------------------
    # max_connections : int, optional
    # --- Maximum open outbound connections per process and event loop.
    # ----------------------------------------------------------------------------------
    max_connections: int = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_MAX_CONNECTIONS", 32),
    )

    # ----------------------------------------------------------------------------------
    # max_keepalive_connections : int, optional
    # --- Maximum idle connections retained, from zero to max_connections.
    # ----------------------------------------------------------------------------------
    max_keepalive_connections: int = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_MAX_KEEPALIVE_CONNECTIONS", 16),
    )

    # ----------------------------------------------------------------------------------
    # keepalive_expiry : float, optional
    # --- Maximum seconds an idle keep-alive connection may remain reusable.
    # ----------------------------------------------------------------------------------
    keepalive_expiry: float = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_KEEPALIVE_EXPIRY", 5.0),
    )

    # ----------------------------------------------------------------------------------
    # max_in_flight : int, optional
    # --- Maximum simultaneous outbound operations on one event loop.
    # ----------------------------------------------------------------------------------
    max_in_flight: int = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_MAX_IN_FLIGHT", 32),
    )

    # ----------------------------------------------------------------------------------
    # max_pending : int, optional
    # --- Maximum operations waiting for admission. Use zero to disable queuing.
    # ----------------------------------------------------------------------------------
    max_pending: int = field(
        default_factory=lambda: Env.get("HTTP_CLIENT_MAX_PENDING", 64),
    )
