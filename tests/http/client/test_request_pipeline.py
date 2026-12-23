# ruff: noqa: PT009, PT027
# Use the assertion API of the framework's TestCase.
"""
Test request preparation and execution-local fixtures.

A transport guard detects unintended network access.
"""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from orionis.test import TestCase
from tests.http.test_support import replace_attribute
from orionis.http.client import manager as http_module
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from orionis.http.client.response import ClientResponse
    from orionis.http.client.request import PreparedRequest

from orionis.http.client.exceptions import (
    HttpClosedException,
    HttpConfigurationException,
    HttpDestinationException,
    HttpFakeException,
    HttpRequestException,
    HttpSizeLimitException,
    HttpTransportException,
)
from orionis.http.client.manager import HttpManager, _prepare_in_worker
from orionis.http.client.urls import origin


async def forbid_transport(_config: object) -> None:
    """Fail immediately if any simulated operation requests a network pool.

    Parameters
    ----------
    _config : object
        Configuration passed to the guarded transport factory.

    Returns
    -------
    None
        Raise ``AssertionError`` instead of returning a value.

    Raises
    ------
    AssertionError
        If a simulated request attempts to allocate a network pool.
    """
    msg = "Unexpected network transport"
    raise AssertionError(msg)


class _Application:
    """
    Provide an isolated HTTP configuration for pipeline tests.

    The manager reads the policy through the application configuration interface.
    """

    def config(self, key: str) -> dict:
        """
        Return the isolated application policy.

        Parameters
        ----------
        key : str
            Identifier used by this test fixture.

        Returns
        -------
        dict
            The test client's outbound profiles, timeouts, and request size limit.
        """
        if key != "http_client":
            raise KeyError(key)
        return {
            "allowed_origins": ["https://CRM.example:443", "https://other.example"],
            "clients": {
                "crm": {"base_url": "https://crm.example", "connect_timeout": 2},
            },
            "max_request_bytes": 4096,
        }


