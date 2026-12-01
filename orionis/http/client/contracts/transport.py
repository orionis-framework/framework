"""
Define the transport boundary for one HTTP attempt.

The response stream belongs to the context returned by the transport.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from contextlib import AbstractAsyncContextManager
    from orionis.http.client.request import PreparedRequest


@dataclass(frozen=True, slots=True, repr=False)
class TransportResponse:
    """
    Expose response metadata and raw bytes only while the attempt is open.

    Consumers finish reading the stream before the attempt context exits.
    """

    status: int
    """
    Expose the HTTP status code returned by the remote endpoint.
    """
    headers: tuple[tuple[str, str], ...]
    """
    Preserve response header order and repeated names.
    """
    chunks: AsyncIterator[bytes]
    """
    Yield raw body chunks while the transport attempt remains open.
    """


class IHttpTransport(ABC):
    """
    Own the resources used to perform individual outbound requests.

    The attempt context owns the lifetime of the response stream.
    """

    __slots__ = ()
    """
    Leave storage for transport state to concrete implementations.
    """

    @abstractmethod
    def open(
        self,
        request: PreparedRequest,
    ) -> AbstractAsyncContextManager[TransportResponse]:
        """
        Open a single attempt and release its response on context exit.

        Parameters
        ----------
        request : PreparedRequest
            Prepared request for this attempt.

        Returns
        -------
        contextlib.AbstractAsyncContextManager[TransportResponse]
            Context owning the response stream and its release.
        """

    @abstractmethod
    async def aclose(self) -> None:
        """
        Release this transport's resources on the owning event loop.

        Returns
        -------
        None
            Finish once the transport has released its resources.
        """
