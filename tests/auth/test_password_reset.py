# ruff: noqa: PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise ``PasswordReset``."""

import asyncio
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlsplit
from jinja2 import DictLoader, Environment
from orionis.auth.guards.session_guard import SessionGuard
from orionis.auth.identity.provider import ModelIdentityProvider
from orionis.auth.middleware import AuthenticateSessionMiddleware, GuestMiddleware
from orionis.auth.passwords.broker import PasswordBroker
from orionis.auth.passwords.schema import build_password_reset_table
from orionis.auth.tokens.functions import hash_token_secret
from orionis.background.task import BackgroundTask
from orionis.failure.runtime import operation
from orionis.database.connection_manager import ConnectionManager
from orionis.foundation.config.auth import Auth, PasswordReset
from orionis.hashing.hash_manager import HashManager
from orionis.http.default.controllers.forgot_password_controller import (
    ForgotPasswordController,
)
from orionis.http.default.schemas.forgot_password import ForgotPasswordSchema
from orionis.http.default.schemas.reset_password import ResetPasswordSchema
from orionis.http.layer.web.exceptions import CSRFTokenMismatchException
from orionis.http.responses import HTMLResponse
from orionis.http.routes.route_resolver import RouteResolver
from orionis.orm.query_builder import QueryBuilder
from orionis.orm.resolver import ConnectionResolver
from orionis.schemas.exceptions.validation import ValidationException
from orionis.schemas.validator import Schema as Validator
from orionis.session.session import Session
from orionis.test import TestCase
from orionis.view.engine import Jinja2Engine
from orionis.view.extensions.csrf import CsrfExtension
from orionis.view.factory import ViewFactory
from orionis.view.globals.csrf import _global_csrf_field
from tests.auth.test_identity_and_session import (
    Account,
    accounts_table,
    build_app,
    fake_request,
)
from tests.auth.test_tokens import tokens_table
from tests.support.failure_runtime import activate_runtime
from tests.http.routes.test_nested_routing import compile_router, make_router
from tests.http.test_kernel import (
    _IdentityMiddlewareDouble,
    _StubApp,
    boot_kernel,
    dispatch,
)

if TYPE_CHECKING:
    from collections.abc import Generator


