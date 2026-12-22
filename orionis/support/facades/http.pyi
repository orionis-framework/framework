# ruff: noqa: PYI021
# Keep public facade methods documented alongside their static signatures.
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

    @classmethod
    def getFacadeAccessor(cls) -> type[IHttpManager]:
        """Return the contract registered for the outbound HTTP manager."""

    @classmethod
    async def resolve(cls, *args: object, **kwargs: object) -> IHttpManager:
        """Resolve the outbound HTTP manager from the application container."""

    @classmethod
    def client(cls, name: str) -> PendingRequest:
        """Select a named integration and start an independent request chain."""

    @classmethod
    def baseUrl(cls, origin: str) -> PendingRequest:
        """Bind relative paths and credentials to an authorized origin."""

    @classmethod
    def acceptJson(cls) -> PendingRequest:
        """Request a JSON representation from the integration."""

    @classmethod
    def asForm(cls) -> PendingRequest:
        """Select URL-encoded form content for the next operation."""

    @classmethod
    def withHeaders(cls, mapping: Mapping[str, str]) -> PendingRequest:
        """Copy and apply the supplied headers to a new chain."""

    @classmethod
    def withToken(cls, token: str) -> PendingRequest:
        """Attach a bearer token to a request with a bound origin."""

    @classmethod
    def withBasicAuth(cls, user: str, password: str) -> PendingRequest:
        """Attach Basic credentials to a request with a bound origin."""

    @classmethod
    def timeout(cls, seconds: float) -> PendingRequest:
        """Set the I/O timeouts within the configured phase limits."""

    @classmethod
    def connectTimeout(cls, seconds: float) -> PendingRequest:
        """Set the connection timeout within the configured limit."""

    @classmethod
    def maxResponseBytes(cls, limit: int) -> PendingRequest:
        """Lower the maximum size of a buffered response."""

    @classmethod
    def deadline(cls, seconds: float) -> PendingRequest:
        """Set the total time budget for the operation."""

    @classmethod
    async def send(
        cls,
        method: str,
        url: str,
        **options: Unpack[RequestOptions],
    ) -> ClientResponse:
        """Perform one outbound HTTP attempt using the supplied method."""

    @classmethod
    async def get(cls, url: str, **options: Unpack[RequestOptions]) -> ClientResponse:
        """Retrieve the representation at the supplied URL."""

    @classmethod
    async def query(cls, url: str, **options: Unpack[RequestOptions]) -> ClientResponse:
        """Send a safe, idempotent query using an explicitly typed request body."""

    @classmethod
    async def head(cls, url: str, **options: Unpack[RequestOptions]) -> ClientResponse:
        """Retrieve the status and headers of the resource."""

    @classmethod
    async def options(
        cls,
        url: str,
        **options: Unpack[RequestOptions],
    ) -> ClientResponse:
        """Request the communication options of the resource."""

    @classmethod
    async def post(cls, url: str, **options: Unpack[RequestOptions]) -> ClientResponse:
        """Submit a representation to the resource."""

    @classmethod
    async def put(cls, url: str, **options: Unpack[RequestOptions]) -> ClientResponse:
        """Send a replacement representation to the resource."""

    @classmethod
    async def patch(cls, url: str, **options: Unpack[RequestOptions]) -> ClientResponse:
        """Send a partial update to the resource."""

    @classmethod
    async def delete(
        cls,
        url: str,
        **options: Unpack[RequestOptions],
    ) -> ClientResponse:
        """Request removal of the target resource."""

    @classmethod
    def fake(cls, fixtures: Fixtures) -> AbstractAsyncContextManager[FakeContext]:
        """Intercept outbound requests within an isolated asynchronous context."""

    @classmethod
    def response(
        cls,
        body: object = b"",
        *,
        status: int = 200,
        headers: HeaderInput = (),
    ) -> FakeResponse:
        """Build an in-memory response for an outbound fake."""
