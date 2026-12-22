# ruff: noqa: TC001
# Resolve public middleware and injection annotations at runtime.
"""Require authentication with the current, session, personal token or JWT guard."""

from typing import ClassVar
from orionis.auth.context.functions import current_auth_context
from orionis.auth.contracts.manager import IAuthManager
from orionis.auth.contracts.permission_repository import IPermissionRepository
from orionis.auth.exceptions import AuthenticationException
from orionis.auth.middleware.resolve_identity import ResolveIdentityMiddleware
from orionis.foundation.config.auth.enums.guards import Guards
from orionis.foundation.contracts.application import IApplication
from orionis.http.responses import RedirectResponse
from orionis.http.layer.contracts.middleware import NextCallable
from orionis.http.request import Request
from orionis.http.responses import Response

# Status used when a browser is sent to the login page instead of
# receiving the plain 401 error document.
_REDIRECT_STATUS: int = 302
"""
Status used when a browser is sent to the login page instead of receiving the plain
401 error document.
"""


class AuthenticateMiddleware(ResolveIdentityMiddleware):
    """
    Require an authenticated identity before reaching the controller.

    Guests never reach the route handler. Browsers are redirected to the
    page declared in ``auth.session.redirect_to`` when one is configured,
    and every other client receives a ``401`` response produced by the
    standard exception handler.

    With no explicit guard, reuse the identity established by the kernel.
    Outside that pipeline, fall back to the configured default guard.

    Responses of protected routes are marked as non-cacheable. Subclasses
    opt out by setting ``cache_control`` to ``None``.
    """

    __slots__ = ("_redirect_to",)
    """Declare the instance attribute slots reserved by this class."""

    # Cache-Control applied to every answer of a protected route.
    cache_control: ClassVar[str | None] = "no-store, private"
    """Cache-Control applied to every answer of a protected route."""

    def __init__(
        self,
        app: IApplication,
        manager: IAuthManager,
        permissions: IPermissionRepository,
    ) -> None:
        """
        Initialise the middleware with its collaborators.

        Parameters
        ----------
        app : orionis.IApplication
            Application exposing the ``auth.session`` configuration.
        manager : orionis.auth.contracts.IAuthManager
            Manager exposing the configured guards.
        permissions : orionis.auth.contracts.IPermissionRepository
            Source the authorization snapshot is built from.

        Returns
        -------
        None
            No return value.
        """
        super().__init__(manager, permissions)
        self._redirect_to: str | None = app.config("auth.session.redirect_to")
        """Redirect to produced by ``app.config``."""

    async def handle(
        self,
        request: Request,
        call_next: NextCallable,
    ) -> Response:
        """
        Reject anonymous requests and continue authenticated ones.

        Parameters
        ----------
        request : orionis.http.Request
            Incoming HTTP request.
        call_next : orionis.http.NextCallable
            Callable advancing to the next layer.

        Returns
        -------
        orionis.http.Response
            Response produced by the rest of the pipeline, or a redirect
            to the login page for anonymous browser requests.

        Raises
        ------
        orionis.auth.AuthenticationException
            When no identity backs the request and no redirect target is
            configured for browsers.
        """
        context = await self._establish(request)
        if context.isGuest:
            response = self._unauthenticated(request)
        else:
            response = await call_next()

        cache_control = self.cache_control
        if cache_control:
            response.setHeader("Cache-Control", cache_control)
        return response

    def _browserRequest(self, request: Request) -> bool:
        """
        Select the browser challenge independently of the identity check.

        Parameters
        ----------
        request : Request
            Incoming HTTP request being processed.

        Returns
        -------
        bool
            Whether a missing identity should lead to the configured login page.
        """
        return not (request.wantsJson() or request.isAjax())

    def _unauthenticated(self, request: Request) -> Response:
        """
        Build the answer given to an anonymous request.

        Parameters
        ----------
        request : orionis.http.Request
            Incoming HTTP request.

        Returns
        -------
        orionis.http.Response
            Redirect to the configured login page.

        Raises
        ------
        orionis.auth.AuthenticationException
            When the client expects a machine readable answer, or no
            redirect target is configured. The exception is translated
            into a ``401`` response by the framework exception handler.
        """
        redirect_to = self._redirect_to
        if (
            current_auth_context().guard == Guards.SESSION.value
            and redirect_to
            and self._browserRequest(request)
        ):
            return RedirectResponse(
                url=redirect_to,
                status_code=_REDIRECT_STATUS,
            )

        error_msg = "Unauthenticated."
        raise AuthenticationException(error_msg)


class AuthenticateSessionMiddleware(AuthenticateMiddleware):
    """Require an identity authenticated through the HTTP session."""

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    guard: ClassVar[str | None] = Guards.SESSION.value


class AuthenticateTokenMiddleware(AuthenticateMiddleware):
    """Require an identity authenticated through a personal access token."""

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    guard: ClassVar[str | None] = Guards.TOKEN.value


class AuthenticateJwtMiddleware(AuthenticateMiddleware):
    """Require the request to authenticate with a signed JWT access token."""

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    guard: ClassVar[str | None] = Guards.JWT.value
    """Select the JWT guard and preserve explicit credential restrictions."""
