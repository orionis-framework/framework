# ruff: noqa: PYI021
# Keep public facade methods documented alongside their static signatures.
"""Declare the typed facade for the outbound HTTP manager."""

from collections.abc import Mapping
from contextlib import AbstractAsyncContextManager
from typing import Unpack
from orionis.container.facades.facade import Facade
from orionis.http.client.contracts.manager import IHttpManager
from orionis.http.client.pending import PendingRequest
from orionis.http.client.request import RequestOptions
from orionis.http.client.response import ClientResponse
from orionis.http.client.testing.fake import (
    FakeContext,
    FakeResponse,
    Fixtures,
    HeaderInput,
)

class Http(Facade):
    """Build outbound requests, send them and supply HTTP test fixtures."""

    @classmethod
    def getFacadeAccessor(cls) -> type[IHttpManager]:
        """Return the container key for the outbound HTTP manager.

        Returns
        -------
        type[IHttpManager]
            The ``IHttpManager`` interface registered with the application.
        """

    @classmethod
    async def resolve(cls, *args: object, **kwargs: object) -> IHttpManager:
        """Resolve the outbound HTTP manager from the application container.

        Parameters
        ----------
        *args : object
            Positional arguments passed to the container when resolving the service.
        **kwargs : object
            Named arguments passed to the container when resolving the service.

        Returns
        -------
        IHttpManager
            The outbound HTTP manager bound to the active application.
        """

    @classmethod
    def client(cls, name: str) -> PendingRequest:
        """Select a named integration and start an independent request chain.

        Parameters
        ----------
        name : str
            Name of a configured integration.

        Returns
        -------
        PendingRequest
            Independent chain carrying the resulting settings.
        """

    @classmethod
    def baseUrl(cls, origin: str) -> PendingRequest:
        """Bind relative paths and credentials to an authorized origin.

        Parameters
        ----------
        origin : str
            Base URL on an authorized origin, optionally including a path prefix.

        Returns
        -------
        PendingRequest
            Independent chain carrying the resulting settings.
        """

    @classmethod
    def acceptJson(cls) -> PendingRequest:
        """Request a JSON representation from the integration.

        Returns
        -------
        PendingRequest
            Independent chain carrying the resulting settings.
        """

    @classmethod
    def asForm(cls) -> PendingRequest:
        """Select URL-encoded form content for the next operation.

        Returns
        -------
        PendingRequest
            Independent chain carrying the resulting settings.
        """

    @classmethod
    def withHeaders(cls, mapping: Mapping[str, str]) -> PendingRequest:
        """Copy and apply the supplied headers to a new chain.

        Parameters
        ----------
        mapping : Mapping[str, str]
            Header names and values to merge into the chain.

        Returns
        -------
        PendingRequest
            Independent chain carrying the resulting settings.
        """

    @classmethod
    def withToken(cls, token: str) -> PendingRequest:
        """Attach a bearer token to a request with a bound origin.

        Parameters
        ----------
        token : str
            Bearer token scoped to the bound origin.

        Returns
        -------
        PendingRequest
            Independent chain carrying the resulting settings.
        """

    @classmethod
    def withBasicAuth(cls, user: str, password: str) -> PendingRequest:
        """Attach Basic credentials to a request with a bound origin.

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

    @classmethod
    def timeout(cls, seconds: float) -> PendingRequest:
        """Set the I/O timeouts within the configured phase limits.

        Parameters
        ----------
        seconds : float
            Positive timeout in seconds.

        Returns
        -------
        PendingRequest
            Independent chain carrying the resulting settings.
        """

    @classmethod
    def connectTimeout(cls, seconds: float) -> PendingRequest:
        """Set the connection timeout within the configured limit.

        Parameters
        ----------
        seconds : float
            Positive timeout in seconds.

        Returns
        -------
        PendingRequest
            Independent chain carrying the resulting settings.
        """

    @classmethod
    def maxResponseBytes(cls, limit: int) -> PendingRequest:
        """Lower the maximum size of a buffered response.

        Parameters
        ----------
        limit : int
            Positive maximum byte count for one response.

        Returns
        -------
        PendingRequest
            A chain using the smaller of this limit and its current ceiling.
        """

    @classmethod
    def deadline(cls, seconds: float) -> PendingRequest:
        """Set the total time budget for the operation.

        Parameters
        ----------
        seconds : float
            Positive timeout in seconds.

        Returns
        -------
        PendingRequest
            Independent chain carrying the resulting settings.
        """

    @classmethod
    async def send(
        cls,
        method: str,
        url: str,
        **options: Unpack[RequestOptions],
    ) -> ClientResponse:
        """Perform one outbound HTTP attempt using the supplied method.

        Parameters
        ----------
        method : str
            HTTP method for this attempt.
        url : str
            Absolute URL or path relative to the bound base URL.
        **options : RequestOptions
            Query parameters, headers and body settings for this request.

        Returns
        -------
        ClientResponse
            Detached status, headers and bounded response body.
        """

    @classmethod
    async def get(cls, url: str, **options: Unpack[RequestOptions]) -> ClientResponse:
        """Retrieve the representation at the supplied URL.

        Parameters
        ----------
        url : str
            Absolute URL or path relative to the bound base URL.
        **options : RequestOptions
            Query parameters, headers and body settings for this request.

        Returns
        -------
        ClientResponse
            Detached status, headers and bounded response body.
        """

    @classmethod
    async def query(cls, url: str, **options: Unpack[RequestOptions]) -> ClientResponse:
        """Send a safe, idempotent query using an explicitly typed request body.

        Parameters
        ----------
        url : str
            Absolute URL or path relative to the bound base URL.
        **options : RequestOptions
            Query parameters, headers and body settings for this request.

        Returns
        -------
        ClientResponse
            Detached status, headers and bounded response body.
        """

    @classmethod
    async def head(cls, url: str, **options: Unpack[RequestOptions]) -> ClientResponse:
        """Retrieve the status and headers of the resource.

        Parameters
        ----------
        url : str
            Absolute URL or path relative to the bound base URL.
        **options : RequestOptions
            Query parameters, headers and body settings for this request.

        Returns
        -------
        ClientResponse
            Response status and headers for the requested resource.
        """

    @classmethod
    async def options(
        cls,
        url: str,
        **options: Unpack[RequestOptions],
    ) -> ClientResponse:
        """Request the communication options of the resource.

        Parameters
        ----------
        url : str
            Absolute URL or path relative to the bound base URL.
        **options : RequestOptions
            Query parameters, headers and body settings for this request.

        Returns
        -------
        ClientResponse
            Detached status, headers and bounded response body.
        """

    @classmethod
    async def post(cls, url: str, **options: Unpack[RequestOptions]) -> ClientResponse:
        """Submit a representation to the resource.

        Parameters
        ----------
        url : str
            Absolute URL or path relative to the bound base URL.
        **options : RequestOptions
            Query parameters, headers and body settings for this request.

        Returns
        -------
        ClientResponse
            Detached status, headers and bounded response body.
        """

    @classmethod
    async def put(cls, url: str, **options: Unpack[RequestOptions]) -> ClientResponse:
        """Send a replacement representation to the resource.

        Parameters
        ----------
        url : str
            Absolute URL or path relative to the bound base URL.
        **options : RequestOptions
            Query parameters, headers and body settings for this request.

        Returns
        -------
        ClientResponse
            Detached status, headers and bounded response body.
        """

    @classmethod
    async def patch(cls, url: str, **options: Unpack[RequestOptions]) -> ClientResponse:
        """Send a partial update to the resource.

        Parameters
        ----------
        url : str
            Absolute URL or path relative to the bound base URL.
        **options : RequestOptions
            Query parameters, headers and body settings for this request.

        Returns
        -------
        ClientResponse
            Detached status, headers and bounded response body.
        """

    @classmethod
    async def delete(
        cls,
        url: str,
        **options: Unpack[RequestOptions],
    ) -> ClientResponse:
        """Request removal of the target resource.

        Parameters
        ----------
        url : str
            Absolute URL or path relative to the bound base URL.
        **options : RequestOptions
            Query parameters, headers and body settings for this request.

        Returns
        -------
        ClientResponse
            Detached status, headers and bounded response body.
        """

    @classmethod
    def fake(cls, fixtures: Fixtures) -> AbstractAsyncContextManager[FakeContext]:
        """Intercept outbound requests within an isolated asynchronous context.

        Parameters
        ----------
        fixtures : Fixtures
            Outcomes keyed by method and absolute URL.

        Returns
        -------
        AbstractAsyncContextManager[FakeContext]
            An async context manager that intercepts requests within its scope.
        """

    @classmethod
    def response(
        cls,
        body: object = b"",
        *,
        status: int = 200,
        headers: HeaderInput = (),
    ) -> FakeResponse:
        """Build an in-memory response for an outbound fake.

        Parameters
        ----------
        body : object, optional
            Raw bytes, text or JSON-compatible fixture payload.
        status : int, optional
            HTTP response status code.
        headers : HeaderInput, optional
            Header fields in request or wire order.

        Returns
        -------
        FakeResponse
            Immutable fixture consumed by the test transport.
        """
