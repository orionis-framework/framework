# ruff: noqa: PYI021
# Keep public facade methods documented alongside their static signatures.
"""Declare the typed facade for the authentication manager."""

from collections.abc import Iterable, Mapping
from datetime import datetime
from orionis.auth.contracts.authenticatable import IAuthenticatable
from orionis.auth.contracts.authorizable import IAuthorizable
from orionis.auth.contracts.context import IAuthenticationContext
from orionis.auth.contracts.guard import IGuard
from orionis.auth.contracts.manager import IAuthManager
from orionis.auth.contracts.policy import IPolicy
from orionis.auth.contracts.snapshot import IAuthorizationSnapshot
from orionis.auth.entities.new_access_token import NewAccessToken
from orionis.container.facades.facade import Facade

class Auth(Facade):
    """Authenticate identities and check permissions in the active request."""

    @classmethod
    def getFacadeAccessor(cls) -> type[IAuthManager]:
        """Return the container key for the authentication manager.

        Returns
        -------
        type[IAuthManager]
            The ``IAuthManager`` interface registered with the application.
        """

    @classmethod
    async def resolve(cls, *args: object, **kwargs: object) -> IAuthManager:
        """Resolve the authentication manager from the application container.

        Parameters
        ----------
        *args : object
            Positional arguments passed to the container when resolving the service.
        **kwargs : object
            Named arguments passed to the container when resolving the service.

        Returns
        -------
        IAuthManager
            The authentication manager bound to the active application.
        """

    @classmethod
    def context(cls) -> IAuthenticationContext:
        """Return the authentication context of the current request.

        Returns
        -------
        IAuthenticationContext
            Context bound to the active scope, or the shared guest context outside a
            request.
        """

    @classmethod
    def user(cls) -> IAuthenticatable | None:
        """Return the identity authenticated for the current request.

        Returns
        -------
        IAuthenticatable | None
            Authenticated identity, or ``None`` for a guest request.
        """

    @classmethod
    def identifier(cls) -> object | None:
        """Return the identifier of the authenticated identity.

        Returns
        -------
        object | None
            Identifier of the identity, or ``None`` for a guest request.
        """

    @classmethod
    def check(cls) -> bool:
        """Report whether the current request is authenticated.

        Returns
        -------
        bool
            True when an identity was resolved by a guard.
        """

    @classmethod
    def guest(cls) -> bool:
        """Report whether the current request is anonymous.

        Returns
        -------
        bool
            True when no identity backs the request.
        """

    @classmethod
    def guard(cls, name: str | None = None) -> IGuard:
        """Return a configured guard by name.

        Parameters
        ----------
        name : str | None, optional
            Guard name. ``None`` selects the configured default guard.

        Returns
        -------
        IGuard
            Guard registered under the requested name.
        """

    @classmethod
    async def attempt(
        cls,
        credentials: Mapping[str, object],
        *,
        remember: bool = False,
    ) -> bool:
        """Authenticate the current request from submitted credentials.

        Parameters
        ----------
        credentials : Mapping[str, object]
            Submitted credentials, typically username and password.
        remember : bool, optional
            Persist a revocable credential for later browser sessions.

        Returns
        -------
        bool
            True when the credentials matched and the session started.
        """

    @classmethod
    async def login(cls, identity: IAuthenticatable) -> None:
        """Authenticate an identity without verifying credentials.

        Parameters
        ----------
        identity : IAuthenticatable
            Identity to remember for subsequent requests.

        Returns
        -------
        None
            The current request now uses the supplied identity.
        """

    @classmethod
    async def logout(cls) -> None:
        """Drop the authenticated state of the current request.

        Returns
        -------
        None
            The request continues without an authenticated identity.
        """

    @classmethod
    async def authorization(cls) -> IAuthorizationSnapshot:
        """Return the effective authorization snapshot of the request.

        Returns
        -------
        IAuthorizationSnapshot
            Immutable view of permissions, roles and token abilities.
        """

    @classmethod
    async def can(cls, permission: str) -> bool:
        """Report whether the current request grants a permission.

        Parameters
        ----------
        permission : str
            Permission name to evaluate.

        Returns
        -------
        bool
            True when the permission is granted.
        """

    @classmethod
    async def cannot(cls, permission: str) -> bool:
        """Report whether the current request lacks a permission.

        Parameters
        ----------
        permission : str
            Permission name to evaluate.

        Returns
        -------
        bool
            True when the permission is not granted.
        """

    @classmethod
    async def canAny(cls, permissions: Iterable[str]) -> bool:
        """Report whether at least one permission is granted.

        Parameters
        ----------
        permissions : Iterable[str]
            Permission names to evaluate.

        Returns
        -------
        bool
            True when at least one permission is granted.
        """

    @classmethod
    async def canAll(cls, permissions: Iterable[str]) -> bool:
        """Report whether every permission is granted.

        Parameters
        ----------
        permissions : Iterable[str]
            Permission names to evaluate.

        Returns
        -------
        bool
            True when every permission is granted.
        """

    @classmethod
    async def hasRole(cls, role: str) -> bool:
        """Report whether the identity owns a role.

        Parameters
        ----------
        role : str
            Role name to evaluate.

        Returns
        -------
        bool
            True when the role is assigned to the identity.
        """

    @classmethod
    async def authorize(cls, permission: str) -> None:
        """Require a permission or abort the current operation.

        Parameters
        ----------
        permission : str
            Permission name to require.

        Returns
        -------
        None
            Execution continues only when the permission is granted.
        """

    @classmethod
    async def allows(cls, ability: str, resource: object) -> bool:
        """Evaluate a policy ability against a resource.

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

    @classmethod
    async def denies(cls, ability: str, resource: object) -> bool:
        """Report whether a policy ability is denied for a resource.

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

    @classmethod
    async def authorizeResource(cls, ability: str, resource: object) -> None:
        """Require a policy ability or abort the current operation.

        Parameters
        ----------
        ability : str
            Ability declared by the policy of the resource.
        resource : object
            Resource instance, or the resource class.

        Returns
        -------
        None
            Execution continues only when the policy allows this operation.
        """

    @classmethod
    def registerPolicy(cls, resource: type, policy: type[IPolicy]) -> None:
        """Bind a policy class to a resource type.

        Parameters
        ----------
        resource : type
            Resource class protected by the policy.
        policy : type[IPolicy]
            Policy class implementing the abilities.

        Returns
        -------
        None
            Subsequent checks for this resource use the registered policy.
        """

    @classmethod
    async def createToken(
        cls,
        name: str,
        *,
        tokenable: IAuthorizable | None = None,
        abilities: Iterable[str] | None = None,
        expires_at: datetime | None = None,
    ) -> NewAccessToken:
        """Issue a personal access token.

        Parameters
        ----------
        name : str
            Human readable label describing the token.
        tokenable : IAuthorizable | None, optional
            Identity owning the token. ``None`` uses the identity authenticated for
            the current request.
        abilities : Iterable[str] | None, optional
            Abilities the token may use. ``None`` keeps the full authorization of
            the identity.
        expires_at : datetime | None, optional
            Moment the token stops being accepted.

        Returns
        -------
        NewAccessToken
            Stored token metadata plus its plain text value.
        """

    @classmethod
    async def revokeCurrentToken(cls) -> bool:
        """Revoke the personal access token that authenticated the current request.

        Returns
        -------
        bool
            True when a PAT was revoked, or False for an anonymous or session
            request.
        """
