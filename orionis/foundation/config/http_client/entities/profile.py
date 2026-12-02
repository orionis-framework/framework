"""
Declare the settings for one named outbound HTTP integration.

Use these fields to override application defaults for requests to its origin.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True, kw_only=True, slots=True)
class HttpClientProfile:
    """
    Configure a named HTTP client for one authorized HTTP or HTTPS origin.

    Supply the service URL in ``base_url``. Omit a timeout or byte limit to inherit
    the application setting. Orionis validates overrides against the global
    limits when it loads the configuration.

    Attributes
    ----------
    base_url : str
        URL on an allowed origin, with an optional path prefix for requests.
    headers : dict[str, str] or None, optional
        Default request headers for this integration.
    connect_timeout : float or None, optional
        Maximum seconds to establish a connection.
    read_timeout : float or None, optional
        Maximum seconds between incoming response chunks.
    write_timeout : float or None, optional
        Maximum seconds without progress while writing a request.
    pool_timeout : float or None, optional
        Maximum seconds to wait for a pooled connection.
    deadline : float or None, optional
        Total seconds available to complete an operation.
    max_request_bytes : int or None, optional
        Maximum size of the encoded request body in bytes.
    max_response_bytes : int or None, optional
        Maximum size of the buffered response body in bytes.
    """

    base_url: str
    headers: dict[str, str] | None = field(default=None, repr=False)
    connect_timeout: float | None = None
    read_timeout: float | None = None
    write_timeout: float | None = None
    pool_timeout: float | None = None
    deadline: float | None = None
    max_request_bytes: int | None = None
    max_response_bytes: int | None = None
