"""
Define the public contract for outbound HTTP.

The container resolves this contract to the application-scoped manager.
"""

from __future__ import annotations
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING
from orionis.http.client.pending import PendingRequest

if TYPE_CHECKING:
    from contextlib import AbstractAsyncContextManager
    from orionis.http.client.testing.fake import (
        FakeContext,
        FakeResponse,
        Fixtures,
        HeaderInput,
    )


class IHttpManager(PendingRequest, ABC):
    """
    Expose request builders, HTTP terminals and context-local fixtures.

    Consumers can inject this contract into a controller or command.
    """

    __slots__ = ()
    """
    Keep the request builder's inherited slot layout.
    """

    async def preload(self) -> None:
        """Prepare optional transport imports before a time-sensitive request.

        Returns
        -------
        None
            Leave managers without lazy imports unchanged.
        """

    @abstractmethod
    def client(self, name: str) -> PendingRequest:
        """
        Select a registered integration and return its independent request chain.

        Parameters
        ----------
        name : str
            Name of a configured integration.

        Returns
        -------
        PendingRequest
            Independent chain carrying the resulting settings.
        """

    @abstractmethod
    def fake(self, fixtures: Fixtures) -> AbstractAsyncContextManager[FakeContext]:
        """
        Intercept sends in this context until its asynchronous exit.

        Parameters
        ----------
        fixtures : Fixtures
            Outcomes keyed by method and absolute URL.

        Returns
        -------
        contextlib.AbstractAsyncContextManager[FakeContext]
            Context selecting the fixture transport until exit.
        """

    @abstractmethod
    def response(
        self,
        body: object = b"",
        *,
        status: int = 200,
        headers: HeaderInput = (),
    ) -> FakeResponse:
        """
        Create a raw or JSON response fixture for a simulated attempt.

        Parameters
        ----------
        body : object
            Raw bytes, text or JSON-compatible fixture payload.
        status : int
            HTTP response status code.
        headers : HeaderInput
            Header fields in request or wire order.

        Returns
        -------
        FakeResponse
            Immutable fixture consumed by the test transport.
        """
