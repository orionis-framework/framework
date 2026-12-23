"""Compile declared routes into runtime dispatch metadata."""

from __future__ import annotations
import re
from inspect import getattr_static
from operator import attrgetter
from typing import TYPE_CHECKING
from orionis.http.routes.contracts.route_compiler import IRouteCompiler
from orionis.http.routes.entities.compiled_route import CompiledPageRoute, CompiledRoute
from orionis.http.routes.enums.protocols import RouteProtocol
from orionis.http.routes.enums.route_types import RouteType
from orionis.http.routes.functions import parse_action
from orionis.http.routes.params_types import PARAM_TYPES, path_tokens
from orionis.http.websocket_middleware import WebSocketMiddleware

if TYPE_CHECKING:
    from collections.abc import Sequence
    from orionis.http.routes.types import ExportedRoute
    from collections.abc import Callable
    from orionis.http.middleware import BaseMiddleware

# Precompiled pattern to normalise named capture groups for collision detection.
_NAMED_GROUP_RE: re.Pattern = re.compile(r"\(\?P<\w+>")
"""Precompiled pattern to normalise named capture groups for collision detection."""


def _validate_literal(fragment: str, path: str) -> None:
    """
    Reject unmatched braces and malformed parameter declarations.

    Parameters
    ----------
    fragment : str
        Literal text between parsed route parameters.
    path : str
        Full route path included in the validation error.

    Returns
    -------
    None
        Accept the fragment only if it contains no unmatched braces.

    Raises
    ------
    ValueError
        If a literal fragment contains a parameter delimiter.
    """
    if "{" in fragment or "}" in fragment:
        error_msg = f"Malformed route parameter in path '{path}'"
        raise ValueError(error_msg)


def _action_name(handler: Callable | type) -> str:
    """
    Return an importable handler name for boot-time dispatch and caching.

    Parameters
    ----------
    handler : collections.abc.Callable | type
        Callable or controller class whose qualified name identifies the action.

    Returns
    -------
    str
        An importable handler name for boot-time dispatch and caching.

    Raises
    ------
    ValueError
        If the handler is local to a function and cannot be imported at boot.
    """
    name = handler.__qualname__
    if "<locals>" in name:
        error_msg = f"Route handlers must be importable: {name}"
        raise ValueError(error_msg)
    return name


def _register_name(names: dict[str, str], route: ExportedRoute | dict) -> None:
    """
    Require one unambiguous URL template per route name.

    Parameters
    ----------
    names : dict[str, str]
        Mutable mapping of route names to their registered path templates.
    route : dict
        Exported route whose name and path are checked for conflicts.

    Returns
    -------
    None
        Record the first path for each name and leave unnamed routes alone.

    Raises
    ------
    ValueError
        If the same name refers to different path templates.
    """
    name = route.get("name")
    if name:
        previous = names.setdefault(name, route["path"])
        if previous != route["path"]:
            error_msg = f"Route name '{name}' refers to multiple paths."
            raise ValueError(error_msg)


def _has_policy(controller: type, policies: dict[int, tuple[type, bool]]) -> bool:
    """Check each controller once without calling descriptors or a custom hash.

    Parameters
    ----------
    controller : type
        Registered controller class.
    policies : dict
        Strong references and markers local to a single compilation.

    Returns
    -------
    bool
        Whether a static HTTP path has a controller-defined policy.
    """
    key = id(controller)
    if key not in policies:
        policy = getattr_static(controller, "http_protocol_policy", None)
        policies[key] = (controller, policy is not None)
    return policies[key][1]


def _is_page(route: dict) -> bool:
    """
    Check page-only metadata after applying the file and group profile.

    Parameters
    ----------
    route : dict
        Route metadata after applying group defaults.

    Returns
    -------
    bool
        Whether this action belongs to a dedicated page file.
    """
    page = route.get("kind") == "inertia"
    if not page and "page_form" in route:
        message = "Declare pageForm only in a page route file."
        raise ValueError(message)
    return page