class TestPasswordReset(TestCase):
    """Exercise persistence, races, hashing and revocation through the broker."""

    async def asyncSetUp(self) -> None:
        """Create independent disk-backed storage and a real password hasher.

        Returns
        -------
        None
            No return value.
        """
        self.temp = tempfile.TemporaryDirectory()
        self.enterContext(self.temp)
        self.app = build_app()
        self.app._config["database"]["connections"]["sqlite"]["database"] = str(
            Path(self.temp.name) / "reset.sqlite",
        )
        self.manager = ConnectionManager(self.app)
        self.previous = ConnectionResolver._manager
        self.addCleanup(ConnectionResolver.setManager, self.previous)
        ConnectionResolver.setManager(self.manager)
        self.connection = self.manager.connection("sqlite")
        self.addAsyncCleanup(self.manager.disconnect)
        for table in (
            accounts_table(),
            tokens_table(),
            build_password_reset_table("password_reset_tokens"),
        ):
            await self.connection.createTable(table)
        self.hashing = HashManager(self.app)
        self.db = QueryBuilder(self.manager)
        self.broker = PasswordBroker(self.app, self.db, self.hashing)
        self.user = await Account.create(
            {
                "email": "ada@example.com",
                "active": True,
                "password": await self.hashing.make("OriginalPassword1!"),
            },
        )

    async def testStoresOnlyDigestAndDoesNotChangePassword(self) -> None:
        """Issue a credential without changing the account or storing its bearer secret.

        Returns
        -------
        None
            No return value.
        """
        _, token = await self.broker.issue(" ADA@example.com ")
        row = await self.db.table("password_reset_tokens").first()
        self.assertEqual(row["token"], hash_token_secret(token))
        self.assertNotIn(token, repr(row))
        self.assertEqual(len(token), 43)
        self.assertEqual(
            (await Account.find(self.user.id)).password,
            self.user.password,
        )
        self.assertTrue(await self.broker.valid(self.user.email, token))
        self.assertTrue(await self.broker.valid(self.user.email, token))

    async def testUnknownEmailDoesNotCreateAToken(self) -> None:
        """Verify that unknown addresses do not grow the reset store.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsNone(await self.broker.issue("missing@example.com"))
        self.assertEqual(await self.db.table("password_reset_tokens").count(), 0)

    async def testCooldownAndReplacementInvalidatePreviousLink(self) -> None:
        """Verify that resends are throttled and only the newest link remains usable.

        Returns
        -------
        None
            No return value.
        """
        _, token = await self.broker.issue(self.user.email)
        self.assertIsNone(await self.broker.issue(self.user.email))
        await self.db.table("password_reset_tokens").update(
            {
                "created_at": int(time.time()) - 60,
            },
        )
        _, replacement = await self.broker.issue(self.user.email)
        self.assertFalse(await self.broker.valid(self.user.email, token))
        self.assertTrue(await self.broker.valid(self.user.email, replacement))

    async def testConcurrentIssueCreatesExactlyOneCredential(self) -> None:
        """Verify that the primary key arbitrates first requests across separate tasks.

        Returns
        -------
        None
            No return value.
        """
        results = await asyncio.gather(
            *(self.broker.issue(self.user.email) for _ in range(6)),
        )
        self.assertEqual(sum(result is not None for result in results), 1)
        self.assertEqual(await self.db.table("password_reset_tokens").count(), 1)

    async def testExpiredTamperedAndWrongAccountLinksAreRejected(self) -> None:
        """Verify that a token is bound to its recipient and expires at the boundary.

        Returns
        -------
        None
            No return value.
        """
        _, token = await self.broker.issue(self.user.email)
        self.assertFalse(await self.broker.valid("other@example.com", token))
        self.assertFalse(await self.broker.valid(self.user.email, "!" * 43))
        self.assertFalse(await self.broker.valid(self.user.email, "x" * 43))
        await self.db.table("password_reset_tokens").update(
            {
                "created_at": int(time.time()) - 3600,
            },
        )
        self.assertIsNone(
            await self.broker.reset(self.user.email, token, "NewPassword1!"),
        )
        self.assertEqual(
            (await Account.find(self.user.id)).password,
            self.user.password,
        )

    async def testResetHashesPasswordRevokesTokensAndSessions(self) -> None:
        """Require fresh login and invalidate old access after a password reset.

        Returns
        -------
        None
            No return value.
        """
        guard = SessionGuard(self.app, ModelIdentityProvider(self.app, self.hashing))
        request = fake_request(Session())
        guard.login(request, self.user)
        api_token = await self.broker.tokens.create(self.user, "test")
        _, token = await self.broker.issue(self.user.email)
        result = await self.broker.reset(self.user.email, token, "NewPassword1!")
        self.assertIsNotNone(result)
        updated = await Account.find(self.user.id)
        self.assertTrue(await self.hashing.check("NewPassword1!", updated.password))
        self.assertFalse(
            await self.hashing.check("OriginalPassword1!", updated.password),
        )
        self.assertIsNone(await guard.resolve(request))
        self.assertIsNone(
            await self.broker.tokens.findByPlainText(api_token.plain_text),
        )
        self.assertIsNone(
            await self.broker.reset(self.user.email, token, "Different1!"),
        )
        self.assertIsNone(await self.broker.issue(self.user.email))

    async def testConcurrentConsumptionHasOneWinner(self) -> None:
        """Allow one concurrent update per reset credential.

        Returns
        -------
        None
            No return value.
        """
        _, token = await self.broker.issue(self.user.email)
        results = await asyncio.gather(
            *(
                self.broker.reset(self.user.email, token, f"Password{i}!")
                for i in range(4)
            ),
        )
        self.assertEqual(sum(result is not None for result in results), 1)

    async def testTransactionFailureRestoresPasswordAndToken(self) -> None:
        """Verify that a failure after the password write must roll back both mutations.

        Returns
        -------
        None
            No return value.
        """
        _, token = await self.broker.issue(self.user.email)
        with (
            patch.object(
                type(self.broker.tokens),
                "revokeAll",
                new=AsyncMock(side_effect=RuntimeError),
            ),
            self.assertRaises(RuntimeError),
        ):
            await self.broker.reset(self.user.email, token, "NewPassword1!")
        self.assertTrue(await self.broker.valid(self.user.email, token))
        self.assertEqual(
            (await Account.find(self.user.id)).password,
            self.user.password,
        )

    async def testIndependentPasswordChangeInvalidatesTheLink(self) -> None:
        """Verify that a link must not survive a password change through another flow.

        Returns
        -------
        None
            No return value.
        """
        _, token = await self.broker.issue(self.user.email)
        await (
            Account.query()
            .where("id", self.user.id)
            .update(
                {
                    "password": await self.hashing.make("ChangedPassword1!"),
                },
            )
        )
        self.assertFalse(await self.broker.valid(self.user.email, token))

    async def testDeletedAccountCannotTransferLinkToReplacement(self) -> None:
        """Keep an old reset grant from following a reassigned email address.

        Returns
        -------
        None
            No return value.
        """
        _, token = await self.broker.issue(self.user.email)
        await Account.query().where("id", self.user.id).delete()
        await Account.create(
            {
                "id": 99,
                "email": self.user.email,
                "password": self.user.password,
            },
        )
        self.assertFalse(await self.broker.valid(self.user.email, token))

    async def testLegacySessionWithoutPasswordFingerprintIsRejected(self) -> None:
        """Require fresh login for sessions created before revocation support.

        Returns
        -------
        None
            No return value.
        """
        session = Session()
        session.put("_auth_identifier", self.user.id)
        guard = SessionGuard(self.app, ModelIdentityProvider(self.app, self.hashing))
        self.assertIsNone(await guard.resolve(fake_request(session)))
        self.assertIsNone(session.get("_auth_identifier"))


class TestPasswordResetValidation(TestCase):
    """Enforce credential policy and trusted link configuration."""

    async def testRejectsWeakMismatchedAndOversizedPasswords(self) -> None:
        """Validate inherited email rules and password confirmation.

        Returns
        -------
        None
            No return value.
        """
        valid = {
            "email": "ada@example.com",
            "token": "x" * 43,
            "password": "NewPassword1!",
            "password_confirmation": "NewPassword1!",
        }
        await Validator.validate(valid, ResetPasswordSchema)
        for changes in (
            {"password": "weak"},
            {"password_confirmation": "Mismatch1!"},
            {"password": "a" * 1025},
            {"email": "invalid"},
            {"token": "short"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValidationException):
                await Validator.validate({**valid, **changes}, ResetPasswordSchema)

    def testPasswordResetLimitsMustBePositive(self) -> None:
        """Reset lifetime and cooldown must be positive integers.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsInstance(
            Auth(passwords={"expiration": 15}).passwords,
            PasswordReset,
        )
        for values in ({"expiration": 0}, {"throttle": -1}, {"expiration": True}):
            with self.assertRaises(ValueError):
                PasswordReset(**values)


