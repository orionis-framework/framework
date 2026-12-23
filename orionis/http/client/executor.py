"""
Collect one response within the request budget.

Network responses and fixtures pass through the same framing and size checks.
"""

from __future__ import annotations

import asyncio
import logging
from http import HTTPStatus
from time import monotonic
from typing import TYPE_CHECKING
from orionis.http.client.exceptions import (
    HttpDecodeException,
    HttpSizeLimitException,
    HttpTransportException,
)
from orionis.http.client.response import ClientResponse

if TYPE_CHECKING:
    from orionis.http.client.contracts.transport import (
        IHttpTransport,
        TransportResponse,
    )
    from orionis.http.client.request import PreparedRequest

_LOG = logging.getLogger("orionis.http.client")
"""
Record completed attempts with sanitized diagnostic fields.
"""
_NO_BODY = frozenset((HTTPStatus.NO_CONTENT, HTTPStatus.NOT_MODIFIED))
"""
Identify final status codes whose responses omit a message body.
"""
_RESPONSE_DIRECTION = "response"
"""
Identify the response as the source of a size-limit error.
"""
_PROTOCOL = "protocol"
"""
Classify invalid message framing as a transport protocol error.
"""


def _field_tokens(headers: tuple[tuple[str, str], ...], name: str) -> list[str]:
    """
    Split comma-delimited framing and encoding fields across header lines.

    Parameters
    ----------
    headers : tuple of tuple[str, str]
        Header fields in request or wire order.
    name : str
        Case-insensitive HTTP field name to match.

    Returns
    -------
    list[str]
        Lowercase field tokens in their original wire order.
    """
    return [
        token.strip(" \t").lower()
        for field, value in headers
        if field.lower() == name
        for token in value.split(",")
    ]


def _framed_length(headers: tuple[tuple[str, str], ...], limit: int) -> int | None:
    """
    Resolve the HTTP/1.1 message length using this transport's framing rules.

    Parameters
    ----------
    headers : tuple of tuple[str, str]
        Header fields in request or wire order.
    limit : int
        Maximum byte count allowed for this operation.

    Returns
    -------
    int | None
        Declared byte length, or None for unknown framing.
    """
    transfer = _field_tokens(headers, "transfer-encoding")
    if transfer:
        if transfer != ["chunked"]:
            raise HttpTransportException(_PROTOCOL)
        # The transport has already removed the chunk framing. Content-Length,
        # when present alongside Transfer-Encoding, does not frame the message.
        return None
    lengths = _field_tokens(headers, "content-length")
    if not lengths:
        return None
    if not all(value.isascii() and value.isdecimal() for value in lengths):
        raise HttpTransportException(_PROTOCOL)
    normalized = {value.lstrip("0") or "0" for value in lengths}
    if len(normalized) != 1:
        raise HttpTransportException(_PROTOCOL)
    digits = normalized.pop()
    maximum = str(limit)
    if (len(digits), digits) > (len(maximum), maximum):
        raise HttpSizeLimitException(_RESPONSE_DIRECTION)
    return int(digits)


async def _read_body(raw: TransportResponse, limit: int) -> bytes:
    """
    Bound each raw chunk before accumulation, including unframed bodies.

    Parameters
    ----------
    raw : TransportResponse
        Open response whose stream belongs to the current attempt.
    limit : int
        Maximum byte count allowed for this operation.

    Returns
    -------
    bytes
        Complete raw body within the response budget.
    """
    encodings = _field_tokens(raw.headers, "content-encoding")
    if any(encoding != "identity" for encoding in encodings):
        message = "Response content encoding is unsupported."
        raise HttpDecodeException(message)
    length = _framed_length(raw.headers, limit)
    body = bytearray()
    async for chunk in raw.chunks:
        if len(chunk) > limit - len(body):
            raise HttpSizeLimitException(_RESPONSE_DIRECTION)
        if length is not None and len(chunk) > length - len(body):
            raise HttpTransportException(_PROTOCOL)
        body.extend(chunk)
    if length is not None and len(body) != length:
        raise HttpTransportException(_PROTOCOL)
    return bytes(body)


async def read_response(
    transport: IHttpTransport,
    request: PreparedRequest,
) -> ClientResponse:
    """
    Run one attempt and log only administrative metadata about the result.

    Parameters
    ----------
    transport : IHttpTransport
        Transport responsible for this attempt.
    request : PreparedRequest
        Authorized request submitted to the transport.

    Returns
    -------
    ClientResponse
        Detached status, headers and bounded response body.
    """
    started = monotonic()
    status = None
    category = "error"
    try:
        async with transport.open(request) as raw:
            status = raw.status
            body = b""
            if (
                request.method != "HEAD"
                and status >= HTTPStatus.OK
                and status not in _NO_BODY
            ):
                body = await _read_body(raw, request.max_response_bytes)
        category = "response"
        return ClientResponse(status, raw.headers, body)
    except asyncio.CancelledError:
        category = "cancelled"
        raise
    finally:
        _LOG.info(
            "HTTP client=%s method=%s result=%s status=%s duration=%.6f attempt=1",
            request.client,
            request.method,
            category,
            status,
            monotonic() - started,
        )
