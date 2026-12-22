# ruff: noqa: ARG002, PT009, PT027
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Preserve collaborator method signatures in deterministic middleware doubles.
"""Verify middleware identity and authorization decisions with controlled services."""

from types import SimpleNamespace
from typing import ClassVar
from orionis.auth.context.context import AuthenticationContext
from orionis.auth.context.functions import bind_auth_context, current_auth_context
from orionis.auth.entities.guard_result import GuardResult
from orionis.auth.exceptions import (
    AuthConfigurationException,
    AuthenticationException,
    AuthorizationException,
)
from orionis.auth.middleware.authenticate import (
    AuthenticateMiddleware,
    AuthenticateSessionMiddleware,
    AuthenticateTokenMiddleware,
)
from orionis.auth.middleware.authorize import (
    RequirePermissionMiddleware,
    RequireRoleMiddleware,
)
from orionis.auth.middleware.guest import GuestMiddleware
from orionis.auth.middleware.policy import RequirePolicyMiddleware
from orionis.auth.middleware.resolve_identity import (
    ResolveIdentityMiddleware,
    ResolveSessionIdentityMiddleware,
)
from orionis.container.context.manager import ScopeManager
from orionis.http.middleware import BaseMiddleware
from orionis.http.responses import PlainTextResponse, RedirectResponse
from orionis.test import TestCase


class _Identity:
    """Provide an identity double answering the authenticatable contract."""

    __slots__ = ("identifier",)

    def __init__(self, identifier: int = 1) -> None:
        """Store the identifier answered by the contract method.

        Parameters
        ----------
        identifier : int
            Identifier returned by the identity contract.

        Returns
        -------
        None
            No return value.
        """
        self.identifier = identifier

    def getAuthIdentifierName(self) -> str:
        """Return the attribute holding the identifier.

        Returns
        -------
        str
            The field name ``identifier`` used for authentication.
        """
        return "identifier"

    def getAuthIdentifier(self) -> object:
        """Return the identifier of this identity.

        Returns
        -------
        object
            The identifier assigned to the test identity.
        """
        return self.identifier

    def getAuthPassword(self) -> str:
        """Return an empty hash; credentials are irrelevant here.

        Returns
        -------
        str
            An empty string because this identity has no password hash.
        """
        return ""


class _StaticGuard:
    """Guard double resolving a fixed result."""

    __slots__ = ("_name", "_result", "calls")

    def __init__(self, name: str, result: GuardResult | None) -> None:
        """Store the guard name and the result it always answers.

        Parameters
        ----------
        name : str
            Guard name exposed to the manager.
        result : GuardResult | None
            Identity resolution result returned on each call.

        Returns
        -------
        None
            No return value.
        """
        self._name = name
        self._result = result
        self.calls = 0

    @property
    def name(self) -> str:
        """Return the configured guard name.

        Returns
        -------
        str
            The name assigned to this guard at construction.
        """
        return self._name

    async def resolve(self, request: object) -> GuardResult | None:
        """Return the configured result and count the call.

        Parameters
        ----------
        request : object
            Request whose guard resolution is recorded.

        Returns
        -------
        GuardResult | None
            The preset guard result or None for an unauthenticated request.
        """
        self.calls += 1
        return self._result


class _StubManager:
    """Provide a manager double exposing only the guard registry."""

    __slots__ = ("guards", "requested")

    def __init__(self, guards: dict[str | None, _StaticGuard]) -> None:
        """Store the guards this manager can hand out.

        Parameters
        ----------
        guards : dict[str | None, _StaticGuard]
            Guard instances indexed by their registered names.

        Returns
        -------
        None
            No return value.
        """
        self.guards = guards
        self.requested: list[str | None] = []

    def guard(self, name: str | None = None) -> _StaticGuard:
        """Return the guard registered under the requested name.

        Parameters
        ----------
        name : str | None
            Guard name or None to request the default guard.

        Returns
        -------
        _StaticGuard
            The registered guard matching the requested name.
        """
        self.requested.append(name)
        return self.guards[name]