class _View:
    """Record explicit context and errors without a live view container."""

    def __init__(self, context: dict) -> None:
        """Capture template context.

        Parameters
        ----------
        context : dict
            Variables passed to the password reset template.

        Returns
        -------
        None
            No return value.
        """
        self.context = context
        self.errors = None

    def withErrors(self, errors: object) -> _View:
        """Capture field errors without persisting any submitted input.

        Parameters
        ----------
        errors : object
            Field errors attached to the redirect.

        Returns
        -------
        object
            The same response double with the submitted field errors attached.
        """
        self.errors = errors
        return self

    def __await__(self) -> Generator[object, None, HTMLResponse]:
        """Return an ordinary response from the awaitable view double.

        Returns
        -------
        Generator[object, None, HTMLResponse]
            An await iterator that completes with the rendered HTML form.
        """

        async def render() -> HTMLResponse:
            """Return an HTML form response.

            Returns
            -------
            object
                An HTML response containing the form marker.
            """
            return HTMLResponse("form")

        return render().__await__()


class TestPasswordResetController(TestCase):
    """Test browser responses and mail construction without sending email."""

    async def testMailUsesRequestBaseUrlAndEncodedRecipient(self) -> None:
        """Build the mail link from the request origin and encode the recipient.

        Returns
        -------
        None
            No return value.
        """
        controller = ForgotPasswordController()
        email = "ada+test@example.com"
        broker = SimpleNamespace(
            issue=AsyncMock(return_value=(SimpleNamespace(email=email), "x" * 43)),
            settings=PasswordReset(),
        )
        module = "orionis.http.default.controllers.forgot_password_controller"
        with patch(module + ".Mail") as mail, patch(module + ".Lang") as lang:
            lang.get.side_effect = lambda message: message
            pending = mail.to.return_value.subject.return_value
            pending.send = AsyncMock()
            await controller._sendLink(
                email,
                "http://192.168.1.20:8000/base",
                broker,
            )
        mail.to.assert_called_once_with(email)
        content = pending.send.call_args.args[0]
        self.assertEqual(content.view, "emails.reset-password")
        parsed = urlsplit(content.data["reset_url"])
        self.assertEqual(parsed.netloc, "192.168.1.20:8000")
        self.assertEqual(parsed.path, "/base/reset-password")
        self.assertEqual(parse_qs(parsed.query)["email"], [email])
        self.assertEqual(content.data["expires_minutes"], 60)

    async def testMailFailureUsesTheCentralHandlerOnce(self) -> None:
        """Report delivery errors through BackgroundTask exactly once.

        Returns
        -------
        None
            No return value.
        """
        app, _, handler = activate_runtime()
        failure = RuntimeError("secret-bearing-backend-error")
        broker = SimpleNamespace(
            issue=AsyncMock(side_effect=failure),
        )
        task = BackgroundTask(
            ForgotPasswordController()._sendLink,
            "ada@example.com",
            "http://192.168.1.20:8000",
            broker,
        )
        with (
            operation(app),
            patch("orionis.background.task.Log") as log,
            self.assertRaisesRegex(
                RuntimeError,
                "secret-bearing-backend-error",
            ) as caught,
        ):
            await task()

        self.assertIs(caught.exception, failure)
        self.assertEqual(handler.reports, [failure])
        self.assertEqual(len(handler.failures), 1)
        self.assertEqual(handler.failures[0][1].flow, "background")
        self.assertIn("_sendLink", handler.failures[0][1].operation)
        log.error.assert_not_called()
        log.info.assert_not_called()

    async def testSuccessRedirectsToLoginAndQueuesNotification(self) -> None:
        """Verify that successful reset does not establish an authenticated session.

        Returns
        -------
        None
            No return value.
        """
        controller = ForgotPasswordController()
        broker = SimpleNamespace(
            valid=AsyncMock(return_value=True),
            reset=AsyncMock(return_value=SimpleNamespace(email="ada@example.com")),
        )
        request = SimpleNamespace(
            data=AsyncMock(
                return_value={
                    "email": "ada@example.com",
                    "token": "x" * 43,
                    "password": "NewPassword1!",
                    "password_confirmation": "NewPassword1!",
                },
            ),
        )
        module = "orionis.http.default.controllers.forgot_password_controller"
        with patch(module + ".Lang") as lang:
            lang.get.side_effect = lambda message: message
            result = await controller.resetPassword(request, broker)
        self.assertEqual(result.getHeader("location"), ["/login"])
        self.assertIsNotNone(result.background)
        self.assertNotIn("token", str(result.getFlashData()))

    async def testReceiptIsIdenticalAndLookupRunsAfterResponse(self) -> None:
        """Verify that known and unknown emails follow the same immediate response path.

        Returns
        -------
        None
            No return value.
        """
        controller = ForgotPasswordController()
        broker = SimpleNamespace(issue=AsyncMock(return_value=None))
        request = SimpleNamespace(baseUrl="http://192.168.1.20:8000")
        with patch(
            "orionis.http.default.controllers.forgot_password_controller.Lang",
        ) as lang:
            lang.get.side_effect = lambda message: message
            receipts = [
                await controller.sendResetLinkEmail(
                    ForgotPasswordSchema(email=email),
                    request,
                    broker,
                )
                for email in ("ada@example.com", "missing@example.com")
            ]
        broker.issue.assert_not_awaited()
        self.assertEqual(receipts[0].getFlashData(), receipts[1].getFlashData())
        self.assertEqual(receipts[0].getHeader("location"), ["/forgot-password"])
        self.assertEqual(receipts[0].getHeader("cache-control"), ["no-store"])
        await receipts[0].background()
        broker.issue.assert_awaited_once()

    async def testInvalidLinkRendersWithoutEchoingSecrets(self) -> None:
        """Render a safe form and private response headers for an invalid link.

        Returns
        -------
        None
            No return value.
        """
        controller = ForgotPasswordController()
        broker = SimpleNamespace(valid=AsyncMock(return_value=False))
        view = _View({})
        with patch(
            "orionis.http.factory.ResponseFactory.view",
            return_value=view,
        ) as render:
            result = await controller.showResetForm(
                SimpleNamespace(
                    queryParams={"email": "ada@example.com", "token": "x" * 43},
                ),
                broker,
            )
        self.assertEqual(result.status_code, 400)
        self.assertEqual(result.getHeader("referrer-policy"), ["no-referrer"])
        self.assertEqual(
            render.call_args.kwargs,
            {"valid": False, "email": "", "token": ""},
        )

    async def testValidationFailureNeverConsumesOrFlashesPassword(self) -> None:
        """Omit passwords from context and flash data after confirmation fails.

        Returns
        -------
        None
            No return value.
        """
        controller = ForgotPasswordController()
        broker = SimpleNamespace(valid=AsyncMock(return_value=True), reset=AsyncMock())
        data = {
            "email": "ada@example.com",
            "token": "x" * 43,
            "password": "NewPassword1!",
            "password_confirmation": "Wrong1!",
        }
        view = _View({})
        with patch(
            "orionis.http.factory.ResponseFactory.view",
            return_value=view,
        ) as render:
            result = await controller.resetPassword(
                SimpleNamespace(data=AsyncMock(return_value=data)),
                broker,
            )
        broker.reset.assert_not_awaited()
        self.assertIsNone(result.getFlashData())
        self.assertNotIn("password", render.call_args.kwargs)
        self.assertIsInstance(view.errors, ValidationException)


