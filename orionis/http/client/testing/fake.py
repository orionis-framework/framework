"""
Simulate outbound HTTP attempts within a fixture scope.

Each scope records its own request history for assertions.
"""

from __future__ import annotations

import json
from collections import deque
from collections.abc import Mapping, Sequence
from contextlib import aclosing, asynccontextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING
from orionis.http.client.contracts.transport import IHttpTransport, TransportResponse
from orionis.http.client.exceptions import (
    HttpClientException,
    HttpClosedException,
    HttpFakeException,
)

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Callable
    from orionis.http.client.request import PreparedRequest


@dataclass(frozen=True, slots=True, repr=False)
class FakeResponse:
    """
    Store immutable metadata and raw body for one simulated response.

    The fake returns the stored bytes through the normal response reader.
    """

    status: int
    """
    Specify the HTTP status code for the simulated response.
    """
    headers: tuple[tuple[str, str], ...]
    """
    Preserve the supplied order and any duplicate response headers.
    """
    body: bytes
    """
    Supply the exact bytes read by the response consumer.
    """


type HeaderInput = Mapping[str, str] | Sequence[tuple[str, str]]
"""
Accept headers as a mapping or an ordered sequence of name and value pairs.
"""
type Outcome = FakeResponse | HttpClientException
"""
Represent a response or a client exception for one simulated attempt.
"""
type Fixtures = Mapping[tuple[str, str], Outcome | Sequence[Outcome]]
"""
Associate a method and absolute URL with a reusable outcome or ordered outcomes.
"""


def fake_response(
    body: object = b"",
    *,
    status: int = 200,
    headers: HeaderInput = (),
) -> FakeResponse:
    """
    Build an immutable fixture from raw bytes, text or a JSON value.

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
    if type(status) is not int or not 100 <= status <= 599:  # noqa: PLR2004
        message = "A fake response requires a valid HTTP status."
        raise HttpFakeException(message)
    pairs = tuple(
        (k, v)
        for k, v in (headers.items() if isinstance(headers, Mapping) else headers)
    )
    if isinstance(body, bytes):
        return FakeResponse(status, pairs, body)
    if isinstance(body, str):
        return FakeResponse(status, pairs, body.encode())
    try:
        encoded = json.dumps(body, allow_nan=False, ensure_ascii=False).encode()
    except TypeError, ValueError, RecursionError:
        message = "Invalid body for a fake HTTP response."
    else:
        if not any(key.lower() == "content-type" for key, _ in pairs):
            pairs += (("Content-Type", "application/json"),)
        return FakeResponse(status, pairs, encoded)
    raise HttpFakeException(message)


async def _body_chunks(body: bytes) -> AsyncGenerator[bytes]:
    """
    Yield raw bytes through the same read path as network responses.

    Parameters
    ----------
    body : bytes
        Payload supplied for this response or request.

    Yields
    ------
    bytes
        One raw body chunk when the payload contains bytes.
    """
    if body:
        yield body


class FakeContext(IHttpTransport):
    """
    Record attempts in this context and reject every unconfigured request.

    Fixture selection occurs at send time, including for previously built chains.
    """

    def __init__(self, fixtures: Fixtures) -> None:
        """
        Copy fixture sequences so consumption is local to this context.

        Parameters
        ----------
        fixtures : Fixtures
            Outcomes keyed by method and absolute URL.

        Returns
        -------
        None
            Initialize an open scope with an empty request history.
        """
        self._closed = False
        """
        Track whether this fixture scope still accepts requests.
        """
        self._history: list[PreparedRequest] = []
        """
        Record prepared requests in the order in which attempts arrive.
        """
        self._fixtures: dict[tuple[str, str], Outcome | deque[Outcome]] = {}
        """
        Store reusable outcomes and consumable sequences for this scope.
        """
        for (method, url), value in fixtures.items():
            outcome = value
            if isinstance(value, Sequence):
                outcome = deque(value)
            self._fixtures[method.upper(), url] = outcome

    @asynccontextmanager
    async def open(self, request: PreparedRequest) -> AsyncGenerator[TransportResponse]:
        """
        Record the attempt, resolve its fixture and yield an owned response.

        Parameters
        ----------
        request : PreparedRequest
            Prepared request for this attempt.

        Yields
        ------
        TransportResponse
            Metadata and raw stream owned by this attempt.
        """
        if self._closed:
            message = "The HTTP fake context is closed."
            raise HttpClosedException(message)
        self._history.append(request)
        outcome = self._fixtures.get((request.method, request.url))
        if isinstance(outcome, deque):
            outcome = outcome.popleft() if outcome else None
        if isinstance(outcome, HttpClientException):
            raise outcome
        if not isinstance(outcome, FakeResponse):
            message = "No HTTP fixture is available for this attempt."
            raise HttpFakeException(message)
        async with aclosing(_body_chunks(outcome.body)) as chunks:
            yield TransportResponse(outcome.status, outcome.headers, chunks)

    async def aclose(self) -> None:
        """
        Permanently reject further sends, including inherited child contexts.

        Returns
        -------
        None
            Leave the scope closed to all subsequent attempts.
        """
        self._closed = True

    def assertSentCount(self, expected: int) -> None:
        """
        Require the recorded number of attempts.

        Parameters
        ----------
        expected : int
            Number of attempts expected in this fixture scope.

        Returns
        -------
        None
            Complete when the expected number of attempts was recorded.
        """
        if type(expected) is not int or expected < 0:
            message = "Expected count must be a nonnegative integer."
            raise AssertionError(message)
        if len(self._history) != expected:
            message = (
                f"Expected {expected} HTTP attempts, recorded {len(self._history)}."
            )
            raise AssertionError(message)

    def assertSent(self, predicate: Callable[[PreparedRequest], bool]) -> None:
        """
        Require a captured request matching the predicate.

        Parameters
        ----------
        predicate : Callable[[PreparedRequest], bool]
            Test condition applied to each captured request.

        Returns
        -------
        None
            Complete when a recorded request satisfies the predicate.
        """
        try:
            if any(predicate(request) for request in self._history):
                return
        except Exception:  # noqa: BLE001 — a predicate may include secret request data.
            message = "HTTP request assertion predicate raised an exception."
        else:
            message = "No captured HTTP attempt matched the predicate."
        raise AssertionError(message)
