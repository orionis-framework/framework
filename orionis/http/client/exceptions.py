"""
Define failures for outbound HTTP operations.

Failures expose categories and status codes suitable for framework diagnostics.
"""

from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from orionis.http.client.response import ClientResponse


class HttpClientException(Exception):
    """
    Represent an outbound HTTP failure.

    Catch this base class to handle all public client errors.
    """


class HttpConfigurationException(HttpClientException, ValueError):
    """
    Report an invalid or unknown integration.

    The message omits profile credentials.
    """


class HttpRequestException(HttpClientException, ValueError):
    """
    Report an invalid outbound request.

    Request declarations are validated before opening a transport.
    """


class HttpDestinationException(HttpRequestException):
    """
    Reject an invalid or unauthorized destination.

    The rejected URL is omitted from diagnostics.
    """


class HttpCapacityException(HttpClientException):
    """
    Reject work when admission capacity is exhausted.

    Limits apply to both in-flight work and waiting requests.
    """


class HttpClosedException(HttpClientException):
    """
    Reject work after its runtime owner closes.

    Tasks inheriting an expired owner receive this error on their next send.
    """


class HttpDecodeException(HttpClientException):
    """
    Report an unsupported or malformed representation.

    Decoding errors omit the remote payload from the message.
    """


class HttpFakeException(HttpClientException):
    """
    Report a fixture definition or matching failure.

    Unmatched attempts fail in the active fixture scope.
    """


class HttpTransportException(HttpClientException):
    """
    Report an attempt that ended before a complete response arrived.

    The category identifies the failing operation.
    """

    def __init__(self, category: str) -> None:
        """
        Expose a safe category independently of the underlying wire error.

        Parameters
        ----------
        category : str
            Sanitized transport failure category.

        Returns
        -------
        None
            Initialize the exception with the public failure category.
        """
        self.category = category
        """
        Identify the transport phase or protocol error reported to the caller.
        """
        super().__init__(f"HTTP transport failure ({category}).")


class HttpTimeoutException(HttpTransportException):
    """
    Report an expired I/O phase or request deadline.

    The phase identifies the budget that expired.
    """

    def __init__(self, phase: str) -> None:
        """
        Retain the phase without including the request.

        Parameters
        ----------
        phase : str
            I/O phase or total deadline that expired.

        Returns
        -------
        None
            Initialize the exception with the expired phase.
        """
        super().__init__("timeout")
        self.phase = phase
        """
        Identify the I/O phase or total deadline that expired.
        """
        self.args = (f"HTTP timeout ({phase}).",)
        """
        Expose the timeout phase through the standard exception message.
        """


class HttpSizeLimitException(HttpClientException):
    """
    Report an exceeded request or response size limit.

    The direction identifies which byte budget was exceeded.
    """

    def __init__(self, direction: str) -> None:
        """
        Identify which side exceeded its limit.

        Parameters
        ----------
        direction : str
            Request or response side of the byte limit.

        Returns
        -------
        None
            Initialize the exception with the affected side of the exchange.
        """
        self.direction = direction
        """
        Identify whether the request or response exceeded its byte limit.
        """
        super().__init__(f"HTTP {direction} exceeds its size limit.")


class HttpStatusException(HttpClientException):
    """
    Report an HTTP error status on explicit request.

    The caller can inspect the original response through the exception.
    """

    def __init__(self, response: ClientResponse) -> None:
        """
        Retain the response for explicit inspection.

        Parameters
        ----------
        response : ClientResponse
            Detached response for explicit inspection.

        Returns
        -------
        None
            Initialize the exception with the response and its status.
        """
        self.response = response
        """
        Expose the detached response that produced the error status.
        """
        super().__init__(f"HTTP status {response.status()}.")