class TestPasswordResetWeb(TestCase):
    """Compile production routes, reject missing CSRF and render real views."""

    async def testRoutesAreWebAndPostRequiresCsrf(self) -> None:
        """Reset endpoints inherit the web pipeline's CSRF protection.

        Returns
        -------
        None
            No return value.
        """
        router = make_router()
        router.auth()
        compiled = compile_router(router)
        resolver = RouteResolver(compiled)
        for method, path, name in (
            ("POST", "/forgot-password", "forgot-password"),
            ("GET", "/reset-password", "password.reset"),
            ("POST", "/reset-password", "password.update"),
        ):
            route = resolver.resolve(method, path).route
            self.assertEqual(route.kind, "web")
            self.assertEqual(route.name, name)
        original_build = _StubApp.build

        async def build(app: _StubApp, concrete: type) -> object:
            """Build middleware dependencies for the route.

            Parameters
            ----------
            app : object
                Test application resolving the dependency.
            concrete : object
                Middleware class requested by the route.

            Returns
            -------
            object
                A middleware double for authentication or the original service
                otherwise.
            """
            if concrete in (GuestMiddleware, AuthenticateSessionMiddleware):
                return _IdentityMiddlewareDouble()
            return await original_build(app, concrete)

        with patch.object(_StubApp, "build", build):
            kernel, _app, _responses, catch = await boot_kernel(
                routes=compiled,
                csrf_enabled=True,
            )
        for path in ("/forgot-password", "/reset-password"):
            await dispatch(kernel, path, "POST")
            self.assertIsInstance(catch.handled[-1], CSRFTokenMismatchException)

    async def testTemplatesRenderWithEscapingAndCsrf(self) -> None:
        """Render reset links and CSRF fields through the controller's view factory.

        Returns
        -------
        None
            No return value.
        """
        environment = Environment(
            loader=DictLoader(
                {
                    "auth/forgot-password.html": "{% csrf %}",
                    "auth/reset-password.html": (
                        "{% csrf %}{% if valid %}"
                        '<input name="email" value="{{ email }}">'
                        '<input name="token" value="{{ token }}">{% endif %}'
                    ),
                },
            ),
            extensions=[CsrfExtension],
            autoescape=True,
            enable_async=True,
        )
        app = SimpleNamespace(
            config=lambda _: None,
            make=AsyncMock(return_value={"_csrf_token": "csrf-test"}),
        )
        environment.globals["csrf_field"] = _global_csrf_field(app)
        views = ViewFactory(
            Jinja2Engine(SimpleNamespace(getJinjaEnvironment=lambda: environment)),
        )
        token = "x" * 43
        request = SimpleNamespace(
            queryParams={"email": 'ada"@example.com', "token": token},
        )
        controller = ForgotPasswordController()
        broker = SimpleNamespace(valid=AsyncMock(return_value=True))
        with patch("orionis.http.factory.ResponseFactory.view", side_effect=views.make):
            forgot = await controller.index()
            valid = await controller.showResetForm(request, broker)
            broker.valid.return_value = False
            invalid = await controller.showResetForm(request, broker)

        csrf = b'name="_csrf" value="csrf-test"'
        self.assertIn(csrf, forgot.getBody())
        self.assertIn(csrf, valid.getBody())
        self.assertIn(b"ada&#34;@example.com", valid.getBody())
        self.assertIn(token.encode(), valid.getBody())
        self.assertNotIn(token.encode(), invalid.getBody())
        self.assertNotIn(b'name="email"', invalid.getBody())
