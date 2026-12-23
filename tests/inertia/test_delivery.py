# ruff: noqa: PT009, PT027
# Use unittest assertions and exercise internal contracts directly.
"""Exercise the provisional response boundary independently of a browser."""

import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from orionis.console.debug.dumper import HttpDump
from orionis.http import Response
from orionis.http.routes.entities.compiled_route import CompiledPageRoute
from orionis.inertia import Inertia
from orionis.inertia.client.assets import Assets
from orionis.foundation.config.inertia import InertiaConfig
from orionis.inertia.http.dispatcher import PageRuntime
from orionis.inertia.http.visit import Visit


class DeliveryTests(unittest.IsolatedAsyncioTestCase):
    """Do not expose a provisional payload until its unique claim succeeds."""

    def setUp(self) -> None:
        """Use a scoped session and an asynchronous storage double.

        Returns
        -------
        None
            Initialize the request session and test store.
        """
        self.store = SimpleNamespace(
            peek=AsyncMock(),
            claim=AsyncMock(return_value=True),
        )
        request = SimpleNamespace(
            baseUrl="https://example.test/sub",
            headers={},
            method="GET",
            state=SimpleNamespace(session=object()),
        )
        self.visit = Visit(
            SimpleNamespace(sessions=self.store),
            request,
            None,
            "/reports",
            "a" * 43,
            inertia=True,
            prefetch=False,
        )

    async def testDeniedBeforeTerminal(self) -> None:
        """Reject an early middleware lookup and leave the transfer untouched.

        Returns
        -------
        None
            Check that the blocked lookup leaves the transfer pending.
        """
        self.assertFalse(await self.visit.read())
        self.store.peek.assert_not_awaited()
        self.assertEqual(self.visit.publicUrl(), "/sub/reports")

    async def testRejectRenderBeforeAuthorization(self) -> None:
        """Prevent middleware from resolving page data before admission.

        Returns
        -------
        None
            Leave page providers untouched even without a transfer token.
        """
        self.visit.nonce = None
        self.visit.inertia = False
        self.visit.runtime.shared = Mock()
        self.visit.runtime.app = AsyncMock()
        self.visit.runtime.renderer = AsyncMock()
        producer = Mock()
        service = Inertia(self.visit)
        service.share({"private": producer})
        self.assertFalse(await self.visit.read())
        with self.assertRaisesRegex(RuntimeError, "authorized"):
            await service.render("Profile")
        producer.assert_not_called()
        self.visit.runtime.app.build.assert_not_awaited()
        self.visit.runtime.renderer.render.assert_not_awaited()

    async def testRenderReservesTheVisitBeforeAwaitingProviders(self) -> None:
        """Serialize competing renders and bound the retained diagnostic keys.

        Returns
        -------
        None
            Evaluate shared properties once and store only short property names.
        """
        visit = self.visit
        visit.nonce = None
        visit.authorized = True
        visit.runtime.assets = Assets("", "")
        visit.runtime.config = InertiaConfig()
        visit.runtime.shared = Mock()
        visit.runtime.app = AsyncMock()
        visit.diagnostic = {"id": "test"}
        service = Inertia(visit)
        provider = visit.runtime.app.build.return_value
        props = {"long" * 50: False, **{f"key{i}": i for i in range(300)}}

        async def shared(_request: object) -> dict[str, str]:
            """Yield execution during the provider lookup.

            Parameters
            ----------
            _request : object
                Incoming page request.

            Returns
            -------
            dict[str, str]
                Properties contributed by the shared provider.
            """
            await asyncio.sleep(0)
            return {"title": "Profile"}

        provider.props.side_effect = shared
        results = await asyncio.gather(
            service.render("Profile", props),
            service.render("Profile", props),
            return_exceptions=True,
        )
        self.assertIsInstance(results[0], Response)
        self.assertIsInstance(results[1], RuntimeError)
        provider.props.assert_awaited_once()
        names = visit.diagnostic["props"]
        self.assertGreater(len(names), 0)
        self.assertLessEqual(len(names), 128)
        self.assertNotIn("long" * 50, names)

    async def testFinalResponse(self) -> None:
        """Reject a copied, failed or unclaimed page before sending its body.

        Returns
        -------
        None
            Verify that only the claimed final page can deliver its body.
        """
        visit = self.visit
        visit.authorized = True
        visit.pending = "pending"
        visit.rendered = Response(b"provisional")
        copied = Response(visit.rendered.getBody())
        copied.setHeader("Set-Cookie", "state=valid")
        blocked = await visit.complete(copied)
        self.assertEqual(blocked.getStatusCode(), 410)
        self.assertEqual(blocked.getHeader("Set-Cookie"), ["state=valid"])
        self.assertFalse(blocked.getBody())
        visit.rendered.withStatusCode(500)
        failed = await visit.complete(visit.rendered)
        self.assertEqual(failed.getStatusCode(), 500)
        self.assertFalse(failed.getBody())
        self.store.claim.assert_not_awaited()
        visit.rendered.withStatusCode(200)
        self.assertIs(await visit.complete(visit.rendered), visit.rendered)
        self.store.claim.return_value = False
        repeated = await visit.complete(visit.rendered)
        self.assertEqual(repeated.getStatusCode(), 410)
        self.assertFalse(repeated.getBody())

    def testBags(self) -> None:
        """Prefer default field errors and reject prototype keys and raw objects.

        Returns
        -------
        None
            Check error selection and rejection of unsafe bag data.
        """
        visit = self.visit
        visit.request.headers["x-inertia-error-bag"] = "new"
        visit.addErrors({"id": "invalid"}, bag="edit")
        visit.addErrors({"title": "required"})
        visit.addErrors({"email": "required"}, bag="other")
        self.assertEqual(visit.errors, {"new": {"title": "required"}})
        with self.assertRaises(ValueError):
            visit.addErrors({"id": "invalid"}, bag="__proto__")
        with self.assertRaises(TypeError):
            visit.addErrors({"title": object()})


