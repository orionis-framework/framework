"""
Manage configured HTTP integrations.

The manager resolves policy at boot and selects the transport at send time.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING, cast

from orionis.foundation.config.http_client import HttpClientConfig
from orionis.foundation.contracts.application import IApplication  # noqa: TC001 — resolved by the container
from orionis.http.client.contracts.manager import IHttpManager
from orionis.http.client.exceptions import (
    HttpCapacityException,
    HttpConfigurationException,
    HttpDestinationException,
    HttpTimeoutException,
)
from orionis.http.client.executor import read_response
from orionis.http.client.pending import PendingRequest
from orionis.http.client.request import (
    Settings,
    prepare,
    snapshot_options,
    user_headers,
)
from orionis.http.client.runtime import runtime_for
from orionis.http.client.testing.fake import FakeContext, fake_response
from orionis.http.client.transports.httpx import create_transport, load_stack
from orionis.http.client.urls import origin_of_url
from orionis.support.concurrency import WorkQueueFullError, threaded

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator
    from orionis.http.client.runtime import Accessor
    from orionis.http.client.request import RequestOptions
    from orionis.http.client.response import ClientResponse
    from orionis.http.client.testing.fake import FakeResponse, Fixtures, HeaderInput

_prepare_in_worker = threaded(prepare)
"""
Serialize detached request data in the bounded callback pool.
"""


class HttpManager(IHttpManager):
    """
    Share application policy while isolating request and test state.

    Configuration is shared, while fixtures follow the active execution context.

    Attributes
    ----------
    _config : HttpClientConfig
        Validated application settings used to initialize profiles and transports.
    _runtime : orionis.http.client.runtime.HttpRuntime
        Track admission and connection ownership across this application's lifetimes.
    _allowed : frozenset[str]
        Canonical origins to which this application may send requests.
    _fake : contextvars.ContextVar
        Select the active fixture scope for the current task.
    _clients : dict[str, Settings]
        Immutable starting settings for each named integration.
    """

    def __init__(self, app: IApplication) -> None:
        """
        Resolve one validated configuration snapshot without opening connections.

        Parameters
        ----------
        app : IApplication
            Application that owns configuration and runtime state.

        Returns
        -------
        None
            Initialize the profiles and the default request chain.
        """
        config = self._config = HttpClientConfig(**app.config("http_client"))
        self._runtime = runtime_for(app)
        self._allowed = frozenset(config.allowed_origins)
        self._fake: ContextVar[FakeContext | None] = ContextVar(
            "orionis_http_fake",
            default=None,
        )
        # Configuration normalizes both profile forms to serializable dictionaries.
        profiles = cast("dict[str, dict[str, object]]", config.clients)
        self._clients = {
            name: self._profile(name, profile)
            for name, profile in profiles.items()
        }
        super().__init__(self, self._profile("default", {}))

    async def preload(self) -> None:
        """Load transport dependencies off the event loop before the first send.

        Returns
        -------
        None
            Keep connection pools lazy and avoid any outbound traffic.
        """
        await asyncio.to_thread(load_stack)

    def _profile(self, name: str, profile: dict) -> Settings:
        """
        Merge integration overrides with application limits.

        Parameters
        ----------
        name : str
            Integration name retained for diagnostics.
        profile : dict
            Validated overrides for the named integration.

        Returns
        -------
        Settings
            Effective policy for the integration.
        """
        config = self._config
        phases = tuple(
            profile.get(key, getattr(config, key))
            for key in (
                "connect_timeout",
                "read_timeout",
                "write_timeout",
                "pool_timeout",
            )
        )
        budget = profile.get("deadline", config.deadline)
        return Settings(
            client=name,
            base=profile.get("base_url"),
            headers=user_headers(profile.get("headers", {}), bound=True),
            timeouts=phases,
            ceilings=phases,
            deadline=budget,
            deadline_ceiling=budget,
            max_request_bytes=profile.get(
                "max_request_bytes",
                config.max_request_bytes,
            ),
            max_response_bytes=profile.get(
                "max_response_bytes",
                config.max_response_bytes,
            ),
        )

    def requireOrigin(self, new: str, current: str | None) -> None:
        """
        Verify the origin and base URL before binding a chain.

        Parameters
        ----------
        new : str
            Normalized base URL requested by the builder.
        current : str | None
            Previously bound base URL, if any.

        Returns
        -------
        None
            Allow the builder to bind the validated origin.

        Raises
        ------
        HttpDestinationException
            If the origin is unauthorized or the chain already uses another base URL.
        """
        if origin_of_url(new) not in self._allowed or (
            current is not None and new != current
        ):
            msg = "HTTP origin is not authorized for this chain."
            raise HttpDestinationException(msg)

    def client(self, name: str) -> PendingRequest:
        """
        Start a fresh chain with the named integration's policy.

        Parameters
        ----------
        name : str
            Name of a configured integration.

        Returns
        -------
        PendingRequest
            Independent chain carrying the resulting settings.

        Raises
        ------
        HttpConfigurationException
            If the integration name is not registered.
        """
        if not isinstance(name, str) or name not in self._clients:
            msg = "Unknown HTTP client."
            raise HttpConfigurationException(msg)
        return PendingRequest(self, self._clients[name])

    @asynccontextmanager
    async def fake(self, fixtures: Fixtures) -> AsyncGenerator[FakeContext]:
        """
        Select a strict test transport for the current execution context.

        Parameters
        ----------
        fixtures : Fixtures
            Outcomes keyed by method and absolute URL.

        Yields
        ------
        FakeContext
            Fixture scope receiving attempts until context exit.
        """
        fake = FakeContext(fixtures)
        token = self._fake.set(fake)
        try:
            yield fake
        finally:
            try:
                await fake.aclose()
            finally:
                self._fake.reset(token)

    @staticmethod
    def response(
        body: object = b"",
        *,
        status: int = 200,
        headers: HeaderInput = (),
    ) -> FakeResponse:
        """
        Build an in-memory response fixture.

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
        return fake_response(body, status=status, headers=headers)

    async def execute(
        self,
        settings: Settings,
        method: str,
        url: str,
        options: RequestOptions,
    ) -> ClientResponse:
        """
        Collect one bounded response within the operation deadline.

        Parameters
        ----------
        settings : Settings
            Immutable policy of the selected request chain.
        method : str
            HTTP method for this attempt.
        url : str
            Absolute URL or path relative to the bound base URL.
        options : RequestOptions
            Query, headers and body arguments supplied to the terminal.

        Returns
        -------
        ClientResponse
            Detached status, headers and bounded response body.
        """
        loop = asyncio.get_running_loop()
        start = loop.time()
        end = start + settings.deadline
        reservation = self._runtime.reserve(
            self._config.max_in_flight,
            self._config.max_pending,
            self._config.max_connections,
        )
        try:
            # Simple terminals finish preparation synchronously. The remaining inputs
            # are detached here so queued serialization never observes caller mutations.
            bulk = "json" in options or "data" in options
            owned = snapshot_options(options, settings) if bulk else options
            initial = (
                None if bulk else prepare(settings, self._allowed, method, url, owned)
            )
            fake = self._fake.get()

            async def exchange(
                get_transport: Accessor,
            ) -> ClientResponse:
                """
                Prepare one admitted request and collect its response.

                Parameters
                ----------
                get_transport : Accessor
                    Accessor for the admitted operation's transport.

                Returns
                -------
                ClientResponse
                    Detached status, headers and bounded response body.
                """
                prepared = initial
                if prepared is None:
                    try:
                        prepared = await _prepare_in_worker(
                            settings,
                            self._allowed,
                            method,
                            url,
                            owned,
                        )
                    except WorkQueueFullError:
                        msg_0 = "HTTP preparation workers are at capacity."
                        raise HttpCapacityException(msg_0) from None
                transport = (
                    fake
                    if fake is not None
                    else await get_transport(
                        lambda: create_transport(self._config),
                    )
                )
                return await read_response(transport, prepared)

            scope = asyncio.timeout_at(end)
            try:
                async with scope:
                    if loop.time() >= end:
                        msg = "deadline"
                        raise HttpTimeoutException(msg)
                    response = await reservation.run(exchange)
                    if loop.time() >= end:
                        msg = "deadline"
                        raise HttpTimeoutException(msg)
            except TimeoutError:
                if scope.expired():
                    msg = "deadline"
                    raise HttpTimeoutException(msg) from None
                raise
            return response
        finally:
            reservation.release()
