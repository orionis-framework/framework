"""Register authentication services and bind the Auth facade."""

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
from orionis.auth.contracts.jwt_tokens import IJwtTokenService
from orionis.auth.guards.session_guard import SessionGuard
from orionis.auth.guards.token_guard import TokenGuard
from orionis.auth.guards.jwt_guard import JwtGuard
from orionis.auth.jwt.codec import JwtCodec
from orionis.auth.jwt.service import JwtTokenService
from orionis.auth.identity.provider import ModelIdentityProvider
from orionis.auth.manager import AuthManager
from orionis.auth.tokens.repository import AccessTokenRepository
from orionis.container.providers.service_provider import ServiceProvider
from orionis.support.facades.auth import Auth as AuthFacade


class AuthProvider(ServiceProvider):
    """
    Register authentication collaborators and initialize the Auth facade eagerly.

    Pinning the facade during boot makes synchronous identity lookups available
    to controllers and templates.
    """

    def register(self) -> None:
        """
        Bind shared authentication services and the request-scoped identity context.

        Register the JWT services for lazy resolution alongside the session and
        personal token guards. Only an enabled profile loads JWT verification keys.

        Returns
        -------
        None
            Register service factories with the application container.
        """
        # Identity resolution and password verification.
        self.app.scoped(IAuthenticationContext, AuthenticationContext)
        self.app.singleton(IIdentityProvider, ModelIdentityProvider)

        # Authorization sources.
        self.app.singleton(IPermissionRepository, DatabasePermissionRepository)
        self.app.singleton(IAuthorizer, Authorizer)
        self.app.singleton(PermissionRegistrar, PermissionRegistrar)

        # Credentials.
        self.app.singleton(IAccessTokenRepository, AccessTokenRepository)
        self.app.singleton(ISessionGuard, SessionGuard)
        self.app.singleton(TokenGuard, TokenGuard)
        self.app.singleton(JwtCodec, JwtCodec)
        self.app.singleton(JwtGuard, JwtGuard)
        self.app.singleton(IJwtTokenService, JwtTokenService)

        # Public entry point backing the ``Auth`` facade.
        self.app.singleton(IAuthManager, AuthManager)

    async def boot(self) -> None:
        """
        Register the enabled JWT guard with the native manager and pin the Auth facade.

        Returns
        -------
        None
            Make the configured authentication manager available to the facade.

        Raises
        ------
        orionis.auth.AuthConfigurationException
            If JWT key material is invalid or another guard already owns its name.
        """
        if self.app.config("auth.jwt.enabled"):
            jwt_guard = await self.app.make(JwtGuard)
            manager = await self.app.make(IAuthManager)
            if isinstance(manager, AuthManager):
                manager.registerGuard(jwt_guard)
        await AuthFacade.pin()
