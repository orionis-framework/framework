# ruff: noqa: TC001
# Resolve public middleware, context, and injection annotations at runtime.
"""Bind a guard-specific identity or guest context to the current request."""

from typing import ClassVar
from orionis.auth.context.context import AuthenticationContext
from orionis.auth.context.functions import (
    authentication_lock,
    bind_auth_context,
    current_auth_context,
)
from orionis.auth.contracts.manager import IAuthManager
from orionis.auth.contracts.permission_repository import IPermissionRepository
from orionis.auth.exceptions import AuthenticationException
from orionis.auth.remember import apply_remember_cookie
from orionis.foundation.config.auth.enums.guards import Guards
from orionis.http.middleware import BaseMiddleware
from orionis.auth.contracts.context import IAuthenticationContext
from orionis.http.layer.contracts.middleware import NextCallable
from orionis.http.request import Request
from orionis.http.responses import Response


class ResolveIdentityMiddleware(BaseMiddleware):
    """
    Resolve the selected guard while allowing anonymous requests to continue.

    The HTTP kernel selects session authentication on web routes and the
    configured bearer guard on API routes. Subclasses can pin the guard.
    Repeated resolution reuses the existing context, including a guest.
    Authenticated requests and requests assigned to JWT retain their guard.
    """

    __slots__ = ("_manager", "_permissions")
    """Declare the instance attribute slots reserved by this class."""

    # An unpinned middleware reuses the request guard. Before any resolution,
    # ``None`` falls back to the configured default guard.
    guard: ClassVar[str | None] = None
    """
    An unpinned middleware reuses the request guard. Before any resolution, ``None``
    falls back to the configured default guard.
    """

    def __init__(
        self,
        manager: IAuthManager,
        permissions: IPermissionRepository,
    ) -> None:
        """
        Initialise the middleware with its collaborators.

        Parameters
        ----------
        manager : orionis.auth.contracts.IAuthManager
            Manager exposing the configured guards.
        permissions : orionis.auth.contracts.IPermissionRepository
            Source the authorization snapshot is built from.

        Returns
        -------
        None
            No return value.
        """
        self._manager = manager
        """Manager exposing the configured guards."""
        self._permissions = permissions
        """Source the authorization snapshot is built from."""

    async def handle(
        self,
        request: Request,
        call_next: NextCallable,
    ) -> Response:
        """
        Bind the authentication context and continue the pipeline.

        Parameters
        ----------
        request : orionis.http.Request
            Incoming HTTP request.
        call_next : orionis.http.NextCallable
            Callable advancing to the next layer.

        Returns
        -------
        orionis.http.Response
            Response produced by the rest of the pipeline.
        """
        await self._establish(request)
        return await call_next()

    async def _establish(self, request: Request) -> IAuthenticationContext:
        """
        Resolve the selected guard and bind its identity to the request scope.

        The context is stored in the container scope opened by the HTTP
        kernel, never on this middleware: instances are shared by every
        concurrent request.

        Parameters
        ----------
        request : orionis.http.Request
            Incoming HTTP request.

        Returns
        -------
        orionis.auth.contracts.IAuthenticationContext
            Context bound for the rest of the request.

        Raises
        ------
        orionis.auth.AuthenticationException
            If a request switches an authenticated context or switches to or from JWT.
        """
        async with authentication_lock():
            context = current_auth_context()
            guard = self._manager.guard(self.guard or context.guard)
            if context.guard == guard.name:
                return context
            if context.isAuthenticated:
                error_msg = "An authenticated request cannot switch guards."
                raise AuthenticationException(error_msg)
            if context.guard is not None and Guards.JWT.value in (
                context.guard,
                guard.name,
            ):
                error_msg = "A request using JWT cannot switch guards."
                raise AuthenticationException(error_msg)
            result = await guard.resolve(request)

            if result is None:
                context = AuthenticationContext(guard=guard.name)
            else:
                context = AuthenticationContext(
                    identity=result.identity,
                    guard=result.guard,
                    abilities=result.abilities,
                    repository=self._permissions,
                    credential_id=result.credential_id,
                )

            bind_auth_context(context)
            return context


class ResolveSessionIdentityMiddleware(ResolveIdentityMiddleware):
    """Resolve a web identity from the session without requiring a login."""

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    guard: ClassVar[str | None] = Guards.SESSION.value

    async def handle(self, request: Request, call_next: NextCallable) -> Response:
        """
        Resolve the session and apply queued cookie changes.

        Parameters
        ----------
        request : orionis.http.Request
            Incoming HTTP request carrying the session.
        call_next : orionis.http.NextCallable
            Callable advancing to the next layer in the request pipeline.

        Returns
        -------
        orionis.http.Response
            Response produced by the remaining pipeline, with any queued
            remember-cookie changes applied.
        """
        result = await super().handle(request, call_next)
        apply_remember_cookie(request, result)
        return result


class ResolveTokenIdentityMiddleware(ResolveIdentityMiddleware):
    """Resolve an API identity from a Bearer token while allowing guests."""

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    guard: ClassVar[str | None] = Guards.TOKEN.value


class ResolveJwtIdentityMiddleware(ResolveIdentityMiddleware):
    """Resolve an access JWT while permitting requests without credentials."""

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    guard: ClassVar[str | None] = Guards.JWT.value
    """Select the JWT guard without trying other bearer mechanisms."""
