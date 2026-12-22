# ruff: noqa: TC001
# Resolve public middleware and injection annotations at runtime.
"""Keep web login and registration routes restricted to guests."""

from typing import ClassVar
from orionis.auth.contracts.manager import IAuthManager
from orionis.auth.contracts.permission_repository import IPermissionRepository
from orionis.auth.exceptions import AuthorizationException
from orionis.auth.middleware.resolve_identity import ResolveIdentityMiddleware
from orionis.foundation.config.auth.enums.guards import Guards
from orionis.foundation.contracts.application import IApplication
from orionis.http.responses import RedirectResponse
from orionis.http.layer.contracts.middleware import NextCallable
from orionis.http.request import Request
from orionis.http.responses import Response

# Target used when ``auth.session.home`` is absent from the configuration.
_DEFAULT_HOME: str = "/home"
"""Target used when ``auth.session.home`` is absent from the configuration."""


class GuestMiddleware(ResolveIdentityMiddleware):
    """
    Keep web login and registration routes restricted to guests.

    Authenticated browsers are sent to the page declared in
    ``auth.session.home``. Subclasses pin a different destination by
    overriding the ``redirect_to`` class attribute.
    """

    __slots__ = ("_home",)
    """Declare the instance attribute slots reserved by this class."""

    guard: ClassVar[str | None] = Guards.SESSION.value

    # Explicit destination replacing the configured home page.
    redirect_to: ClassVar[str | None] = None
    """Explicit destination replacing the configured home page."""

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
        self._home: str = (
            self.redirect_to or app.config("auth.session.home") or _DEFAULT_HOME
        )
        """Redirect destination for users who are already authenticated."""

    def _browserRequest(self, request: Request) -> bool:
        """
        Select the home redirect independently of the guest check.

        Parameters
        ----------
        request : Request
            Incoming HTTP request being processed.

        Returns
        -------
        bool
            Whether an authenticated browser should be sent to the home page.
        """
        return not (request.wantsJson() or request.isAjax())

    async def handle(self, request: Request, call_next: NextCallable) -> Response:
        """
        Continue for guests and reject authenticated access to guest routes.

        Parameters
        ----------
        request : orionis.http.Request
            Incoming request.
        call_next : orionis.http.NextCallable
            Remaining route pipeline.

        Returns
        -------
        orionis.http.Response
            Guest response or a browser redirect to the home page.

        Raises
        ------
        orionis.auth.AuthorizationException
            If an authenticated JSON or AJAX client accesses a guest-only route.
        """
        context = await self._establish(request)
        if context.isGuest:
            return await call_next()
        if not self._browserRequest(request):
            error_msg = "This route is only available to guests."
            raise AuthorizationException(error_msg)
        return RedirectResponse(url=self._home)
