# ruff: noqa: ANN401, C901, PLR0913, PLR2004
# Keep established public and external protocol names and signatures.
"""Provide http operations.

Includes ``Response``, ``ResponseTemplate``, ``HTMLResponse``,
``PlainTextResponse``.
"""

from __future__ import annotations
import asyncio
import json
import mimetypes
from collections.abc import AsyncIterable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time
from decimal import Decimal
from email.utils import format_datetime
from enum import Enum
from http.cookies import SimpleCookie
from pathlib import Path
from stat import S_ISREG
from typing import TYPE_CHECKING, Any, ClassVar, Literal, Self, cast
from urllib.parse import quote
from uuid import UUID
import msgspec.json as _msgspec_json
from orionis.background.task import BackgroundTask
from orionis.http.adapters.response.files import complete_file_read, open_file
from orionis.http.adapters.response.streams import _SyncStreamIterator
from orionis.http.contracts.response import IResponse
from orionis.http.payload.estructures.headers import _validate_header
from orionis.http.sse import ServerSentEvent, _EventStreamIterator
from orionis.session.flash import _FlashData
from orionis.support import facades

if TYPE_CHECKING:
    from orionis.http.enums.status import HTTPStatus

_STATUS_CODE_TYPE_ERROR = "status_code must be an integer"
"""Describe the required integer status-code type."""


