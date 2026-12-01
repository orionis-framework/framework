"""
Expose detached HTTP responses.

Response bodies can be inspected after the connection returns to the pool.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from email.message import Message
from http import HTTPStatus
from typing import Self
from orionis.http.client.exceptions import HttpDecodeException, HttpStatusException
from orionis.support.types.sentinel import MISSING


def _invalid_number(_value: str) -> None:
    """
    Decline non-standard JSON constants.

    Parameters
    ----------
    _value : str
        Unsupported numeric literal reported by the JSON decoder.

    Returns
    -------
    None
        This decoder callback always raises ValueError.
    """
    message = "Invalid number in JSON."
    raise ValueError(message)


@dataclass(frozen=True, slots=True, repr=False)
class ClientResponse:
    """
    Store the status, ordered header fields and bounded body of a response.

    Repeated header fields retain their wire order.

    Attributes
    ----------
    _status : int
        HTTP status code supplied by the transport.
    _headers : tuple of tuple[str, str]
        Header fields in received order, including duplicates.
    _body : bytes
        Complete response body retained after the stream closes.
    """

    _status: int
    _headers: tuple[tuple[str, str], ...]
    _body: bytes

    def status(self) -> int:
        """
        Return the HTTP status code.

        Returns
        -------
        int
            Numeric HTTP status code.
        """
        return self._status

    def ok(self) -> bool:
        """
        Return whether the response has status 200.

        Returns
        -------
        bool
            True if the response has status 200.
        """
        return self._status == HTTPStatus.OK

    def successful(self) -> bool:
        """
        Return whether the status is in the successful class.

        Returns
        -------
        bool
            True if the status is in the successful class.
        """
        return self._status // 100 == 2  # noqa: PLR2004

    def clientError(self) -> bool:
        """
        Return whether the status is in the client error class.

        Returns
        -------
        bool
            True if the status is in the client error class.
        """
        return self._status // 100 == 4  # noqa: PLR2004

    def serverError(self) -> bool:
        """
        Return whether the status is in the server error class.

        Returns
        -------
        bool
            True if the status is in the server error class.
        """
        return self._status // 100 == 5  # noqa: PLR2004

    def failed(self) -> bool:
        """
        Return whether the response has an HTTP error status.

        Returns
        -------
        bool
            True if the response has an HTTP error status.
        """
        return self.clientError() or self.serverError()

    def throw(self) -> Self:
        """
        Raise a status exception on 4xx or 5xx, otherwise return this result.

        Returns
        -------
        ClientResponse
            This response after checking its status.

        Raises
        ------
        HttpStatusException
            If the response has a 4xx or 5xx status.
        """
        if self.failed():
            raise HttpStatusException(self)
        return self

    def headers(self) -> tuple[tuple[str, str], ...]:
        """
        Return every header field in wire order, including duplicate names.

        Returns
        -------
        tuple of tuple[str, str]
            All header pairs in wire order, including repeated field names.
        """
        return self._headers

    def headerValues(self, name: str) -> tuple[str, ...]:
        """
        Return every value of a case-insensitive header name.

        Parameters
        ----------
        name : str
            Case-insensitive HTTP field name.

        Returns
        -------
        tuple of str
            Matching values in wire order.
        """
        key = name.lower()
        return tuple(value for field, value in self._headers if field.lower() == key)

    def header(self, name: str, default: str | None = None) -> str | None:
        """
        Return the first matching header or the supplied default.

        Parameters
        ----------
        name : str
            Case-insensitive HTTP field name.
        default : str | None
            Value returned when the header is absent.

        Returns
        -------
        str | None
            First matching value or the supplied default.
        """
        key = name.lower()
        return next((v for k, v in self._headers if k.lower() == key), default)

    def body(self) -> bytes:
        """
        Return the complete, bounded response body.

        Returns
        -------
        bytes
            Complete response body.
        """
        return self._body

    def text(self) -> str:
        """
        Decode using the declared character set, defaulting to UTF-8.

        Returns
        -------
        str
            Decoded response text.

        Raises
        ------
        HttpDecodeException
            If the declared charset is unknown or the body cannot be decoded.
        """
        metadata = Message()
        metadata["Content-Type"] = self.header("Content-Type") or ""
        charset = metadata.get_content_charset() or "utf-8"
        try:
            return self._body.decode(charset)
        except LookupError, ValueError:
            pass
        message = "Cannot decode the response text with its character set."
        raise HttpDecodeException(message)

    def json(self, path: str | None = None, *, default: object = MISSING) -> object:
        """
        Decode JSON and optionally traverse a dot-separated object path.

        Parameters
        ----------
        path : str | None
            Dot-separated object path, or None for the decoded document.
        default : object
            Value returned when a path segment is missing.

        Returns
        -------
        object
            Decoded document, selected value or the explicit fallback.

        Raises
        ------
        HttpDecodeException
            If the body contains invalid JSON or exceeds the decoder nesting limit.
        KeyError
            If the object path is missing and no default was supplied.
        """
        try:
            value = json.loads(self._body, parse_constant=_invalid_number)
        except ValueError, RecursionError:
            message = "Cannot decode the response as JSON."
        else:
            if path is None:
                return value
            for segment in path.split("."):
                if not isinstance(value, dict) or segment not in value:
                    if default is not MISSING:
                        return default
                    raise KeyError(path)
                value = value[segment]
            return value
        raise HttpDecodeException(message)
