# ruff: noqa: PLR0913, TC001, TC003
# Retain the injected collaborators and concrete public runtime annotations.
"""Expose authentication and authorization to application code."""

from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import cast
from orionis.auth.context.context import AuthenticationContext
from orionis.auth.context.functions import (
    authentication_lock,
    bind_auth_context,
    current_auth_context,
)
from orionis.auth.contracts.authorizable import IAuthorizable
from orionis.auth.contracts.authenticatable import IAuthenticatable
from orionis.auth.contracts.authorizer import IAuthorizer
from orionis.auth.contracts.context import IAuthenticationContext
from orionis.auth.contracts.guard import IGuard
from orionis.auth.contracts.manager import IAuthManager
from orionis.auth.contracts.permission_repository import IPermissionRepository
from orionis.auth.contracts.policy import IPolicy
from orionis.auth.contracts.session_guard import ISessionGuard
from orionis.auth.contracts.snapshot import IAuthorizationSnapshot
from orionis.auth.contracts.token_repository import IAccessTokenRepository
from orionis.auth.entities.new_access_token import NewAccessToken
from orionis.auth.exceptions import (
    AuthConfigurationException,
    AuthException,
    AuthenticationException,
    AuthorizationException,
    GuardNotFoundException,
)
from orionis.auth.guards.token_guard import TokenGuard
from orionis.container.context.manager import ScopeManager
from orionis.container.context.scope import ScopedContext
from orionis.foundation.contracts.application import IApplication
from orionis.http.request import Request

_UNAUTHENTICATED = "Unauthenticated."
"""Describe the absence of a current authenticated identity."""