class Response(_FlashData, IResponse):
    """Represent an HTTP response with status, headers, cookies and body."""

    __slots__ = (
        "_body",
        "_flash",
        "_headers",
        "_raw_headers",
        "_stream",
        "background",
        "media_type",
        "status_code",
    )
    """Declare the instance attribute slots reserved by this class."""

    # Encode text responses using UTF-8.
    charset: ClassVar[str] = "utf-8"
    """Encode text responses using UTF-8."""

    def __init__(  # NOSONAR
        self: Self,
        content: Any | None = None,
        status_code: HTTPStatus | int = 200,
        headers: Mapping[str, str] | None = None,
        media_type: str | None = None,
        background: BackgroundTask | None = None,
    ) -> None:
        """
        Initialize the BaseResponse object.

        Parameters
        ----------
        content : typing.Any, optional
            The response content or stream.
        status_code : orionis.http.enums.HTTPStatus | int, optional
            The HTTP status code for the response.
        headers : collections.abc.Mapping[str, str] | None, optional
            The headers to include in the response.
        media_type : str | None, optional
            The media type of the response.
        background : orionis.background.BackgroundTask | None, optional
            The background task to run after response.

        Returns
        -------
        None
            This method does not return a value.
        """
        if not isinstance(status_code, int):
            error_msg = _STATUS_CODE_TYPE_ERROR
            raise TypeError(error_msg)

        if not 100 <= status_code <= 599:
            error_msg = "status_code must be between 100 and 599"
            raise ValueError(error_msg)

        self.status_code = status_code
        """The HTTP status code for the response."""
        self.media_type = media_type
        """The media type of the response."""

        self._body: bytes | None = None
        """HTTP response body or encoded payload returned to the client."""
        self._stream: AsyncIterable[bytes] | None = None
        """Iterator supplying response body chunks."""

        # Initialize flash data when it is first queued.
        self._flash: dict[str, Any] | None = None
        """Initialize flash data when it is first queued."""

        # Retain asynchronous content as a response stream.
        if hasattr(content, "__aiter__"):
            self._stream = content
        else:
            self._body = self.render(content)

        self._headers: dict[str, str | list[str]] = {}
        """The headers to include in the response."""
        self._raw_headers: tuple[tuple[bytes, bytes], ...] | None = None
        """Protocol-ready header pairs emitted with the response."""

        if headers:
            # Accept dictionaries and other mapping implementations.
            if type(headers) is not dict and not isinstance(headers, Mapping):
                error_msg = "headers must be a mapping"
                raise TypeError(error_msg)

            store = self._headers
            for key, value in headers.items():
                key_lower = key.lower()
                existing = store.get(key_lower)
                if existing is None:
                    store[key_lower] = value
                elif isinstance(existing, list):
                    existing.append(value)
                else:
                    store[key_lower] = [existing, value]

        if background is not None and not isinstance(background, BackgroundTask):
            error_msg = "background must be a BackgroundTask or None"
            raise TypeError(error_msg)

        self.background = background
        """The background task to run after response."""

    def withStatusCode(self: Self, status_code: HTTPStatus | int) -> Self:
        """
        Set the HTTP status code and return the response.

        Parameters
        ----------
        status_code : orionis.http.enums.HTTPStatus | int
            HTTP status code between ``100`` and ``599``.

        Returns
        -------
        typing.Self
            The same response, enabling fluent chaining.

        Raises
        ------
        TypeError
            If *status_code* is not an integer.
        ValueError
            If *status_code* is outside the accepted HTTP range.
        """
        if not isinstance(status_code, int):
            error_msg = _STATUS_CODE_TYPE_ERROR
            raise TypeError(error_msg)

        if not 100 <= status_code <= 599:
            error_msg = "status_code must be between 100 and 599"
            raise ValueError(error_msg)

        self.status_code = status_code
        return self

    def withHeaders(self: Self, headers: Mapping[str, str]) -> Self:
        """
        Merge response headers and return the response.

        Replace existing values for each supplied name without changing
        unrelated headers. Header names are compared without regard to case.

        Parameters
        ----------
        headers : collections.abc.Mapping[str, str]
            Header names and values to apply through ``setHeader()``.

        Returns
        -------
        typing.Self
            The same response, enabling fluent chaining.

        Raises
        ------
        TypeError
            If *headers* is not a mapping.
        """
        if type(headers) is not dict and not isinstance(headers, Mapping):
            error_msg = "headers must be a mapping"
            raise TypeError(error_msg)

        for key, value in headers.items():
            self.setHeader(key, value)
        return self

    def withBackground(self: Self, background: BackgroundTask | None) -> Self:
        """
        Set the background task and return the response.

        Parameters
        ----------
        background : orionis.background.BackgroundTask | None
            Task to run after the response is sent, or ``None`` to clear it.

        Returns
        -------
        typing.Self
            The same response, enabling fluent chaining.

        Raises
        ------
        TypeError
            If *background* is neither a background task nor ``None``.
        """
        if background is not None and not isinstance(background, BackgroundTask):
            error_msg = "background must be a BackgroundTask or None"
            raise TypeError(error_msg)

        self.background = background
        return self

    def render(self: Self, content: Any) -> bytes:
        """
        Render the content to bytes.

        Parameters
        ----------
        content : typing.Any
            The content to render.

        Returns
        -------
        bytes
            The rendered content as bytes.
        """
        if content is None:
            return b""

        if type(content) is str:
            return content.encode(self.charset)

        # Preserve immutable byte content.
        if isinstance(content, bytes):
            return content
        if isinstance(content, (bytearray, memoryview)):
            return bytes(content)

        if isinstance(content, str):
            return content.encode(self.charset)

        return str(content).encode(self.charset)

    def addHeader(self: Self, key: str, value: str) -> None:
        """
        Add a header to the response.

        Parameters
        ----------
        key : str
            The header name.
        value : str
            The header value.

        Returns
        -------
        None
            This method does not return a value.
        """
        key_lower = key.lower()
        # Append the value to the named header.
        headers = self._headers
        existing = headers.get(key_lower)
        if existing is None:
            headers[key_lower] = value
        elif isinstance(existing, list):
            existing.append(value)
        else:
            headers[key_lower] = [existing, value]
        self._raw_headers = None

    def setHeader(self: Self, key: str, value: str) -> None:
        """
        Set a header, replacing any existing values.

        Parameters
        ----------
        key : str
            The header name.
        value : str
            The header value.

        Returns
        -------
        None
            This method does not return a value.
        """
        key_lower = key.lower()
        cached = self._raw_headers
        if cached is not None:
            _validate_header(key_lower, value)
            self._raw_headers = (
                None
                if key_lower in self._headers
                else (*cached, (key_lower.encode("latin-1"), value.encode("latin-1")))
            )
        self._headers[key_lower] = value

    def getHeader(self: Self, key: str) -> list[str] | None:
        """
        Get the values for a header.

        Parameters
        ----------
        key : str
            The header name.

        Returns
        -------
        list[str] | None
            The list of header values, or None if not present.
        """
        key_lower = key.lower()
        value = self._headers.get(key_lower)
        if value is None:
            return None
        # Preserve the mutable list returned by the public header accessor.
        if not isinstance(value, list):
            value = [value]
            self._headers[key_lower] = value
        self._raw_headers = None
        return value

    def hasHeader(self: Self, key: str) -> bool:
        """
        Check if a header is present.

        Parameters
        ----------
        key : str
            The header name.

        Returns
        -------
        bool
            True if the header is present, False otherwise.
        """
        return key.lower() in self._headers

    def removeHeader(self: Self, key: str) -> None:
        """
        Remove a header from the response.

        Parameters
        ----------
        key : str
            The header name.

        Returns
        -------
        None
            This method does not return a value.
        """
        self._headers.pop(key.lower(), None)
        self._raw_headers = None

    def getRawHeaders(self: Self) -> list[tuple[bytes, bytes]]:
        """
        Return the headers as a list of (key, value) byte tuples.

        Returns
        -------
        list of tuple of (bytes, bytes)
            The headers as (key, value) pairs encoded in latin-1.
        """
        cached = self._raw_headers
        if cached is not None:
            return list(cached)
        result = []
        for key, values in self._headers.items():
            encoded_key = key.encode("latin-1")
            if isinstance(values, str):
                _validate_header(key, values)
                result.append((encoded_key, values.encode("latin-1")))
            else:
                for value in values:
                    _validate_header(key, value)
                    result.append((encoded_key, value.encode("latin-1")))
        return result

    def getStringHeaders(self: Self) -> list[tuple[str, str]]:
        """
        Return the headers as a list of (key, value) string tuples.

        Returns
        -------
        list of tuple of str
            The headers represented as (key, value) string pairs.
        """
        result = []
        for key, values in self._headers.items():
            if isinstance(values, str):
                _validate_header(key, values)
                result.append((key, values))
            else:
                for value in values:
                    _validate_header(key, value)
                    result.append((key, value))
        return result

    def setCookie(  # NOSONAR
        self: Self,
        key: str,
        value: str = "",
        *,
        max_age: int | None = None,
        expires: datetime | str | int | None = None,
        path: str | None = "/",
        domain: str | None = None,
        secure: bool = False,
        http_only: bool = False,
        same_site: Literal["lax", "strict", "none"] | None = "lax",
        partitioned: bool = False,
    ) -> None:
        """
        Set a cookie header in the response.

        Parameters
        ----------
        key : str
            The cookie name.
        value : str, optional
            The cookie value. Defaults to an empty string.
        max_age : int | None, optional
            The maximum age of the cookie in seconds.
        expires : datetime.datetime | str | int | None, optional
            Cookie expiry. A naive datetime uses the application timezone.
        path : str | None, optional
            The path for which the cookie is valid.
        domain : str | None, optional
            The domain for which the cookie is valid.
        secure : bool, optional
            Whether the cookie is secure.
        http_only : bool, optional
            Whether the cookie is HTTP only.
        same_site : str | None, optional
            The SameSite policy for the cookie.
        partitioned : bool, optional
            Whether the cookie is partitioned.

        Returns
        -------
        None
            This method does not return a value.
        """
        cookie = SimpleCookie()
        cookie[key] = ""
        morsel = cookie[key]

        # Percent-encode the value ourselves: SimpleCookie would otherwise
        # wrap values containing characters such as '@' in double quotes.
        morsel.set(key, value, quote(value, safe=""))

        if max_age is not None:
            morsel["max-age"] = str(max_age)

        if isinstance(expires, datetime):
            if expires.utcoffset() is None:
                expires = facades.DateTime.fromDatetime(expires)
            expires = format_datetime(
                expires.astimezone(UTC),
                usegmt=True,
            )

        if expires is not None:
            morsel["expires"] = str(expires)

        if path:
            morsel["path"] = path

        if domain:
            morsel["domain"] = domain

        if same_site is not None:
            s = same_site.lower()
            if s not in {"lax", "strict", "none"}:
                error_msg = "same_site must be 'lax', 'strict' or 'none'"
                raise ValueError(error_msg)
            if s == "none" and not secure:
                error_msg = "SameSite=None requires secure=True"
                raise ValueError(error_msg)
            morsel["samesite"] = s

        if secure:
            morsel["secure"] = True

        if http_only:
            morsel["httponly"] = True

        if partitioned:
            morsel["partitioned"] = True

        cookie_value = cookie.output(header="").strip()
        self.addHeader("set-cookie", cookie_value)

    def deleteCookie(
        self: Self,
        key: str,
        *,
        path: str = "/",
        domain: str | None = None,
    ) -> None:
        """
        Delete a cookie by setting its expiration to the past.

        Parameters
        ----------
        key : str
            The name of the cookie to delete.
        path : str, default="/"
            The path for which the cookie is valid.
        domain : str | None, optional
            The domain for which the cookie is valid.

        Returns
        -------
        None
            This method does not return a value.
        """
        self.setCookie(
            key,
            max_age=0,
            expires=datetime(1970, 1, 1, tzinfo=UTC),
            path=path,
            domain=domain,
        )

    def withCookie(  # NOSONAR
        self: Self,
        key: str,
        value: str = "",
        *,
        max_age: int | None = None,
        expires: datetime | str | int | None = None,
        path: str | None = "/",
        domain: str | None = None,
        secure: bool = False,
        http_only: bool = False,
        same_site: Literal["lax", "strict", "none"] | None = "lax",
        partitioned: bool = False,
    ) -> Self:
        """
        Attach a cookie and return the response for chaining.

        Parameters
        ----------
        key : str
            The cookie name.
        value : str, optional
            The cookie value. Defaults to an empty string.
        max_age : int | None, optional
            The maximum age of the cookie in seconds.
        expires : datetime.datetime | str | int | None, optional
            Cookie expiry. A naive datetime uses the application timezone.
        path : str | None, optional
            The path for which the cookie is valid.
        domain : str | None, optional
            The domain for which the cookie is valid.
        secure : bool, optional
            Whether the cookie is secure.
        http_only : bool, optional
            Whether the cookie is HTTP only.
        same_site : str | None, optional
            The SameSite policy for the cookie.
        partitioned : bool, optional
            Whether the cookie is partitioned.

        Returns
        -------
        typing.Self
            The same response instance, allowing fluent chaining.
        """
        self.setCookie(
            key,
            value,
            max_age=max_age,
            expires=expires,
            path=path,
            domain=domain,
            secure=secure,
            http_only=http_only,
            same_site=same_site,
            partitioned=partitioned,
        )
        return self

    def withCookies(
        self: Self,
        cookies: Mapping[str, str | Mapping[str, Any]],
    ) -> Self:
        """
        Attach several cookies at once and return the response.

        Parameters
        ----------
        cookies : typing.Mapping[str, str | typing.Mapping[str, typing.Any]]
            Mapping of cookie names to either a plain value or a mapping of
            keyword arguments accepted by :meth:`orionis.http.Response.setCookie`.

        Returns
        -------
        typing.Self
            The same response instance, allowing fluent chaining.
        """
        for key, options in cookies.items():
            if isinstance(options, Mapping):
                self.setCookie(key, **options)
            else:
                self.setCookie(key, options)
        return self

    def withoutCookie(
        self: Self,
        key: str,
        *,
        path: str = "/",
        domain: str | None = None,
    ) -> Self:
        """
        Expire a cookie and return the response for chaining.

        Parameters
        ----------
        key : str
            The name of the cookie to delete.
        path : str, default="/"
            The path for which the cookie is valid.
        domain : str | None, optional
            The domain for which the cookie is valid.

        Returns
        -------
        typing.Self
            The same response instance, allowing fluent chaining.
        """
        self.deleteCookie(key, path=path, domain=domain)
        return self

    def getFlashData(self: Self) -> dict[str, Any] | None:
        """
        Return the data queued by ``withFlash()`` for the session flash bag.

        Returns
        -------
        dict[str, typing.Any] | None
            The queued key-value pairs, or None when nothing was queued.
        """
        return self._flash

    def getBody(self: Self) -> bytes | None:
        """
        Return the response body as bytes.

        Returns
        -------
        bytes | None
            The response body as bytes, or None if not set.
        """
        return self._body

    def getStream(self: Self) -> AsyncIterable[bytes] | None:
        """
        Return the response stream if present.

        Returns
        -------
        collections.abc.AsyncIterable[bytes] | None
            The response stream, or None if not set.
        """
        return self._stream

    def hasStream(self: Self) -> bool:
        """
        Check if the response has a stream.

        Returns
        -------
        bool
            True if a stream is present, False otherwise.
        """
        return self._stream is not None

    async def runBackground(self: Self) -> None:
        """
        Run the background task if it exists.

        Returns
        -------
        None
            This method does not return a value.
        """
        if self.background:
            await self.background()

    def getStatusCode(self: Self) -> int:
        """
        Return the HTTP status code of the response.

        Returns
        -------
        int
            The HTTP status code.
        """
        return self.status_code

    def getMediaType(self: Self) -> str | None:
        """
        Return the media type of the response.

        Returns
        -------
        str | None
            The media type, or None if not set.
        """
        return self.media_type


