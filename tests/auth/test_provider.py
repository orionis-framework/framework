# ruff: noqa: PT009, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Verify authentication service bindings, lifetimes and provider boot."""

from orionis.auth.authorization.authorizer import Authorizer
from orionis.auth.authorization.registrar import PermissionRegistrar
from orionis.auth.authorization.repository import DatabasePermissionRepository
from orionis.auth.context.context import AuthenticationContext
from orionis.auth.contracts.authorizer import IAuthorizer
from orionis.auth.contracts.context import IAuthenticationContext
from orionis.auth.contracts.identity_provider import IIdentityProvider
from orionis.auth.contracts.manager import IAuthManager
from orionis.auth.contracts.permission_repository import IPermissionRepository
from orionis.auth.contracts.session_guard import ISessionGuard
from orionis.auth.contracts.token_repository import IAccessTokenRepository
from orionis.auth.guards.session_guard import SessionGuard
from orionis.auth.guards.token_guard import TokenGuard
from orionis.auth.guards.jwt_guard import JwtGuard
from orionis.auth.jwt.codec import JwtCodec
from orionis.auth.jwt.service import JwtTokenService
from orionis.auth.contracts.jwt_tokens import IJwtTokenService
from orionis.auth.identity.provider import ModelIdentityProvider
from orionis.auth.manager import AuthManager
from orionis.auth import provider as provider_module
from orionis.auth.provider import AuthProvider
from orionis.auth.tokens.repository import AccessTokenRepository
from orionis.container.context.manager import ScopeManager
from orionis.container.providers.deferrable_provider import DeferrableProvider
from orionis.container.providers.service_provider import ServiceProvider
from orionis.foundation.application import Application
from orionis.foundation.core_providers import CORE_PROVIDERS
from orionis.support.facades.auth import Auth as AuthFacade
from orionis.test import TestCase


class _RecordingApp:
    """Record the authentication provider's container registrations."""

    __slots__ = ("scopeds", "singletons")

    def __init__(self) -> None:
        """Start with an empty registration journal.

        Returns
        -------
        None
            No return value.
        """
        self.singletons: list[tuple[type, type]] = []
        self.scopeds: list[tuple[type, type]] = []

    def scoped(self, abstract: type, concrete: type) -> bool:
        """Record a request-scoped registration.

        Parameters
        ----------
        abstract : type
            Service contract requested by the application.
        concrete : type
            Implementation registered for that contract.

        Returns
        -------
        bool
            True after recording the request-scoped binding.
        """
        self.scopeds.append((abstract, concrete))
        return True

    def config(self, key: str) -> bool:
        """Read the JWT enable flag for the provider registration fixture.

        Parameters
        ----------
        key : str
            Configuration path requested by the provider.

        Returns
        -------
        bool
            False for the default JWT enable flag.
        """
        if key != "auth.jwt.enabled":
            raise KeyError(key)
        return False

    def singleton(self, abstract: type, concrete: type) -> bool:
        """Record a singleton registration.

        Parameters
        ----------
        abstract : type
            Service contract requested by the application.
        concrete : type
            Implementation registered for that contract.

        Returns
        -------
        bool
            True after recording the singleton binding.
        """
        self.singletons.append((abstract, concrete))
        return True


class _StubFacade:
    """Provide a facade double recording how many times it was pinned."""

    __slots__ = ("pins",)

    def __init__(self) -> None:
        """Start with an empty pin counter.

        Returns
        -------
        None
            No return value.
        """
        self.pins = 0

    async def pin(self) -> None:
        """Record that the facade was pinned.

        Returns
        -------
        None
            No return value.
        """
        self.pins += 1