class PersistenceFailureTests(unittest.IsolatedAsyncioTestCase):
    """Exercise dispatch before and after the guarded persistence boundary."""

    def setUp(self) -> None:
        """Control failures without connecting to a real session backend.

        Returns
        -------
        None
            Initialize the delivery lifecycle with a controllable session backend.
        """
        self.session = object()
        self.request = SimpleNamespace(
            headers={},
            path="/reports",
            url="https://example.test/reports",
            baseUrl="https://example.test",
            method="GET",
            state=SimpleNamespace(session=self.session),
        )
        self.resolved = SimpleNamespace(
            route=Mock(spec=CompiledPageRoute, page_form=None),
        )
        self.sessions = SimpleNamespace(
            startPage=AsyncMock(return_value=self.session),
            commit=AsyncMock(return_value="saved"),
            abort=AsyncMock(),
        )
        self.catch = SimpleNamespace(
            exception=AsyncMock(
                return_value=Response("private detail", status_code=500),
            ),
        )
        self.runtime = PageRuntime(
            app=None,
            routes=None,
            config=InertiaConfig(),
            assets=Assets("v1", ""),
            sessions=self.sessions,
            stacks={},
            schemas={},
            catch=self.catch,
            pipeline=None,
            handler=None,
            shared=None,
            renderer=None,
            tools=None,
        )

    async def testInterruptions(self) -> None:
        """Abort a cancelled visit or debug dump and propagate the interruption.

        Returns
        -------
        None
            Verify that interrupted requests abort the transfer and propagate.
        """
        for error in (asyncio.CancelledError(), HttpDump(Mock())):
            with (
                patch.object(PageRuntime, "_run", side_effect=error),
                self.assertRaises(type(error)),
            ):
                await self.runtime.dispatch(None, self.request, self.resolved)
            self.sessions.abort.assert_awaited_once_with(self.session)
            self.assertNotIn("_page_visit", vars(self.request.state))
            self.sessions.abort.reset_mock()
        self.sessions.commit.assert_not_awaited()
        self.catch.exception.assert_not_awaited()

    async def testStoreUnavailable(self) -> None:
        """Withhold provisional responses and avoid committing after failed startup.

        Returns
        -------
        None
            Check that failed session startup prevents delivery and commit.
        """
        self.sessions.startPage.side_effect = OSError("unavailable")
        unavailable = await self.runtime.dispatch(None, self.request, self.resolved)
        self.assertEqual(unavailable.getStatusCode(), 503)
        self.assertNotIn("_page_visit", vars(self.request.state))
        self.sessions.commit.assert_not_awaited()
        self.sessions.abort.assert_not_awaited()
        self.sessions.startPage.side_effect = None
        self.sessions.commit.side_effect = OSError("unavailable")
        with patch.object(PageRuntime, "_run", return_value=Response("provisional")):
            failed = await self.runtime.dispatch(None, self.request, self.resolved)
        self.assertEqual(failed.getStatusCode(), 500)
        self.assertNotIn(b"provisional", failed.getBody())
        self.assertNotIn(b"private detail", failed.getBody())
        self.assertEqual(failed.getHeader("cache-control"), ["private, no-store"])
        self.sessions.abort.assert_awaited_once_with(self.session)

    async def testMissingExceptionResponse(self) -> None:
        """Return a generic page when the exception handler produces no response.

        Returns
        -------
        None
            Abort persistence and keep exception details private.
        """
        self.catch.exception.return_value = None
        failure = RuntimeError("private error detail")
        with patch.object(PageRuntime, "_run", side_effect=failure):
            response = await self.runtime.dispatch(None, self.request, self.resolved)
        self.assertEqual(response.getStatusCode(), 500)
        self.assertNotIn(b"private error detail", response.getBody())
        self.sessions.abort.assert_awaited_once_with(self.session)
        self.sessions.commit.assert_not_awaited()

    async def testFailureAfterCommit(self) -> None:
        """Keep the committed cookie while dropping data and avoiding a second abort.

        Returns
        -------
        None
            Check that cleanup preserves the committed cookie and runs only once.
        """
        original = Response(b"provisional")
        original.setHeader("Set-Cookie", "sessionid=rotated")
        with (
            patch.object(PageRuntime, "_run", return_value=original),
            patch.object(Visit, "complete", side_effect=OSError("unavailable")),
        ):
            failed = await self.runtime.dispatch(None, self.request, self.resolved)
        self.assertEqual(failed.getStatusCode(), 503)
        self.assertEqual(failed.getHeader("Set-Cookie"), ["sessionid=rotated"])
        self.assertFalse(failed.getBody())
        self.sessions.abort.assert_not_awaited()
        self.sessions.commit.assert_awaited_once_with(original, self.session)
        for result, code in (("conflict", 409), ("revoked", 401)):
            self.sessions.commit.return_value = result
            with patch.object(PageRuntime, "_run", return_value=original):
                failed = await self.runtime.dispatch(None, self.request, self.resolved)
            self.assertEqual(failed.getStatusCode(), code)
            self.assertFalse(failed.getHeader("Set-Cookie"))
            self.assertFalse(failed.getBody())