@dataclass(frozen=True, slots=True, init=False)
class ResponseTemplate:
    """
    Store validated immutable content for independent response instances.

    Parameters
    ----------
    content : bytes | str, optional
        Constant response content, encoded once as UTF-8.
    status_code : int, optional
        HTTP status shared by newly created responses.
    headers : collections.abc.Mapping[str, str] | None, optional
        Constant headers copied and encoded when the template is constructed.
    media_type : str | None, optional
        Response media type metadata.
    """

    body: bytes
    """HTTP response body or encoded payload returned to the client."""
    status_code: int
    """Valid HTTP response status."""
    media_type: str | None
    """Media type metadata copied to each response."""
    _headers: tuple[tuple[str, str], ...] = field(repr=False)
    """Constant headers copied from the caller's mapping."""
    _raw_headers: tuple[tuple[bytes, bytes], ...] = field(repr=False)
    """Protocol-ready header pairs emitted with the response."""

    def __init__(
        self: Self,
        content: bytes | str = b"",
        status_code: int = 200,
        headers: Mapping[str, str] | None = None,
        media_type: str | None = None,
    ) -> None:
        """
        Validate and snapshot constant response content and headers.

        Parameters
        ----------
        content : bytes | str, optional
            Constant content to encode once.
        status_code : int, optional
            Valid HTTP response status.
        headers : collections.abc.Mapping[str, str] | None, optional
            Constant headers copied from the caller's mapping.
        media_type : str | None, optional
            Media type metadata copied to each response.

        Returns
        -------
        None
            The immutable template is initialized.

        Raises
        ------
        TypeError
            If the content is not text or bytes, or headers are not strings.
        """
        if not isinstance(content, (bytes, str)):
            error_msg = "ResponseTemplate content must be bytes or str"
            raise TypeError(error_msg)
        validated = Response(content, status_code, headers, media_type)
        pairs = validated.getStringHeaders()
        if any(not isinstance(value, str) for _, value in pairs):
            error_msg = "ResponseTemplate header values must be strings"
            raise TypeError(error_msg)
        object.__setattr__(self, "body", validated.getBody())
        object.__setattr__(self, "status_code", status_code)
        object.__setattr__(self, "media_type", media_type)
        object.__setattr__(self, "_headers", tuple(pairs))
        object.__setattr__(self, "_raw_headers", tuple(validated.getRawHeaders()))

    def make(self: Self) -> Response:
        """
        Create a response with independent headers, cookies, and background.

        Returns
        -------
        orionis.http.Response
            Mutable response sharing only immutable body and encoded headers.
        """
        response = object.__new__(Response)
        response.status_code = self.status_code
        response.media_type = self.media_type
        response._body = self.body
        response._stream = None
        response._flash = None
        response.background = None
        headers: dict[str, str | list[str]] = {}
        for key, value in self._headers:
            previous = headers.get(key)
            if previous is None:
                headers[key] = value
            elif isinstance(previous, list):
                previous.append(value)
            else:
                headers[key] = [previous, value]
        response._headers = headers
        response._raw_headers = self._raw_headers
        return response


