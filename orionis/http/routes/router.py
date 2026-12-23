# ruff: noqa: PLC0415, SLF001, TC001
# Keep runtime reflection annotations and intentionally deferred imports.
"""Register application routes and configure their shared dispatch options."""

from collections.abc import Sequence
from itertools import chain
from typing import TYPE_CHECKING
from orionis.foundation.contracts.application import IApplication
from orionis.http.default.responses import DefaultResponses
from orionis.http.routes.contracts.router import IRouter
from orionis.http.routes.exceptions.fallback_route_already_registered import (
    FallbackRouteAlreadyRegisteredException,
)
from orionis.http.routes.fluent import FluentRoute
from orionis.http.routes.functions import (
    flatten_middleware,
    normalize_path,
    parse_action,
    system_route_paths,
)
from orionis.http.routes.group import RouteGroup
from orionis.http.routes.types import RouterExport, MiddlewareInput, RouteAction

if TYPE_CHECKING:
    from collections.abc import Callable
    from orionis.realtime.hub import Hub


class Router(IRouter):
    """Register application routes and configure their shared dispatch options."""

    _DEFAULT_PATHS = frozenset(
        {
            "/favicon.ico",
            "/robots.txt",
            "/sitemap.xml",
        },
    )
    """Default paths used by ``Router``."""

    def __init__(
        self,
        app: IApplication,
    ) -> None:
        """
        Initialise the Router and register default system routes.

        Parameters
        ----------
        app : orionis.IApplication
            The application instance.

        Returns
        -------
        None
            State is stored on the instance; no value is returned.
        """
        self.__app = app
        """The application instance."""
        self.__fallback: tuple[type | None, Callable | str | None] = (
            None,
            None,
        )
        """Handler or route selected when no ordinary route matches."""
        self.__routes: dict[str, FluentRoute] = {}
        """Route definitions registered in this routing context."""
        self.__replaceable_routes: dict[str, FluentRoute] = {}
        """Previously registered routes eligible for replacement."""
        self.__docs_routes: dict[str, str] = {}
        """Built-in documentation paths and route IDs, registered as a pair."""
        self.__current_kind: str = "web"
        """Current kind identifier: ``web``."""
        self.__defaultRoutes()

    def __defaultRoutes(self) -> None:
        """
        Register default routes for built-in HTTP responses.

        Existing system endpoints take precedence over documentation.

        Returns
        -------
        None
            Default routes are registered on the instance;
            no value is returned.
        """
        self.get("/favicon.ico", [DefaultResponses, "favicon"])
        self.get("/robots.txt", [DefaultResponses, "robotsTxt"])
        self.get("/sitemap.xml", [DefaultResponses, "sitemapXml"])
        health, docs = system_route_paths(self.__app)
        self.get(health, [DefaultResponses, "health"])
        if (
            docs is not None
            and docs != health
            and DefaultResponses.OPENAPI_PATH not in (docs, health)
            and docs not in self._DEFAULT_PATHS
            and not docs.startswith(DefaultResponses.ASSET_PREFIX)
        ):
            self.__docs_routes = {
                docs: self.get(docs, [DefaultResponses, "docs"]).id,
                DefaultResponses.OPENAPI_PATH: self.get(
                    DefaultResponses.OPENAPI_PATH,
                    [DefaultResponses, "openapi"],
                ).id,
            }

    def __addSingleRoute(
        self,
        method: str,
        path: str,
        action: RouteAction | None = None,
        *,
        view: str | None = None,
    ) -> FluentRoute:
        """
        Create and register a single HTTP route.

        Parameters
        ----------
        method : str
            HTTP method (e.g. ``'GET'``, ``'POST'``).
        path : str
            URL path for the route.
        action : orionis.http.routes.types.RouteAction | None, optional
            Callable, invokable controller class (defining ``__call__``),
            or ``[ControllerClass, 'method_name']`` list.
            If omitted or None, call ``action(controller, handler)`` on the
            returned route before exporting the router.
        view : str | None, optional
            Template name rendered directly by the kernel, used instead of
            *action* for view-only routes.

        Returns
        -------
        orionis.http.routes.fluent.FluentRoute
            The registered FluentRoute instance.
        """
        fluent_route = FluentRoute(method, path, action, view=view)._kind(
            self.__current_kind,
        )
        normalized_path = fluent_route.path
        if method == "GET" and normalized_path in self._DEFAULT_PATHS:
            previous = self.__replaceable_routes.get(normalized_path)
            if previous is not None and previous.path == normalized_path:
                del self.__routes[previous.id]
            self.__replaceable_routes[normalized_path] = fluent_route
        self.__routes[fluent_route.id] = fluent_route
        return fluent_route

    def _routeCount(self) -> int:
        """Count registrations without exporting or copying action metadata.

        Returns
        -------
        int
            Current number of declared routes before compilation.
        """
        return len(self.__routes)

    def _setKind(self, kind: str) -> None:
        """
        Set the route group kind context for subsequent registrations.

        All routes registered after this call will carry the given
        *kind* value (``'web'`` or ``'api'``) in their exported dict.
        The loader calls this before importing each route file so that
        the routes defined in that file are tagged accordingly.

        Parameters
        ----------
        kind : str
            Route group kind, either ``'web'`` or ``'api'``.

        Returns
        -------
        None
            Context is updated in place; no value is returned.
        """
        self.__current_kind = kind

    def websocket(
        self,
        path: str,
        action: RouteAction | None = None,
    ) -> FluentRoute:
        """
        Register a WebSocket connection handler independently of HTTP routes.

        Parameters
        ----------
        path : str
            Connection path, supporting the usual converted path parameters.
        action : orionis.http.routes.types.RouteAction | None, optional
            Function, controller action, or invokable controller.

        Returns
        -------
        orionis.http.routes.fluent.FluentRoute
            Route builder accepting WebSocketMiddleware and route groups.
        """
        return self.__addSingleRoute("WEBSOCKET", path, action)

    def hub(
        self,
        path: str,
        hub: type[Hub],
        *,
        protocol: str = "json",
    ) -> FluentRoute:
        """
        Register a Hub endpoint using a fixed JSON or MessagePack codec.

        Parameters
        ----------
        path : str
            Connection path supporting converted route parameters.
        hub : type[orionis.realtime.Hub]
            Hub class providing explicitly decorated remote methods.
        protocol : str, optional
            Realtime codec, either ``json`` (default) or ``msgpack``.

        Returns
        -------
        orionis.http.routes.fluent.FluentRoute
            Connection route supporting names, groups and socket middleware.

        Raises
        ------
        TypeError
            If hub is not a Hub subclass.
        ValueError
            If the protocol is unsupported.
        """
        route = FluentRoute("WEBSOCKET", path)._hub(hub, protocol)
        route._kind(self.__current_kind)
        self.__routes[route.id] = route
        return route

    def auth(
        self,
        login_controller: type | None = None,
        register_controller: type | None = None,
        forgot_password_controller: type | None = None,
    ) -> None:
        """Register the built-in web authentication routes.

        Call once from a web route file. Each controller can be overridden
        independently; omitted controllers use the framework defaults. Login,
        registration and password recovery accept guests; email verification
        accepts anyone so a link opened from a signed-in browser still works;
        logout requires a session identity and accepts POST only. Session and
        CSRF middleware are supplied by the kernel's web pipeline.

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
            Registers GET/POST login, sign-up, forgot-password and
            reset-password routes, GET email verification, and POST logout.
            The named routes include ``login``, ``register``,
            ``forgot-password``, ``password.reset``, ``password.update``,
            ``verify-email`` and ``logout``.

        Raises
        ------
        ValueError
            If registration is attempted outside the web route context.
        """
        if self.__current_kind != "web":
            error_msg = "The auth() helper can only be used in the web route file."
            raise ValueError(error_msg)

        # Keep the application-specific auth controllers out of imports for
        # applications that do not register the built-in auth routes.
        from orionis.http.routes.auth import build_auth_routes

        build_auth_routes(
            self,
            login_controller=login_controller,
            register_controller=register_controller,
            forgot_password_controller=forgot_password_controller,
        )

    def view(
        self,
        path: str,
        view: str,
    ) -> FluentRoute:
        """
        Register a GET route that renders a template with no controller.

        Parameters
        ----------
        path : str
            URL path for the route.
        view : str
            Template name in dot notation (e.g. ``'welcome'``) or a
            relative path (e.g. ``'pages/welcome.html'``).

        Returns
        -------
        orionis.http.routes.fluent.FluentRoute
            The registered FluentRoute instance.

        Raises
        ------
        ValueError
            If ``view`` is not a non-empty string.
        """
        if not isinstance(view, str) or not view.strip():
            error_msg = "View name must be a non-empty string"
            raise ValueError(error_msg)

        return self.__addSingleRoute("GET", path, view=view.strip())

    def post(
        self,
        path: str,
        action: RouteAction | None = None,
    ) -> FluentRoute:
        """
        Register a POST route.

        Parameters
        ----------
        path : str
            URL path for the route.
        action : orionis.http.routes.types.RouteAction | None, optional
            Callable, invokable controller class (defining ``__call__``),
            or ``[ControllerClass, 'method_name']`` list.
            If omitted or None, call ``action(controller, handler)`` on the
            returned route before exporting the router.

        Returns
        -------
        orionis.http.routes.fluent.FluentRoute
            The registered FluentRoute instance.
        """
        return self.__addSingleRoute("POST", path, action)

    def query(
        self,
        path: str,
        action: RouteAction | None = None,
    ) -> FluentRoute:
        """
        Register a QUERY route.

        Parameters
        ----------
        path : str
            URL path for the route.
        action : orionis.http.routes.types.RouteAction | None, optional
            Callable, invokable controller class (defining ``__call__``),
            or ``[ControllerClass, 'method_name']`` list.
            If omitted or None, call ``action(controller, handler)`` on the
            returned route before exporting the router.

        Returns
        -------
        orionis.http.routes.fluent.FluentRoute
            The registered FluentRoute instance.
        """
        return self.__addSingleRoute("QUERY", path, action)

    def get(
        self,
        path: str,
        action: RouteAction | None = None,
    ) -> FluentRoute:
        """
        Register a GET route.

        Parameters
        ----------
        path : str
            URL path for the route.
        action : orionis.http.routes.types.RouteAction | None, optional
            Callable, invokable controller class (defining ``__call__``),
            or ``[ControllerClass, 'method_name']`` list.
            If omitted or None, call ``action(controller, handler)`` on the
            returned route before exporting the router.

        Returns
        -------
        orionis.http.routes.fluent.FluentRoute
            The registered FluentRoute instance.
        """
        return self.__addSingleRoute("GET", path, action)

    def put(
        self,
        path: str,
        action: RouteAction | None = None,
    ) -> FluentRoute:
        """
        Register a PUT route.

        Parameters
        ----------
        path : str
            URL path for the route.
        action : orionis.http.routes.types.RouteAction | None, optional
            Callable, invokable controller class (defining ``__call__``),
            or ``[ControllerClass, 'method_name']`` list.
            If omitted or None, call ``action(controller, handler)`` on the
            returned route before exporting the router.

        Returns
        -------
        orionis.http.routes.fluent.FluentRoute
            The registered FluentRoute instance.
        """
        return self.__addSingleRoute("PUT", path, action)

    def delete(
        self,
        path: str,
        action: RouteAction | None = None,
    ) -> FluentRoute:
        """
        Register a DELETE route.

        Parameters
        ----------
        path : str
            URL path for the route.
        action : orionis.http.routes.types.RouteAction | None, optional
            Callable, invokable controller class (defining ``__call__``),
            or ``[ControllerClass, 'method_name']`` list.
            If omitted or None, call ``action(controller, handler)`` on the
            returned route before exporting the router.

        Returns
        -------
        orionis.http.routes.fluent.FluentRoute
            The registered FluentRoute instance.
        """
        return self.__addSingleRoute("DELETE", path, action)

    def patch(
        self,
        path: str,
        action: RouteAction | None = None,
    ) -> FluentRoute:
        """
        Register a PATCH route.

        Parameters
        ----------
        path : str
            URL path for the route.
        action : orionis.http.routes.types.RouteAction | None, optional
            Callable, invokable controller class (defining ``__call__``),
            or ``[ControllerClass, 'method_name']`` list.
            If omitted or None, call ``action(controller, handler)`` on the
            returned route before exporting the router.

        Returns
        -------
        orionis.http.routes.fluent.FluentRoute
            The registered FluentRoute instance.
        """
        return self.__addSingleRoute("PATCH", path, action)

    def fallback(
        self,
        action: RouteAction,
    ) -> None:
        """
        Register the fallback handler for unmatched routes (HTTP 404).

        Only one fallback may be registered; a second call raises
        ``FallbackRouteAlreadyRegisteredException``.

        Parameters
        ----------
        action : orionis.http.routes.types.RouteAction
            Callable, invokable controller class (defining ``__call__``),
            or ``[ControllerClass, 'method_name']`` list. Required because
            fallback registration does not return a fluent route builder.

        Returns
        -------
        None
            The fallback is stored on the instance; no value is returned.

        Raises
        ------
        orionis.http.routes.exceptions.fallback_route_already_registered.FallbackRouteAlreadyRegisteredException
            If a fallback handler has already been registered.
        TypeError
            If the action is None or is not an accepted handler form.
        ValueError
            If a controller pair has an invalid length or names a missing
            method.
        """
        if self.__current_kind == "inertia":
            message = "Declare the fallback in a conventional web route file."
            raise ValueError(message)
        if self.__fallback != (None, None):
            error_msg = (
                "Fallback route already registered. Only one fallback is allowed."
            )
            raise FallbackRouteAlreadyRegisteredException(error_msg)

        _callable, _handler = parse_action(action)
        if isinstance(_callable, type) and _handler is None:
            self.__fallback = (_callable, "__call__")
        elif _handler is None:
            self.__fallback = (None, _callable)
        else:
            self.__fallback = (_callable, _handler)

    def group(
        self,
        *,
        prefix: str | None = None,
        middleware: MiddlewareInput | None = None,
        without_middleware: MiddlewareInput | None = None,
        routes: Sequence[FluentRoute | RouteGroup] | None = None,
        public: bool | None = None,
    ) -> RouteGroup:
        """
        Compose a group and return its flattened membership for nesting.

        Parameters
        ----------
        prefix : str | None, optional
            Prefix prepended to every descendant path.
        middleware : orionis.http.routes.types.MiddlewareInput | None, optional
            Parent middleware executed before descendant middleware.
        without_middleware : orionis.http.routes.types.MiddlewareInput | None, optional
            Exclusions applied to the final compiled middleware stack.
        routes : Sequence[FluentRoute | RouteGroup] | None, optional
            Routes or groups already registered by inner expressions.
        public : bool | None, optional
            Inherited stateless profile; explicit child choices take precedence.

        Returns
        -------
        orionis.http.routes.group.RouteGroup
            Already registered routes, usable as members of another group.

        Raises
        ------
        ValueError
            If the group is empty, its context is invalid, or a route appears
            more than once. Validation completes before any route is changed.
        TypeError
            If membership is not a sequence of routes and groups.
        """
        members = self.__groupMembers(routes)
        if public is not None and not isinstance(public, bool):
            error_msg = "The public group profile must be a boolean"
            raise TypeError(error_msg)
        if prefix is not None and not isinstance(prefix, str):
            error_msg = "Group prefix must be a string if provided."
            raise ValueError(error_msg)
        normalized_prefix = normalize_path(prefix).rstrip("/") if prefix else ""
        try:
            parent_middleware = tuple(
                flatten_middleware(middleware) if middleware is not None else (),
            )
            excluded = frozenset(
                flatten_middleware(without_middleware)
                if without_middleware is not None
                else (),
            )
        except TypeError as exc:
            error_msg = (  # NOSONAR(S1110) - Preserve multiline grouping.
                "Group middleware and without_middleware must contain "
                "BaseMiddleware subclasses."
            )
            raise ValueError(error_msg) from exc

        for route in members:
            route.inheritGroup(
                normalized_prefix,
                parent_middleware,
                excluded,
                public=public,
            )
            self.__routes[route.id] = route
        return RouteGroup(members)

    @staticmethod
    def __groupMembers(
        routes: Sequence[FluentRoute | RouteGroup] | None,
    ) -> tuple[FluentRoute, ...]:
        """
        Validate and flatten membership without mutating any routes.

        Parameters
        ----------
        routes : Sequence[FluentRoute | RouteGroup] | None
            Nonempty sequence of routes or groups to flatten in declaration order.

        Returns
        -------
        tuple[orionis.http.routes.fluent.FluentRoute, ``...``]
            Unique leaf routes in declaration order.

        Raises
        ------
        ValueError
            If membership is empty or contains duplicate routes.
        TypeError
            If a member is neither a route nor a group.
        """
        if routes is not None and (
            not isinstance(routes, Sequence)
            or isinstance(routes, (str, bytes, bytearray))
        ):
            error_msg = "Group routes must be a sequence of routes or groups."
            raise TypeError(error_msg)
        if not routes:
            error_msg = "Group routes must not be empty."
            raise ValueError(error_msg)
        members: list[FluentRoute] = []
        seen: set[str] = set()
        leaves = chain.from_iterable(
            member.routes if isinstance(member, RouteGroup) else (member,)
            for member in routes
        )
        for route in leaves:
            if not isinstance(route, FluentRoute):
                error_msg = "Group members must be FluentRoute or RouteGroup instances."
                raise TypeError(error_msg)
            if route.id in seen:
                error_msg = "A route must occur only once within a group."
                raise ValueError(error_msg)
            seen.add(route.id)
            members.append(route)
        if not members:
            error_msg = "Group routes must not be empty."
            raise ValueError(error_msg)
        return tuple(members)

    def export(self) -> RouterExport:
        """
        Export all registered routes and the fallback handler.

        Returns
        -------
        dict
            A dictionary with two keys:

            - ``'routes'``: list of all registered routes as dicts.
            - ``'fallback'``: tuple
              ``(class_or_None, handler_or_callable)``.

        Raises
        ------
        ValueError
            If a registered route still has no action or view.
        """
        routes = [r.export() for r in self.__routes.values()]
        # Check final paths after grouping. An application GET at either path
        # must neither expose an orphan contract nor feed Swagger a foreign one.
        docs = self.__docs_routes
        if docs and any(
            route["method"] == "GET"
            and route["path"] in docs
            and route["id"] != docs[route["path"]]
            for route in routes
        ):
            routes = [route for route in routes if route["id"] not in docs.values()]
        return {
            "routes": routes,
            "fallback": self.__fallback,
        }