class _StaticRepository:
    """Provide a permission repository double returning a fixed authorization."""

    __slots__ = ("permissions", "roles")

    def __init__(
        self,
        permissions: tuple[str, ...] = (),
        roles: tuple[str, ...] = (),
    ) -> None:
        """Store the authorization every identity resolves to.

        Parameters
        ----------
        permissions : tuple[str, ...]
            Permission names granted by the repository.
        roles : tuple[str, ...]
            Role names assigned by the repository.

        Returns
        -------
        None
            No return value.
        """
        self.permissions = permissions
        self.roles = roles

    async def loadFor(
        self,
        authorizable: object,
    ) -> tuple[frozenset[str], frozenset[str]]:
        """Return the configured permissions and roles.

        Parameters
        ----------
        authorizable : object
            Identity whose authorization data is requested.

        Returns
        -------
        tuple[frozenset[str], frozenset[str]]
            Immutable sets of permission names and role names, in that order.
        """
        return frozenset(self.permissions), frozenset(self.roles)


class _StubApp:
    """Provide an application double answering only the auth configuration."""

    __slots__ = ("_home", "_redirect_to")

    def __init__(
        self,
        redirect_to: str | None = None,
        home: str | None = None,
    ) -> None:
        """Store the configured redirect and home targets.

        Parameters
        ----------
        redirect_to : str | None
            Destination for unauthenticated visitors.
        home : str | None
            Destination for users who are already signed in.

        Returns
        -------
        None
            No return value.
        """
        self._redirect_to = redirect_to
        self._home = home

    def config(self, key: str | None = None) -> str | None:
        """Answer the two keys the middleware reads.

        Parameters
        ----------
        key : str | None
            Authentication setting requested by the middleware.

        Returns
        -------
        str or None
            Configured redirect target, home target, or no matching value.
        """
        if key == "auth.session.redirect_to":
            return self._redirect_to
        if key == "auth.session.home":
            return self._home
        return None


class _RecordingAuthorizer:
    """Provide an authorizer double answering fixed verdicts."""

    __slots__ = ("calls", "verdict")

    def __init__(self, *, verdict: bool) -> None:
        """Store the verdict every check answers.

        Parameters
        ----------
        verdict : bool
            Authorization decision returned by the test policy.

        Returns
        -------
        None
            No return value.
        """
        self.verdict = verdict
        self.calls: list[tuple[str, object]] = []

    async def can(self, context: object, permission: str) -> bool:
        """Record and answer a single permission check.

        Parameters
        ----------
        context : object
            Current authentication context under evaluation.
        permission : str
            Permission required for access.

        Returns
        -------
        bool
            The preset decision for the recorded permission.
        """
        self.calls.append(("can", permission))
        return self.verdict

    async def canAny(self, context: object, permissions: object) -> bool:
        """Record and answer an any-of permission check.

        Parameters
        ----------
        context : object
            Current authentication context under evaluation.
        permissions : object
            Permissions of which at least one must be granted.

        Returns
        -------
        bool
            The preset decision for the recorded any-permission check.
        """
        self.calls.append(("canAny", tuple(permissions)))
        return self.verdict

    async def canAll(self, context: object, permissions: object) -> bool:
        """Record and answer an all-of permission check.

        Parameters
        ----------
        context : object
            Current authentication context under evaluation.
        permissions : object
            Permissions that must all be granted.

        Returns
        -------
        bool
            The preset decision for the recorded all-permissions check.
        """
        self.calls.append(("canAll", tuple(permissions)))
        return self.verdict

    async def hasRole(self, context: object, role: str) -> bool:
        """Record and answer a role check.

        Parameters
        ----------
        context : object
            Current authentication context under evaluation.
        role : str
            Role required for access.

        Returns
        -------
        bool
            The preset membership decision for the recorded role.
        """
        self.calls.append(("hasRole", role))
        return self.verdict

    async def allows(
        self,
        context: object,
        ability: str,
        resource: object,
    ) -> bool:
        """Record and answer a policy check.

        Parameters
        ----------
        context : object
            Current authentication context under evaluation.
        ability : str
            Policy action requested by the caller.
        resource : object
            Resource governed by the policy.

        Returns
        -------
        bool
            The preset policy decision for the recorded ability and resource.
        """
        self.calls.append(("allows", (ability, resource)))
        return self.verdict

    def registerPolicy(self, resource: type, policy: type) -> None:
        """Record a policy registration.

        Parameters
        ----------
        resource : type
            Resource type covered by the policy.
        policy : type
            Policy type registered for the resource.

        Returns
        -------
        None
            No return value.
        """
        self.calls.append(("registerPolicy", (resource, policy)))


class _Post:
    """Provide a resource double protected by a policy."""

    __slots__ = ()