class HTMLResponse(Response):
    """Render an HTML response with the corresponding content type."""

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    # Content type advertised by this response.
    _CONTENT_TYPE: ClassVar[str] = "text/html; charset=utf-8"
    """Content type advertised by this response."""

    def __init__(
        self: Self,
        content: str | bytes = "",
        status_code: HTTPStatus | int = 200,
        headers: Mapping[str, str] | None = None,
        background: BackgroundTask | None = None,
    ) -> None:
        """
        Initialize an HTMLResponse with HTML content.

        Parameters
        ----------
        content : str | bytes, optional
            HTML content to include in the response.
        status_code : orionis.http.enums.HTTPStatus | int, optional
            HTTP status code for the response.
        headers : collections.abc.Mapping[str, str] | None, optional
            Optional response headers.
        background : orionis.background.BackgroundTask | None, optional
            Optional background task to run after response.

        Returns
        -------
        None
            This method does not return a value.
        """
        super().__init__(
            content=content,
            status_code=status_code,
            headers=headers,
            media_type="text/html",
            background=background,
        )

        if type(self) is HTMLResponse and not self._headers:
            self._headers["content-type"] = self._CONTENT_TYPE
        elif not self.hasHeader("content-type"):
            self.setHeader("content-type", self._CONTENT_TYPE)


