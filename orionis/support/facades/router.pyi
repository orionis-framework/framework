# ruff: noqa: PYI021
# Keep public facade methods documented alongside their static signatures.
"""Declare the typed facade for the router."""

from collections.abc import Sequence
from orionis.container.facades.facade import Facade
from orionis.http.routes.contracts.router import IRouter
from orionis.http.routes.fluent import FluentRoute
from orionis.http.routes.group import RouteGroup
from orionis.http.routes.types import RouterExport, MiddlewareInput, RouteAction
from orionis.realtime.hub import Hub

class Route(Facade):
    """Register routes, group handlers and export routing metadata."""

    @classmethod
    def getFacadeAccessor(cls) -> str:
        """Return the container key for the router.

        Returns
        -------
        str
            Binding alias ``x-orionis-IRouter``.
        """

    @classmethod
    async def resolve(cls, *args: object, **kwargs: object) -> IRouter:
        """Resolve the router from the application container.

        Parameters
        ----------
        *args : object
            Positional arguments passed to the container when resolving the service.
        **kwargs : object
            Named arguments passed to the container when resolving the service.

        Returns
        -------
        IRouter
            The router bound to the active application.
        """

    @classmethod
    def hub(
        cls,
        path: str,
        hub: type[Hub],
        *,
        protocol: str = "json",
    ) -> FluentRoute:
        """Register a Hub endpoint using a fixed JSON or MessagePack codec.

        Parameters
        ----------
        path : str
            Connection path supporting converted route parameters.
        hub : type[Hub]
            Hub class providing explicitly decorated remote methods.
        protocol : str, optional
            Realtime codec, either ``json`` (default) or ``msgpack``.

        Returns
        -------
        FluentRoute
            Connection route supporting names, groups and socket middleware.
        """

    @classmethod
    def websocket(
        cls,
        path: str,
        action: RouteAction | None = None,
    ) -> FluentRoute:
        """Register a WebSocket connection handler independently of HTTP routes.

        Parameters
        ----------
        path : str
            Connection path, supporting the usual converted path parameters.
        action : RouteAction | None, optional
            Function, controller action, or invokable controller.

        Returns
        -------
        FluentRoute
            Route builder accepting WebSocketMiddleware and route groups.
        """

    @classmethod
    def auth(
        cls,
        login_controller: type | None = None,
        register_controller: type | None = None,
        forgot_password_controller: type | None = None,
    ) -> None:
        """Register the built-in web authentication routes.

        Parameters
        ----------
        login_controller : type | None, optional
            Controller for login and logout.
        register_controller : type | None, optional
            Controller for registration and email verification.
        forgot_password_controller : type | None, optional
            Controller for forgot-password and password-reset routes.

        Returns
        -------
        None
            The web router includes login, registration and account recovery routes.
        """

    @classmethod
    def view(
        cls,
        path: str,
        view: str,
    ) -> FluentRoute:
        """Register a GET route that renders a template with no controller.

        Parameters
        ----------
        path : str
            URL path for the route.
        view : str
            Template name in dot notation (e.g. ``'welcome'``) or a relative path
            (e.g. ``'pages/welcome.html'``).

        Returns
        -------
        FluentRoute
            The registered FluentRoute instance.
        """

    @classmethod
    def post(
        cls,
        path: str,
        action: RouteAction | None = None,
    ) -> FluentRoute:
        """Register a POST route.

        Parameters
        ----------
        path : str
            URL path for the route.
        action : RouteAction | None, optional
            Handler callable, invokable controller or controller and method pair.

        Returns
        -------
        FluentRoute
            The registered FluentRoute instance.
        """

    @classmethod
    def get(
        cls,
        path: str,
        action: RouteAction | None = None,
    ) -> FluentRoute:
        """Register a GET route.

        Parameters
        ----------
        path : str
            URL path for the route.
        action : RouteAction | None, optional
            Handler callable, invokable controller or controller and method pair.

        Returns
        -------
        FluentRoute
            The registered FluentRoute instance.
        """

    @classmethod
    def query(
        cls,
        path: str,
        action: RouteAction | None = None,
    ) -> FluentRoute:
        """Register a QUERY route.

        Parameters
        ----------
        path : str
            URL path for the route.
        action : RouteAction | None, optional
            Handler callable, invokable controller or controller and method pair.

        Returns
        -------
        FluentRoute
            The registered FluentRoute instance.
        """

    @classmethod
    def put(
        cls,
        path: str,
        action: RouteAction | None = None,
    ) -> FluentRoute:
        """Register a PUT route.

        Parameters
        ----------
        path : str
            URL path for the route.
        action : RouteAction | None, optional
            Handler callable, invokable controller or controller and method pair.

        Returns
        -------
        FluentRoute
            The registered FluentRoute instance.
        """

    @classmethod
    def delete(
        cls,
        path: str,
        action: RouteAction | None = None,
    ) -> FluentRoute:
        """Register a DELETE route.

        Parameters
        ----------
        path : str
            URL path for the route.
        action : RouteAction | None, optional
            Handler callable, invokable controller or controller and method pair.

        Returns
        -------
        FluentRoute
            The registered FluentRoute instance.
        """

    @classmethod
    def patch(
        cls,
        path: str,
        action: RouteAction | None = None,
    ) -> FluentRoute:
        """Register a PATCH route.

        Parameters
        ----------
        path : str
            URL path for the route.
        action : RouteAction | None, optional
            Handler callable, invokable controller or controller and method pair.

        Returns
        -------
        FluentRoute
            The registered FluentRoute instance.
        """

    @classmethod
    def fallback(
        cls,
        action: RouteAction,
    ) -> None:
        """Register the fallback handler for unmatched routes (HTTP 404).

        Parameters
        ----------
        action : RouteAction
            Handler callable, invokable controller or controller and method pair.

        Returns
        -------
        None
            Requests without a matching route use the registered handler.
        """

    @classmethod
    def group(
        cls,
        *,
        prefix: str | None = None,
        middleware: MiddlewareInput | None = None,
        without_middleware: MiddlewareInput | None = None,
        routes: Sequence[FluentRoute | RouteGroup] | None = None,
        public: bool | None = None,
    ) -> RouteGroup:
        """Compose a group and return its flattened membership for nesting.

        Parameters
        ----------
        prefix : str | None, optional
            Prefix prepended to every descendant path.
        middleware : MiddlewareInput | None, optional
            Parent middleware executed before descendant middleware.
        without_middleware : MiddlewareInput | None, optional
            Exclusions applied to the final compiled middleware stack.
        routes : Sequence[FluentRoute | RouteGroup] | None, optional
            Routes or groups already registered by inner expressions.
        public : bool | None, optional
            Inherited stateless profile. Explicit child choices take precedence.

        Returns
        -------
        RouteGroup
            Already registered routes, usable as members of another group.
        """

    @classmethod
    def export(cls) -> RouterExport:
        """Export all registered routes and the fallback handler.

        Returns
        -------
        RouterExport
            Registered route declarations and the optional fallback handler.
        """