class RouteCompiler(IRouteCompiler):
    """Compile declared routes into runtime dispatch metadata."""

    def compile(
        self,
        routes: Sequence[ExportedRoute | dict],
        fallback: tuple | None,
        app_middleware: list[type] | None = None,
    ) -> tuple[dict[str, dict], tuple | None]:
        """
        Compile a list of raw route dicts into a ready-to-dispatch structure.

        Parameters
        ----------
        routes : list[dict]
            Raw route dicts as returned by ``Router.export()["routes"]``.
        fallback : tuple | None
            Raw fallback tuple from ``Router.export()["fallback"]``.
        app_middleware : list[type] | None, optional
            Global middleware classes to prepend to every route's middleware
            stack before route-specific middleware is applied.

        Returns
        -------
        tuple[dict[str, dict], tuple | None]
            A pair ``(compiled_routes, fallback)`` where
            ``compiled_routes`` maps each HTTP method to
            ``{"static": {path: CompiledRoute},
            "dynamic": [CompiledRoute, ...]}``. Dynamic lists are
            sorted descending by ``priority_score`` so more-specific
            patterns are matched first.

        Raises
        ------
        ValueError
            If two dynamic routes produce the same structural URL
            pattern (collision).
        TypeError
            If an invokable class does not define ``__call__``.
        """
        compiled_routes: dict[str, dict] = {}
        seen_signatures: dict[str, str] = {}
        names: dict[str, str] = {}
        policies: dict[int, tuple[type, bool]] = {}

        for route in routes:
            _register_name(names, route)
            method = route["method"]
            path = route["path"]
            is_static, compiled = self.__compileRoute(
                route,
                policies,
                app_middleware,
            )

            method_bucket = compiled_routes.get(method)
            if method_bucket is None:
                method_bucket = {"static": {}, "dynamic": []}
                compiled_routes[method] = method_bucket

            if is_static:
                static_bucket = method_bucket["static"]
                if path in static_bucket:
                    error_msg = (
                        f"Route conflict detected for {method} "
                        f"'{path}':\n"
                        "  A static route with the same method and path "
                        "is already registered."
                    )
                    raise ValueError(error_msg)

                static_bucket[path] = compiled
            else:
                # Collision detection: two dynamic routes whose regex patterns
                # are structurally identical would match identical URLs,
                # making one unreachable.
                signature = self.__routeSignature(method, compiled.regex)
                if signature in seen_signatures:
                    error_msg = (
                        f"Route conflict detected for {method} "
                        f"'{path}':\n"
                        f"  '{path}' and "
                        f"'{seen_signatures[signature]}' produce the same "
                        "URL pattern and would collide at dispatch.\n"
                        f"  Signature: {signature}"
                    )
                    raise ValueError(error_msg)
                seen_signatures[signature] = path
                method_bucket["dynamic"].append(compiled)

        # Sort each method's dynamic routes by specificity (descending).
        # More static segments → higher score → matched first.
        priority_key = attrgetter("priority_score")
        for bucket in compiled_routes.values():
            bucket["dynamic"].sort(
                key=priority_key,
                reverse=True,
            )

        return compiled_routes, fallback

    @staticmethod
    def compilePath(
        path: str,
    ) -> tuple[bool, re.Pattern | None, dict[str, Callable]]:
        """
        Determine whether a path is static or dynamic and compile its regex.

        This method is intentionally public so that
        :class:`orionis.http.routes.route_cache.RouteCache`
        can call it during cache deserialisation to reconstruct ``regex``
        and ``converters`` without ever persisting callable objects.

        Parameters
        ----------
        path : str
            The route path, e.g. ``'/users/{id:int}'``.

        Returns
        -------
        tuple[bool, ``re.Pattern`` | None, dict[str, collections.abc.Callable]]
            ``(is_static, regex, converters)`` — ``regex`` and
            ``converters`` are ``None`` / empty for static paths.
        """
        if "{" not in path and "}" not in path:
            return True, None, {}

        regex, converters = RouteCompiler.__buildPathRegex(path)
        return False, regex, converters

    # ── Private helpers ───────────────────────────────────────────────────────

    def __compileRoute(  # NOSONAR
        self,
        route: ExportedRoute | dict,
        policies: dict[int, tuple[type, bool]],
        app_middleware: list[type] | None = None,
    ) -> tuple[bool, CompiledRoute]:
        """
        Compile a single raw route dict into a ``CompiledRoute``.

        Parameters
        ----------
        route : orionis.http.routes.types.ExportedRoute or dict
            Exported handler, transport, middleware, and optional API guard.
        policies : dict
            Controller policy markers shared within this compilation only.
        app_middleware : list[type] or None, optional
            Global middleware applied before route-specific HTTP middleware.

        Returns
        -------
        tuple[bool, orionis.http.routes.entities.compiled_route.CompiledRoute]
            ``(is_static, compiled_route)``.
        """
        # Determine the final middleware stack for this route, respecting
        # global and route-specific middleware and exclusions.
        protocol = (
            RouteProtocol.WEBSOCKET
            if route["method"] == "WEBSOCKET"
            else RouteProtocol.HTTP
        )
        if RouteProtocol(route.get("protocol", protocol)) is not protocol:
            error_msg = "Route protocol does not match its dispatch method"
            raise ValueError(error_msg)
        without_middleware = set(route.get("without_middleware", ()))
        middleware = list(route.get("middleware", ()))
        seen: set[type[BaseMiddleware]] = set()
        stack: list[type[BaseMiddleware]] = []

        # Global middleware first
        for mw in () if protocol is RouteProtocol.WEBSOCKET else app_middleware or ():
            if mw in without_middleware or mw in seen:
                continue
            seen.add(mw)
            stack.append(mw)

        # Route middleware second
        for mw in middleware:
            if mw in without_middleware or mw in seen:
                continue
            is_socket_middleware = issubclass(mw, WebSocketMiddleware)
            if is_socket_middleware != (protocol is RouteProtocol.WEBSOCKET):
                error_msg = "Route middleware must match its HTTP/WebSocket protocol"
                raise TypeError(error_msg)
            seen.add(mw)
            stack.append(mw)

        # Store the middleware execution order as a tuple.
        compiled_middlewares = tuple(stack)

        # Resolve the action type and build the action descriptor for dispatch.
        path = route["path"]
        if protocol is RouteProtocol.WEBSOCKET and route.get("view") is not None:
            error_msg = "WebSocket routes require a connection handler, not a view"
            raise ValueError(error_msg)
        route_type, action = self.__buildAction(route)
        hub_protocol = route.get("hub_protocol")
        if route_type is RouteType.HUB and (
            protocol is not RouteProtocol.WEBSOCKET
            or hub_protocol not in ("json", "msgpack")
        ):
            error_msg = "Hub routes require WebSocket and a json or msgpack codec"
            raise ValueError(error_msg)
        is_static, regex, converters = self.compilePath(path)
        segment_count, priority_score = self.__routeMetrics(path)

        # A policy can govern all verbs at the same path. Retain only its
        # presence so OpenAPI generation need not import a hidden controller.
        has_policy = False
        if (
            is_static
            and protocol is RouteProtocol.HTTP
            and route_type
            in (
                RouteType.CONTROLLER,
                RouteType.INVOKABLE,
            )
        ):
            controller = (
                route["class"]
                if route_type is RouteType.CONTROLLER
                else route["callable_handler"]
            )
            has_policy = _has_policy(controller, policies)

        # Build the CompiledRoute with all the resolved information.
        page = _is_page(route)
        constructor = CompiledPageRoute if page else CompiledRoute
        compiled = constructor(
            **({"page_form": route.get("page_form")} if page else {}),
            path=path,
            method=route["method"],
            type=route_type,
            action=action,
            name=route.get("name"),
            regex=regex,
            segment_count=segment_count,
            priority_score=priority_score,
            kind="web" if page else route.get("kind", "web"),
            public=route.get("public", False),
            auth_guard=route.get("auth_guard"),
            documentation=route.get("documentation"),
            has_endpoint_policy=has_policy,
            converters=converters,
            middleware=middleware,
            without_middleware=without_middleware,
            compiled_middlewares=compiled_middlewares,
            protocol=protocol,
            hub_protocol=hub_protocol,
        )
        return is_static, compiled

    @staticmethod
    def __buildAction(route: ExportedRoute | dict) -> tuple[RouteType, dict]:
        """
        Resolve the handler type and build the action descriptor for a route.

        Parameters
        ----------
        route : dict
            Raw route dictionary from the router export.

        Returns
        -------
        tuple[orionis.http.routes.enums.route_types.RouteType, dict]
            A tuple of the resolved ``RouteType`` and an action
            descriptor dict containing the information needed to
            dispatch the request.

        Raises
        ------
        TypeError
            If an invokable class does not define ``__call__``.
        """
        # View routes carry only a template name, so they stay JSON-safe and
        # survive the compiled route cache without importing any module.
        hub = route.get("hub")
        if hub is not None:
            return RouteType.HUB, {
                "class": _action_name(hub),
                "module": hub.__module__,
            }
        view_name = route.get("view")
        if view_name is not None:
            return RouteType.VIEW, {"view": view_name}

        callable_handler = route.get("callable_handler")

        if callable_handler is not None:
            parse_action(callable_handler)
            if isinstance(callable_handler, type):
                return RouteType.INVOKABLE, {
                    "class": _action_name(callable_handler),
                    "module": callable_handler.__module__,
                    "method": "__call__",
                }
            return RouteType.FUNCTION, {
                "function": _action_name(callable_handler),
                "module": callable_handler.__module__,
            }

        # Controller-based route: [ControllerClass, 'method_name']
        _class, handler = parse_action([route.get("class"), route.get("handler")])
        return RouteType.CONTROLLER, {
            "class": _action_name(_class),
            "module": _class.__module__,
            "method": handler,
        }

    @staticmethod
    def __buildPathRegex(
        path: str,
    ) -> tuple[re.Pattern, dict[str, Callable]]:
        """
        Compile a route path with placeholders into a regex and converters.

        Parameters
        ----------
        path : str
            Route path containing placeholders,
            e.g. ``'/user/{id:int}'``.

        Returns
        -------
        tuple[``re.Pattern``, dict[str, collections.abc.Callable]]
            Compiled regex pattern and a dict mapping parameter names
            to their converter callables.

        Raises
        ------
        ValueError
            If an unknown parameter type is encountered in the path.
        """
        param_types = PARAM_TYPES
        converters: dict[str, Callable] = {}
        parts: list[str] = []
        last_end = 0

        # Iterate over placeholders and build the regex incrementally.
        # Static segments are escaped so characters like '.' are literals.
        for match in path_tokens(path):
            fragment = path[last_end : match.start()]
            _validate_literal(fragment, path)
            parts.append(re.escape(fragment))
            name, type_name = match.groups()
            if not name.isidentifier() or name in converters:
                error_msg = f"Invalid or duplicate parameter '{name}' in path '{path}'"
                raise ValueError(error_msg)
            if type_name is None:
                type_name = "str"
            if type_name not in param_types:
                error_msg = f"Unknown parameter type: '{type_name}' in path '{path}'"
                raise ValueError(error_msg)
            type_info = param_types[type_name]
            parts.append(f"(?P<{name}>{type_info['pattern']})")
            converters[name] = type_info["converter"]
            last_end = match.end()

        # Escape any remaining static tail after the last placeholder.
        tail = path[last_end:]
        _validate_literal(tail, path)
        parts.append(re.escape(tail))

        regex = re.compile(f"^{''.join(parts)}$")
        return regex, converters

    @staticmethod
    def __routeSignature(method: str, regex: re.Pattern) -> str:
        """
        Build a collision-detection key for a dynamic route.

        Two routes collide when they match the same set of URLs regardless
        of parameter names, e.g. ``/users/{id}`` and ``/users/{name}``
        both produce ``^/users/(?P<param>[^/]+)$``.

        The key normalises every named capture group to the fixed
        placeholder ``param`` and prefixes with the HTTP method::

            GET:^/users/(?P<param>[^/]+)$

        Parameters
        ----------
        method : str
            HTTP method in uppercase.
        regex : ``re.Pattern``
            Compiled route regex.

        Returns
        -------
        str
            Normalised signature string.
        """
        normalised = _NAMED_GROUP_RE.sub("(?P<param>", regex.pattern)
        return f"{method}:{normalised}"

    @staticmethod
    def __routeMetrics(path: str) -> tuple[int, int]:
        """
        Compute the segment count and specificity score for a route path.

        Higher scores are more specific and should be matched first.
        The formula weights static segments heavily so that
        ``/users/me`` (score 20) always beats ``/users/{id}``
        (score 9).

        Parameters
        ----------
        path : str
            The route path, e.g. ``'/users/{id}/settings'``.

        Returns
        -------
        tuple[int, int]
            ``(segment_count, priority_score)`` where the score is
            ``static_segments * 10 - dynamic_segments``.
        """
        # Count static and dynamic segments in a single pass.
        static = 0
        dynamic = 0
        for s in path.split("/"):
            if not s:
                continue
            if "{" in s:
                dynamic += 1
            else:
                static += 1
        return static + dynamic, static * 10 - dynamic