class TestAuthProvider(TestCase):
    """Validate how the authentication module is wired."""

    def testIsRegisteredAsACoreProvider(self) -> None:
        """Validate that the module ships enabled by default.

        Applications must not have to register it by hand.

        Returns
        -------
        None
            No return value.
        """
        self.assertIn(AuthProvider, CORE_PROVIDERS)

    def testIsAServiceProvider(self) -> None:
        """Validate the base class of the provider.

        The container only boots real service providers.

        Returns
        -------
        None
            No return value.
        """
        self.assertTrue(issubclass(AuthProvider, ServiceProvider))

    def testIsNotDeferred(self) -> None:
        """Validate that the provider boots eagerly.

        ``Auth.user()`` is synchronous, so the facade must already be
        pinned when a template or a controller reads it. A deferred
        provider would hand out a dispatcher instead.

        Returns
        -------
        None
            No return value.
        """
        self.assertFalse(issubclass(AuthProvider, DeferrableProvider))

    def testRegistersServicesWithTheirRequiredLifetimes(self) -> None:
        """Verify the provider registers shared services and request-scoped state.

        Returns
        -------
        None
            Check the JWT bindings and the scoped authentication context.
        """
        app = _RecordingApp()
        AuthProvider(app).register()

        self.assertEqual(
            app.singletons,
            [
                (IIdentityProvider, ModelIdentityProvider),
                (IPermissionRepository, DatabasePermissionRepository),
                (IAuthorizer, Authorizer),
                (PermissionRegistrar, PermissionRegistrar),
                (IAccessTokenRepository, AccessTokenRepository),
                (ISessionGuard, SessionGuard),
                (TokenGuard, TokenGuard),
                (JwtCodec, JwtCodec),
                (JwtGuard, JwtGuard),
                (IJwtTokenService, JwtTokenService),
                (IAuthManager, AuthManager),
            ],
        )
        self.assertEqual(
            app.scopeds,
            [(IAuthenticationContext, AuthenticationContext)],
        )

    def testTheFacadeAccessorMatchesTheRegisteredContract(self) -> None:
        """Validate the consistency between provider and facade.

        A mismatch would make the facade unresolvable at boot time.

        Returns
        -------
        None
            No return value.
        """
        self.assertIs(AuthFacade.getFacadeAccessor(), IAuthManager)


class TestAuthProviderBoot(TestCase):
    """Validate the boot phase of the provider."""

    def setUp(self) -> None:
        """Install a facade double for the duration of the test.

        Returns
        -------
        None
            No return value.
        """
        self._module = provider_module
        self._original = provider_module.AuthFacade
        self._facade = _StubFacade()
        self.addCleanup(setattr, self._module, "AuthFacade", self._original)
        provider_module.AuthFacade = self._facade

    async def testBootPinsTheFacade(self) -> None:
        """Validate that the facade becomes a direct passthrough.

        Without pinning, every ``Auth`` attribute access would build a
        deferred dispatcher and break the synchronous API.

        Returns
        -------
        None
            No return value.
        """
        await AuthProvider(_RecordingApp()).boot()
        self.assertEqual(self._facade.pins, 1)


class TestAuthFacadeInABootedApplication(TestCase):
    """Validate the facade as the running application exposes it."""

    def testTheFacadeIsPinnedAfterStartup(self) -> None:
        """Validate that the eager provider ran during boot.

        These assertions only hold inside a booted runtime, which is
        exactly the environment the test runner provides.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsNotNone(AuthFacade._pinned_instance)

    def testTheFacadeAnswersSynchronously(self) -> None:
        """Validate the synchronous surface used by templates.

        ``Auth.check()`` must return a boolean, never a dispatcher.

        Returns
        -------
        None
            No return value.
        """
        self.assertIsInstance(AuthFacade.check(), bool)
        self.assertIsInstance(AuthFacade.guest(), bool)
        self.assertIsNone(AuthFacade.user())

    async def testContextInjectionIsScopedEvenBeforeAuthentication(self) -> None:
        """Resolve the authentication context through the real container.

        Validates the scoped binding: one guest context per request, and
        never the same instance across two scopes.

        Returns
        -------
        None
            No return value.
        """
        app = Application()
        async with ScopeManager():
            first = await app.make(IAuthenticationContext)
            self.assertIs(first, await app.make(IAuthenticationContext))
            self.assertTrue(first.isGuest)
        async with ScopeManager():
            second = await app.make(IAuthenticationContext)
            self.assertIsNot(first, second)
            self.assertTrue(second.isGuest)