class AuthManager(IAuthManager):
    """
    Resolve authentication guards and delegate authorization for the request.

    The session and personal token guards are available at construction.
    Providers may register additional named guards during boot. Each request
    stores its authenticated identity in the current container scope.
    """

    __slots__ = (
        "__authorizer",
        "__default_guard",
        "__guards",
        "__permissions",
        "__session_guard",
        "__token_guard_name",
        "__tokens",
    )
    """Declare the instance attribute slots reserved by this class."""

    def __init__(
        self,
        app: IApplication,
        authorizer: IAuthorizer,
        permissions: IPermissionRepository,
        session_guard: ISessionGuard,
        token_guard: TokenGuard,
        tokens: IAccessTokenRepository,
    ) -> None:
        """
        Register the session and personal token guards with their shared services.

        Parameters
        ----------
        app : orionis.IApplication
            Application exposing the ``auth`` configuration.
        authorizer : orionis.auth.contracts.IAuthorizer
            Component answering permission, role and policy questions.
        permissions : orionis.auth.contracts.IPermissionRepository
            Source the authorization snapshot is built from.
        session_guard : orionis.auth.contracts.ISessionGuard
            Guard backing web authentication.
        token_guard : orionis.auth.guards.TokenGuard
            Guard backing personal access token authentication.
        tokens : orionis.auth.contracts.IAccessTokenRepository
            Store used to issue and revoke personal access tokens.

        Returns
        -------
        None
            No return value.
        """
        self.__authorizer = authorizer
        """Component answering permission, role and policy questions."""
        self.__permissions = permissions
        """Source the authorization snapshot is built from."""
        self.__tokens = tokens
        """Store used to issue and revoke personal access tokens."""
        self.__session_guard = session_guard
        """Guard backing web authentication."""
        self.__token_guard_name = token_guard.name
        """Identify the guard whose credentials belong to the personal token store."""

        # Register the configured guard classes by name.
        self.__guards: dict[str, IGuard] = {
            session_guard.name: session_guard,
            self.__token_guard_name: token_guard,
        }
        """Register the configured guard classes by name."""
        self.__default_guard = cast(
            "str",
            app.config("auth.default") or session_guard.name,
        )
        """Name the guard selected when the caller supplies no override."""

    # ── Authentication state ──────────────────────────────────────────

    def context(self) -> IAuthenticationContext:
        """
        Return the authentication context of the current request.

        Returns
        -------
        orionis.auth.contracts.IAuthenticationContext
            Context bound to the active scope, or the shared guest
            context outside a request.
        """
        return current_auth_context()

    def user(self) -> IAuthenticatable | None:
        """
        Return the identity authenticated for the current request.

        Returns
        -------
        orionis.auth.contracts.IAuthenticatable | None
            Authenticated identity, or ``None`` for a guest request.
        """
        return current_auth_context().identity

    def identifier(self) -> object | None:
        """
        Return the identifier of the authenticated identity.

        Returns
        -------
        object | None
            Identifier of the identity, or ``None`` for a guest request.
        """
        return current_auth_context().identifier()

    def check(self) -> bool:
        """
        Report whether the current request is authenticated.

        Returns
        -------
        bool
            True when an identity was resolved by a guard.
        """
        return current_auth_context().isAuthenticated

    def guest(self) -> bool:
        """
        Report whether the current request is anonymous.

        Returns
        -------
        bool
            True when no identity backs the request.
        """
        return current_auth_context().isGuest

    def guard(self, name: str | None = None) -> IGuard:
        """
        Return a configured guard by name.

        Parameters
        ----------
        name : str | None, optional
            Guard name. ``None`` selects the configured default guard.

        Returns
        -------
        orionis.auth.contracts.IGuard
            Guard registered under the requested name.

        Raises
        ------
        orionis.auth.GuardNotFoundException
            When no guard is registered under the given name.
        """
        key = name or self.__default_guard
        guard = self.__guards.get(key)
        if guard is None:
            error_msg = (
                f"Authentication guard '{key}' is not registered. "
                f"Available guards: {sorted(self.__guards)!s}."
            )
            raise GuardNotFoundException(error_msg)
        return guard

    def registerGuard(self, guard: IGuard) -> None:
        """
        Register a guard by name and allow repeat registration of the same instance.

        Parameters
        ----------
        guard : orionis.auth.contracts.IGuard
            Stateless guard to share across request scopes.

        Returns
        -------
        None
            The manager resolves the guard by its declared name.

        Raises
        ------
        orionis.auth.AuthConfigurationException
            When another guard already owns the same name.
        """
        if self.__guards.setdefault(guard.name, guard) is not guard:
            message = f"Authentication guard '{guard.name}' is already registered."
            raise AuthConfigurationException(message)

    # ── Session lifecycle ─────────────────────────────────────────────

    async def attempt(
        self,
        credentials: Mapping[str, object],
        *,
        remember: bool = False,
    ) -> bool:
        """
        Authenticate the current request from submitted credentials.

        Credential based login is a session operation, so it always runs
        through the session guard regardless of the default guard.

        Parameters
        ----------
        credentials : collections.abc.Mapping[str, object]
            Submitted credentials, typically username and password.
        remember : bool, optional
            Persist a revocable credential for later browser sessions.

        Returns
        -------
        bool
            True when the credentials matched and the session started.
        """
        async with authentication_lock():
            request = self.__request()
            identity = await self.__session_guard.attempt(
                request,
                credentials,
                remember=remember,
            )
            if identity is None:
                return False

            self.__rebind(identity, self.__session_guard.name)
            return True

    async def login(self, identity: IAuthenticatable) -> None:
        """
        Authenticate an identity without verifying credentials.

        Parameters
        ----------
        identity : orionis.auth.contracts.IAuthenticatable
            Identity to remember for subsequent requests.

        Returns
        -------
        None
            No return value.
        """
        async with authentication_lock():
            request = self.__request()
            self.__session_guard.login(request, identity)
            self.__rebind(identity, self.__session_guard.name)

    async def logout(self) -> None:
        """
        Drop the authenticated state of the current request.

        Returns
        -------
        None
            No return value.
        """
        async with authentication_lock():
            request = self.__request()
            await self.__session_guard.logout(request)
            bind_auth_context(AuthenticationContext(guard=self.__session_guard.name))

    # ── Authorization ─────────────────────────────────────────────────

    async def authorization(self) -> IAuthorizationSnapshot:
        """
        Return the effective authorization snapshot of the request.

        Returns
        -------
        orionis.auth.contracts.IAuthorizationSnapshot
            Immutable view of permissions, roles and token abilities.
        """
        return await current_auth_context().authorization()

    async def can(self, permission: str) -> bool:
        """
        Report whether the current request grants a permission.

        Parameters
        ----------
        permission : str
            Permission name to evaluate.

        Returns
        -------
        bool
            True when the permission is granted.
        """
        return await self.__authorizer.can(current_auth_context(), permission)

    async def cannot(self, permission: str) -> bool:
        """
        Report whether the current request lacks a permission.

        Parameters
        ----------
        permission : str
            Permission name to evaluate.

        Returns
        -------
        bool
            True when the permission is not granted.
        """
        granted = await self.can(permission)
        return not granted

    async def canAny(self, permissions: Iterable[str]) -> bool:
        """
        Report whether at least one permission is granted.

        Parameters
        ----------
        permissions : collections.abc.Iterable[str]
            Permission names to evaluate.

        Returns
        -------
        bool
            True when at least one permission is granted.
        """
        return await self.__authorizer.canAny(
            current_auth_context(),
            permissions,
        )

    async def canAll(self, permissions: Iterable[str]) -> bool:
        """
        Report whether every permission is granted.

        Parameters
        ----------
        permissions : collections.abc.Iterable[str]
            Permission names to evaluate.

        Returns
        -------
        bool
            True when every permission is granted.
        """
        return await self.__authorizer.canAll(
            current_auth_context(),
            permissions,
        )

    async def hasRole(self, role: str) -> bool:
        """
        Report whether the identity owns a role.

        Parameters
        ----------
        role : str
            Role name to evaluate.

        Returns
        -------
        bool
            True when the role is assigned to the identity.
        """
        return await self.__authorizer.hasRole(current_auth_context(), role)

    async def authorize(self, permission: str) -> None:
        """
        Require a permission or abort the current operation.

        Parameters
        ----------
        permission : str
            Permission name to require.

        Returns
        -------
        None
            No return value.

        Raises
        ------
        orionis.auth.AuthenticationException
            When the request carries no authenticated identity.
        orionis.auth.AuthorizationException
            When the identity is authenticated but lacks the permission.
        """
        context = current_auth_context()
        if context.isGuest:
            error_msg = _UNAUTHENTICATED
            raise AuthenticationException(error_msg)

        granted = await self.__authorizer.can(context, permission)
        if not granted:
            error_msg = "This action is unauthorized."
            raise AuthorizationException(error_msg)

    async def allows(self, ability: str, resource: object) -> bool:
        """
        Evaluate a policy ability against a resource.

        Parameters
        ----------
        ability : str
            Ability declared by the policy of the resource.
        resource : object
            Resource instance, or the resource class.

        Returns
        -------
        bool
            True when the policy allows the operation.
        """
        return await self.__authorizer.allows(
            current_auth_context(),
            ability,
            resource,
        )

    async def denies(self, ability: str, resource: object) -> bool:
        """
        Report whether a policy ability is denied for a resource.

        Parameters
        ----------
        ability : str
            Ability declared by the policy of the resource.
        resource : object
            Resource instance, or the resource class.

        Returns
        -------
        bool
            True when the policy denies the operation.
        """
        allowed = await self.allows(ability, resource)
        return not allowed

    async def authorizeResource(self, ability: str, resource: object) -> None:
        """
        Require a policy ability or abort the current operation.

        Parameters
        ----------
        ability : str
            Ability declared by the policy of the resource.
        resource : object
            Resource instance, or the resource class.

        Returns
        -------
        None
            No return value.

        Raises
        ------
        orionis.auth.AuthenticationException
            When the request carries no authenticated identity.
        orionis.auth.AuthorizationException
            When the policy denies the operation.
        """
        context = current_auth_context()
        if context.isGuest:
            error_msg = _UNAUTHENTICATED
            raise AuthenticationException(error_msg)

        allowed = await self.__authorizer.allows(context, ability, resource)
        if not allowed:
            error_msg = "This action is unauthorized."
            raise AuthorizationException(error_msg)

    def registerPolicy(self, resource: type, policy: type[IPolicy]) -> None:
        """
        Bind a policy class to a resource type.

        Parameters
        ----------
        resource : type
            Resource class protected by the policy.
        policy : type[orionis.auth.contracts.IPolicy]
            Policy class implementing the abilities.

        Returns
        -------
        None
            No return value.
        """
        self.__authorizer.registerPolicy(resource, policy)

    # ── Personal access tokens ────────────────────────────────────────

    async def createToken(
        self,
        name: str,
        *,
        tokenable: IAuthorizable | None = None,
        abilities: Iterable[str] | None = None,
        expires_at: datetime | None = None,
    ) -> NewAccessToken:
        """
        Issue a personal access token.

        Parameters
        ----------
        name : str
            Human readable label describing the token.
        tokenable : orionis.auth.contracts.IAuthorizable | None, optional
            Identity owning the token. ``None`` uses the identity
            authenticated for the current request.
        abilities : collections.abc.Iterable[str] | None, optional
            Abilities the token may use. ``None`` keeps the full
            authorization of the identity.
        expires_at : datetime.datetime | None, optional
            Moment the token stops being accepted.

        Returns
        -------
        orionis.auth.entities.NewAccessToken
            Stored token metadata plus its plain text value.

        Raises
        ------
        orionis.auth.AuthenticationException
            When no identity is available to own the token.
        orionis.auth.AuthorizationException
            When a token-authenticated request tries to issue another token.
        orionis.auth.AuthException
            When the identity cannot own tokens because it does not
            implement :class:`orionis.auth.contracts.IAuthorizable`.
        """
        context = current_auth_context()
        if context.credentialId is not None:
            error_msg = "Token authentication cannot issue personal access tokens."
            raise AuthorizationException(error_msg)
        owner = tokenable if tokenable is not None else context.identity
        if owner is None:
            error_msg = _UNAUTHENTICATED
            raise AuthenticationException(error_msg)

        if not isinstance(owner, IAuthorizable):
            error_msg = (
                "Personal access tokens require an identity implementing IAuthorizable."
            )
            raise AuthException(error_msg)

        return await self.__tokens.create(
            owner,
            name,
            abilities=abilities,
            expires_at=expires_at,
        )

    async def revokeCurrentToken(self) -> bool:
        """
        Revoke the personal access token that authenticated the current request.

        Returns
        -------
        bool
            True when a PAT was revoked, or False for an anonymous or session request.

        Raises
        ------
        orionis.auth.AuthException
            When the credential belongs to another guard, including JWT.
        """
        context = current_auth_context()
        if context.credentialId is None:
            return False
        async with authentication_lock():
            credential = context.credentialId
            if current_auth_context() is not context or credential is None:
                return False
            if context.guard != self.__token_guard_name:
                error_msg = "Only personal access tokens can be revoked by this method."
                raise AuthException(error_msg)
            revoked = await self.__tokens.revoke(credential)
            bind_auth_context(AuthenticationContext(guard=context.guard))
            return revoked

    # ── Internals ─────────────────────────────────────────────────────

    def __rebind(self, identity: IAuthenticatable, guard: str) -> None:
        """
        Bind a freshly authenticated identity to the current scope.

        Parameters
        ----------
        identity : orionis.auth.contracts.IAuthenticatable
            Identity that just authenticated.
        guard : str
            Name of the guard that authenticated it.

        Returns
        -------
        None
            No return value.
        """
        bind_auth_context(
            AuthenticationContext(
                identity=identity,
                guard=guard,
                repository=self.__permissions,
            ),
        )

    @staticmethod
    def __request() -> Request:
        """
        Return the request bound to the current container scope.

        Returns
        -------
        orionis.http.Request
            Request being handled right now.

        Raises
        ------
        orionis.auth.AuthException
            If the active container scope has no HTTP request.
        """
        scope = ScopedContext.getCurrentScope()
        if isinstance(scope, ScopeManager) and scope.isActive:
            request = scope[Request]
            if request is not None:
                return cast("Request", request)

        error_msg = (
            "No active HTTP request. Session authentication can only be "
            "performed while handling a request."
        )
        raise AuthException(error_msg)
