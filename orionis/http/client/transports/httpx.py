"""
Send HTTP/1.1 requests through a shared connection pool.

Each request explicitly supplies its credentials and timeout settings.
"""

from __future__ import annotations

import asyncio
import ssl
from contextlib import asynccontextmanager, suppress
from importlib import import_module
from typing import TYPE_CHECKING
from orionis.http.client.contracts.transport import IHttpTransport, TransportResponse
from orionis.http.client.exceptions import (
    HttpDestinationException,
    HttpTimeoutException,
    HttpTransportException,
)
from orionis.http.client.runtime import complete_cleanup

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator
    from types import ModuleType
    import httpx
    from orionis.foundation.config.http_client import HttpClientConfig
    from orionis.http.client.request import PreparedRequest


def load_stack() -> ModuleType:
    """Import the HTTP stack without opening a pool or reading certificates.

    Returns
    -------
    types.ModuleType
        HTTPX module with its HTTP/1.1 transport dependency available.
    """
    http = import_module("httpx")
    import_module("httpcore")
    return http


def _dependencies() -> tuple[ModuleType, ssl.SSLContext]:
    """
    Load the HTTP stack and verified trust store outside the event loop.

    Returns
    -------
    tuple[ModuleType, ssl.SSLContext]
        HTTPX module and verified SSL context.
    """
    http = load_stack()
    return http, http.create_ssl_context(verify=True, trust_env=False)


def _failure(
    http: ModuleType,
    error: Exception,
) -> HttpTimeoutException | HttpTransportException:
    """
    Translate HTTPX failures without retaining private request data.

    Parameters
    ----------
    http : ModuleType
        HTTPX module loaded by the transport factory.
    error : Exception
        Exception to classify for the caller.

    Returns
    -------
    HttpTimeoutException | HttpTransportException
        Sanitized error for the failed I/O phase.
    """
    timeout_phases = (
        (http.ConnectTimeout, "connect"),
        (http.ReadTimeout, "read"),
        (http.WriteTimeout, "write"),
        (http.PoolTimeout, "pool"),
    )
    for error_type, phase in timeout_phases:
        if isinstance(error, error_type):
            return HttpTimeoutException(phase)
    if isinstance(error, http.ConnectError):
        cause: BaseException | None = error
        while cause is not None:
            if isinstance(cause, ssl.SSLCertVerificationError):
                failure = HttpTransportException("connect")
                failure.__cause__ = ssl.SSLCertVerificationError(
                    "Peer certificate verification failed.",
                )
                return failure
            cause = cause.__cause__ or cause.__context__
        return HttpTransportException("connect")
    if isinstance(error, http.ReadError):
        return HttpTransportException("read")
    if isinstance(error, http.WriteError):
        return HttpTransportException("write")
    return HttpTransportException("protocol")


class HttpxTransport(IHttpTransport):
    """
    Perform single attempts without redirects, cookies or ambient proxies.

    TLS verification uses the trust store created for this transport.
    """

    def __init__(self, http: ModuleType, pool: httpx.AsyncBaseTransport) -> None:
        """
        Bind the loaded HTTPX module and its pool to this owner.

        Parameters
        ----------
        http : ModuleType
            HTTPX module loaded by the transport factory.
        pool : ``httpx.AsyncBaseTransport``
            HTTPX pool owned by this transport.

        Returns
        -------
        None
            Initialize the transport with its existing worker-local pool.
        """
        self._http = http
        """
        Retain the HTTPX module used to construct and classify attempts.
        """
        self._pool = pool
        """
        Own the asynchronous pool used for this worker's HTTP exchanges.
        """

    async def _closeResponse(self, raw: httpx.Response) -> None:
        """
        Translate a failed release before a cancelled owner's reporter sees it.

        Parameters
        ----------
        raw : ``httpx.Response``
            Open response whose stream belongs to the current attempt.

        Returns
        -------
        None
            Finish after the response stream releases its connection.
        """
        try:
            await raw.aclose()
        except self._http.HTTPError as error:
            failure = _failure(self._http, error)
        else:
            return
        raise failure

    @asynccontextmanager
    async def open(self, request: PreparedRequest) -> AsyncGenerator[TransportResponse]:
        """
        Open one attempt, protect cleanup and translate public wire errors.

        Parameters
        ----------
        request : PreparedRequest
            Prepared request for this attempt.

        Yields
        ------
        TransportResponse
            Metadata and raw stream owned by this attempt.
        """
        from orionis.http.client.urls import origin_of_url  # noqa: PLC0415

        url = self._http.URL(request.url)
        origin = url.copy_with(path="/", query=None, fragment=None)
        if str(origin).rstrip("/") != origin_of_url(request.url):
            message = "The transport disagrees with the authorized origin."
            raise HttpDestinationException(message)
        headers = [(k, v) for k, v in request.headers if k.lower() != "accept-encoding"]
        headers.append(("Accept-Encoding", "identity"))
        timeouts = dict(
            zip(("connect", "read", "write", "pool"), request.timeouts, strict=True),
        )
        wire = self._http.Request(
            request.method,
            url,
            headers=headers,
            content=request.body,
            extensions={"timeout": timeouts},
        )
        try:
            raw = await self._pool.handle_async_request(wire)
            try:
                fields = tuple(
                    (key.decode("ascii"), value.decode("latin-1"))
                    for key, value in raw.headers.raw
                )
                # aiter_raw() closes at EOF inside the cancellable reader. Own the
                # underlying byte stream so the only close runs to completion below.
                yield TransportResponse(raw.status_code, fields, aiter(raw.stream))
            except BaseException:
                with suppress(Exception, asyncio.CancelledError):
                    await complete_cleanup(self._closeResponse(raw))
                raise
            else:
                await complete_cleanup(self._closeResponse(raw))
                return
        except self._http.HTTPError as error:
            failure = _failure(self._http, error)
        raise failure

    async def aclose(self) -> None:
        """
        Wait for the owning pool to release its sockets.

        Returns
        -------
        None
            Complete after the pool releases its open connections.
        """
        await self._pool.aclose()


async def create_transport(config: HttpClientConfig) -> IHttpTransport:
    """
    Prepare trust off-loop, then construct the pool on the calling loop.

    Parameters
    ----------
    config : HttpClientConfig
        Validated application HTTP client configuration.

    Returns
    -------
    IHttpTransport
        Transport initialized on the owning event loop.
    """
    http, trust = await asyncio.to_thread(_dependencies)
    limits = http.Limits(
        max_connections=config.max_connections,
        max_keepalive_connections=config.max_keepalive_connections,
        keepalive_expiry=config.keepalive_expiry,
    )
    pool = http.AsyncHTTPTransport(
        verify=trust,
        trust_env=False,
        http1=True,
        http2=False,
        retries=0,
        limits=limits,
    )
    return HttpxTransport(http, pool)