class PlainTextResponse(Response):
    """Return a plain-text HTTP response."""

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    # Content type advertised by this response.
    _CONTENT_TYPE: ClassVar[str] = "text/plain; charset=utf-8"
    """Content type advertised by this response."""

    def __init__(
        self: Self,
        content: str | bytes = "",
        status_code: HTTPStatus | int = 200,
        headers: Mapping[str, str] | None = None,
        background: BackgroundTask | None = None,
    ) -> None:
        """
        Initialize a plain text response.

        Parameters
        ----------
        content : str | bytes, optional
            The plain text content for the response.
        status_code : orionis.http.enums.HTTPStatus | int, optional
            The HTTP status code for the response.
        headers : collections.abc.Mapping[str, str] | None, optional
            Optional response headers.
        background : orionis.background.BackgroundTask | None, optional
            Optional background task to run after response.

        Returns
        -------
        None
            This method does not return a value.
        """
        super().__init__(
            content=content,
            status_code=status_code,
            headers=headers,
            media_type="text/plain",
            background=background,
        )

        if type(self) is PlainTextResponse and not self._headers:
            self._headers["content-type"] = self._CONTENT_TYPE
        elif not self.hasHeader("content-type"):
            self.setHeader("content-type", self._CONTENT_TYPE)


class JSONResponse(Response):
    """Encode a JSON response while preserving response metadata."""

    __slots__ = (
        "_json_default",
        "_json_ensure_ascii",
        "_json_indent",
        "_json_separators",
    )
    """Declare the instance attribute slots reserved by this class."""

    # Content type advertised by this response.
    _CONTENT_TYPE: ClassVar[str] = "application/json; charset=utf-8"
    """Content type advertised by this response."""

    def __init__(
        self: Self,
        content: Any,
        status_code: HTTPStatus | int = 200,
        headers: Mapping[str, str] | None = None,
        background: BackgroundTask | None = None,
        *,
        indent: int | None = None,
        ensure_ascii: bool = False,
        separators: tuple[str, str] | None = None,
        default: Any | None = None,
    ) -> None:
        """
        Initialize a JSONResponse with serialized JSON content.

        Parameters
        ----------
        content : typing.Any
            Content to serialize as JSON.
        status_code : orionis.http.enums.HTTPStatus | int, optional
            HTTP status code for the response.
        headers : collections.abc.Mapping[str, str] | None, optional
            Response headers to include.
        background : orionis.background.BackgroundTask | None, optional
            Background task to run after response.
        indent : int | None, optional
            Indentation level for pretty-printing JSON.
        ensure_ascii : bool, optional
            Whether to escape non-ASCII characters.
        separators : tuple[str, str] | None, optional
            Item and key separators for JSON output.
        default : typing.Any | None, optional
            Custom encoder for unsupported types.

        Returns
        -------
        None
            This constructor does not return a value.
        """
        # Store options before super().__init__ so render() can access them
        self._json_indent = indent
        """Indentation level for pretty-printing JSON."""
        self._json_ensure_ascii = ensure_ascii
        """Whether to escape non-ASCII characters."""
        self._json_separators = separators
        """Item and key separators for JSON output."""
        # Select the custom encoder or the default type handler.
        self._json_default = (
            default if default is not None else JSONResponse._defaultEncoder
        )
        """Select the custom encoder or the default type handler."""

        # Initialize the parent Response with JSON media type
        super().__init__(
            content=content,
            status_code=status_code,
            headers=headers,
            media_type="application/json",
            background=background,
        )

        # Ensure the Content-Type header is set for JSON responses
        if type(self) is JSONResponse and not self._headers:
            self._headers["content-type"] = self._CONTENT_TYPE
        elif not self.hasHeader("content-type"):
            self.setHeader("content-type", self._CONTENT_TYPE)

    def render(self: Self, content: Any) -> bytes:
        """
        Serialize content to JSON bytes.

        Parameters
        ----------
        content : typing.Any
            The content to serialize as JSON.

        Returns
        -------
        bytes
            The serialized JSON content as UTF-8 encoded bytes.

        Raises
        ------
        TypeError
            If the content cannot be serialized to JSON.
        """
        # Read the JSON formatting options.
        indent = self._json_indent
        ensure_ascii = self._json_ensure_ascii
        separators = self._json_separators
        default_fn = self._json_default

        # Serialize compact UTF-8 JSON with msgspec.
        if indent is None and not ensure_ascii and separators is None:
            return _msgspec_json.encode(content, enc_hook=default_fn)

        # Use compact separators when neither indent nor custom separators are set
        if separators is None and indent is None:
            separators = (",", ":")

        json_string = json.dumps(
            content,
            indent=indent,
            ensure_ascii=ensure_ascii,
            separators=separators,
            default=default_fn,
        )

        return json_string.encode("utf-8")

    @staticmethod
    def _defaultEncoder(obj: Any) -> Any:
        """
        Encode unsupported types for JSON serialization.

        Parameters
        ----------
        obj : typing.Any
            The object to encode.

        Returns
        -------
        typing.Any
            The encoded object suitable for JSON serialization.

        Raises
        ------
        TypeError
            If the object cannot be encoded for JSON serialization.
        """
        # Handle datetime, date, and time objects
        if isinstance(obj, (datetime, date, time)):
            return obj.isoformat()
        # Handle Decimal objects
        if isinstance(obj, Decimal):
            return str(obj)
        # Handle UUID objects
        if isinstance(obj, UUID):
            return str(obj)
        # Handle Enum objects
        if isinstance(obj, Enum):
            return obj.value
        # Handle set and frozenset objects
        if isinstance(obj, (set, frozenset)):
            return list(obj)
        # Raise error if object is not serializable
        error_msg = f"Object of type {type(obj).__name__} is not JSON serializable"
        raise TypeError(error_msg)