def web_request(*, wants_json: bool = False, ajax: bool = False) -> SimpleNamespace:
    """Build a request double with content negotiation answers.

    Parameters
    ----------
    wants_json : bool
        Whether content negotiation selects JSON.
    ajax : bool
        Whether the request identifies itself as asynchronous.

    Returns
    -------
    SimpleNamespace
        A request with configurable JSON and AJAX detection.
    """
    return SimpleNamespace(
        state=SimpleNamespace(),
        wantsJson=lambda: wants_json,
        isAjax=lambda: ajax,
    )


async def call_next() -> str:
    """Return the terminal marker used by middleware tests.

    Returns
    -------
    str
        The marker ``handled`` when middleware passes control to the route.
    """
    return "handled"


class _CacheableArea(AuthenticateMiddleware):
    """Provide a protected area opting out of the non-cacheable default."""

    __slots__ = ()

    cache_control: ClassVar[str | None] = None


class _BackToRoot(GuestMiddleware):
    """Provide a guest route pinning its own redirect target."""

    __slots__ = ()

    redirect_to: ClassVar[str | None] = "/"


class _CanViewUsers(RequirePermissionMiddleware):
    """Route guard requiring a single permission."""

    __slots__ = ()

    permissions: ClassVar[tuple[str, ...]] = ("users.view",)


class _CanManageUsers(RequirePermissionMiddleware):
    """Route guard requiring several permissions at once."""

    __slots__ = ()

    permissions: ClassVar[tuple[str, ...]] = ("users.view", "users.delete")
    requires_all: ClassVar[bool] = False


class _MissingPermissions(RequirePermissionMiddleware):
    """Provide a misconfigured route guard declaring no permission."""

    __slots__ = ()


class _MustBeAdmin(RequireRoleMiddleware):
    """Route guard requiring a single role."""

    __slots__ = ()

    roles: ClassVar[tuple[str, ...]] = ("admin",)


class _MissingRoles(RequireRoleMiddleware):
    """Provide a misconfigured route guard declaring no role."""

    __slots__ = ()


class _CanCreatePosts(RequirePolicyMiddleware):
    """Route guard delegating to the policy of a resource class."""

    __slots__ = ()

    ability: ClassVar[str] = "create"
    resource: ClassVar[type | None] = _Post


class _MissingPolicy(RequirePolicyMiddleware):
    """Provide a misconfigured route guard declaring no ability nor resource."""

    __slots__ = ()


