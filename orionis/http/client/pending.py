"""
Build isolated chains of outbound HTTP requests.

Each configuration method returns a chain with its own settings.
"""

from __future__ import annotations

from base64 import b64encode
from dataclasses import replace
from typing import TYPE_CHECKING, Unpack

from orionis.http.client.exceptions import HttpRequestException, HttpSizeLimitException
from orionis.http.client.request import (
    MAX_HEADER_BYTES,
    merge_headers,
    seconds as validate_seconds,
    user_headers,
)
from orionis.http.client.urls import base_url

if TYPE_CHECKING:
    from collections.abc import Mapping
    from orionis.http.client.manager import HttpManager
    from orionis.http.client.request import RequestOptions, Settings
    from orionis.http.client.response import ClientResponse


class PendingRequest:
    """
    Build isolated chains and delegate every terminal to the same executor.

    A chain can be reused concurrently with independent credentials on each branch.

    Attributes
    ----------
    _manager : orionis.http.client.manager.HttpManager
        Application manager that authorizes and executes requests.
    _settings : orionis.http.client.request.Settings
        Immutable settings inherited by requests from this chain.
    """

    __slots__ = ("_manager", "_settings")
    """
    Reserve storage for the application manager and immutable chain settings.
    """

    def __init__(self, manager: HttpManager, settings: Settings) -> None:
        """
        Bind the operation to its immutable policy and application manager.

        Parameters
        ----------
        manager : HttpManager
            Application-scoped outbound HTTP service.
        settings : Settings
            Immutable policy of the selected request chain.

        Returns
        -------
        None
            Store the manager and the immutable policy for this chain.
        """
        self._manager = manager
        self._settings = settings

    def baseUrl(self, origin: str) -> PendingRequest:
        """
        Bind a base URL for subsequent request paths.

        Parameters
        ----------
        origin : str
            Base URL on an authorized origin, optionally including a path prefix.

        Returns
        -------
        PendingRequest
            Independent chain carrying the resulting settings.

        Raises
        ------
        HttpDestinationException
            If the base is invalid, unauthorized or already bound elsewhere.
        """
        base = base_url(origin)
        self._manager.requireOrigin(base, self._settings.base)
        return PendingRequest(self._manager, replace(self._settings, base=base))

    def withHeaders(self, mapping: Mapping[str, str]) -> PendingRequest:
        """
        Overlay a copied, case-insensitive set of caller-controlled headers.

        Parameters
        ----------
        mapping : collections.abc.Mapping[str, str]
            Header names and values to merge into the chain.

        Returns
        -------
        PendingRequest
            Independent chain carrying the resulting settings.
        """
        values = user_headers(mapping, bound=self._settings.base is not None)
        return self._headers(values)

    def _headers(self, values: tuple[tuple[str, str], ...]) -> PendingRequest:
        """
        Return a new chain with the merged header fields.

        Parameters
        ----------
        values : tuple of tuple[str, str]
            Header fields to overlay on the existing chain.

        Returns
        -------
        PendingRequest
            Independent chain carrying the resulting settings.
        """
        updated = merge_headers(self._settings.headers, values)
        return PendingRequest(self._manager, replace(self._settings, headers=updated))

    def acceptJson(self) -> PendingRequest:
        """
        Request a JSON representation.

        Returns
        -------
        PendingRequest
            Independent chain carrying the resulting settings.
        """
        return self.withHeaders({"Accept": "application/json"})

    def asForm(self) -> PendingRequest:
        """
        Require a form-encoded request body.

        Returns
        -------
        PendingRequest
            Independent chain carrying the resulting settings.
        """
        return PendingRequest(self._manager, replace(self._settings, form=True))

    def _authorize(self, value: str) -> PendingRequest:
        """
        Bind an authorization field to the selected origin.

        Parameters
        ----------
        value : str
            Authorization field value for the bound origin.

        Returns
        -------
        PendingRequest
            Independent chain carrying the resulting settings.
        """
        if self._settings.base is None:
            msg = "Bind an origin before supplying credentials."
            raise HttpRequestException(msg)
        return self._headers((("Authorization", value),))

    def withToken(self, token: str) -> PendingRequest:
        """
        Attach one bearer credential to the bound origin.

        Parameters
        ----------
        token : str
            Bearer token scoped to the bound origin.

        Returns
        -------
        PendingRequest
            Independent chain carrying the resulting settings.
        """
        if not isinstance(token, str) or not token:
            msg = "Invalid bearer credential."
            raise HttpRequestException(msg)
        if len(token) > MAX_HEADER_BYTES:
            msg = "request"
            raise HttpSizeLimitException(msg)
        if not token.isascii() or not token.isprintable() or " " in token:
            msg = "Invalid bearer credential."
            raise HttpRequestException(msg)
        return self._authorize("Bearer " + token)

    def withBasicAuth(self, user: str, password: str) -> PendingRequest:
        """
        Attach UTF-8 Basic credentials to the bound origin.

        Parameters
        ----------
        user : str
            Basic authentication user name.
        password : str
            Basic authentication password.

        Returns
        -------
        PendingRequest
            Independent chain carrying the resulting settings.
        """
        if not isinstance(user, str) or not isinstance(password, str):
            msg = "Invalid Basic credentials."
            raise HttpRequestException(msg)
        if len(user) + len(password) > MAX_HEADER_BYTES:
            msg = "request"
            raise HttpSizeLimitException(msg)
        if ":" in user or not (user + password).isprintable():
            msg = "Invalid Basic credentials."
            raise HttpRequestException(msg)
        credentials = f"{user}:{password}".encode()
        return self._authorize("Basic " + b64encode(credentials).decode("ascii"))

    def timeout(self, seconds: float) -> PendingRequest:
        """
        Apply the duration to all I/O phases within each administrative ceiling.

        Parameters
        ----------
        seconds : float
            Positive timeout in seconds.

        Returns
        -------
        PendingRequest
            Independent chain carrying the resulting settings.
        """
        duration = validate_seconds(seconds)
        times = tuple(min(cap, duration) for cap in self._settings.ceilings)
        return PendingRequest(self._manager, replace(self._settings, timeouts=times))

    def connectTimeout(self, seconds: float) -> PendingRequest:
        """
        Set the connect timeout within its configured ceiling.

        Parameters
        ----------
        seconds : float
            Positive timeout in seconds.

        Returns
        -------
        PendingRequest
            Independent chain carrying the resulting settings.
        """
        duration = validate_seconds(seconds)
        if duration > self._settings.ceilings[0]:
            msg = "Connect timeout exceeds its ceiling."
            raise HttpRequestException(msg)
        times = (duration, *self._settings.timeouts[1:])
        return PendingRequest(self._manager, replace(self._settings, timeouts=times))

    def maxResponseBytes(self, limit: int) -> PendingRequest:
        """
        Bound the buffered response without increasing the chain's limit.

        Parameters
        ----------
        limit : int
            Positive maximum byte count for one response.

        Returns
        -------
        PendingRequest
            A chain using the smaller of this limit and its current ceiling.

        Raises
        ------
        HttpRequestException
            If the supplied limit is not a positive integer.
        """
        if type(limit) is not int or limit <= 0:
            msg = "Response byte limit must be a positive integer."
            raise HttpRequestException(msg)
        maximum = min(limit, self._settings.max_response_bytes)
        settings = replace(self._settings, max_response_bytes=maximum)
        return PendingRequest(self._manager, settings)

    def deadline(self, seconds: float) -> PendingRequest:
        """
        Set the total request budget in seconds.

        Parameters
        ----------
        seconds : float
            Positive timeout in seconds.

        Returns
        -------
        PendingRequest
            Independent chain carrying the resulting settings.
        """
        duration = validate_seconds(seconds)
        if duration > self._settings.deadline_ceiling:
            msg = "Deadline exceeds its ceiling."
            raise HttpRequestException(msg)
        return PendingRequest(self._manager, replace(self._settings, deadline=duration))

    async def send(
        self,
        method: str,
        url: str,
        **options: Unpack[RequestOptions],
    ) -> ClientResponse:
        """
        Prepare and send a single HTTP attempt.

        Parameters
        ----------
        method : str
            HTTP method for this attempt.
        url : str
            Absolute URL or path relative to the bound base URL.
        **options : orionis.http.client.request.RequestOptions
            Query, headers and body arguments supplied to the terminal.

        Returns
        -------
        ClientResponse
            Detached status, headers and bounded response body.

        Raises
        ------
        HttpRequestException
            If the destination, body or headers violate the request policy.
        HttpCapacityException
            If the admission queue or the preparation workers are at capacity.
        HttpTransportException
            If an I/O phase fails or the request deadline expires.
        HttpSizeLimitException
            If the request or response exceeds its configured byte limit.
        """
        return await self._manager.execute(self._settings, method, url, options)

    async def get(self, url: str, **options: Unpack[RequestOptions]) -> ClientResponse:
        """
        Send one GET request.

        Parameters
        ----------
        url : str
            Absolute URL or path relative to the bound base URL.
        **options : orionis.http.client.request.RequestOptions
            Query, headers and body arguments supplied to the terminal.

        Returns
        -------
        ClientResponse
            Detached status, headers and bounded response body.
        """
        return await self.send("GET", url, **options)

    async def query(
        self,
        url: str,
        **options: Unpack[RequestOptions],
    ) -> ClientResponse:
        """
        Send one safe, idempotent QUERY with its explicitly typed content.

        Parameters
        ----------
        url : str
            Absolute URL or path relative to the bound base URL.
        **options : orionis.http.client.request.RequestOptions
            Query, headers and body arguments supplied to the terminal.

        Returns
        -------
        ClientResponse
            Detached status, headers and bounded response body.

        Raises
        ------
        HttpRequestException
            If query content is absent or raw bytes lack a concrete media type.
        """
        return await self.send("QUERY", url, **options)

    async def head(self, url: str, **options: Unpack[RequestOptions]) -> ClientResponse:
        """
        Send one HEAD request.

        Parameters
        ----------
        url : str
            Absolute URL or path relative to the bound base URL.
        **options : orionis.http.client.request.RequestOptions
            Query, headers and body arguments supplied to the terminal.

        Returns
        -------
        ClientResponse
            Detached status, headers and bounded response body.
        """
        return await self.send("HEAD", url, **options)

    async def options(
        self,
        url: str,
        **options: Unpack[RequestOptions],
    ) -> ClientResponse:
        """
        Send one OPTIONS request.

        Parameters
        ----------
        url : str
            Absolute URL or path relative to the bound base URL.
        **options : orionis.http.client.request.RequestOptions
            Query, headers and body arguments supplied to the terminal.

        Returns
        -------
        ClientResponse
            Detached status, headers and bounded response body.
        """
        return await self.send("OPTIONS", url, **options)

    async def post(self, url: str, **options: Unpack[RequestOptions]) -> ClientResponse:
        """
        Send one POST request.

        Parameters
        ----------
        url : str
            Absolute URL or path relative to the bound base URL.
        **options : orionis.http.client.request.RequestOptions
            Query, headers and body arguments supplied to the terminal.

        Returns
        -------
        ClientResponse
            Detached status, headers and bounded response body.
        """
        return await self.send("POST", url, **options)

    async def put(self, url: str, **options: Unpack[RequestOptions]) -> ClientResponse:
        """
        Send one PUT request.

        Parameters
        ----------
        url : str
            Absolute URL or path relative to the bound base URL.
        **options : orionis.http.client.request.RequestOptions
            Query, headers and body arguments supplied to the terminal.

        Returns
        -------
        ClientResponse
            Detached status, headers and bounded response body.
        """
        return await self.send("PUT", url, **options)

    async def patch(
        self,
        url: str,
        **options: Unpack[RequestOptions],
    ) -> ClientResponse:
        """
        Send one PATCH request.

        Parameters
        ----------
        url : str
            Absolute URL or path relative to the bound base URL.
        **options : orionis.http.client.request.RequestOptions
            Query, headers and body arguments supplied to the terminal.

        Returns
        -------
        ClientResponse
            Detached status, headers and bounded response body.
        """
        return await self.send("PATCH", url, **options)

    async def delete(
        self,
        url: str,
        **options: Unpack[RequestOptions],
    ) -> ClientResponse:
        """
        Send one DELETE request.

        Parameters
        ----------
        url : str
            Absolute URL or path relative to the bound base URL.
        **options : orionis.http.client.request.RequestOptions
            Query, headers and body arguments supplied to the terminal.

        Returns
        -------
        ClientResponse
            Detached status, headers and bounded response body.
        """
        return await self.send("DELETE", url, **options)