class RedirectResponse(Response):
    """Return an HTTP redirect to the configured location."""

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    # Content type advertised by this response.
    _CONTENT_TYPE: ClassVar[str] = "text/plain; charset=utf-8"
    """Content type advertised by this response."""

    def __init__(
        self: Self,
        url: str,
        status_code: HTTPStatus | int = 302,
        headers: Mapping[str, str] | None = None,
        background: BackgroundTask | None = None,
    ) -> None:
        """
        Initialize a redirect response.

        Parameters
        ----------
        url : str
            Target URL for redirection.
        status_code : orionis.http.enums.HTTPStatus | int, optional
            Redirect status code (301, 302, 303, 307, 308).
        headers : collections.abc.Mapping[str, str] | None, optional
            Optional additional headers.
        background : orionis.background.BackgroundTask | None, optional
            Optional background task.

        Returns
        -------
        None
            This method does not return a value.
        """
        if not isinstance(url, str):
            error_msg = "url must be a string"
            raise TypeError(error_msg)

        if not 300 <= status_code <= 399:
            error_msg = "Redirect status_code must be 3xx"
            raise ValueError(error_msg)

        content = f"Redirecting to {url}"

        super().__init__(
            content=content,
            status_code=status_code,
            headers=headers,
            media_type="text/plain",
            background=background,
        )

        if type(self) is RedirectResponse and not self._headers:
            self._headers["location"] = url
            self._headers["content-type"] = self._CONTENT_TYPE
        else:
            self.setHeader("location", url)
            if not self.hasHeader("content-type"):
                self.setHeader("content-type", self._CONTENT_TYPE)

    def withStatusCode(self: Self, status_code: HTTPStatus | int) -> Self:
        """
        Set a redirect status code and return the response.

        Parameters
        ----------
        status_code : orionis.http.enums.HTTPStatus | int
            Redirect status code between ``300`` and ``399``.

        Returns
        -------
        typing.Self
            The same response, enabling fluent chaining.

        Raises
        ------
        TypeError
            If *status_code* is not an integer.
        ValueError
            If *status_code* is outside the redirect status range.
        """
        if not isinstance(status_code, int):
            error_msg = _STATUS_CODE_TYPE_ERROR
            raise TypeError(error_msg)

        if not 300 <= status_code <= 399:
            error_msg = "Redirect status_code must be 3xx"
            raise ValueError(error_msg)

        return super().withStatusCode(status_code)


