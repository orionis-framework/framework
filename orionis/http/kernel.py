# ruff: noqa: BLE001, C901, PLC0415, TC001, TRY400
# Keep runtime reflection annotations and intentionally deferred imports.
# Preserve error ownership, cleanup, and non-recursive failure reporting.
"""Serve concurrent requests within one worker event loop."""

import asyncio
import importlib
import logging
from operator import attrgetter
from threading import BoundedSemaphore
from typing import TYPE_CHECKING, cast
import msgspec
from orionis.auth.context.functions import current_auth_context
from orionis.auth.exceptions import (
    AuthenticationException,
    AuthorizationException,
    JwtAuthenticationException,
    JwtRefreshException,
    JwtRequestException,
)
from orionis.auth.middleware.resolve_identity import (
    ResolveIdentityMiddleware,
    ResolveJwtIdentityMiddleware,
    ResolveSessionIdentityMiddleware,
    ResolveTokenIdentityMiddleware,
)
from orionis.console.debug.dumper import HttpDump
from orionis.console.output.http_request import HTTPRequestPrinter
from orionis.container.context.manager import ScopeManager
from orionis.container.entities.invocation import callable_plan, warm_controller_plan
from orionis.failure.contracts.catch import ICatch
from orionis.failure.enums.kernel_type import KernelContext
from orionis.failure.runtime import capture, capture_result
from orionis.foundation.contracts.application import IApplication
from orionis.foundation.enums.lifespan import Lifespan
from orionis.foundation.enums.runtimes import Runtime
from orionis.foundation.config.http.entitites.body import HTTPBodyLimits
from orionis.foundation.config.http.entitites.websocket import HTTPWebSocket
from orionis.http._schema_response import SchemaResponseOptions
from orionis.http.adapters.request.asgi import ASGITransportAdapter
from orionis.http.adapters.request.rsgi import RSGITransportAdapter
from orionis.http.adapters.response.asgi import ASGIResponseAdapter
from orionis.http.adapters.response.rsgi import RSGIResponseAdapter
from orionis.http.adapters.websocket.asgi import ASGIWebSocketTransport
from orionis.http.contracts.kernel import IKernelHTTP
from orionis.http.contracts.endpoint_policy import IHttpEndpointPolicy
from orionis.http.default.responses import DefaultResponses
from orionis.http.enums.interfaces import Interface
from orionis.http.enums.status import HTTPStatus
from orionis.http.exceptions.response_validation import ResponseValidationException
from orionis.http.layer.shared.cors import CORSMiddleware
from orionis.http.layer.shared.maintenance import UnderMaintenanceMiddleware
from orionis.http.layer.shared.proxies import ProxiesMiddleware
from orionis.http.layer.shared.rate_limit import RateLimitMiddleware
from orionis.http.layer.shared.security import SecurityMiddleware
from orionis.http.layer.web.csrf_token import CSRFTokenMiddleware
from orionis.http.layer.web.start_session import StartSessionMiddleware
from orionis.http.payload.body import PayloadTooLargeException
from orionis.http.request import Request
from orionis.http.responses import JSONResponse, Response
from orionis.http.routes.entities.compiled_route import CompiledPageRoute
from orionis.http.routes.enums.route_types import RouteType
from orionis.http.routes.enums.protocols import RouteProtocol
from orionis.http.routes.exceptions.route_not_found import RouteNotFound
from orionis.http.routes.exceptions.method_not_allowed import MethodNotAllowed
from orionis.http.routes.loader import RouteLoader
from orionis.http.routes.functions import normalize_request_path
from orionis.http.routes.route_resolver import RouteResolver
from orionis.http.validation import validation_response
from orionis.http.websocket import WebSocket, WebSocketDisconnected
from orionis.schemas.exceptions.validation import ValidationException
from orionis.schemas.schema import Schema
from orionis.schemas.validator import Schema as SchemaValidator
from orionis.support.facades.view import View

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from granian._granian import RSGIWebsocketProtocol
    from granian.rsgi import HTTPProtocol, Scope, WebsocketProtocol
    from orionis.http.adapters.request.contracts.transport import TransportAdapter
    from orionis.http.default.contracts.responses import IDefaultResponses
    from orionis.http.routes.contracts.loader import IRouteLoader
    from orionis.http.routes.entities.compiled_route import CompiledRoute
    from orionis.http.routes.entities.resolved_route import ResolvedRoute
    from orionis.inertia.http.dispatcher import PageRuntime
    from orionis.realtime.runtime import HubRuntime

# Kernel context identifier reused across all request scopes.
_KERNEL_CONTEXT: KernelContext = KernelContext.HTTP
_LOGGER = logging.getLogger(__name__)
"""Logger used by ``kernel``."""
_SHUTDOWN_TIMEOUT = 5.0
"""Shutdown timeout value used by ``kernel``."""


class _MiddlewareNext[T]:
    """Hold one request-local continuation that can be consumed only once."""

    __slots__ = ("_args", "_called", "_terminal")
    """Declare the instance attribute slots reserved by this class."""

    def __init__(self, terminal: Callable, args: tuple) -> None:
        """
        Bind a continuation to its fixed arguments.

        Parameters
        ----------
        terminal : collections.abc.Callable
            Asynchronous next middleware or handler.
        args : tuple
            Arguments supplied when advancing the pipeline.

        Returns
        -------
        None
            The continuation is ready for one invocation.
        """
        self._terminal = terminal
        """Asynchronous next middleware or handler."""
        self._args = args
        """Arguments supplied when advancing the pipeline."""
        self._called = False
        """Called flag used by ``_MiddlewareNext``."""

    async def __call__(self) -> T:
        """
        Advance once, including when concurrent tasks call the continuation.

        Returns
        -------
        orionis.http.Response
            Response returned by the next middleware or handler.

        Raises
        ------
        RuntimeError
            If the middleware already consumed this continuation.
        """
        if self._called:
            error_msg = "next() has already been called in this middleware layer."
            raise RuntimeError(error_msg)
        self._called = True
        return await self._terminal(*self._args)


class _MiddlewarePipeline[T]:
    """
    Run the middleware pipeline with request-local state.

    A single instance encapsulates the execution state for one middleware stack
    invocation. Each layer receives a fixed continuation so concurrent
    invocations cannot change the depth observed by another middleware.
    """

    __slots__ = (
        "_called",
        "_instances",
        "_n",
        "_request",
        "_terminal",
        "_terminal_args",
    )
    """Declare the instance attribute slots reserved by this class."""

    def __init__(
        self,
        instances: tuple,
        request: Request | WebSocket,
        terminal: Callable[..., Awaitable[T]],
        terminal_args: tuple = (),
    ) -> None:
        """
        Store the middleware stack and terminal callable for one request.

        Parameters
        ----------
        instances : tuple
            Ordered tuple of pre-built middleware instances.
        request : orionis.http.Request
            Incoming HTTP request forwarded to each layer.
        terminal : Callable[``...``, Awaitable[Response]]
            Async callable invoked after all middleware layers have run.
        terminal_args : tuple, optional
            Positional arguments forwarded to the terminal callable.

        Returns
        -------
        None
            Store the middleware stack and terminal callable for one request.
        """
        self._instances = instances
        """Ordered tuple of pre-built middleware instances."""
        self._request = request
        """Incoming HTTP request forwarded to each layer."""
        self._terminal = terminal
        """Async callable invoked after all middleware layers have run."""
        self._terminal_args = terminal_args
        """Positional arguments forwarded to the terminal callable."""
        self._n = len(instances)
        """N produced by ``len``."""
        self._called = False
        """Called flag used by ``_MiddlewarePipeline``."""

    async def __call__(self) -> T:
        """
        Start the middleware stack once for this request.

        Returns
        -------
        ``T``
            Result produced by the middleware stack or terminal.

        Raises
        ------
        RuntimeError
            If this pipeline has already started.
        """
        if self._called:
            error_msg = "next() has already been called in this middleware layer."
            raise RuntimeError(error_msg)
        self._called = True
        return await self.__advance(0)

    async def __advance(self, depth: int) -> T:
        """
        Invoke the layer at a fixed depth with its own continuation.

        Parameters
        ----------
        depth : int
            Position of the middleware or terminal to execute.

        Returns
        -------
        ``T``
            Result returned by this middleware and its descendants.
        """
        if depth >= self._n:
            return await self._terminal(*self._terminal_args)
        continuation = _MiddlewareNext(self.__advance, (depth + 1,))
        return await self._instances[depth].handle(self._request, continuation)