class TestResolveIdentityMiddleware(TestCase):
    """Validate the middleware that only establishes the context."""

    async def testReusesTheRequestGuardInsteadOfTheConfiguredDefault(self) -> None:
        """Respect the kernel's web or API context in an unpinned middleware.

        Returns
        -------
        None
            No return value.
        """
        for identity in (None, _Identity(7)):
            manager = _StubManager({"token": _StaticGuard("token", None)})
            middleware = ResolveIdentityMiddleware(manager, _StaticRepository())
            async with ScopeManager():
                context = AuthenticationContext(identity=identity, guard="token")
                bind_auth_context(context)
                result = await middleware.handle(web_request(), call_next)
                self.assertEqual(result, "handled")
                self.assertIs(current_auth_context(), context)
                self.assertEqual(manager.requested, ["token"])
                self.assertEqual(manager.guards["token"].calls, 0)

    async def testPinnedGuardCannotReplaceAnAuthenticatedRequest(self) -> None:
        """Preserve guard-switch protection during automatic identity resolution.

        Returns
        -------
        None
            No return value.
        """
        manager = _StubManager({"session": _StaticGuard("session", None)})
        middleware = ResolveSessionIdentityMiddleware(manager, _StaticRepository())
        async with ScopeManager():
            context = AuthenticationContext(identity=_Identity(7), guard="token")
            bind_auth_context(context)
            with self.assertRaises(AuthenticationException):
                await middleware.handle(web_request(), call_next)
            self.assertIs(current_auth_context(), context)
            self.assertEqual(manager.guards["session"].calls, 0)

    async def testBindsTheResolvedIdentity(self) -> None:
        """Validate the normal path of identity resolution.

        Everything downstream reads the identity from the context.

        Returns
        -------
        None
            No return value.
        """
        guard = _StaticGuard(
            "session",
            GuardResult(identity=_Identity(7), guard="session"),
        )
        middleware = ResolveIdentityMiddleware(
            _StubManager({None: guard}),
            _StaticRepository(),
        )
        request = web_request()

        async with ScopeManager():
            result = await middleware.handle(request, call_next)

            self.assertEqual(result, "handled")
            self.assertEqual(current_auth_context().identifier(), 7)

    async def testGuestsStillReachTheController(self) -> None:
        """Validate that this middleware never rejects.

        Public pages must keep working for anonymous visitors.

        Returns
        -------
        None
            No return value.
        """
        guard = _StaticGuard("session", None)
        middleware = ResolveIdentityMiddleware(
            _StubManager({None: guard}),
            _StaticRepository(),
        )

        async with ScopeManager():
            result = await middleware.handle(web_request(), call_next)

            self.assertEqual(result, "handled")
            self.assertTrue(current_auth_context().isGuest)

    async def testUsesTheDefaultGuardUnlessPinned(self) -> None:
        """Validate how the guard is selected.

        The base class defers to the configured default guard.

        Returns
        -------
        None
            No return value.
        """
        guard = _StaticGuard("session", None)
        manager = _StubManager({None: guard})
        middleware = ResolveIdentityMiddleware(manager, _StaticRepository())

        async with ScopeManager():
            await middleware.handle(web_request(), call_next)

        self.assertEqual(manager.requested, [None])

    async def testCarriesTheCredentialAbilitiesIntoTheContext(self) -> None:
        """Validate that a token restriction survives the middleware.

        Dropping the abilities would silently widen the credential.

        Returns
        -------
        None
            No return value.
        """
        guard = _StaticGuard(
            "token",
            GuardResult(
                identity=_Identity(7),
                guard="token",
                abilities=frozenset({"users.view"}),
                credential_id=99,
            ),
        )
        middleware = ResolveIdentityMiddleware(
            _StubManager({None: guard}),
            _StaticRepository(("users.view",)),
        )

        async with ScopeManager():
            await middleware.handle(web_request(), call_next)
            context = current_auth_context()

            self.assertEqual(context.abilities, frozenset({"users.view"}))
            self.assertEqual(context.credentialId, 99)


