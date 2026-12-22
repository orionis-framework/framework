# ruff: noqa: PLC0415
# Keep runtime reflection annotations and intentionally deferred imports.
"""Build route definitions through chainable routing options."""

from __future__ import annotations
from copy import deepcopy
from typing import TYPE_CHECKING, Literal, Self
from orionis.http.routes.contracts.fluent import IFluentRoute
from orionis.http.routes.enums.protocols import RouteProtocol
from orionis.http.routes.functions import (
    flatten_middleware,
    normalize_path,
    parse_action,
)
from orionis.http.routes.route_id import RouteID

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence
    from orionis.http.openapi import BodySpec, ParameterSpec, ResponseSpec
    from orionis.http.middleware import BaseMiddleware
    from orionis.http.websocket_middleware import WebSocketMiddleware
    from orionis.http.routes.types import ExportedRoute, MiddlewareInput, RouteAction
    from orionis.realtime.hub import Hub


class FluentRoute(IFluentRoute):
    """
    Build route definitions through chainable routing options.

    Attributes
    ----------
    __method
        HTTP method (e.g., 'GET', 'POST').
    __path
        Route path.
    __id
        Identifier used to correlate or locate this protocol or storage record.
    __class
        Controller class selected to handle the route.
    __handler
        Callable or method selected to handle the registered operation.
    __callable_handler
        Direct callable selected as the route action.
    __name
        Name identifying this declaration within its containing registry.
    __middleware
        Middleware applied around the route handler.
    __without_middleware
        Without middleware produced by ``set``.
    __kind
        Kind identifier: ``web``.
    __public
        Whether the route is marked for public access.
    __auth_guard : str | None
        Select an explicit API bearer guard or inherit the configured default.
    __documentation : dict or None
        Optional metadata for the application's OpenAPI document.
    __view
        Template name rendered directly by the kernel. When given, the route carries no
        Python handler and *action* is not parsed.
    __hub
        Realtime hub class attached to the route.
    __hub_protocol
        Wire protocol selected for the realtime hub route.
    """

    _ALLOWED_METHODS: frozenset[str] = frozenset(
        {
            "GET",
            "POST",
            "PUT",
            "DELETE",
            "PATCH",
            "QUERY",
            "WEBSOCKET",
        },
    )
    """Allowed methods used by ``FluentRoute``."""

    def __init__(
        self,
        method: str,
        path: str,
        action: RouteAction | None = None,
        *,
        view: str | None = None,
    ) -> None:
        """
        Initialize a FluentRoute instance.

        Parameters
        ----------
        method : str
            HTTP method (e.g., 'GET', 'POST').
        path : str
            Route path.
        action : orionis.http.routes.types.RouteAction | None, optional
            Invokable controller class, controller and method pair, or function.
            A view takes precedence. An action can also be assigned later
            through ``action()``.
        view : str | None, optional
            Template name rendered directly by the kernel. When given, the
            route carries no Python handler and *action* is not parsed.

        Returns
        -------
        None
            The instance is initialized; no value is returned.

        Raises
        ------
        TypeError
            If method or path is not a string, or a supplied action is invalid.
        ValueError
            If method is unsupported, view is invalid, or a controller pair
            has an invalid length or names a missing method.
        """
        # Validate the method and path parameters
        if not isinstance(method, str):
            error_msg = "HTTP method must be a string"
            raise TypeError(error_msg)
        method_upper = method.upper()
        if method_upper not in self._ALLOWED_METHODS:
            error_msg = (
                f"Invalid HTTP method: {method}. "
                f"Allowed methods are: {', '.join(self._ALLOWED_METHODS)}"
            )
            raise ValueError(error_msg)
        if not isinstance(path, str):
            error_msg = "Path must be a string"
            raise TypeError(error_msg)

        # Initialize route attributes
        self.__method: str = method_upper
        self.__path: str = normalize_path(path)
        self.__id: str = RouteID.next(method_upper, self.__path)
        self.__class: type | None = None
        self.__handler: str | None = None
        self.__callable_handler: Callable | None = None
        self.__name: str | None = None
        self.__middleware: list[type[BaseMiddleware | WebSocketMiddleware]] = []
        self.__without_middleware: set[type[BaseMiddleware | WebSocketMiddleware]]
        self.__without_middleware = set()
        self.__kind: str = "web"
        self.__page_form: tuple[str, bool] | None = None
        """Optional return page and validation-only flag for a form submission."""
        self.__public: bool | None = None
        self.__auth_guard: str | None = None
        self.__documentation: dict[str, object] | None = None
        self.__view: str | None = view
        self.__hub: type[Hub] | None = None
        self.__hub_protocol: str | None = None

        # A view route is rendered by the kernel and has no Python handler.
        if view is not None:
            if not isinstance(view, str) or not view.strip():
                error_msg = "View name must be a non-empty string"
                raise ValueError(error_msg)
            self.__view = view.strip()
            return

        # Allow the fluent action setter to complete registration later.
        if action is None:
            return

        # Parse the action and set the appropriate handler attributes
        _callable, _handler = parse_action(action)
        if _callable and _handler is None:
            self.__callable_handler = _callable
        else:
            self.__class = _callable
            self.__handler = _handler

    @property
    def path(self) -> str:
        """
        Return the current canonical path, including inherited prefixes.

        Returns
        -------
        str
            The current canonical path, including inherited prefixes.
        """
        return self.__path

    @property
    def id(self) -> str:
        """
        Return the unique identifier of the route.

        Returns
        -------
        str
            The unique identifier of the route.
        """
        return self.__id

    def action(self, controller: type, handler: str) -> Self:
        """
        Set the controller class and handler for the route.

        Parameters
        ----------
        controller : type
            Controller class to associate with the route.
        handler : str
            Name of the handler method.

        Returns
        -------
        typing.Self
            This FluentRoute instance for method chaining.
        """
        _callable, _handler = parse_action([controller, handler])
        self.__class = _callable
        self.__handler = _handler
        self.__callable_handler = None
        self.__view = None
        self.__hub = None
        self.__hub_protocol = None
        return self

    def _hub(self, hub: type[Hub], protocol: str) -> Self:
        """
        Set the Hub class and its fixed connection codec.

        Parameters
        ----------
        hub : type[orionis.realtime.Hub]
            Concrete Hub subclass resolved through the application container.
        protocol : str
            Realtime codec name: ``json`` or ``msgpack``.

        Returns
        -------
        typing.Self
            This connection route with an explicit Hub action.

        Raises
        ------
        TypeError
            If the class does not inherit from Hub.
        ValueError
            If the route is HTTP or the codec is unsupported.
        """
        from orionis.realtime.hub import Hub

        if not isinstance(hub, type) or not issubclass(hub, Hub):
            error_msg = "Hub routes require a Hub subclass"
            raise TypeError(error_msg)
        if self.__method != "WEBSOCKET" or protocol not in ("json", "msgpack"):
            error_msg = "Hub routes require WebSocket and a json or msgpack codec"
            raise ValueError(error_msg)
        self.__hub = hub
        self.__hub_protocol = protocol
        self.__class = None
        self.__handler = None
        self.__callable_handler = None
        self.__view = None
        return self

    def name(self, name: str) -> Self:
        """
        Set the name for the route.

        Parameters
        ----------
        name : str
            Name to assign to the route.

        Returns
        -------
        typing.Self
            This FluentRoute instance for method chaining.
        """
        if not isinstance(name, str):
            error_msg = "Route name must be a string"
            raise TypeError(error_msg)
        if not name.strip():
            error_msg = "Route name must not be empty"
            raise ValueError(error_msg)
        self.__name = name.strip()
        return self

    def pageForm(self, *, back: str, precognition: bool = False) -> Self:
        """Declare the target GET and opt a page action into validation-only visits.

        Parameters
        ----------
        back : str
            Path of the GET page where validation errors are displayed.
        precognition : bool, optional
            Allow protected validation probes before invoking the action.

        Returns
        -------
        typing.Self
            This route, retaining its form metadata until compilation.
        """
        if self.__page_form is not None:
            message = "Declare pageForm once on an Inertia action."
            raise ValueError(message)
        self.__page_form = (back, precognition)
        return self

    def document(  # noqa: PLR0913
        self,
        *,
        summary: str | None = None,
        description: str | None = None,
        tags: Sequence[str] = (),
        deprecated: bool | None = None,
        operation_id: str | None = None,
        visibility: Literal["internal", "public", "hidden"] | None = None,
        parameters: Sequence[ParameterSpec] = (),
        body: BodySpec | None = None,
        responses: Mapping[int | Literal["default"], ResponseSpec] | None = None,
        security: Sequence[Mapping[str, Sequence[str]]] | None = None,
    ) -> Self:
        """
        Describe this operation without changing request or response handling.

        Parameters
        ----------
        summary : str or None
            Short public summary.
        description : str or None
            Public details about the operation.
        tags : collections.abc.Sequence[str]
            Ordered labels. Repeated labels are retained once.
        deprecated : bool or None
            Mark the operation as deprecated.
        operation_id : str or None
            Stable explicit identifier for clients.
        visibility : str or None
            Select internal, public or hidden documentation independently
            of the route's middleware.
        parameters : collections.abc.Sequence
            Parameter descriptions for existing request fields.
        body : orionis.http.openapi.BodySpec or None
            Representations accepted by the operation.
        responses : collections.abc.Mapping or None
            Status codes or the default response mapped to descriptions.
        security : collections.abc.Sequence or None
            Explicit alternatives. An empty sequence declares anonymous access.

        Returns
        -------
        typing.Self
            The same route for chaining.

        Raises
        ------
        ValueError
            If the declaration is repeated or contains invalid metadata.
        TypeError
            If a specification or model type is unsupported.
        """
        from orionis.http.openapi.descriptors import describe

        if self.__documentation is not None:
            message = "A route can only be documented once."
            raise ValueError(message)
        self.__documentation = describe(
            summary=summary,
            description=description,
            tags=tags,
            deprecated=deprecated,
            operation_id=operation_id,
            visibility=visibility,
            parameters=parameters,
            body=body,
            responses=responses,
            security=security,
        )
        return self

    def authGuard(self, guard: str) -> Self:
        """
        Select the bearer guard used to resolve identities on an API route.

        Parameters
        ----------
        guard : str
            Guard name, either ``token`` or ``jwt``.

        Returns
        -------
        typing.Self
            This route with an explicit identity-resolution mechanism.

        Raises
        ------
        ValueError
            If the guard name is unsupported.
        """
        if guard not in ("token", "jwt"):
            error_msg = "An API authentication guard must be token or jwt."
            raise ValueError(error_msg)
        self.__auth_guard = guard
        return self

    def public(self, *, enabled: bool = True) -> Self:
        """
        Select a stateless route without automatic session or identity setup.

        Global security, CORS, rate limits, and explicitly attached middleware
        still run. Web session, CSRF, and automatic identity resolution do not.
        Use this profile only for endpoints that do not use cookie credentials.

        Parameters
        ----------
        enabled : bool, optional
            Whether to opt out of the default web or API context middleware.
            False explicitly retains that context inside a public group.

        Returns
        -------
        typing.Self
            This route with the requested execution profile.

        Raises
        ------
        TypeError
            If enabled is not a boolean.
        """
        if not isinstance(enabled, bool):
            error_msg = "The public route profile must be a boolean"
            raise TypeError(error_msg)
        self.__public = enabled
        return self

    def middleware(
        self,
        *middleware: MiddlewareInput,
    ) -> Self:
        """
        Add middleware to the route.

        Parameters
        ----------
        *middleware : orionis.http.routes.types.MiddlewareInput
            One or more middleware classes (not instances) to attach.
            Classes may be passed individually or wrapped in a
            ``list``, ``tuple`` or ``set``.

        Returns
        -------
        typing.Self
            This FluentRoute instance for method chaining.
        """
        self.__middleware.extend(flatten_middleware(*middleware))
        return self

    def withOutMiddleware(
        self,
        *middleware: MiddlewareInput,
    ) -> Self:
        """
        Exclude one or more middleware classes from the route.

        Parameters
        ----------
        *middleware : orionis.http.routes.types.MiddlewareInput
            One or more middleware classes to exclude from this route.
            Classes may be passed individually or wrapped in a
            ``list``, ``tuple`` or ``set``.

        Returns
        -------
        typing.Self
            This FluentRoute instance for method chaining.
        """
        self.__without_middleware.update(flatten_middleware(*middleware))
        return self

    def prefix(self, prefix: str) -> Self:
        """
        Prepend a path segment to the route's current path.

        Parameters
        ----------
        prefix : str
            The path prefix to prepend.

        Returns
        -------
        typing.Self
            This FluentRoute instance for method chaining.
        """
        if not isinstance(prefix, str):
            error_msg = "Prefix must be a string"
            raise TypeError(error_msg)
        normalized = normalize_path(prefix).rstrip("/")
        self.__path = (
            normalized + self.__path if self.__path != "/" else normalized or "/"
        )
        return self

    def inheritGroup(
        self,
        prefix: str,
        middleware: tuple[type[BaseMiddleware | WebSocketMiddleware], ...],
        without_middleware: frozenset[type[BaseMiddleware | WebSocketMiddleware]],
        *,
        public: bool | None = None,
    ) -> Self:
        """
        Apply validated group context during registration.

        Parameters
        ----------
        prefix : str
            Canonical prefix without a trailing slash, or an empty string.
        middleware : tuple[type[orionis.http.BaseMiddleware], ``...``]
            Parent middleware, in declaration order.
        without_middleware : frozenset[type[orionis.http.BaseMiddleware]]
            Exclusions inherited by the route.
        public : bool | None, optional
            Parent profile applied only when the route has no explicit profile.

        Returns
        -------
        typing.Self
            This route with the parent context prepended.
        """
        if prefix:
            self.__path = prefix + self.__path if self.__path != "/" else prefix
        # The compiler removes duplicates after all parent layers are known.
        self.__middleware[:0] = middleware
        self.__without_middleware.update(without_middleware)
        if self.__public is None and public is not None:
            self.__public = public
        return self

    def _kind(self, kind: str) -> Self:
        """
        Set the kind of the route (e.g., 'web', 'api').

        Parameters
        ----------
        kind : str
            The kind to set for the route.

        Returns
        -------
        typing.Self
            This FluentRoute instance for method chaining.
        """
        if not isinstance(kind, str):
            error_msg = "Kind must be a string"
            raise TypeError(error_msg)
        self.__kind = kind.strip().lower()
        return self

    def export(self) -> ExportedRoute:
        """
        Export a complete route configuration as a plain dictionary.

        Returns
        -------
        orionis.http.routes.types.ExportedRoute
            Route metadata for dispatch, middleware, and identity resolution.
            The guard is ``None`` when the route inherits the default.

        Raises
        ------
        ValueError
            If the route has neither a view nor an assigned action.
        """
        if (
            self.__view is None
            and self.__callable_handler is None
            and self.__class is None
            and self.__hub is None
        ):
            error_msg = (
                f"Route {self.__method} '{self.__path}' has no action. "
                "Call .action(controller, handler) before exporting routes."
            )
            raise ValueError(error_msg)
        exported: ExportedRoute = {
            "id": self.__id,
            "method": self.__method,
            "protocol": (
                RouteProtocol.WEBSOCKET
                if self.__method == "WEBSOCKET"
                else RouteProtocol.HTTP
            ),
            "path": self.__path,
            "class": self.__class,
            "handler": self.__handler,
            "callable_handler": self.__callable_handler,
            "view": self.__view,
            "hub": self.__hub,
            "hub_protocol": self.__hub_protocol,
            "name": self.__name,
            "middleware": self.__middleware,
            "without_middleware": self.__without_middleware,
            "kind": self.__kind,
            "public": bool(self.__public),
            "auth_guard": self.__auth_guard,
        }
        if self.__page_form is not None:
            exported["page_form"] = self.__page_form
        if self.__documentation is not None:
            exported["documentation"] = deepcopy(self.__documentation)
        return exported