class TestRequestPipeline(TestCase):
    """
    Verify request policy and fixture isolation.

    A transport guard counts unexpected network attempts.
    """

    def setUp(self) -> None:
        """
        Create a manager isolated from other tests.

        Returns
        -------
        None
            Prepare the fixture for each test.
        """
        self.manager = HttpManager(_Application())
        self.crm = self.manager.client("crm")
        self.url = "https://crm.example/people"

    async def testLimitResponsePerAttempt(self) -> None:
        """Narrow the byte ceiling without mutating the profile or widening a chain.

        Returns
        -------
        None
            Verify per-attempt limits, immutable profiles and invalid limit rejection.
        """
        fixtures = {("GET", self.url): self.manager.response(b"abc")}
        restricted = self.crm.maxResponseBytes(2)
        async with self.manager.fake(fixtures):
            with self.assertRaises(HttpSizeLimitException):
                await restricted.maxResponseBytes(10).get("/people")
            self.assertEqual((await self.crm.get("/people")).body(), b"abc")
            reply = await self.crm.maxResponseBytes(3).get("/people")
            self.assertEqual(reply.body(), b"abc")
        for invalid in (0, -1, True, 1.5):
            with self.subTest(value=invalid), self.assertRaises(HttpRequestException):
                self.crm.maxResponseBytes(invalid)

    async def testBodyFormatsAndVerbs(self) -> None:
        """
        Exercise every HTTP verb and explicit request encoder.

        Returns
        -------
        None
            No return value.
        """
        manager = self.manager
        for method in ("post", "put", "patch", "delete", "options", "head", "get"):
            with self.subTest(method=method):
                async with manager.fake(
                    {(method.upper(), self.url): manager.response(None)},
                ) as fake:
                    response = await getattr(self.crm, method)("/people")
                    if method == "head":
                        self.assertEqual(response.body(), b"")
                    else:
                        self.assertIsNone(response.json())
                    fake.assertSent(lambda r: r.body is None)
        async with manager.fake({("POST", self.url): manager.response(b"")}) as fake:
            await self.crm.post("/people", json=None)
            await self.crm.post("/people", json={"a": ["á", 'x"y', 0.5, None]})
            await self.crm.asForm().post("/people", data=[("q", "a b"), ("q", "á")])
            await self.crm.post("/people", content=b"\xff")
            fake.assertSentCount(4)
            fake.assertSent(lambda r: r.body == b"null")
            fake.assertSent(
                lambda r: (
                    r.body
                    and r.body.startswith(b"{")
                    and json.loads(r.body)["a"][0] == "á"
                ),
            )
            fake.assertSent(
                lambda r: (
                    r.body == b"q=a+b&q=%C3%A1"
                    and dict(r.headers)["Content-Type"].startswith(
                        "application/x-www-form-urlencoded",
                    )
                ),
            )
            fake.assertSent(lambda r: r.body == b"\xff")

    async def testQueryMediaTypesAndUriParameters(self) -> None:
        """
        Use the same QUERY preparation for named clients and the generic sender.

        Returns
        -------
        None
            No return value.
        """
        url = self.url + "?page=2"
        fixtures = {("QUERY", url): self.manager.response([])}
        async with self.manager.fake(fixtures) as fake:
            result = await self.crm.query("/people", params={"page": "2"}, json=None)
            self.assertEqual(result.json(), [])
            await self.manager.send("query", url, data={"role": "editor"})
            await self.crm.query(
                "/people?page=2",
                content=b"",
                headers={"Content-Type": "application/x-search"},
            )
            fake.assertSentCount(3)
            for body, media in (
                (b"null", "application/json"),
                (b"role=editor", "application/x-www-form-urlencoded"),
                (b"", "application/x-search"),
            ):
                fake.assertSent(
                    lambda req, body=body, media=media: (
                        req.method == "QUERY"
                        and req.body == body
                        and dict(req.headers)["Content-Type"] == media
                    ),
                )

    async def testQueryRejectsMissingRepresentationBeforeTransport(self) -> None:
        """
        Decline an omitted query description, unsuitable raw types and conflicts.

        Returns
        -------
        None
            Fail unless the operation raises ``HttpRequestException``.
        """
        async with self.manager.fake({}) as fake:
            for options in (
                {},
                {"params": {"id": "1"}},
                {"content": b"words"},
                {"content": b"words", "headers": {"Content-Type": "*/*"}},
                {"content": b"words", "headers": {"Content-Type": "invalid"}},
                {"json": {"id": 1}, "headers": {"Content-Type": "text/plain"}},
                {"json": None, "content": b""},
            ):
                with (
                    self.subTest(options=options),
                    self.assertRaises(HttpRequestException),
                ):
                    await self.crm.query("/people", **options)
            fake.assertSentCount(0)

    async def testAsciiSchemePortAndPercentEscapes(self) -> None:
        """
        Keep IDNA hostnames and reject Unicode substitutions in ASCII-only fields.

        Returns
        -------
        None
            Fail unless the operation raises ``HttpDestinationException``.
        """
        self.assertEqual(
            origin("HTTPS://café.example:443"),
            "https://xn--caf-dma.example",
        )
        for url in (
            "http\u017f://crm.example",
            "https://crm.example:\uff14\uff14\uff13",
        ):
            with self.assertRaises(HttpDestinationException):
                origin(url)
        async with self.manager.fake({}) as fake:
            with self.assertRaises(HttpDestinationException):
                await self.crm.get("/people?name=%\uff12A")
            fake.assertSentCount(0)

    async def testIpPortDestinationsUseTheAuthorizedHttpOrigin(self) -> None:
        """Resolve IP and port targets through direct, bound and named clients.

        Returns
        -------
        None
            Fail unless the operation raises ``HttpDestinationException``.
        """
        for host in ("192.0.2.10", "[::1]"):
            with self.subTest(host=host):
                service = f"{host}:8080/swm-api-net2"
                policy = {
                    "allowed_origins": [service],
                    "clients": {"service": {"base_url": service}},
                }
                app = SimpleNamespace(config={"http_client": policy}.get)
                manager = HttpManager(app)
                url = "http://" + service + "/status?page=1"
                async with manager.fake({("GET", url): manager.response("ok")}) as fake:
                    await manager.get(service + "/status?page=1")
                    await manager.baseUrl(service).get("/status", params={"page": "1"})
                    await manager.client("service").get("/status?page=1")
                    for target in (
                        "https://" + service + "/status",
                        f"http://{host}:8081/status",
                    ):
                        with self.assertRaises(HttpDestinationException):
                            await manager.get(target)
                    fake.assertSentCount(3)

    async def testChainsDoNotShareCredentialsOrCallerData(self) -> None:
        """
        Check independent credentials, limits and ordered query values.

        Returns
        -------
        None
            No return value.
        """
        mutable = {"X-Integration": "original", "accept": "text/plain"}
        base = (
            self.crm.withHeaders(mapping=mutable)
            .acceptJson()
            .timeout(5)
            .connectTimeout(seconds=1)
            .deadline(2)
        )
        mutable["X-Integration"] = "changed"
        first = base.withToken("alice")
        second = base.withToken("discarded").withBasicAuth("user", "pass")
        url = self.url + "?page=1&tag=uno&tag=dos"
        async with self.manager.fake(
            {("GET", url): self.manager.response({"data": []})},
        ) as fake:
            results = await asyncio.gather(
                *(
                    chain.get("/people?page=1", params=[("tag", "uno"), ("tag", "dos")])
                    for chain in (first, second, base)
                ),
            )
            self.assertEqual([r.throw().json("data") for r in results], [[], [], []])
            fake.assertSentCount(3)
            fake.assertSent(
                lambda r: dict(r.headers).get("Authorization") == "Bearer alice",
            )
            fake.assertSent(
                lambda r: dict(r.headers).get("Authorization") == "Basic dXNlcjpwYXNz",
            )
            fake.assertSent(lambda r: "Authorization" not in dict(r.headers))
            fake.assertSent(
                lambda r: (
                    dict(r.headers)["X-Integration"] == "original"
                    and dict(r.headers)["Accept"] == "application/json"
                    and r.timeouts == (1, 5, 5, 2)
                ),
            )

    async def testDeniedDestinationsReserveNoTransport(self) -> None:
        """
        Reject unauthorized origins before touching the selected transport.

        Returns
        -------
        None
            Fail unless the operation raises ``HttpDestinationException``.
        """
        with replace_attribute(http_module, "create_transport", forbid_transport):
            async with self.manager.fake({}) as fake:
                for target in (
                    "https://unknown.example/path",
                    "http://crm.example",
                    "https://user@crm.example/",
                    "https://crm.example:444",
                    "https://crm.example/#frag",
                    "https://crm.example/\n",
                    "https://crm.example\\path",
                    "//other.example",
                ):
                    with (
                        self.subTest(target=target),
                        self.assertRaises(HttpDestinationException),
                    ):
                        await self.manager.get(target)
                for path in ("//other.example/action", self.url, "relative"):
                    with self.assertRaises(HttpDestinationException):
                        await self.crm.withToken("private").get(path)
                with self.assertRaises(HttpDestinationException):
                    self.crm.withToken("private").baseUrl("https://other.example")
                fake.assertSentCount(0)
        self.assertEqual(
            origin("https://BÜCHER.example:443"),
            "https://xn--bcher-kva.example",
        )

    async def testInvalidOptionsAreRejectedBeforeTheAttempt(self) -> None:
        """
        Validate method, headers, content type and capacity before an attempt.

        Returns
        -------
        None
            Fail unless the operation raises ``HttpRequestException``.
        """
        async with self.manager.fake({}) as fake:
            for options in (
                {"json": [], "content": b""},
                {"content": "text"},
                {"data": {"a": 4}},
                {"json": {"x": float("nan")}},
                {"json": {3: "bad"}},
                {"json": object()},
                {"json": [], "headers": {"content-TYPE": "text/html"}},
                {
                    "json": [],
                    "headers": {"Content-Type": "application/json; charset=utf-16"},
                },
            ):
                with (
                    self.subTest(options=options),
                    self.assertRaises(HttpRequestException),
                ):
                    await self.crm.post("/people", **options)
            for reserved in (
                "Host",
                "Proxy-Authorization",
                "Cookie",
                "Content-length",
                "Transfer-Encoding",
                "Connection",
                "Accept-Encoding",
                "Authorization",
                "Expect",
            ):
                with self.assertRaises(HttpRequestException):
                    await self.crm.post("/people", headers={reserved: "x"})
            with self.assertRaises(HttpRequestException):
                self.manager.withHeaders({"X-Key": "value"})
            with self.assertRaises(HttpRequestException):
                self.manager.withToken("token")
            with self.assertRaises(HttpRequestException):
                self.crm.connectTimeout(3)
            with self.assertRaises(HttpRequestException):
                self.crm.timeout(float("nan"))
            with self.assertRaises(HttpRequestException):
                await self.crm.get("/people", json=None)
            with self.assertRaises(HttpRequestException):
                await self.crm.asForm().post("/people", json=[])
            with self.assertRaises(HttpConfigurationException):
                self.manager.client("unknown")
            for options in (
                {"content": b"x" * 4097},
                {"json": {"x": "á" * 3000}},
                {"data": {"q": "á" * 4096}},
                {"headers": {"X-Test": "x" * 17000}},
                {"params": {"q": "á" * 5000}},
            ):
                with self.assertRaises(HttpSizeLimitException):
                    await self.crm.post("/people", **options)
            fake.assertSentCount(0)

    async def testNestedAndConcurrentFakesRestoreWithoutUsingNetwork(self) -> None:
        """
        Keep parallel fixtures independent and reject stale contexts.

        Returns
        -------
        None
            Fail unless the operation raises ``HttpClosedException``.
        """
        release = asyncio.Event()

        async def late() -> ClientResponse:
            """
            Send from an inherited context after its parent has exited.

            Returns
            -------
            ClientResponse
                Detached status, headers and bounded response body.
            """
            await release.wait()
            return await self.crm.get("/people")

        with replace_attribute(http_module, "create_transport", forbid_transport):
            async with self.manager.fake(
                {("GET", self.url): self.manager.response(1)},
            ) as outer:

                async def independent(n: int) -> object:
                    """
                    Read a fixture private to this child.

                    Parameters
                    ----------
                    n : int
                        Sequence number of the test transport.

                    Returns
                    -------
                    object
                        The decoded people payload visible only inside this child's fake
                        scope.
                    """
                    async with self.manager.fake(
                        {("GET", self.url): self.manager.response(n)},
                    ):
                        await asyncio.sleep(0)
                        return (await self.crm.get("/people")).json()

                self.assertEqual(
                    await asyncio.gather(independent(2), independent(3)),
                    [2, 3],
                )
                deferred = asyncio.create_task(late())
                self.assertEqual((await self.crm.get("/people")).json(), 1)
                outer.assertSentCount(1)
            release.set()
            with self.assertRaises(HttpClosedException):
                await deferred

    async def testQueuedEncoderSeesOwnedBodyAndQuery(self) -> None:
        """
        Freeze caller-owned inputs before a queued encoder can yield.

        Returns
        -------
        None
            No return value.
        """
        started, resume = asyncio.Event(), asyncio.Event()

        async def gate(*args: object) -> PreparedRequest:
            """
            Hold the detached arguments until the caller has mutated its input.

            Parameters
            ----------
            *args : object
                Positional arguments supplied by the caller.

            Returns
            -------
            PreparedRequest
                Authorized, serialized request ready for transport.
            """
            started.set()
            await resume.wait()
            return await _prepare_in_worker(*args)

        body = {"data": [{"name": "first"}]}
        params = [("id", "42")]
        url = self.url + "?id=42"
        async with self.manager.fake(
            {("POST", url): self.manager.response(body=True)},
        ) as fake:
            with replace_attribute(http_module, "_prepare_in_worker", gate):
                send = asyncio.create_task(
                    self.crm.post("/people", json=body, params=params),
                )
                await asyncio.wait_for(started.wait(), timeout=2)
                body["data"][0]["name"] = "changed"
                params[0] = ("id", "changed")
                resume.set()
                await send
            fake.assertSent(
                lambda r: json.loads(r.body) == {"data": [{"name": "first"}]},
            )

    async def testCanonicalPathAndHeaderBudgetMatchTheWire(self) -> None:
        """
        Normalize dot segments and include generated headers in the size limit.

        Returns
        -------
        None
            Fail unless the operation raises ``HttpDestinationException``.
        """
        async with self.manager.fake(
            {("GET", self.url): self.manager.response(body=True)},
        ) as fake:
            await self.crm.get("/v1/.././people")
            fake.assertSent(lambda r: dict(r.headers)["Host"] == "crm.example")
            with self.assertRaises(HttpDestinationException):
                await self.crm.get("/bad%escape")
            with self.assertRaises(HttpSizeLimitException):
                await self.crm.get("/people", headers={"X": "x" * 16350})
            with self.assertRaises(HttpRequestException):
                self.crm.timeout(10**1000)
            fake.assertSentCount(1)

    async def testRejectedInputsDiscardSensitiveParserExceptions(self) -> None:
        """
        Discard parser diagnostics that retain rejected user data.

        Returns
        -------
        None
            Fail unless the operation raises ``HttpDestinationException``.
        """
        for options in (
            {"json": "sentinel\ud800"},
            {"data": {"name": "sentinel\ud800"}},
        ):
            with self.assertRaises(HttpRequestException) as failure:
                await self.crm.post("/people", **options)
            self.assertIsNone(failure.exception.__context__)
            self.assertNotIn("sentinel", str(failure.exception))
        with self.assertRaises(HttpDestinationException) as target:
            await self.manager.get("https://sentinel_bad.example/path")
        self.assertIsNone(target.exception.__context__)
        self.assertNotIn("sentinel", str(target.exception))

    async def testFixtureSequencesAndSingleAttempt(self) -> None:
        """
        Consume fake outcomes in order and never retry a failed attempt.

        Returns
        -------
        None
            Fail unless the operation raises ``HttpTransportException``.
        """
        responses = [self.manager.response(status=503), HttpTransportException("read")]
        async with self.manager.fake({("GET", self.url): responses}) as fake:
            self.assertTrue((await self.crm.get("/people")).serverError())
            with self.assertRaises(HttpTransportException):
                await self.crm.get("/people")
            with self.assertRaises(HttpFakeException):
                await self.crm.get("/people")
            fake.assertSentCount(3)