class TestAuthenticateMiddleware(TestCase):
    """Validate the middleware that rejects anonymous requests."""

    async def testAuthenticatedRequestsContinue(self) -> None:
        """Validate the happy path.

        A resolved identity reaches the controller, and the answer is
        marked as non-cacheable because it carries private data.

        Returns
        -------
        None
            No return value.
        """
        guard = _StaticGuard(
            "session",
            GuardResult(identity=_Identity(1), guard="session"),
        )
        middleware = AuthenticateMiddleware(
            _StubApp(),
            _StubManager({None: guard}),
            _StaticRepository(),
        )

        async def handled() -> PlainTextResponse:
            """Return the response expected by the middleware.

            Returns
            -------
            PlainTextResponse
                A plain-text response containing the marker ``handled``.
            """
            return PlainTextResponse("handled")

        async with ScopeManager():
            response = await middleware.handle(web_request(), handled)

            self.assertEqual(response.getBody(), b"handled")
            self.assertEqual(
                response.getHeader("cache-control"),
                ["no-store, private"],
            )

    async def testTheCacheControlHeaderCanBeDisabled(self) -> None:
        """Validate the opt-out of the non-cacheable default.

        A subclass serving public data keeps the upstream headers intact.

        Returns
        -------
        None
            No return value.
        """
        guard = _StaticGuard(
            "session",
            GuardResult(identity=_Identity(1), guard="session"),
        )
        middleware = _CacheableArea(
            _StubApp(),
            _StubManager({None: guard}),
            _StaticRepository(),
        )

        async def handled() -> PlainTextResponse:
            """Return the response expected by the middleware.

            Returns
            -------
            PlainTextResponse
                A plain-text response containing the marker ``handled``.
            """
            return PlainTextResponse("handled")

        async with ScopeManager():
            response = await middleware.handle(web_request(), handled)

            self.assertIsNone(response.getHeader("cache-control"))

    async def testGuestsRaiseAnAuthenticationError(self) -> None:
        """Validate the ``401`` path without a redirect target.

        The exception handler turns it into an unauthenticated response.

        Returns
        -------
        None
            No return value.
        """
        guard = _StaticGuard("session", None)
        middleware = AuthenticateMiddleware(
            _StubApp(),
            _StubManager({None: guard}),
            _StaticRepository(),
        )

        async with ScopeManager():
            with self.assertRaises(AuthenticationException):
                await middleware.handle(web_request(), call_next)

    async def testBrowsersAreRedirectedToTheConfiguredPage(self) -> None:
        """Validate the browser friendly rejection.

        A redirect keeps the flash data alive, unlike a raised exception.

        Returns
        -------
        None
            No return value.
        """
        guard = _StaticGuard("session", None)
        middleware = AuthenticateMiddleware(
            _StubApp("/login"),
            _StubManager({None: guard}),
            _StaticRepository(),
        )

        async with ScopeManager():
            response = await middleware.handle(web_request(), call_next)

        self.assertIsInstance(response, RedirectResponse)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.getHeader("location"), ["/login"])

    async def testJsonClientsNeverGetARedirect(self) -> None:
        """Validate the content negotiation of the rejection.

        An API client expects a status code, not a redirect.

        Returns
        -------
        None
            No return value.
        """
        guard = _StaticGuard("session", None)
        middleware = AuthenticateMiddleware(
            _StubApp("/login"),
            _StubManager({None: guard}),
            _StaticRepository(),
        )

        async with ScopeManager():
            with self.assertRaises(AuthenticationException):
                await middleware.handle(web_request(wants_json=True), call_next)

    async def testAjaxClientsNeverGetARedirect(self) -> None:
        """Validate that background requests are answered with a status.

        Following a redirect would replace the page fragment with HTML.

        Returns
        -------
        None
            No return value.
        """
        guard = _StaticGuard("session", None)
        middleware = AuthenticateMiddleware(
            _StubApp("/login"),
            _StubManager({None: guard}),
            _StaticRepository(),
        )

        async with ScopeManager():
            with self.assertRaises(AuthenticationException):
                await middleware.handle(web_request(ajax=True), call_next)

    async def testTheGuardSpecificVariantsPinTheirGuard(self) -> None:
        """Validate the ready made session and token middlewares.

        Each one must always ask for its own guard.

        Returns
        -------
        None
            No return value.
        """
        session_guard = _StaticGuard("session", None)
        token_guard = _StaticGuard("token", None)
        manager = _StubManager(
            {
                "session": session_guard,
                "token": token_guard,
            },
        )

        session_middleware = AuthenticateSessionMiddleware(
            _StubApp(),
            manager,
            _StaticRepository(),
        )
        token_middleware = AuthenticateTokenMiddleware(
            _StubApp(),
            manager,
            _StaticRepository(),
        )

        for middleware in (session_middleware, token_middleware):
            async with ScopeManager():
                with self.assertRaises(AuthenticationException):
                    await middleware.handle(web_request(), call_next)

        self.assertEqual(manager.requested, ["session", "token"])

    async def testTokenRoutesNeverRedirectToTheSessionLogin(self) -> None:
        """Return an authentication failure for token clients without Accept.

        Returns
        -------
        None
            No return value.
        """
        middleware = AuthenticateTokenMiddleware(
            _StubApp("/login"),
            _StubManager({"token": _StaticGuard("token", None)}),
            _StaticRepository(),
        )
        async with ScopeManager():
            with self.assertRaises(AuthenticationException):
                await middleware.handle(web_request(), call_next)


