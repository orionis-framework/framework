from dataclasses import dataclass, field
from orionis.foundation.config.http_client import HttpClientConfig

@dataclass(frozen=True, kw_only=True)
class BootstrapHttpClient(HttpClientConfig):

    # ----------------------------------------------------------------------------------
    # allowed_origins : tuple[str, ...] | list[str], optional
    # --- Exact HTTPS origins the application trusts, including non-default ports.
    # --- Start with no authorized origins. Configure destinations before sending.
    # ----------------------------------------------------------------------------------
    allowed_origins: tuple[str, ...] | list[str] = field(default_factory=tuple)

    # ----------------------------------------------------------------------------------
    # clients : dict[str, dict[str, object]], optional
    # --- Named integrations, each with a base_url in allowed_origins.
    # --- Optional headers and smaller request budgets apply to that integration.
    # ----------------------------------------------------------------------------------
    clients: dict[str, dict[str, object]] = field(default_factory=dict)

    # ----------------------------------------------------------------------------------
    # connect_timeout : float, optional
    # --- Maximum seconds allowed to establish a connection.
    # ----------------------------------------------------------------------------------
    connect_timeout: float = 5.0

    # ----------------------------------------------------------------------------------
    # read_timeout : float, optional
    # --- Maximum seconds between incoming response chunks.
    # ----------------------------------------------------------------------------------
    read_timeout: float = 5.0

    # ----------------------------------------------------------------------------------
    # write_timeout : float, optional
    # --- Maximum seconds without progress while writing a request.
    # ----------------------------------------------------------------------------------
    write_timeout: float = 5.0

    # ----------------------------------------------------------------------------------
    # pool_timeout : float, optional
    # --- Maximum seconds spent waiting for an available pooled connection.
    # ----------------------------------------------------------------------------------
    pool_timeout: float = 2.0

    # ----------------------------------------------------------------------------------
    # deadline : float, optional
    # --- Total seconds allowed for admission, connection, sending and response reading.
    # ----------------------------------------------------------------------------------
    deadline: float = 15.0

    # ----------------------------------------------------------------------------------
    # max_request_bytes : int, optional
    # --- Maximum encoded request size in bytes. The default is 1 MiB.
    # ----------------------------------------------------------------------------------
    max_request_bytes: int = 1_048_576

    # ----------------------------------------------------------------------------------
    # max_response_bytes : int, optional
    # --- Maximum buffered response size in bytes. The default is 4 MiB.
    # ----------------------------------------------------------------------------------
    max_response_bytes: int = 4_194_304

    # ----------------------------------------------------------------------------------
    # max_connections : int, optional
    # --- Maximum open outbound connections per process and event loop.
    # ----------------------------------------------------------------------------------
    max_connections: int = 32

    # ----------------------------------------------------------------------------------
    # max_keepalive_connections : int, optional
    # --- Maximum idle connections retained, from zero to max_connections.
    # ----------------------------------------------------------------------------------
    max_keepalive_connections: int = 16

    # ----------------------------------------------------------------------------------
    # keepalive_expiry : float, optional
    # --- Maximum seconds an idle keep-alive connection may remain reusable.
    # ----------------------------------------------------------------------------------
    keepalive_expiry: float = 5.0

    # ----------------------------------------------------------------------------------
    # max_in_flight : int, optional
    # --- Maximum simultaneous outbound operations on one event loop.
    # ----------------------------------------------------------------------------------
    max_in_flight: int = 32

    # ----------------------------------------------------------------------------------
    # max_pending : int, optional
    # --- Maximum operations waiting for admission. Use zero to disable queuing.
    # ----------------------------------------------------------------------------------
    max_pending: int = 64
