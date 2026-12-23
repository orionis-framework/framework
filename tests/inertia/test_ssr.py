# ruff: noqa: PT009, PT027
# Keep assertion methods compatible with the native unittest-based runner.
"""Exercise renderer admission, isolation and graceful degradation."""

import asyncio
import json
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch
from orionis.http.client import HttpManager, PendingRequest
from orionis.http.client.exceptions import HttpDestinationException
from orionis.inertia.rendering.ssr import Renderer, RenderError


class TestRenderer(IsolatedAsyncioTestCase):
    """Cover the native HTTP send path and failure policy without external I/O."""

    origin = "http://127.0.0.1:13714"

    def setUp(self) -> None:
        """Create a local outbound manager and a reference renderer response.

        Returns
        -------
        None
            Prepare the outbound client, page payload and renderer fixture.
        """
        self.http = HttpManager(
            SimpleNamespace(config=lambda _: {"allowed_origins": [self.origin]}),
        )
        self.renderer = Renderer(self.origin, http=self.http)
        self.url = self.origin + "/render"
        self.page = {
            "component": "Home",
            "props": {"name": "Ada"},
            "url": "/",
            "version": "one",
        }
        self.payload = json.dumps(self.page).encode()
        self.result = {
            "body": '<script data-page="app" type="application/json">'
            + self.payload.decode()
            + '</script><div data-server-rendered="true" id="app">Hello</div>',
            "head": ["<title>Home</title>"],
        }

    async def testRendererUsesOneApprovedTarget(self) -> None:
        """Send only the projected page and accept the matching root from the server.

        Returns
        -------
        None
            Check the target, outbound payload and response root.
        """
        async with self.http.fake(
            {("POST", self.url): self.http.response(self.result)},
        ) as fake:
            rendered = await self.renderer.render(self.payload)
            self.assertEqual(rendered.head, self.result["head"][0])
            self.assertEqual(rendered.body, self.result["body"])
            fake.assertSentCount(1)
            fake.assertSent(
                lambda r: (
                    r.body == self.payload
                    and not any(
                        name.lower() in ("authorization", "cookie", "x-xsrf-token")
                        for name, _ in r.headers
                    )
                ),
            )

    async def testHydrationPreservesJsonTypes(self) -> None:
        """Accept JS numeric normalization but reject typed state changes.

        Returns
        -------
        None
            Compare hydration values without conflating distinct JSON types.
        """
        page = self.page | {"props": {"flags": [True, False, {"total": 1.0}]}}
        payload = json.dumps(page).encode()
        for flags, accepted in (
            ([True, False, {"total": 1}], True),
            ([1, False, {"total": 1}], False),
            ([True, 0, {"total": 1}], False),
            ([True, False, {"total": True}], False),
            ([True, False, {"total": "1"}], False),
            ([True, False], False),
        ):
            state = page | {"props": {"flags": flags}}
            body = self.result["body"].replace(self.payload.decode(), json.dumps(state))
            response = self.http.response(self.result | {"body": body})
            with self.subTest(flags=flags):
                async with self.http.fake({("POST", self.url): response}):
                    rendered = await self.renderer.render(payload)
                    self.assertEqual(rendered is not None, accepted)

    async def testSingleRootAndBootstrap(self) -> None:
        """Reject duplicate elements in the SSR head or body with alternate markup.

        Returns
        -------
        None
            Check rejection of repeated roots or bootstrap elements.
        """
        body = self.result["body"]
        for extra in (
            "<section id='app'></section>",
            "<DIV ID=app></DIV>",
            '<div id="&#97;pp"></div>',
            "<script type='application/json' data-page='app'>{}</script>",
        ):
            for result in (
                self.result | {"head": [extra]},
                self.result | {"body": body.replace("Hello", extra)},
            ):
                response = self.http.response(result)
                with self.subTest(extra=extra):
                    async with self.http.fake({("POST", self.url): response}):
                        self.assertIsNone(await self.renderer.render(self.payload))
        comment = '<!-- <div id="app"></div> --><span id="other">ok</span>'
        response = self.http.response(
            self.result | {"body": body.replace("Hello", comment)},
        )
        async with self.http.fake({("POST", self.url): response}):
            self.assertIsNotNone(await self.renderer.render(self.payload))

    async def testVitePathRequiresMatchingDevelopmentOrigin(self) -> None:
        """Select the Vite endpoint only when development and SSR explicitly match.

        Returns
        -------
        None
            Verify the renderer path for matching development origins.
        """
        vite = Renderer(self.origin, http=self.http, dev_origin=self.origin)
        url = self.origin + "/__inertia_ssr"
        async with self.http.fake(
            {("POST", url): self.http.response(self.result)},
        ) as fake:
            self.assertIsNotNone(await vite.render(self.payload))
            fake.assertSentCount(1)

    async def testFailureModes(self) -> None:
        """Refuse mismatched pages, oversize responses and redirects without retry.

        Returns
        -------
        None
            Check the failure response and the number of outbound attempts.
        """
        strict = Renderer(self.origin, http=self.http, required=True)
        responses = (
            self.http.response({}, status=500),
            self.http.response(b"{"),
            self.http.response(
                {},
                status=307,
                headers={"Location": "https://other.test"},
            ),
            self.http.response({"body": "hello", "head": []}),
            self.http.response(self.result | {"head": "private"}),
            self.http.response(self.result | {"head": ['<meta id="app">']}),
            self.http.response(
                self.result | {"body": self.result["body"].replace("Ada", "Bob")},
            ),
            self.http.response(
                self.result
                | {"body": self.result["body"].replace('id="app"', 'id="other"')},
            ),
            self.http.response(b"x" * (2_097_152 + 1)),
        )
        for response in responses:
            async with self.http.fake({("POST", self.url): response}) as fake:
                self.assertIsNone(await self.renderer.render(self.payload))
                with self.assertRaises(RenderError):
                    await strict.render(self.payload)
                fake.assertSentCount(2)

    async def testNoUnsafeTarget(self) -> None:
        """Reject untrusted hosts, link-local metadata addresses and paths.

        Returns
        -------
        None
            Verify that invalid destinations fail before a request is sent.
        """
        for origin in (
            "http://169.254.169.254",
            "http://10.1.2.3",
            "https://example.test",
            "https://8.8.8.8",
            self.origin + "/redirect",
            self.origin + "?target",
            "http://token@127.0.0.1:13714",
            "https://[::1]evil:8443",
        ):
            with self.subTest(origin=origin), self.assertRaises(ValueError):
                Renderer(origin, http=self.http)
        with self.assertRaises(HttpDestinationException):
            Renderer("http://127.0.0.1:4567", http=self.http)

    async def testAdmissionAndCancellation(self) -> None:
        """Bound concurrent sends, propagate cancellation and restore admission.

        Returns
        -------
        None
            Check that cancellation releases capacity for later renders.
        """
        started = asyncio.Queue()
        event = asyncio.Event()

        async def suspended(*_args: object, **_kwargs: object) -> None:
            """Block until the task is explicitly cancelled.

            Parameters
            ----------
            *_args : object
                Positional request arguments ignored by the suspended sender.
            **_kwargs : object
                Request options ignored while waiting for cancellation.

            Returns
            -------
            None
                Signal request admission and wait for the release event.
            """
            started.put_nowait(None)
            await event.wait()

        with patch.object(PendingRequest, "post", suspended):
            calls = [
                asyncio.create_task(self.renderer.render(self.payload))
                for _ in range(8)
            ]
            for _ in calls:
                await asyncio.wait_for(started.get(), 1)
            self.assertIsNone(
                await asyncio.wait_for(self.renderer.render(self.payload), 0.2),
            )
            for task in calls:
                task.cancel()
            results = await asyncio.gather(*calls, return_exceptions=True)
            self.assertTrue(
                all(isinstance(exc, asyncio.CancelledError) for exc in results),
            )
        async with self.http.fake(
            {("POST", self.url): self.http.response(self.result)},
        ):
            self.assertIsNotNone(await self.renderer.render(self.payload))