class TestRequirePermissionMiddleware(TestCase):
    """Validate the permission gate placed on a route."""

    async def testAllowsAnAuthorizedIdentity(self) -> None:
        """Validate the happy path of a permission gate.

        The controller runs when the permission is granted.

        Returns
        -------
        None
            No return value.
        """
        authorizer = _RecordingAuthorizer(verdict=True)
        middleware = _CanViewUsers(authorizer)

        async with ScopeManager():
            bind_auth_context(
                AuthenticationContext(identity=_Identity(), guard="session"),
            )
            self.assertEqual(
                await middleware.handle(web_request(), call_next),
                "handled",
            )

        self.assertEqual(authorizer.calls, [("canAll", ("users.view",))])

    async def testRejectsAnUnauthorizedIdentity(self) -> None:
        """Validate the ``403`` path.

        The identity is known but lacks the permission.

        Returns
        -------
        None
            No return value.
        """
        middleware = _CanViewUsers(_RecordingAuthorizer(verdict=False))

        async with ScopeManager():
            bind_auth_context(
                AuthenticationContext(identity=_Identity(), guard="session"),
            )
            with self.assertRaises(AuthorizationException):
                await middleware.handle(web_request(), call_next)

    async def testRejectsGuestsAsUnauthenticated(self) -> None:
        """Validate the ``401`` path of an authorization gate.

        A guest is not forbidden, it is simply unauthenticated.

        Returns
        -------
        None
            No return value.
        """
        middleware = _CanViewUsers(_RecordingAuthorizer(verdict=True))

        async with ScopeManager():
            with self.assertRaises(AuthenticationException):
                await middleware.handle(web_request(), call_next)

    async def testSupportsAnyOfSemantics(self) -> None:
        """Validate the alternative combination mode.

        Holding one of the listed permissions is enough.

        Returns
        -------
        None
            No return value.
        """
        authorizer = _RecordingAuthorizer(verdict=True)
        middleware = _CanManageUsers(authorizer)

        async with ScopeManager():
            bind_auth_context(
                AuthenticationContext(identity=_Identity(), guard="session"),
            )
            await middleware.handle(web_request(), call_next)

        self.assertEqual(
            authorizer.calls,
            [("canAny", ("users.view", "users.delete"))],
        )

    async def testFailsFastWhenNoPermissionIsDeclared(self) -> None:
        """Validate the guard against a misconfigured subclass.

        Silently allowing the request would be a security hole.

        Returns
        -------
        None
            No return value.
        """
        middleware = _MissingPermissions(_RecordingAuthorizer(verdict=True))

        async with ScopeManager():
            with self.assertRaises(AuthConfigurationException):
                await middleware.handle(web_request(), call_next)

    def testIsARegularMiddlewareClass(self) -> None:
        """Validate that the gate plugs into the routing pipeline.

        Only ``BaseMiddleware`` subclasses may be attached to a route.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(issubclass(_CanViewUsers, BaseMiddleware))


class TestRequireRoleMiddleware(TestCase):
    """Validate the role gate placed on a route."""

    async def testAllowsAnIdentityHoldingTheRole(self) -> None:
        """Validate the happy path of a role gate.

        Roles are evaluated through the authorizer.

        Returns
        -------
        None
            No return value.
        """
        authorizer = _RecordingAuthorizer(verdict=True)
        middleware = _MustBeAdmin(authorizer)

        async with ScopeManager():
            bind_auth_context(
                AuthenticationContext(identity=_Identity(), guard="session"),
            )
            self.assertEqual(
                await middleware.handle(web_request(), call_next),
                "handled",
            )

        self.assertEqual(authorizer.calls, [("hasRole", "admin")])

    async def testRejectsAnIdentityWithoutTheRole(self) -> None:
        """Validate the ``403`` path of a role gate.

        The controller must never run.

        Returns
        -------
        None
            No return value.
        """
        middleware = _MustBeAdmin(_RecordingAuthorizer(verdict=False))

        async with ScopeManager():
            bind_auth_context(
                AuthenticationContext(identity=_Identity(), guard="session"),
            )
            with self.assertRaises(AuthorizationException):
                await middleware.handle(web_request(), call_next)

    async def testRejectsGuestsAsUnauthenticated(self) -> None:
        """Validate that anonymous requests are answered with ``401``.

        Roles cannot be evaluated without an identity.

        Returns
        -------
        None
            No return value.
        """
        middleware = _MustBeAdmin(_RecordingAuthorizer(verdict=True))

        async with ScopeManager():
            with self.assertRaises(AuthenticationException):
                await middleware.handle(web_request(), call_next)

    async def testFailsFastWhenNoRoleIsDeclared(self) -> None:
        """Validate the guard against a misconfigured subclass.

        An empty requirement would let everything through.

        Returns
        -------
        None
            No return value.
        """
        middleware = _MissingRoles(_RecordingAuthorizer(verdict=True))

        async with ScopeManager():
            with self.assertRaises(AuthConfigurationException):
                await middleware.handle(web_request(), call_next)

    async def testRoleMembershipCannotBypassTokenRestrictions(self) -> None:
        """Require a capability gate for restricted token credentials.

        Returns
        -------
        None
            No return value.
        """
        middleware = _MustBeAdmin(_RecordingAuthorizer(verdict=True))
        async with ScopeManager():
            bind_auth_context(
                AuthenticationContext(
                    identity=_Identity(),
                    guard="token",
                    abilities=(),
                ),
            )
            with self.assertRaises(AuthorizationException):
                await middleware.handle(web_request(), call_next)


class TestRequirePolicyMiddleware(TestCase):
    """Validate the policy gate placed on a route."""

    async def testAllowsWhenThePolicyAgrees(self) -> None:
        """Validate the happy path of a policy gate.

        The ability is evaluated against the resource class.

        Returns
        -------
        None
            No return value.
        """
        authorizer = _RecordingAuthorizer(verdict=True)
        middleware = _CanCreatePosts(authorizer)

        async with ScopeManager():
            bind_auth_context(
                AuthenticationContext(identity=_Identity(), guard="session"),
            )
            self.assertEqual(
                await middleware.handle(web_request(), call_next),
                "handled",
            )

        self.assertEqual(authorizer.calls, [("allows", ("create", _Post))])

    async def testRejectsWhenThePolicyDenies(self) -> None:
        """Validate the ``403`` path of a policy gate.

        A denial must stop the pipeline.

        Returns
        -------
        None
            No return value.
        """
        middleware = _CanCreatePosts(_RecordingAuthorizer(verdict=False))

        async with ScopeManager():
            bind_auth_context(
                AuthenticationContext(identity=_Identity(), guard="session"),
            )
            with self.assertRaises(AuthorizationException):
                await middleware.handle(web_request(), call_next)

    async def testRejectsGuestsAsUnauthenticated(self) -> None:
        """Validate that anonymous requests never reach a policy.

        Policies always receive a real identity.

        Returns
        -------
        None
            No return value.
        """
        middleware = _CanCreatePosts(_RecordingAuthorizer(verdict=True))

        async with ScopeManager():
            with self.assertRaises(AuthenticationException):
                await middleware.handle(web_request(), call_next)

    async def testFailsFastWhenTheGateIsIncomplete(self) -> None:
        """Validate the guard against a misconfigured subclass.

        Both the ability and the resource are mandatory.

        Returns
        -------
        None
            No return value.
        """
        middleware = _MissingPolicy(_RecordingAuthorizer(verdict=True))

        async with ScopeManager():
            with self.assertRaises(AuthConfigurationException):
                await middleware.handle(web_request(), call_next)


class TestGuestMiddleware(TestCase):
    """Validate the guest-only routes used for login and registration."""

    async def testGuestsReachTheForm(self) -> None:
        """Continue without inventing an authenticated identity.

        Returns
        -------
        None
            No return value.
        """
        middleware = GuestMiddleware(
            _StubApp(),
            _StubManager({"session": _StaticGuard("session", None)}),
            _StaticRepository(),
        )
        async with ScopeManager():
            self.assertEqual(
                await middleware.handle(web_request(), call_next),
                "handled",
            )

    async def testAuthenticatedBrowsersLeaveTheGuestRoute(self) -> None:
        """Redirect an authenticated browser to the configured home page.

        Returns
        -------
        None
            No return value.
        """
        result = GuardResult(identity=_Identity(), guard="session")
        middleware = GuestMiddleware(
            _StubApp(home="/dashboard"),
            _StubManager({"session": _StaticGuard("session", result)}),
            _StaticRepository(),
        )
        async with ScopeManager():
            response = await middleware.handle(web_request(), call_next)
            self.assertEqual(response.getStatusCode(), 302)
            self.assertEqual(response.getHeader("location"), ["/dashboard"])

    async def testAnExplicitTargetOverridesTheConfiguredHome(self) -> None:
        """Honour the destination pinned by a subclass.

        Returns
        -------
        None
            No return value.
        """
        result = GuardResult(identity=_Identity(), guard="session")
        middleware = _BackToRoot(
            _StubApp(home="/dashboard"),
            _StubManager({"session": _StaticGuard("session", result)}),
            _StaticRepository(),
        )
        async with ScopeManager():
            response = await middleware.handle(web_request(), call_next)
            self.assertEqual(response.getHeader("location"), ["/"])

    async def testAuthenticatedJsonClientsAreForbidden(self) -> None:
        """Use 403 for a known identity denied access to a guest-only route.

        Returns
        -------
        None
            No return value.
        """
        result = GuardResult(identity=_Identity(), guard="session")
        middleware = GuestMiddleware(
            _StubApp(),
            _StubManager({"session": _StaticGuard("session", result)}),
            _StaticRepository(),
        )
        async with ScopeManager():
            with self.assertRaises(AuthorizationException):
                await middleware.handle(web_request(wants_json=True), call_next)
