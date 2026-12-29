"""
Select the response framing shared by ASGI and RSGI.

Apply the final method and status before selecting any body source or byte range.
"""

from orionis.http.enums.status import HTTPStatus
from orionis.http.responses import FileResponse, Response

_NO_CONTENT = (HTTPStatus.NO_CONTENT, HTTPStatus.RESET_CONTENT, HTTPStatus.NOT_MODIFIED)
"""
Identify final statuses that never carry response content.
"""
_FRAMING_FIELDS = frozenset(
    {"content-length", "content-range", "transfer-encoding", "trailer"},
)
"""
Identify fields to reconsider when a response has no content.
"""


def _head_headers(response: Response) -> list[tuple[str, str]]:
    """
    Preserve a known representation length without pulling a stream.

    Parameters
    ----------
    response : orionis.http.Response
        Response to a HEAD request with an ordinary representation.

    Returns
    -------
    list of tuple
        A detached header list with any inferred length.
    """
    headers = response.getStringHeaders()
    if response.hasHeader("content-length") or response.hasHeader("transfer-encoding"):
        return headers
    if isinstance(response, FileResponse):
        headers.append(("content-length", str(response.getFileSize())))
    elif not response.hasStream():
        headers.append(("content-length", str(len(response.getBody() or b""))))
    return headers


def empty_response_headers(
    response: Response,
    method: str,
    status: int,
) -> list[tuple[str, str]] | None:
    """
    Prepare headers for an empty transfer without mutating the response.

    RFC 9110 sections 6.4.1, 8.6 and 15.3.6 distinguish the length of a
    representation from the bytes permitted on the wire.

    Parameters
    ----------
    response : orionis.http.Response
        Result after controller and middleware changes.
    method : str
        Original request method.
    status : int
        Final response status before range processing.

    Returns
    -------
    list of tuple or None
        Headers for empty delivery, or None to send the selected representation.
    """
    tunnel = (
        method == "CONNECT" and HTTPStatus.OK <= status < HTTPStatus.MULTIPLE_CHOICES
    )
    if status >= HTTPStatus.OK and status not in _NO_CONTENT and not tunnel:
        return _head_headers(response) if method == "HEAD" else None

    fields = response.getStringHeaders()
    headers = [pair for pair in fields if pair[0] not in _FRAMING_FIELDS]
    if status == HTTPStatus.RESET_CONTENT and not tunnel:
        headers.append(("content-length", "0"))
    elif status == HTTPStatus.NOT_MODIFIED:
        # Only a known representation length is meaningful on a 304 response.
        lengths = [value for key, value in fields if key == "content-length"]
        if len(lengths) == 1 and lengths[0].isascii() and lengths[0].isdigit():
            headers.append(("content-length", lengths[0]))
    return headers