class StreamingResponse(Response):
    """Stream response chunks without buffering the complete body."""

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    def __init__(  # NOSONAR
        self: Self,
        content: AsyncIterable[bytes] | Iterable[bytes],
        status_code: HTTPStatus | int = 200,
        headers: Mapping[str, str] | None = None,
        media_type: str | None = None,
        background: BackgroundTask | None = None,
    ) -> None:
        """
        Initialize a streaming response.

        Parameters
        ----------
        content : collections.abc.AsyncIterable[bytes] | collections.abc.Iterable[bytes]
            Streaming content source.
        status_code : orionis.http.enums.HTTPStatus | int, optional
            HTTP status code for the response.
        headers : collections.abc.Mapping[str, str] | None, optional
            Optional response headers.
        media_type : str | None, optional
            Optional media type for the response.
        background : orionis.background.BackgroundTask | None, optional
            Optional background task to run after response.

        Returns
        -------
        None
            This constructor does not return a value.
        """
        if isinstance(content, AsyncIterable):
            stream = content
        elif isinstance(content, Iterable):
            stream = self._wrapSyncIterable(content)
        else:
            error_msg = (
                "StreamingResponse content must be "
                "AsyncIterable[bytes] or Iterable[bytes]"
            )
            raise TypeError(error_msg)

        super().__init__(
            content=stream,
            status_code=status_code,
            headers=headers,
            media_type=media_type,
            background=background,
        )

        self._body = None
        """HTTP response body or encoded payload returned to the client."""

        if media_type:
            response_type = type(self)
            # Subclasses retain their header hooks and evaluation order.
            if (
                response_type is StreamingResponse
                or response_type is EventStreamResponse
                or response_type is FileResponse
            ):
                if "content-type" not in self._headers:
                    self._headers["content-type"] = (
                        f"{media_type}; charset={self.charset}"
                        if media_type.startswith("text/")
                        else media_type
                    )
            elif not self.hasHeader("content-type"):
                self.setHeader(
                    "content-type",
                    f"{media_type}; charset={self.charset}"
                    if media_type.startswith("text/")
                    else media_type,
                )

    def _wrapSyncIterable(
        self: Self,
        iterable: Iterable[bytes],
    ) -> AsyncIterable[bytes]:
        """
        Adapt a synchronous iterable of bytes to an asynchronous iterable.

        Parameters
        ----------
        iterable : collections.abc.Iterable[bytes]
            The synchronous iterable yielding byte chunks.

        Returns
        -------
        collections.abc.AsyncIterable[bytes]
            An asynchronous iterable yielding byte chunks.

        Raises
        ------
        TypeError
            If any chunk in the iterable is not bytes-like.
        """
        return _SyncStreamIterator(iterable)


