# ruff: noqa: PT009, SLF001
# Use the HTTP suite's native TestCase assertions and isolated collaborators.
"""Compare OpenAPI security with real bearer and permission checks."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from orionis.auth.authorization.authorizer import Authorizer
from orionis.auth.context.functions import current_auth_context
from orionis.auth.guards.session_guard import SessionGuard
from orionis.auth.guards.token_guard import TokenGuard
from orionis.auth.manager import AuthManager
from orionis.auth.middleware import (
    AuthenticateTokenMiddleware,
    ResolveSessionIdentityMiddleware,
    ResolveTokenIdentityMiddleware,
)
from orionis.container.container import Container
from orionis.container.context.scope import ScopedContext
from orionis.http.adapters.response.asgi import ASGIResponseAdapter
from orionis.http.adapters.response.rsgi import RSGIResponseAdapter
from orionis.http import Request, Response
from orionis.http.kernel import KernelHTTP
from orionis.http.openapi import ResponseSpec
from orionis.http.routes.loader import RouteLoader
from orionis.http.routes.router import Router
from orionis.session.manager import SessionManager
from orionis.test import TestCase
from tests.auth.test_http import _HttpCatch
from tests.auth.test_middleware import _CanCreatePosts, _MustBeAdmin, _StaticRepository
from tests.http import test_kernel as fixtures
from tests.http.openapi.test_builder import PolicyController, api, contract
from tests.http.openapi.test_transports import _App, _exchange
from tests.http.routes.test_nested_routing import compile_router
from tests.http.test_authentication import (
    _CREDENTIAL,
    _CanViewUsers,
    _Identities,
    _Tokens,
)


class _HideChallenge(AuthenticateTokenMiddleware):
    """Illustrate a nonstandard response for an anonymous caller."""

    __slots__ = ()

    def _unauthenticated(self, _request: Request) -> Response:
        """Hide the account route when there is no authenticated identity.

        Parameters
        ----------
        _request : Request
            Incoming API request.

        Returns
        -------
        Response
            Application-owned denial response.
        """
        return Response(status_code=404)


def _profile() -> dict[str, bool]:
    """Report only the presence of a verified request identity.

    Returns
    -------
    dict
        Result of the current request's bearer authentication.
    """
    return {"authenticated": current_auth_context().isAuthenticated}


class TestOpenAPISecurity(TestCase):
    """Exercise bearer authentication and authorization without external storage."""

    def testBearerRequirementsCannotShareOneHeader(self) -> None:
        """Reject simultaneous token and JWT schemes even when JWT is enabled.

        Returns
        -------
        None
            Verify rejection of the conflicting bearer requirements.
        """
        route = api("GET", "/account").document(security=({"token": (), "jwt": ()},))
        self.assertTrue(contract(route, jwt=True).has_errors)

    def testNativeRolesAndPoliciesUseBearerErrors(self) -> None:
        """Describe denied bearer requests without publishing internal rules.

        Returns
        -------
        None
            Check the documented authentication and authorization responses.
        """
        for check in (_CanCreatePosts, _MustBeAdmin):
            result = contract(
                api("GET", "/report").authGuard("jwt").middleware(check),
                jwt=True,
            )
            self.assertFalse(result.has_errors, result.report)
            operation = result.document["paths"]["/report"]["get"]
            self.assertEqual(operation["security"], [{"jwt": []}])
            self.assertEqual(set(operation["responses"]), {"200", "401", "403"})

    def testRespectDeclaredErrorsAndCustomPolicies(self) -> None:
        """Defer to application responses and preserve optional authentication.

        Returns
        -------
        None
            Verify the declared error schemas and optional access settings.
        """
        declared = (
            api("GET", "/private")
            .middleware(
                AuthenticateTokenMiddleware,
            )
            .document(responses={401: ResponseSpec("Missing personal token")})
        )
        custom = api("GET", "/custom", [PolicyController, "handle"]).middleware(
            AuthenticateTokenMiddleware,
            _CanViewUsers,
        )
        optional = api("GET", "/optional").middleware(ResolveTokenIdentityMiddleware)
        challenge = (
            api("GET", "/account")
            .middleware(_HideChallenge)
            .document(
                responses={404: ResponseSpec("Account unavailable")},
            )
        )
        result = contract(declared, custom, optional, challenge)
        self.assertFalse(result.has_errors, result.report)
        paths = result.document["paths"]
        errors = paths["/private"]["get"]["responses"]
        self.assertEqual(errors["401"]["description"], "Missing personal token")
        self.assertNotIn("403", errors)
        self.assertNotIn("security", paths["/optional"]["get"])
        account = paths["/account"]["get"]
        self.assertEqual(account["security"], [{"token": []}])
        self.assertEqual(set(account["responses"]), {"200", "404"})
        for path in ("/custom", "/optional"):
            self.assertEqual(set(paths[path]["get"]["responses"]), {"200"})

    async def testBearerSecurityMatchesKernel(self) -> None:
        """Compare the served contract with real anonymous and restricted requests.

        Returns
        -------
        None
            Compare the published denial statuses with real HTTP responses.
        """
        self.addCleanup(ScopedContext.reset, ScopedContext.setCurrentScope(None))
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        app = _App(Path(directory.name))
        self.addCleanup(Container._instances.pop, type(app.container), None)
        app._tree["app"] = {
            "name": "Accounts",
            "locale": "en",
            "env": "production",
            "debug": False,
        }
        router = Router(SimpleNamespace(routeHealthCheck="/up", routeDocs="/docs"))
        router._setKind("api")
        router.get("/users", _profile).middleware(
            AuthenticateTokenMiddleware,
            _CanViewUsers,
        ).document(visibility="public")
        identities = _Identities()
        tokens = _Tokens()
        grants = _StaticRepository()
        authorizer = Authorizer(app)
        auth = AuthManager(
            app,
            authorizer,
            grants,
            SessionGuard(app, identities),
            TokenGuard(tokens, identities),
            tokens,
        )
        catch = _HttpCatch(fixtures._StubDefaultResponses(), app)
        app.builds = {
            RouteLoader: fixtures._StubRouteLoader(compile_router(router), None),
            fixtures.DefaultResponses: fixtures.DefaultResponses(app, None, None),
            fixtures.StartSessionMiddleware: fixtures.StartSessionMiddleware(
                SessionManager(app, object()),
                catch,
            ),
            ResolveSessionIdentityMiddleware: ResolveSessionIdentityMiddleware(
                auth,
                grants,
            ),
            ResolveTokenIdentityMiddleware: ResolveTokenIdentityMiddleware(
                auth,
                grants,
            ),
            AuthenticateTokenMiddleware: AuthenticateTokenMiddleware(app, auth, grants),
            _CanViewUsers: _CanViewUsers(authorizer),
            fixtures.HTTPRequestPrinter: fixtures._StubRequestPrinter(),
            ASGIResponseAdapter: ASGIResponseAdapter(),
            RSGIResponseAdapter: RSGIResponseAdapter(),
        }
        kernel = KernelHTTP(app, catch)
        await kernel.boot()
        headers = {"authorization": f"Bearer {_CREDENTIAL}"}
        for interface in ("asgi", "rsgi"):
            tokens.lookups.clear()
            status, _, schema = await _exchange(
                kernel,
                interface,
                "GET",
                "/openapi.json",
            )
            self.assertEqual(status, 200)
            self.assertEqual(tokens.lookups, [])
            self.assertNotIn(_CREDENTIAL.encode(), schema)
            self.assertNotIn(b"users.view", schema)
            data = json.loads(schema)
            operation = data["paths"]["/users"]["get"]
            self.assertEqual(operation["security"], [{"token": []}])
            self.assertEqual(
                data["components"]["securitySchemes"],
                {"token": {"type": "http", "scheme": "bearer"}},
            )
            self.assertEqual(set(operation["responses"]), {"200", "401", "403"})
            grants.permissions = ()
            status, response_headers, _ = await _exchange(
                kernel,
                interface,
                "GET",
                "/users",
            )
            self.assertEqual(status, 401)
            self.assertEqual(response_headers["www-authenticate"], "Bearer")
            status, _, _ = await _exchange(
                kernel,
                interface,
                "GET",
                "/users",
                extra_headers=headers,
            )
            self.assertEqual(status, 403)
            grants.permissions = ("users.view",)
            status, _, body = await _exchange(
                kernel,
                interface,
                "GET",
                "/users",
                extra_headers=headers,
            )
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(body), {"authenticated": True})