class KernelHTTP(IKernelHTTP):
    """Serve concurrent requests within one worker event loop."""

    __slots__ = (
        "__api_guard",
        "__api_middleware",
        "__app",
        "__asgi_adapter",
        "__body_limits",
        "__boot",
        "__catch",
        "__cls_dispatch",
        "__cors",
        "__default_responses",
        "__endpoint_policies",
        "__fallback",
        "__fn_dispatch",
        "__health_path",
        "__hub_dispatch",
        "__jwt_middleware",
        "__middleware_cache",
        "__pages",
        "__printer_enabled",
        "__proxies",
        "__rate_limit",
        "__rate_limit_enabled",
        "__request_printer",
        "__request_slots",
        "__routes",
        "__rsgi_adapter",
        "__security",
        "__under_maintenance",
        "__view_dispatch",
        "__web_middleware",
        "__websocket_config",
        "__websocket_slots",
        "__websocket_tasks",
    )
    """Declare the instance attribute slots reserved by this class."""

    def __init__(
        self,
        app: IApplication,
        catch: ICatch,
    ) -> None:
        """
        Initialize the HTTP kernel with application and failure handler.

        Parameters
        ----------
        app : orionis.IApplication
            Application instance providing configuration and DI container.
        catch : orionis.failure.contracts.ICatch
            Failure handler used to format unhandled exceptions.

        Returns
        -------
        None
            Initialize the HTTP kernel with application and failure handler.
        """
        self.__app = app
        """Application instance providing configuration and DI container."""
        self.__pages: PageRuntime | None = None
        """Optional page runtime used only for compiled web pages."""
        self.__boot: bool = False
        """Boot flag used by ``KernelHTTP``."""
        self.__catch: ICatch = catch
        """Failure handler used to format unhandled exceptions."""
        self.__body_limits = HTTPBodyLimits()
        """Body limits produced by ``HTTPBodyLimits``."""
        self.__request_slots = self.__body_limits.max_concurrent_requests
        """
        Request slots obtained from ``self.__body_limits.max_concurrent_requests``.
        """
        self.__websocket_config = HTTPWebSocket()
        """Websocket config produced by ``HTTPWebSocket``."""
        self.__websocket_slots = BoundedSemaphore(
            self.__websocket_config.max_connections,
        )
        """Synchronization primitive controlling access to websocket slots."""
        self.__websocket_tasks: set[asyncio.Task] = set()
        """Websocket tasks produced by ``set``."""
        # Associate each route middleware stack with its instances.
        self.__middleware_cache: dict[tuple, tuple] = {}
        """Associate each route middleware stack with its instances."""
        self.__endpoint_policies: dict[str, IHttpEndpointPolicy] = {}
        """Compiled policies associated with each dispatched endpoint."""

    def disconnectPaths(self) -> frozenset[str]:
        """
        Expose compiled endpoint opt-ins to the application transport wrapper.

        Returns
        -------
        frozenset[str]
            Result of the operation described above.
        """
        return frozenset(
            path
            for path, policy in self.__endpoint_policies.items()
            if policy.monitor_disconnects
        )

    async def __configureApiGuards(self) -> None:
        """Validate API guard selection and build the optional JWT pipeline.

        Returns
        -------
        None
            Store the default API guard and prepare any required JWT middleware.

        Raises
        ------
        ValueError
            If a guard is unknown, a route conflicts with its identity middleware,
            or an API route requires JWT while JWT is disabled.
        """
        api_guard = self.__app.config("auth.api_guard")
        if api_guard is None:
            api_guard = "token"
        if not isinstance(api_guard, str) or api_guard not in ("token", "jwt"):
            error_msg = "Unknown API authentication guard."
            raise ValueError(error_msg)
        self.__api_guard = api_guard
        """Select the bearer guard for API routes that inherit the default."""
        default_jwt = self.__app.config("auth.default") == "jwt"
        jwt_required = api_guard == "jwt"
        for route in self.__routes.allRoutes():
            if self.__validateRouteGuard(route, default_jwt=default_jwt):
                jwt_required = True
        if jwt_required and self.__app.config("auth.jwt.enabled") is not True:
            error_msg = "JWT API routes require auth.jwt.enabled."
            raise ValueError(error_msg)
        self.__jwt_middleware: tuple = (
            (await self.__app.build(ResolveJwtIdentityMiddleware),)
            if jwt_required
            else ()
        )
        """Hold the identity middleware for routes that select JWT."""

    def __validateRouteGuard(self, route: CompiledRoute, *, default_jwt: bool) -> bool:
        """Check that each HTTP identity resolver agrees with the route's guard.

        Parameters
        ----------
        route : orionis.http.routes.entities.compiled_route.CompiledRoute
            Compiled route with its middleware in execution order.
        default_jwt : bool
            Whether an unpinned resolver on a public route starts with JWT.

        Returns
        -------
        bool
            Whether the route requires the JWT identity pipeline.

        Raises
        ------
        ValueError
            If a resolver would switch the route into or out of JWT authentication.
        """
        if route.protocol is not RouteProtocol.HTTP:
            return False
        jwt_route = (
            not route.public
            and route.kind == "api"
            and (route.auth_guard or self.__api_guard) == "jwt"
        )
        # Public routes start without a context. Unpinned resolvers then
        # reuse the guard established by the preceding resolver.
        resolves_jwt = jwt_route or (route.public and default_jwt)
        for middleware in route.compiled_middlewares:
            if not issubclass(middleware, ResolveIdentityMiddleware):
                continue
            if middleware.guard is not None:
                resolves_jwt = middleware.guard == "jwt"
            if resolves_jwt != jwt_route:
                error_msg = (
                    f"Authentication middleware on {route.path} conflicts with "
                    "the selected guard. JWT requires a non-public HTTP API route."
                )
                raise ValueError(error_msg)
        return jwt_route

    async def boot(self) -> None:
        """
        Prepare route dispatch, identity resolution, and transport adapters.

        Returns
        -------
        None
            Initialize the worker once before it accepts requests.
        """
        # Prevent redundant initialization on repeated calls.
        if self.__boot:
            return

        # Load the page runtime before building the shared HTTP dispatch tables.
        if getattr(self.__app, "routePages", ()):
            from orionis.inertia.runtime import compose
        else:
            compose = None

        # Build the route resolver from the loaded route definitions.
        table = self.__routeResolve(
            route_loader=await self.__app.build(RouteLoader),
        )
        await self.__configureApiGuards()

        # Eagerly import all handler modules and build int-keyed dispatch tables.
        await self.__preloadHandlers()

        # Pre-build middleware instance tuples for every route stack.
        await self.__preloadMiddleware()

        # Resolve web identities only after session restoration and CSRF checks.
        self.__web_middleware: tuple = (
            await self.__app.build(StartSessionMiddleware),
            CSRFTokenMiddleware(config=self.__app.config("http").get("csrf", {})),
            await self.__app.build(ResolveSessionIdentityMiddleware),
        )
        """Resolve web identities only after session restoration and CSRF checks."""
        if compose is not None:
            self.__pages = await compose(
                self.__app,
                self.__routes,
                self.__web_middleware,
                self.__middleware_cache,
                self.__fn_dispatch,
                self.__cls_dispatch,
                self.__catch,
                _MiddlewarePipeline,
                KernelHTTP.__callHandler,
            )

        # Build the default response factory for common HTTP error responses.
        self.__default_responses: IDefaultResponses = await self.__app.build(
            DefaultResponses,
        )
        """Build the default response factory for common HTTP error responses."""
        if isinstance(self.__default_responses, DefaultResponses):
            self.__default_responses.bindRoutes(table)

        # Instantiate global middleware from the application HTTP configuration.
        self.__defaultMiddleware(
            http_config=self.__app.config("http"),
            default_responses=self.__default_responses,
            under_maintenance=self.__app.underMaintenance(),
        )
        self.__health_path = self.__app.routeHealthCheck.rstrip("/")
        """Health path produced by ``self.__app.routeHealthCheck.rstrip``."""

        # API identity resolution uses Bearer credentials without starting a session.
        self.__api_middleware: tuple = (
            await self.__app.build(ResolveTokenIdentityMiddleware),
        )
        """Resolve a personal access token for API routes using the token guard."""

        # Protocol-level response adapters for RSGI and ASGI transports.
        self.__rsgi_adapter = await self.__app.build(RSGIResponseAdapter)
        """Protocol-level response adapters for RSGI and ASGI transports."""
        self.__asgi_adapter = await self.__app.build(ASGIResponseAdapter)
        """Adapter translating ASGI request events into framework operations."""

        # Request logger; only active when the application runs in debug mode.
        self.__request_printer = await self.__app.build(HTTPRequestPrinter)
        """Request logger; only active when the application runs in debug mode."""
        self.__request_printer.setEnabled(enabled=self.__app.isDebug())
        # Record whether requests should be timed and logged.
        self.__printer_enabled: bool = self.__app.isDebug()
        """Record whether requests should be timed and logged."""

        # Resolve the registered fallback handler.
        _raw_fallback = self.__routes.fallback()
        self.__fallback: tuple | None = (
            _raw_fallback
            if (_raw_fallback is not None and _raw_fallback != (None, None))
            else None
        )
        """Handler or route selected when no ordinary route matches."""

        if any(
            route.protocol is RouteProtocol.WEBSOCKET
            for route in self.__routes.allRoutes()
        ):
            self.__app.on(
                Lifespan.SHUTDOWN,
                self.__shutdownWebSockets,
                runtime=Runtime.HTTP,
            )
        self.__boot = True

    def __routeResolve(
        self,
        route_loader: IRouteLoader,
    ) -> dict:
        """
        Initialize route resolver with loaded routes.

        Build a route resolver instance configured with routes loaded
        from the provided route loader and cache settings.

        Parameters
        ----------
        route_loader : orionis.http.routes.contracts.loader.IRouteLoader
            Route loader instance to discover and load routes.

        Returns
        -------
        dict
            Same compiled table for dispatch and the built-in API reference.
        """
        # Build the resolver with compiled routes and a fixed hot-cache budget.
        table = route_loader.load()
        self.__routes = RouteResolver(
            routes=table,
            fallback=route_loader.fallback,
            hot_cache_size=512,
        )
        """Build the resolver with compiled routes and a fixed hot-cache budget."""
        return table

    async def __preloadHandlers(self) -> None:
        """
        Import route handlers and prepare their dependency metadata at boot time.

        Populates two int-keyed dispatch tables using route object identity,
        eliminating per-request module imports, attribute lookups, and tuple
        key construction from the handler invocation hot path. View routes are
        stored in a third table holding only their template name. Ordinary
        constructor and action plans are prepared without resolving services
        or creating controller instances. Custom descriptors remain lazy.

        Returns
        -------
        None
            Import route handlers and prepare their dependency metadata at boot time.
        """
        fn_dispatch: dict[int, object] = {}
        cls_dispatch: dict[int, tuple[type, str]] = {}
        view_dispatch: dict[int, str] = {}
        hub_dispatch: dict[int, HubRuntime] = {}
        module_cache: dict[str, object] = {}
        policy_instances: dict[type[IHttpEndpointPolicy], IHttpEndpointPolicy] = {}

        # Walk every registered route once and store fully resolved callables.
        for route in self.__routes.allRoutes():
            action = route.action
            route_id = id(route)

            # View routes have no Python handler; bind the template directly.
            if route.type is RouteType.VIEW:
                view_dispatch[route_id] = action["view"]
                continue

            module_name = action["module"]
            module = module_cache.get(module_name)
            if module is None:
                module = importlib.import_module(module_name)
                module_cache[module_name] = module

            if route.type is RouteType.HUB:
                # Realtime is imported only when a Hub route needs its runtime.
                realtime = importlib.import_module("orionis.realtime.runtime")
                contracts = importlib.import_module(
                    "orionis.realtime.contracts.manager",
                )

                hub = attrgetter(action["class"])(module)
                hub_dispatch[route_id] = realtime.HubRuntime(
                    self.__app,
                    await self.__app.make(contracts.IConnectionManager),
                    hub,
                    route.hub_protocol or "json",
                )
            elif route.type is RouteType.FUNCTION:
                function = attrgetter(action["function"])(module)
                callable_plan(function)
                fn_dispatch[route_id] = function
            else:
                controller = attrgetter(action["class"])(module)
                method = action["method"]
                warm_controller_plan(controller, method)
                cls_dispatch[route_id] = (controller, method)
                await self.__preloadEndpointPolicy(controller, route, policy_instances)

        self.__fn_dispatch: dict[int, object] = fn_dispatch
        """Fn dispatch supplied through ``fn_dispatch``."""
        self.__cls_dispatch: dict[int, tuple[type, str]] = cls_dispatch
        """Cls dispatch supplied through ``cls_dispatch``."""
        self.__view_dispatch: dict[int, str] = view_dispatch
        """View dispatch supplied through ``view_dispatch``."""
        self.__hub_dispatch = hub_dispatch
        """Hub dispatch supplied through ``hub_dispatch``."""

    async def __preloadEndpointPolicy(
        self,
        controller: type,
        route: CompiledRoute,
        policy_instances: dict[type[IHttpEndpointPolicy], IHttpEndpointPolicy],
    ) -> None:
        """
        Bind one validated policy instance to a static HTTP endpoint.

        Parameters
        ----------
        controller : type
            Controller declaring an optional HTTP protocol policy.
        route : orionis.http.routes.entities.compiled_route.CompiledRoute
            Compiled route associated with the controller.
        policy_instances : dict[type[IHttpEndpointPolicy], IHttpEndpointPolicy]
            Policy instances already constructed during this kernel boot.

        Returns
        -------
        None
            The endpoint uses the shared policy instance for its policy type.

        Raises
        ------
        TypeError
            If a policy is not a policy class or the route is dynamic.
        """
        policy_type = getattr(controller, "http_protocol_policy", None)
        if policy_type is None or route.protocol is not RouteProtocol.HTTP:
            return
        if (
            route.regex is not None
            or not isinstance(policy_type, type)
            or not issubclass(policy_type, IHttpEndpointPolicy)
        ):
            error_msg = "HTTP endpoint policies require a static path and policy class"
            raise TypeError(error_msg)
        policy = policy_instances.get(policy_type)
        if policy is None:
            policy = await self.__app.build(policy_type)
            policy_instances[policy_type] = policy
        self.__endpoint_policies[route.path] = policy

    def __defaultMiddleware(
        self,
        http_config: dict,
        default_responses: IDefaultResponses,
        *,
        under_maintenance: bool = False,
    ) -> None:
        """
        Initialize default HTTP middleware stack.

        Configure and instantiate the default middleware chain including
        proxies, security, CORS, and rate limiting middleware.

        Parameters
        ----------
        http_config : dict
            HTTP configuration dictionary with middleware settings.
        default_responses : orionis.http.default.contracts.responses.IDefaultResponses
            Default response handler for middleware rejections.

        under_maintenance : bool
            Whether maintenance mode is active when the middleware stack is built.

        Returns
        -------
        None
            Initialize default HTTP middleware stack.
        """
        limits = http_config.get("body_limits", {})
        websocket = http_config.get("websocket", {})
        self.__websocket_config = (
            websocket
            if isinstance(websocket, HTTPWebSocket)
            else HTTPWebSocket(**websocket)
        )
        self.__websocket_slots = BoundedSemaphore(
            self.__websocket_config.max_connections,
        )
        self.__body_limits = (
            limits if isinstance(limits, HTTPBodyLimits) else HTTPBodyLimits(**limits)
        )
        self.__request_slots = self.__body_limits.max_concurrent_requests
        self.__proxies = ProxiesMiddleware(
            config=http_config.get("proxies"),
        )
        """Proxies produced by ``ProxiesMiddleware``."""
        self.__security = SecurityMiddleware(
            config=http_config.get("security"),
            default_responses=default_responses,
        )
        """Security produced by ``SecurityMiddleware``."""
        self.__cors = CORSMiddleware(
            config=http_config.get("cors"),
        )
        """Cors produced by ``CORSMiddleware``."""
        self.__rate_limit = RateLimitMiddleware(
            config=http_config.get("rate_limit"),
            default_responses=default_responses,
        )
        """Rate limit produced by ``RateLimitMiddleware``."""
        self.__under_maintenance = UnderMaintenanceMiddleware(
            under_maintenance=under_maintenance,
            default_responses=default_responses,
        )
        """Middleware that serves the maintenance response when enabled."""
        # Record whether rate limiting is active.
        self.__rate_limit_enabled = self.__rate_limit.isEnabled()
        """Record whether rate limiting is active."""
        if (
            self.__rate_limit_enabled
            and http_config["rate_limit"].get("rate_limit_store", "memory") == "redis"
        ):
            self.__app.on(
                Lifespan.SHUTDOWN,
                self.__rate_limit.close,
                runtime=Runtime.HTTP,
            )

    async def __rsgiResponse(
        self,
        adapter: RSGITransportAdapter,
        response: Response,
        protocol: HTTPProtocol,
        policy: IHttpEndpointPolicy | None = None,
    ) -> None:
        """
        Send an RSGI HTTP response through the transport adapter.

        Apply CORS post-processing headers, log request details, and send
        the response back to the client via the RSGI protocol adapter.

        Parameters
        ----------
        adapter : orionis.http.adapters.request.rsgi.RSGITransportAdapter
            RSGI transport adapter with HTTP scope and client connection.
        response : orionis.http.Response
            HTTP response object to send to client.
        protocol : ``granian.rsgi.HTTPProtocol``
            RSGI HTTP protocol version indicator.

        policy : orionis.http.contracts.endpoint_policy.IHttpEndpointPolicy | None
            Optional endpoint policy that adapts the response before RSGI delivery.

        Returns
        -------
        None
            Send an RSGI HTTP response through the transport adapter.
        """
        try:
            if policy is not None:
                response = await policy.response(response)
            self.__cors.after(adapter, response)
            # Log request details only when the debug printer is active.
            if self.__printer_enabled:
                self.__request_printer.printRequest(adapter, response)
            return await self.__rsgi_adapter.send(adapter, response, protocol)
        except Exception as error:
            await capture(
                error,
                app=self.__app,
                flow="http",
                phase="send",
                metadata={"transport": "rsgi"},
            )
            raise

    async def __asgiResponse(
        self,
        adapter: TransportAdapter,
        response: Response,
        receive: object,
        send: object,
        policy: IHttpEndpointPolicy | None = None,
    ) -> None:
        """
        Send ASGI HTTP response through transport adapter.

        Apply CORS post-processing headers, log request details, and send
        the response back to the client via ASGI protocol adapter.

        Parameters
        ----------
        adapter : orionis.http.adapters.request.contracts.transport.TransportAdapter
            Transport adapter encapsulating the HTTP request.
        response : orionis.http.Response
            HTTP response object to send to client.
        receive : object
            ASGI receive callable for reading request body.
        send : object
            ASGI send callable for sending response.

        policy : orionis.http.contracts.endpoint_policy.IHttpEndpointPolicy | None
            Optional endpoint policy that adapts the response before ASGI delivery.

        Returns
        -------
        None
            Send ASGI HTTP response through transport adapter.
        """
        try:
            if policy is not None:
                response = await policy.response(response)
            self.__cors.after(adapter, response)
            # Log request details only when the debug printer is active.
            if self.__printer_enabled:
                self.__request_printer.printRequest(adapter, response)
            return await self.__asgi_adapter.send(
                adapter,
                response,
                receive,
                send,
            )
        except Exception as error:
            await capture(
                error,
                app=self.__app,
                flow="http",
                phase="send",
                metadata={"transport": "asgi"},
            )
            raise

    async def __globalMiddleware(
        self,
        adapter: TransportAdapter,
    ) -> Response | None:
        """
        Execute global middleware and serve packaged default-page assets.

        Process request through middleware pipeline: proxies detection,
        security validation, and CORS negotiation. Framework assets remain
        available during maintenance and after rate-limit rejections.

        Parameters
        ----------
        adapter : orionis.http.adapters.request.contracts.transport.TransportAdapter
            Transport adapter encapsulating the HTTP request.

        Returns
        -------
        orionis.http.Response | None
            HTTP response if middleware rejects request, None if request
            passes all middleware checks.
        """
        # Apply trusted-proxy IP and scheme normalization.
        adapter = self.__proxies.handle(adapter)
        # Default pages need their assets even when application access is denied.
        path = adapter.path()
        is_asset = path.startswith(DefaultResponses.ASSET_PREFIX)
        # Check shared maintenance state for application routes.
        if (
            not is_asset
            and path.rstrip("/") != self.__health_path
            and self.__app.underMaintenance()
        ):
            response = await self.__under_maintenance.handle(
                adapter,
                under_maintenance=True,
            )
            if response is not None:
                return response
        # Enforce baseline security header policies.
        response = await self.__security.handle(adapter)
        if response is not None:
            return response
        if is_asset and adapter.method() not in {"GET", "HEAD"}:
            return Response(status_code=405, headers={"Allow": "GET, HEAD"})
        # Validate origin and handle CORS preflight requests.
        response = self.__cors.before(adapter)
        if response is not None or not is_asset:
            return response
        return self.__default_responses.asset(
            path[len(DefaultResponses.ASSET_PREFIX) :],
        )

    async def __preloadMiddleware(self) -> None:
        """
        Pre-build middleware instances for all routes at boot time.

        Iterate every compiled route and eagerly resolve each middleware
        class through the container. Results are stored keyed by the
        immutable stack tuple so identical stacks share the same instances.

        Returns
        -------
        None
            Pre-build middleware instances for all routes at boot time.
        """
        for route in self.__routes.allRoutes():
            if route.method == "WEBSOCKET":
                continue
            stack = route.compiled_middlewares
            if stack and stack not in self.__middleware_cache:
                built = [await self.__app.build(mw_class) for mw_class in stack]
                self.__middleware_cache[stack] = tuple(built)

    async def __routeLayer(
        self,
        request: Request,
        resolved_route: ResolvedRoute,
    ) -> Response:
        """
        Establish the web or API context before running route middleware.

        Web routes restore the session and enforce CSRF checks. API routes use
        their selected bearer guard. Public routes skip automatic identity setup.
        Route middleware can require authentication for any of these profiles.

        Parameters
        ----------
        request : orionis.http.Request
            Incoming HTTP request.
        resolved_route : orionis.http.routes.entities.resolved_route.ResolvedRoute
            Resolved route metadata.

        Returns
        -------
        orionis.http.Response
            HTTP response produced by the middleware pipeline.
        """
        if resolved_route.route.public:
            if not resolved_route.route.compiled_middlewares:
                return await self.__callHandler(resolved_route, request)
            return await self.__requestLayer(request, resolved_route)
        if resolved_route.kind == "web":
            if isinstance(resolved_route.route, CompiledPageRoute):
                if self.__pages is None:
                    msg = "A compiled page requires an active Inertia runtime."
                    raise RuntimeError(msg)
                return await self.__pages.dispatch(self, request, resolved_route)
            instances = self.__web_middleware
            terminal = self.__webTerminal
        else:
            selected = resolved_route.route.auth_guard or self.__api_guard
            instances = (
                self.__jwt_middleware if selected == "jwt" else self.__api_middleware
            )
            terminal = self.__requestLayer

        if not instances:
            return await terminal(request, resolved_route)
        if len(instances) == 1:
            return await instances[0].handle(
                request,
                _MiddlewareNext(terminal, (request, resolved_route)),
            )

        # Keep continuation state local to this request.
        pipeline = _MiddlewarePipeline(
            instances=instances,
            request=request,
            terminal=terminal,
            terminal_args=(request, resolved_route),
        )
        return await pipeline()

    async def __webTerminal(
        self,
        request: Request,
        resolved_route: ResolvedRoute,
    ) -> Response:
        """
        Run the route pipeline and translate validation failures for the web.

        Validation errors are caught here, inside the session middleware, so
        the resulting redirect still gets its flash bag persisted.

        Parameters
        ----------
        request : orionis.http.Request
            Incoming HTTP request.
        resolved_route : orionis.http.routes.entities.resolved_route.ResolvedRoute
            Resolved route metadata.

        Returns
        -------
        orionis.http.Response
            Handler response, or a redirect back carrying the errors.
        """
        try:
            return await self.__requestLayer(request, resolved_route)
        except ValidationException as exc:
            await capture(
                exc,
                app=self.__app,
                flow="http",
                phase="validation",
                expected=True,
                metadata={"transport": request.interface.value},
            )
            return await validation_response(exc, request, self.__default_responses)

    async def __requestLayer(
        self,
        request: Request,
        resolved_route: ResolvedRoute,
    ) -> Response:
        """
        Execute route-level middleware for the resolved route.

        Parameters
        ----------
        request : orionis.http.Request
            Incoming HTTP request.
        resolved_route : orionis.http.routes.entities.resolved_route.ResolvedRoute
            Resolved route with matched handler and path parameters.

        Returns
        -------
        orionis.http.Response
            HTTP response produced by the pipeline or the handler.
        """
        stack = resolved_route.route.compiled_middlewares
        # Invoke the handler directly when no route middleware is configured.
        if not stack:
            return await self.__callHandler(resolved_route, request)

        instances = self.__middleware_cache.get(stack)
        if instances is None:
            built = [await self.__app.build(mw_class) for mw_class in stack]
            instances = tuple(built)
            self.__middleware_cache[stack] = instances

        if len(instances) == 1:
            return await instances[0].handle(
                request,
                _MiddlewareNext(self.__callHandler, (resolved_route, request)),
            )

        # Keep continuation state local to this request.
        pipeline = _MiddlewarePipeline(
            instances=instances,
            request=request,
            terminal=self.__callHandler,
            terminal_args=(resolved_route, request),
        )
        return await pipeline()

    async def __callHandler(  # NOSONAR
        self,
        resolved_route: ResolvedRoute,
        request: Request,
    ) -> Response:
        """
        Dispatch the route handler and validate direct schema results.

        Reuse boot-time dispatch tables and serialize structured results.
        Return explicit responses unchanged.

        Parameters
        ----------
        resolved_route : orionis.http.routes.entities.resolved_route.ResolvedRoute
            Resolved route descriptor with handler reference and path params.
        request : orionis.http.Request
            Request-local parameters, including middleware changes.

        Returns
        -------
        orionis.http.Response
            Handler response or JSON response containing the handler result.

        Raises
        ------
        TypeError
            If the handler does not return a Response, dict, or msgspec.Struct.
        orionis.http.exceptions.response_validation.ResponseValidationException
            If a returned Orionis schema violates its output contract.
        """
        route = resolved_route.route
        params = request.routeParams()
        route_id = id(route)
        fn = self.__fn_dispatch.get(route_id)

        if fn is not None:
            # Function-based route: invoke directly through the DI container.
            response = await self.__app.invoke(fn, **params)
        else:
            handler = self.__cls_dispatch.get(route_id)
            if handler is not None:
                # Use the application-owned service for built-in response routes.
                cls, method = handler
                instance = (
                    self.__default_responses
                    if cls is DefaultResponses
                    else await self.__app.build(cls)
                )
                response = await self.__app.call(
                    instance,
                    method,
                    **params,
                )
            else:
                # View route: render the template bound at boot time.
                response = await View.make(self.__view_dispatch[route_id])

        if isinstance(response, Response):
            return response

        # Ordinary response objects and mappings never enter schema validation.
        if isinstance(response, dict):
            return JSONResponse(status_code=200, content=response)

        # Schema-based response objects require validation against their contract.
        if isinstance(response, msgspec.Struct):
            if isinstance(response, Schema):
                options = SchemaResponseOptions.forResult(response)
                try:
                    response = await SchemaValidator.validate(response, type(response))
                except ValidationException as exc:
                    # A broken output contract is an application failure, not
                    # invalid client input eligible for 422 or a form redirect.
                    error_msg = "The response schema is invalid."
                    raise ResponseValidationException(error_msg) from exc
                if options is not None:
                    return JSONResponse(
                        content=response,
                        status_code=options.status_code,
                        headers=options.headers,
                        background=options.background,
                    )
            return JSONResponse(status_code=200, content=response)

        error_msg = "Route handler must return a Response object"
        raise TypeError(error_msg)

    async def __callFallback(
        self,
        fallback: tuple,
    ) -> Response:
        """
        Invoke the registered fallback handler and return its response.

        Parameters
        ----------
        fallback : tuple
            Pair of ``(handler_class_or_callable, method_name_or_function)``.

        Returns
        -------
        orionis.http.Response
            HTTP response produced by the fallback handler.

        Raises
        ------
        TypeError
            If the fallback does not return a Response object.
        """
        _class, _method_or_func = fallback
        response = None
        if isinstance(_class, type) and isinstance(_method_or_func, str):
            # Class-based fallback: resolve the instance and call its method.
            instance = await self.__app.build(_class)
            response = await self.__app.call(instance, _method_or_func)
        elif callable(_method_or_func):
            # Function-based fallback: invoke directly through the container.
            response = await self.__app.invoke(_method_or_func)

        if not isinstance(response, Response):
            error_msg = "Fallback handler must return a Response object"
            raise TypeError(error_msg)

        return response

    async def __handleException(
        self,
        exc: Exception,
        request: object,
        policy: IHttpEndpointPolicy | None = None,
    ) -> Response:
        """
        Translate a caught exception into an HTTP response.

        Parameters
        ----------
        exc : Exception
            The exception raised during request processing.
        request : object
            Current request object (may be the raw transport adapter for
            pre-routing errors).

        policy : orionis.http.contracts.endpoint_policy.IHttpEndpointPolicy | None
            Optional endpoint policy for classifying and presenting exceptions.

        Returns
        -------
        orionis.http.Response
            Appropriate HTTP response for the given exception type.
        """
        try:
            if isinstance(exc, HttpDump):
                raise exc
            return await self.__exceptionResponse(exc, request, policy)
        except HttpDump as dump:
            if not self.__app.isDebug():
                return await self.__exceptionResponse(
                    RuntimeError(str(dump)),
                    request,
                    policy,
                )
            try:
                html = dump.dumper.toHtml(insert_line=dump.insert_line)
                return await self.__default_responses.dump(html)
            except Exception as error:
                return await self.__exceptionResponse(error, request, policy)

    async def __isExpectedFailure(
        self,
        exc: Exception,
        policy: IHttpEndpointPolicy | None,
    ) -> bool:
        """
        Classify an error while observing failures of a custom classifier.

        Parameters
        ----------
        exc : Exception
            Original error whose ownership must be preserved.
        policy : orionis.http.contracts.endpoint_policy.IHttpEndpointPolicy | None
            Optional endpoint-specific failure policy.

        Returns
        -------
        bool
            Whether the original error is expected.
        """
        expected = isinstance(
            exc,
            (
                PayloadTooLargeException,
                ValidationException,
                RouteNotFound,
                MethodNotAllowed,
                JwtAuthenticationException,
                JwtRequestException,
                JwtRefreshException,
            ),
        ) or (
            isinstance(exc, (AuthenticationException, AuthorizationException))
            and current_auth_context().guard == "jwt"
        )
        classifier = getattr(policy, "isExpectedFailure", None)
        if not expected and classifier is not None:
            try:
                expected = bool(classifier(exc))
            except Exception as classification_error:
                await capture(
                    exc,
                    app=self.__app,
                    flow="http",
                    phase="execution",
                )
                await capture(
                    classification_error,
                    app=self.__app,
                    flow="http",
                    phase="classification",
                )
        return expected

    async def __exceptionResponse(
        self,
        exc: Exception,
        request: object,
        policy: IHttpEndpointPolicy | None,
    ) -> Response:
        """
        Apply endpoint policies and application handling to an ordinary error.

        Parameters
        ----------
        exc : Exception
            Error to report or translate.
        request : object
            Typed request or the adapter used before routing.
        policy : orionis.http.contracts.endpoint_policy.IHttpEndpointPolicy | None
            Optional endpoint-specific failure policy.

        Returns
        -------
        orionis.http.Response
            Response produced by ordinary failure handling.
        """
        expected = await self.__isExpectedFailure(exc, policy)
        if isinstance(request, Request):
            transport = request.interface.value
        elif isinstance(request, ASGITransportAdapter):
            transport = "asgi"
        else:
            transport = "rsgi"
        await capture(
            exc,
            app=self.__app,
            flow="http",
            phase="execution",
            expected=expected,
            metadata={"transport": transport},
        )
        if policy is not None:
            return await policy.exception(exc, request)
        if isinstance(exc, PayloadTooLargeException):
            return await self.__default_responses.error(
                status_code=413,
                content="Request payload exceeds the configured limits.",
                expects_json=request.wantsJson(),
            )
        if isinstance(exc, ValidationException):
            # API routes always answer with the structured field errors; web
            # routes never reach this point (see __webTerminal).
            return await self.__default_responses.error(
                status_code=422,
                content=exc.error(),
                expects_json=True,
            )
        if isinstance(exc, RouteNotFound) and self.__fallback is not None:
            # Delegate unmatched routes to the registered fallback handler.
            return await self.__callFallback(self.__fallback)
        # Forward all other exceptions to the application failure handler.
        response = await self.__catch.exception(exc, request)
        if (
            isinstance(exc, MethodNotAllowed)
            and response.getStatusCode() == HTTPStatus.METHOD_NOT_ALLOWED
        ):
            path = request.path if isinstance(request, Request) else request.path()
            response.setHeader("Allow", ", ".join(self.__routes.options(path)))
        return response

    async def __bodyLengthResponse(self, adapter: TransportAdapter) -> Response | None:
        """
        Reject invalid framing and declared oversized bodies before reading.

        Parameters
        ----------
        adapter : orionis.http.adapters.request.contracts.transport.TransportAdapter
            Incoming transport metadata.

        Returns
        -------
        orionis.http.Response | None
            A 400 or 413 response for rejected framing, otherwise None. Stream
            byte counting remains authoritative when length is absent or false.
        """
        headers = adapter.headers()
        raw_length = headers.get("content-length")
        if raw_length is None:
            return None
        length = raw_length.strip()
        if (
            headers.count("content-length") != 1
            or "transfer-encoding" in headers
            or not length.isascii()
            or not length.isdecimal()
        ):
            return await self.__default_responses.error(
                status_code=400,
                content="Invalid Content-Length framing.",
                expects_json=adapter.wantsJson(),
            )
        length = length.lstrip("0") or "0"
        maximum = str(self.__body_limits.max_body_size)
        if len(length) > len(maximum) or (
            len(length) == len(maximum) and length > maximum
        ):
            raise PayloadTooLargeException
        return None

    async def __processRequest(  # NOSONAR
        self,
        interface: Interface,
        adapter: TransportAdapter,
        receive_or_protocol: object,
        request_context: ScopeManager,
        policy: IHttpEndpointPolicy | None = None,
    ) -> Response:
        """
        Build the HTTP response for this request.

        Runs global middleware, rate limiting, route resolution, and the
        handler pipeline. Debug dumps interrupt only this request with an
        HTML response; ordinary errors are delegated to ``__handleException``.

        Parameters
        ----------
        interface : orionis.http.enums.Interface
            Transport interface type used to construct the BodyStream.
        adapter : orionis.http.adapters.request.contracts.transport.TransportAdapter
            Protocol adapter carrying request metadata.
        receive_or_protocol : object
            ASGI receive callable or RSGI HTTPProtocol instance.
        request_context : orionis.container.context.manager.ScopeManager
            Active DI request scope for per-request bindings.

        policy : orionis.http.contracts.endpoint_policy.IHttpEndpointPolicy | None
            Optional endpoint policy used when request processing raises an error.

        Returns
        -------
        orionis.http.Response
            The fully constructed HTTP response.
        """
        request_context.set("kernel", _KERNEL_CONTEXT)
        # Start the request timer only when the debug printer is active.
        if self.__printer_enabled:
            self.__request_printer.startTimer()

        # Use the transport adapter as the request placeholder for early errors.
        request = adapter
        try:
            # Execute global middleware and resolve packaged static assets.
            response = await self.__globalMiddleware(adapter)
            if response is None:
                response = await self.__bodyLengthResponse(adapter)
            if response is None and self.__rate_limit_enabled:
                response = await self.__rate_limit.handle(adapter)
            if response is not None:
                status = response.getStatusCode()
                if status >= HTTPStatus.BAD_REQUEST:
                    await capture_result(
                        status,
                        app=self.__app,
                        flow="http",
                        phase="admission",
                        expected=True,
                    )
                return response

            method = adapter.method()
            path = adapter.path()

            # The internal connection dispatch key is never an HTTP verb.
            if method == "WEBSOCKET":
                raise RouteNotFound

            if self.__pages is not None and path.startswith("/build/assets/"):
                asset = await self.__pages.asset(adapter)
                if asset is not None:
                    return asset

            # Return an Allow header response for OPTIONS introspection requests.
            if method == "OPTIONS":
                allowed_methods = self.__routes.options(path)
                headers: dict[str, str] = {
                    "Allow": ", ".join(allowed_methods),
                }
                if "QUERY" in allowed_methods:
                    headers["Accept-Query"] = (
                        "application/json, application/x-www-form-urlencoded"
                    )
                return Response(status_code=200, headers=headers)

            # Resolve the route and construct the fully typed request object.
            resolved_route = self.__routes.resolve(method=method, path=path)
            if resolved_route.route.protocol is not RouteProtocol.HTTP:
                raise RouteNotFound
            request = Request(
                interface=interface,
                adapter=adapter,
                receive_or_protocol=receive_or_protocol,
                params=resolved_route.params,
                body_limits=self.__body_limits,
            )
            request_context[Request] = request

            # Dispatch through the web or API middleware pipeline.
            return await self.__routeLayer(request, resolved_route)

        except Exception as e:
            # Delegate all ordinary exceptions to the unified exception handler.
            return await self.__handleException(e, request, policy)

    async def handleRSGI(
        self,
        scope: Scope,
        protocol: HTTPProtocol | WebsocketProtocol,
    ) -> object | None:
        """
        Handle an incoming RSGI HTTP request end-to-end.

        Parameters
        ----------
        scope : ``granian.rsgi.Scope``
            Granian RSGI scope with connection metadata.
        protocol : ``granian.rsgi.HTTPProtocol``
            RSGI protocol object for writing the response.

        Returns
        -------
        object | None
            Result of sending the RSGI response, or None on error.
        """
        adapter = RSGITransportAdapter(scope)
        if getattr(scope, "proto", "http") == "ws":
            return await self.__handleWebSocket(
                Interface.RSGI,
                adapter,
                protocol,
            )
        policy = (
            self.__endpoint_policies.get(normalize_request_path(adapter.path()))
            if self.__endpoint_policies
            else None
        )
        if policy is not None and (response := policy.before(adapter)) is not None:
            if (status := response.getStatusCode()) >= HTTPStatus.BAD_REQUEST:
                await capture_result(
                    status,
                    app=self.__app,
                    flow="http",
                    phase="admission",
                    expected=True,
                    metadata={"transport": "rsgi"},
                )
            return await self.__rsgiResponse(adapter, response, protocol, policy)
        if not self.__request_slots:
            await capture_result(
                503,
                app=self.__app,
                flow="http",
                phase="admission",
                expected=True,
            )
            response = Response(
                status_code=503,
                headers={"Retry-After": "1"},
                content="HTTP request capacity exceeded.",
            )
            return await self.__rsgiResponse(adapter, response, protocol, policy)
        # Admission cannot interleave with another task before the first await.
        self.__request_slots -= 1
        try:
            async with self.__app.beginScope() as request_context:
                primary = None
                try:
                    response = await self.__processRequest(
                        Interface.RSGI,
                        adapter,
                        protocol,
                        request_context,
                        policy,
                    )
                    return await self.__rsgiResponse(
                        adapter,
                        response,
                        protocol,
                        policy,
                    )
                except Exception as error:
                    primary = error
                    await capture(
                        error,
                        app=self.__app,
                        flow="http",
                        phase="response",
                    )
                    raise
                except BaseException as error:
                    primary = error
                    raise
                finally:
                    request = request_context[Request]
                    if isinstance(request, Request):
                        try:
                            request.close()
                        except Exception as error:
                            await capture(
                                error,
                                app=self.__app,
                                flow="http",
                                phase="cleanup",
                            )
                            if primary is None:
                                raise
        finally:
            self.__request_slots += 1

    async def handleASGI(
        self,
        scope: dict,
        receive: object,
        send: object,
    ) -> None:
        """
        Handle an incoming ASGI HTTP request end-to-end.

        Parameters
        ----------
        scope : dict
            ASGI connection scope dict with request metadata.
        receive : object
            ASGI receive callable for reading request body.
        send : object
            ASGI send callable for writing response messages.

        Returns
        -------
        None
            Handle an incoming ASGI HTTP request end-to-end.
        """
        adapter = ASGITransportAdapter(scope)
        if scope["type"] == "websocket":
            adapter["method"] = "GET"
            return await self.__handleWebSocket(
                Interface.ASGI,
                adapter,
                receive,
                send,
            )
        policy = (
            self.__endpoint_policies.get(normalize_request_path(adapter.path()))
            if self.__endpoint_policies
            else None
        )
        if policy is not None and (response := policy.before(adapter)) is not None:
            if (status := response.getStatusCode()) >= HTTPStatus.BAD_REQUEST:
                await capture_result(
                    status,
                    app=self.__app,
                    flow="http",
                    phase="admission",
                    expected=True,
                    metadata={"transport": "asgi"},
                )
            return await self.__asgiResponse(adapter, response, receive, send, policy)
        if not self.__request_slots:
            await capture_result(
                503,
                app=self.__app,
                flow="http",
                phase="admission",
                expected=True,
            )
            response = Response(
                status_code=503,
                headers={"Retry-After": "1"},
                content="HTTP request capacity exceeded.",
            )
            return await self.__asgiResponse(adapter, response, receive, send, policy)
        self.__request_slots -= 1
        try:
            async with self.__app.beginScope() as request_context:
                primary = None
                try:
                    response = await self.__processRequest(
                        Interface.ASGI,
                        adapter,
                        receive,
                        request_context,
                        policy,
                    )
                    return await self.__asgiResponse(
                        adapter,
                        response,
                        receive,
                        send,
                        policy,
                    )
                except Exception as error:
                    primary = error
                    await capture(
                        error,
                        app=self.__app,
                        flow="http",
                        phase="response",
                    )
                    raise
                except BaseException as error:
                    primary = error
                    raise
                finally:
                    request = request_context[Request]
                    if isinstance(request, Request):
                        try:
                            request.close()
                        except Exception as error:
                            await capture(
                                error,
                                app=self.__app,
                                flow="http",
                                phase="cleanup",
                            )
                            if primary is None:
                                raise
        finally:
            self.__request_slots += 1

    def __websocketOriginAllowed(self, adapter: TransportAdapter) -> bool:
        """
        Check browser origins before allowing an application handshake.

        Parameters
        ----------
        adapter : orionis.http.adapters.request.contracts.transport.TransportAdapter
            Proxy-normalized handshake metadata.

        Returns
        -------
        bool
            True for missing Origin, same origin, or an explicit allowed origin.
        """
        origin = adapter.headers().get("origin")
        if not origin:
            return True
        origin = origin.lower().rstrip("/")
        allowed = self.__websocket_config.allow_origins
        if "*" in allowed or origin in allowed:
            return True
        scheme = adapter.scheme()
        scheme = {"ws": "http", "wss": "https"}.get(scheme, scheme)
        host = adapter.headers().get("host", "").lower()
        return bool(host) and origin == f"{scheme}://{host}"

    async def __callWebSocketHandler(
        self,
        resolved_route: ResolvedRoute,
        socket: WebSocket,
    ) -> None:
        """
        Invoke a preloaded connection handler through the scoped container.

        Parameters
        ----------
        resolved_route : orionis.http.routes.entities.resolved_route.ResolvedRoute
            Compiled route with converted parameters.
        socket : orionis.http.WebSocket
            Scoped connection injected into application handlers.

        Returns
        -------
        None
            Run the handler for the lifetime of the connection.

        Raises
        ------
        TypeError
            If the handler returns an HTTP response or another value.
        """
        route_id = id(resolved_route.route)
        hub = self.__hub_dispatch.get(route_id)
        if hub is not None:
            await hub.serve(socket)
            return
        function = self.__fn_dispatch.get(route_id)
        if function is not None:
            result = await self.__app.invoke(function, **socket.routeParams())
        else:
            controller, method = self.__cls_dispatch[route_id]
            instance = await self.__app.build(controller)
            result = await self.__app.call(instance, method, **socket.routeParams())
        if result is not None:
            error_msg = "WebSocket handlers must return None"
            raise TypeError(error_msg)

    async def __handleWebSocket(
        self,
        interface: Interface,
        adapter: TransportAdapter,
        receive_or_protocol: object,
        send: object = None,
    ) -> None:
        """
        Dispatch a bounded connection inside a dedicated lifetime scope.

        Parameters
        ----------
        interface : orionis.http.enums.Interface
            Server protocol identifier.
        adapter : orionis.http.adapters.request.contracts.transport.TransportAdapter
            Handshake request metadata.
        receive_or_protocol : object
            ASGI receive callback or Granian WebsocketProtocol.
        send : object, optional
            ASGI send callback, omitted for RSGI.

        Returns
        -------
        None
            Complete connection handling and release acquired admission.
        """
        if interface is Interface.ASGI:
            transport = ASGIWebSocketTransport(
                adapter.getScope(),
                cast("Callable[[], Awaitable[dict]]", receive_or_protocol),
                cast("Callable[[dict], Awaitable[None]]", send),
            )
        else:
            from orionis.http.adapters.websocket.rsgi import RSGIWebSocketTransport

            transport = RSGIWebSocketTransport(
                cast("RSGIWebsocketProtocol", receive_or_protocol),
            )
        socket = WebSocket(
            transport,
            adapter,
            max_message_size=self.__websocket_config.max_message_size,
        )
        if not self.__websocket_slots.acquire(blocking=False):
            await capture_result(
                503,
                app=self.__app,
                flow="websocket",
                phase="admission",
                expected=True,
            )
            await socket.reject(status_code=503)
            return
        task = asyncio.current_task()
        if task is not None:
            self.__websocket_tasks.add(task)
        try:
            async with self.__app.beginScope() as connection_context:
                connection_context.set("kernel", _KERNEL_CONTEXT)
                connection_context[WebSocket] = socket
                await self.__runWebSocket(adapter, socket, interface)
        finally:
            self.__websocket_slots.release()
            if task is not None:
                self.__websocket_tasks.discard(task)

    async def __runWebSocket(
        self,
        adapter: TransportAdapter,
        socket: WebSocket,
        interface: Interface,
    ) -> None:
        """
        Run an admitted connection and observe errors before transport cleanup.

        Parameters
        ----------
        adapter : TransportAdapter
            Adapter used to resolve the connection endpoint.
        socket : WebSocket
            Admitted socket whose closure this boundary owns.
        interface : Interface
            Server protocol attached to failure metadata.

        Returns
        -------
        None
            Finish handling and attempt closure without replacing an escaping error.
        """
        primary = None
        try:
            await self.__processWebSocket(adapter, socket)
        except WebSocketDisconnected:
            pass
        except Exception as error:
            primary = error
            # Application exception strings may contain credentials.
            delivered = await capture(
                error,
                app=self.__app,
                flow="websocket",
                phase="execution",
                metadata={
                    "transport": interface.value,
                    "accepted": socket.accepted,
                    "closed": socket.closed,
                },
            )
            if delivered is None:
                _LOGGER.error("WebSocket handler failed")
            if socket.accepted:
                await self.__closeWebSocket(
                    socket,
                    code=1011 if socket.supportsCloseDetails else 1000,
                    primary=primary,
                )
            raise
        except BaseException as error:
            primary = error
            raise
        finally:
            if not socket.closed:
                await self.__closeWebSocket(socket, primary=primary)

    async def __closeWebSocket(
        self,
        socket: WebSocket,
        *,
        code: int = 1000,
        primary: BaseException | None = None,
    ) -> None:
        """
        Close a connection while retaining the failure already escaping its owner.

        Parameters
        ----------
        socket : WebSocket
            Accepted connection or pending handshake owned by the HTTP kernel.
        code : int, optional
            Protocol close status selected by the connection owner.
        primary : BaseException | None, optional
            Failure escaping this connection, not an unrelated caller exception.

        Returns
        -------
        None
            Complete closure and observe any secondary operational error.

        Raises
        ------
        Exception
            If closing fails without an existing primary error or cancellation.
        """
        try:
            await socket.close(code=code)
        except Exception as close_error:
            await capture(
                close_error,
                app=self.__app,
                flow="websocket",
                phase="cleanup",
            )
            if primary is None:
                raise

    async def __shutdownWebSockets(self) -> None:
        """Cancel connection lifetimes within the existing shutdown lifecycle.

        Returns
        -------
        None
            Await cooperative cleanup for at most five seconds.
        """
        tasks = self.__websocket_tasks - {asyncio.current_task()}
        if not tasks:
            return
        for task in tasks:
            task.cancel()
        done, pending = await asyncio.wait(tasks, timeout=_SHUTDOWN_TIMEOUT)
        for task in done:
            if not task.cancelled():
                # Each request observes its failure before completing. Retrieve
                # it here without reporting it again in the shutdown operation.
                task.exception()
        if pending:
            _LOGGER.warning("WebSocket handlers exceeded shutdown cleanup deadline")

    async def __processWebSocket(
        self,
        adapter: TransportAdapter,
        socket: WebSocket,
    ) -> None:
        """
        Validate a handshake and run its connection middleware and handler.

        Parameters
        ----------
        adapter : orionis.http.adapters.request.contracts.transport.TransportAdapter
            Handshake metadata for global guards and route matching.
        socket : orionis.http.WebSocket
            Connection already bound to the active application scope.

        Returns
        -------
        None
            Reject the handshake or await the application connection lifetime.

        Raises
        ------
        TypeError
            If middleware returns a value instead of None.
        """
        rejection = await self.__globalMiddleware(adapter)
        if rejection is None and self.__rate_limit_enabled:
            rejection = await self.__rate_limit.handle(adapter)
        if rejection is not None:
            status = rejection.getStatusCode()
            await capture_result(
                status,
                app=self.__app,
                flow="websocket",
                phase="handshake",
                expected=True,
            )
            await socket.reject(
                status_code=status if status >= HTTPStatus.BAD_REQUEST else 404,
            )
            return
        if not self.__websocketOriginAllowed(adapter):
            await capture_result(
                403,
                app=self.__app,
                flow="websocket",
                phase="handshake",
                expected=True,
            )
            await socket.reject()
            return
        try:
            resolved = self.__routes.resolve("WEBSOCKET", adapter.path())
        except (RouteNotFound, MethodNotAllowed) as error:
            await capture(
                error,
                app=self.__app,
                flow="websocket",
                phase="handshake",
                expected=True,
            )
            await socket.reject(status_code=404)
            return
        socket.routeParams().update(resolved.params)
        instances = tuple(
            [  # NOSONAR
                await self.__app.build(middleware)
                for middleware in resolved.route.compiled_middlewares
            ],
        )
        pipeline = _MiddlewarePipeline(
            instances,
            socket,
            self.__callWebSocketHandler,
            (resolved, socket),
        )
        result = await pipeline()
        if result is not None:
            error_msg = "WebSocket middleware must return None"
            raise TypeError(error_msg)
