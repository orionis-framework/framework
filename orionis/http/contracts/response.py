# ruff: noqa: ANN401, PLR0913
# Keep established public and external protocol names and signatures.
"""Define the contract for response implementations."""

from __future__ import annotations
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, Literal, Self

if TYPE_CHECKING:
    from collections.abc import AsyncIterable, Mapping
    from datetime import datetime
    from orionis.background.task import BackgroundTask
    from orionis.http.enums.status import HTTPStatus


class IResponse(ABC):
    """Define the contract for response implementations."""

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    @abstractmethod
    def withStatusCode(self, status_code: HTTPStatus | int) -> Self:
        """
        Set the HTTP status code and return the response.

        Parameters
        ----------
        status_code : orionis.http.enums.HTTPStatus | int
            HTTP status code between ``100`` and ``599``.

        Returns
        -------
        Self
            The same response, enabling fluent chaining.

        Raises
        ------
        TypeError
            If *status_code* is not an integer.
        ValueError
            If *status_code* is outside the accepted HTTP range.
        """

    @abstractmethod
    def withHeaders(self, headers: Mapping[str, str]) -> Self:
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
        Self
            The same response, enabling fluent chaining.

        Raises
        ------
        TypeError
            If *headers* is not a mapping.
        """

    @abstractmethod
    def withBackground(self, background: BackgroundTask | None) -> Self:
        """
        Set the background task and return the response.

        Parameters
        ----------
        background : orionis.background.BackgroundTask | None
            Task to run after the response is sent, or ``None`` to clear it.

        Returns
        -------
        Self
            The same response, enabling fluent chaining.

        Raises
        ------
        TypeError
            If *background* is neither a background task nor ``None``.
        """

    @abstractmethod
    def render(self, content: Any) -> bytes:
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

    @abstractmethod
    def addHeader(self, key: str, value: str) -> None:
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

    @abstractmethod
    def setHeader(self, key: str, value: str) -> None:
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

    @abstractmethod
    def getHeader(self, key: str) -> list[str] | None:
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

    @abstractmethod
    def hasHeader(self, key: str) -> bool:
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

    @abstractmethod
    def removeHeader(self, key: str) -> None:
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

    @abstractmethod
    def getRawHeaders(self) -> list[tuple[bytes, bytes]]:
        """
        Return the headers as a list of (key, value) byte tuples.

        Returns
        -------
        list of tuple of (bytes, bytes)
            The headers as (key, value) pairs encoded in latin-1.
        """

    @abstractmethod
    def setCookie(
        self,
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

    @abstractmethod
    def deleteCookie(
        self,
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

    @abstractmethod
    def withCookie(
        self,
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

    @abstractmethod
    def withCookies(
        self,
        cookies: Mapping[str, str | Mapping[str, Any]],
    ) -> Self:
        """
        Attach several cookies at once and return the response.

        Parameters
        ----------
        cookies : Mapping[str, str | Mapping[str, Any]]
            Mapping of cookie names to either a plain value or a mapping of
            keyword arguments accepted by
            :meth:`orionis.http.contracts.response.IResponse.setCookie`.

        Returns
        -------
        typing.Self
            The same response instance, allowing fluent chaining.
        """

    @abstractmethod
    def withoutCookie(
        self,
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

    @abstractmethod
    def withFlash(self, key: str, value: Any = None) -> Self:
        """
        Flash a status message into the session and return the response.

        Parameters
        ----------
        key : str
            Flash data key.
        value : typing.Any, optional
            Value to flash.

        Returns
        -------
        typing.Self
            The same response instance, allowing fluent chaining.
        """

    @abstractmethod
    def withInput(self, values: Mapping[str, Any]) -> Self:
        """
        Flash the submitted payload so the next request can repopulate it.

        Parameters
        ----------
        values : collections.abc.Mapping[str, typing.Any]
            Submitted form payload to remember.  Credential-like fields
            are stripped before storing.

        Returns
        -------
        typing.Self
            The same response instance, allowing fluent chaining.
        """

    @abstractmethod
    def withErrors(self, errors: Mapping[str, Any] | Exception) -> Self:
        """
        Flash validation errors for the next request.

        Parameters
        ----------
        errors : collections.abc.Mapping[str, typing.Any] | Exception
            Mapping of field to message(s), or a validation exception.

        Returns
        -------
        typing.Self
            The same response instance, allowing fluent chaining.
        """

    @abstractmethod
    def getFlashData(self) -> dict[str, Any] | None:
        """
        Return the data queued by ``withFlash()`` for the session flash bag.

        Returns
        -------
        dict[str, typing.Any] | None
            The queued key-value pairs, or None when nothing was queued.
        """

    @abstractmethod
    def getBody(self) -> bytes | None:
        """
        Return the response body as bytes.

        Returns
        -------
        bytes | None
            The response body as bytes, or None if not set.
        """

    @abstractmethod
    def getStream(self) -> AsyncIterable[bytes] | None:
        """
        Return the response stream if present.

        Returns
        -------
        collections.abc.AsyncIterable[bytes] | None
            The response stream, or None if not set.
        """

    @abstractmethod
    def hasStream(self) -> bool:
        """
        Check if the response has a stream.

        Returns
        -------
        bool
            True if a stream is present, False otherwise.
        """

    @abstractmethod
    async def runBackground(self) -> None:
        """
        Run the background task if it exists.

        Returns
        -------
        None
            This method does not return a value.
        """

    @abstractmethod
    def getStatusCode(self) -> int:
        """
        Return the HTTP status code of the response.

        Returns
        -------
        int
            The HTTP status code.
        """

    @abstractmethod
    def getMediaType(self) -> str | None:
        """
        Return the media type of the response.

        Returns
        -------
        str | None
            The media type, or None if not set.
        """