class EventStreamResponse(StreamingResponse):
    """Stream typed server-sent events through the existing response transport."""

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    def __init__(
        self: Self,
        content: AsyncIterable[ServerSentEvent | str] | Iterable[ServerSentEvent | str],
        status_code: HTTPStatus | int = 200,
        headers: Mapping[str, str] | None = None,
        background: BackgroundTask | None = None,
    ) -> None:
        """
        Initialize a lazy UTF-8 event stream with SSE response headers.

        Parameters
        ----------
        content : ``AsyncIterable`` or ``Iterable``
            Events or strings, each encoded only when the transport requests it.
        status_code : orionis.http.enums.HTTPStatus | int, optional
            HTTP status code for the response.
        headers : collections.abc.Mapping[str, str] | None, optional
            Response headers; Content-Length is discarded for event streams.
        background : orionis.background.BackgroundTask | None, optional
            Task to run after successful delivery and producer cleanup.

        Returns
        -------
        None
            Validate response metadata while deferring producer iteration and I/O.

        Raises
        ------
        TypeError
            If the content does not implement synchronous or asynchronous iteration.
        """
        super().__init__(
            content=_EventStreamIterator(content),
            status_code=status_code,
            headers=headers,
            media_type="text/event-stream",
            background=background,
        )
        if type(self) is EventStreamResponse:
            self._headers.setdefault("cache-control", "no-cache")
            self._headers.setdefault("x-accel-buffering", "no")
            self._headers.pop("content-length", None)
        else:
            if not self.hasHeader("cache-control"):
                self.setHeader("cache-control", "no-cache")
            if not self.hasHeader("x-accel-buffering"):
                self.setHeader("x-accel-buffering", "no")
            self.removeHeader("content-length")

    def getStream(self: Self) -> _EventStreamIterator:
        """
        Return the owned byte iterator without starting its event source.

        Returns
        -------
        orionis.http.sse._EventStreamIterator
            Lazy encoder whose ``aclose()`` method finalizes the event source.
        """
        return cast("_EventStreamIterator", self._stream)

    def getRawHeaders(self: Self) -> list[tuple[bytes, bytes]]:
        """
        Serialize headers without a fixed event-stream content length.

        Returns
        -------
        list of tuple of bytes
            ASGI response headers, excluding any later Content-Length mutation.
        """
        headers = super().getRawHeaders()
        if "content-length" in self._headers:
            return [pair for pair in headers if pair[0] != b"content-length"]
        return headers

    def getStringHeaders(self: Self) -> list[tuple[str, str]]:
        """
        Serialize headers without a fixed event-stream content length.

        Returns
        -------
        list of tuple of str
            RSGI response headers, excluding any later Content-Length mutation.
        """
        headers = super().getStringHeaders()
        if "content-length" in self._headers:
            return [pair for pair in headers if pair[0] != "content-length"]
        return headers


class FileResponse(StreamingResponse):
    """Serve a filesystem resource through an HTTP response."""

    __slots__ = ("_chunk_size", "_file_size", "_path")
    """Declare the instance attribute slots reserved by this class."""

    def __init__(
        self: Self,
        path: str | Path,
        status_code: int = 200,
        headers: Mapping[str, str] | None = None,
        media_type: str | None = None,
        filename: str | None = None,
        chunk_size: int = 64 * 1024,
        background: BackgroundTask | None = None,
    ) -> None:
        """
        Initialize a file streaming response.

        Parameters
        ----------
        path : str | pathlib.Path
            Path to the file to serve.
        status_code : int, default=200
            HTTP status code for the response.
        headers : collections.abc.Mapping[str, str] | None, optional
            Optional response headers.
        media_type : str | None, optional
            Optional media type for the response.
        filename : str | None, optional
            Optional filename for Content-Disposition header.
        chunk_size : int, default=65536
            Size of file chunks to read and send.
        background : orionis.background.BackgroundTask | None, optional
            Optional background task to run after response.

        Returns
        -------
        None
            This constructor does not return a value.
        """
        self._path = Path(path)
        """Path to the file to serve."""

        file_stat = self._path.stat()
        if not S_ISREG(file_stat.st_mode):
            error_msg = f"Path is not a file: {self._path}"
            raise ValueError(error_msg)

        if not isinstance(chunk_size, int):
            error_msg = "chunk_size must be an integer"
            raise TypeError(error_msg)
        if chunk_size <= 0:
            error_msg = "chunk_size must be greater than zero"
            raise ValueError(error_msg)
        self._chunk_size = chunk_size
        """Size of file chunks to read and send."""

        if media_type is None:
            guessed, _ = mimetypes.guess_file_type(self._path)
            media_type = guessed or "application/octet-stream"

        stream = self._fileIterator()

        super().__init__(
            content=stream,
            status_code=status_code,
            headers=headers,
            media_type=media_type,
            background=background,
        )

        # Advertise the file size recorded during validation.
        self._file_size = file_stat.st_size
        """Advertise the file size recorded during validation."""
        if type(self) is FileResponse:
            self._headers["content-length"] = str(self._file_size)
            if filename:
                self._headers["content-disposition"] = (
                    f'attachment; filename="{filename}"'
                )
        else:
            self.setHeader("content-length", str(self._file_size))
            if filename:
                disposition = f'attachment; filename="{filename}"'
                self.setHeader("content-disposition", disposition)

    def getPath(self: Self) -> Path:
        """
        Return the file path.

        Returns
        -------
        pathlib.Path
            The path to the file being served.
        """
        return self._path

    def getFileSize(self: Self) -> int:
        """
        Return the file size in bytes.

        Returns
        -------
        int
            The size of the file in bytes.
        """
        return self._file_size

    async def _fileIterator(self: Self) -> AsyncIterable[bytes]:
        """
        Yield file content in chunks asynchronously.

        Returns
        -------
        collections.abc.AsyncIterable[bytes]
            An asynchronous iterable yielding file chunks as bytes.
        """
        # Read file chunks through the event loop executor.
        loop = asyncio.get_running_loop()
        executor = loop.run_in_executor
        chunk_size = self._chunk_size
        file = await open_file(self._path)
        try:
            read = file.read
            while True:
                chunk = await complete_file_read(executor(None, read, chunk_size))
                if not chunk:
                    break
                yield chunk
        finally:
            await executor(None, file.close)
