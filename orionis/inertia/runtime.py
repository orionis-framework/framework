"""Compose one page dispatch function per active HTTP kernel."""

from __future__ import annotations

import asyncio
import inspect
from dataclasses import dataclass
from pkgutil import resolve_name
from typing import TYPE_CHECKING

from orionis.auth.middleware.authenticate import (
    AuthenticateMiddleware,
    AuthenticateSessionMiddleware,
)
from orionis.auth.middleware.guest import GuestMiddleware
from orionis.console.debug.dumper import HttpDump
from orionis.failure.runtime import capture
from orionis.http.layer.web.csrf_token import CSRFTokenMiddleware
from orionis.http.responses import Response
from orionis.http.routes.entities.compiled_route import CompiledPageRoute
from orionis.http.routes.exceptions.method_not_allowed import MethodNotAllowed
from orionis.http.routes.exceptions.route_not_found import RouteNotFound
from orionis.inertia.assets import load_assets
from orionis.inertia.config import PageConfig
from orionis.inertia.development import (
    client_build,
    development_origin,
    local_development,
)
from orionis.inertia.errors import error_page
from orionis.inertia.forms import form_schema, invalid, probe
from orionis.inertia.navigation import inherit, normalize
from orionis.inertia.props import InvalidSelector
from orionis.inertia.protocol import VisitError, clean_url, finish, validate_visit
from orionis.inertia.render import Inertia
from orionis.inertia.state import Visit
from orionis.inertia.static import file_response
from orionis.schemas.exceptions.validation import ValidationException

# Load the session guard with the page runtime, before the common HTTP stack.
from orionis.session.guarded import GuardedSessions  # noqa: TC001

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from orionis.failure.contracts.catch import ICatch
    from orionis.foundation.contracts.application import IApplication
    from orionis.http.adapters.request.contracts.transport import TransportAdapter
    from orionis.http.request import Request
    from orionis.http.routes.entities.resolved_route import ResolvedRoute
    from orionis.http.routes.route_resolver import RouteResolver
    from orionis.inertia.assets import Assets
    from orionis.inertia.ssr import Renderer
    from orionis.inertia.root import RootView

_ERROR_STATUS = 400
"""First HTTP status eligible for a restricted error page."""


class _PageAuth(AuthenticateSessionMiddleware):
    """Retain the session guard and allow browser challenges on XHR visits."""

    __slots__ = ()
    """Reuse the session middleware storage without per-visit state."""

    def _browserRequest(self, _request: Request) -> bool:
        """Treat a compiled page action as a browser navigation.

        Parameters
        ----------
        _request : Request
            Current page request, including XHR visits.

        Returns
        -------
        bool
            True to select the configured browser login challenge.
        """
        return True


class _PageGuest(GuestMiddleware):
    """Use the configured home redirect on a page-only guest rejection."""

    __slots__ = ()
    """Reuse the guest middleware storage without per-visit state."""

    def _browserRequest(self, _request: Request) -> bool:
        """Treat a compiled page action as a browser navigation.

        Parameters
        ----------
        _request : Request
            Current page request, including XHR visits.

        Returns
        -------
        bool
            True to select the browser redirect for signed-in users.
        """
        return True


@dataclass(slots=True, frozen=True)
class PageRuntime:
    """Keep immutable runtime dependencies and prebuilt route stacks."""

    app: IApplication
    """Application owning the request scope and service bindings."""
    routes: RouteResolver
    """Compiled route resolver used for page destination checks."""
    config: PageConfig
    """Validated settings for this page-enabled application."""
    assets: Assets
    """Version and document tags selected at HTTP startup."""
    sessions: GuardedSessions
    """Persistence coordinator shared by page and ordinary web visits."""
    stacks: dict[int, tuple]
    """Prebuilt middleware sequence indexed by compiled route identity."""
    schemas: dict[int, type]
    """Input schemas for routes with validation probes enabled."""
    catch: ICatch
    """Application exception handler for failures before transmission."""
    pipeline: type
    """Native middleware pipeline constructor."""
    handler: Callable
    """Kernel entry point for an authorized route action."""
    shared: type | None
    """Optional provider class for shared page properties."""
    renderer: Renderer | None
    """Private document renderer when server rendering is enabled."""
    tools: object | None
    """Optional diagnostics restricted to local development."""
    local_files: bool = False
    """Serve verified browser assets from a development build only."""
    root_view: RootView | None = None
    """Wrap initial visits in a project view when configured."""

    async def asset(self, adapter: TransportAdapter) -> Response | None:
        """Handle a manifest asset after global HTTP admission checks.

        Parameters
        ----------
        adapter : orionis.http.adapters.request.contracts.transport.TransportAdapter
            Incoming ASGI or RSGI request for a local client file.

        Returns
        -------
        orionis.http.Response or None
            Asset response or None when normal routing owns the request.
        """
        path = adapter.path() or ""
        name = path.removeprefix("/build/")
        build = self.assets.build
        if not self.local_files or build is None or name not in self.assets.files:
            return None
        # A user route takes precedence. A generic fallback must still allow
        # the application to load its scripts and styles.
        try:
            self.routes.resolve("GET", path)
        except RouteNotFound:
            pass
        except MethodNotAllowed:
            return None
        else:
            return None
        if adapter.method() not in {"GET", "HEAD"}:
            return Response(status_code=405, headers={"Allow": "GET, HEAD"})
        return await asyncio.to_thread(
            file_response,
            build / name,
            adapter.headers().get("if-none-match", ""),
        )

    async def dispatch(
        self,
        kernel: object,
        request: Request,
        resolved: ResolvedRoute,
    ) -> Response:
        """Dispatch a compiled page through its session and middleware stack.

        Parameters
        ----------
        kernel : object
            HTTP kernel owning the selected action.
        request : Request
            Request in the current application scope.
        resolved : ResolvedRoute
            Compiled route and matched parameters.

        Returns
        -------
        Response
            Finalized page representation.
        """
        route = resolved.route
        form = bool(route.page_form and route.page_form[1])
        try:
            validate_visit(request)
            path, nonce = clean_url(request)
        except VisitError:
            return finish(Response(status_code=400), form=form)
        visit = Visit(
            self,
            request,
            route,
            path,
            nonce,
            "x-inertia" in request.headers,
            request.headers.get("purpose", "").lower() == "prefetch",
        )
        request.state._page_visit = visit  # noqa: SLF001
        if self.tools:
            self.tools.begin(visit)
        try:
            session = await self.sessions.startPage(request)
        except Exception as error:  # noqa: BLE001
            await self.catch.exception(error, request)
            return finish(Response(status_code=503), form=form)
        try:
            response = await self._run(kernel, resolved, visit)
            outcome = await self.sessions.commit(response, session)
        except BaseException as error:
            await self.sessions.abort(session)
            if not isinstance(error, Exception) or isinstance(error, HttpDump):
                raise
            response = await self._failure(visit, error)
        else:
            response = await self._complete(visit, response, outcome)
        if self.tools:
            self.tools.record(visit, response)
        return finish(response, form=form)

    async def _failure(self, visit: Visit, error: Exception) -> Response:
        """
        Build the response after rolling back a failed visit.

        Parameters
        ----------
        visit : Visit
            Current page visit and its request state.
        error : Exception
            Exception raised during the failed page visit.

        Returns
        -------
        Response
            A page error or a normalized response from the exception handler.
        """
        if isinstance(error, (VisitError, InvalidSelector)):
            failure = Response(status_code=400)
        else:
            failure = await self.catch.exception(error, visit.request)
        if failure.getStatusCode() >= _ERROR_STATUS:
            return await error_page(visit, failure)
        return normalize(visit, failure)

    async def _complete(
        self,
        visit: Visit,
        response: Response,
        outcome: str,
    ) -> Response:
        """Expose provisional data only after successful persistence and claim.

        Parameters
        ----------
        visit : Visit
            Current request and its provisional delivery state.
        response : Response
            Result of the page middleware pipeline.
        outcome : str
            Session persistence result for this request.

        Returns
        -------
        Response
            Response safe to send after the session and transfer checks.
        """
        if outcome in ("conflict", "revoked"):
            status = 409 if outcome == "conflict" else 401
            return inherit(Response(status_code=status), response, cookies=False)
        if outcome == "invalidated":
            if visit.pending:
                return inherit(Response(status_code=410), response)
            return response
        try:
            return await visit.complete(response)
        except VisitError:
            return inherit(Response(status_code=400), response)
        except Exception as error:  # noqa: BLE001
            await self.catch.exception(error, visit.request)
            return inherit(Response(status_code=503), response)

    async def _run(
        self,
        kernel: object,
        resolved: ResolvedRoute,
        visit: Visit,
    ) -> Response:
        """Keep authorization, validation and error handling inside the session.

        Parameters
        ----------
        kernel : object
            HTTP kernel owning the selected action.
        resolved : ResolvedRoute
            Compiled route and matched parameters.
        visit : Visit
            Current page request and navigation state.

        Returns
        -------
        Response
            Normalized action result or restricted error page.
        """
        request = visit.request
        response = await self.pipeline(
            instances=self.stacks[id(resolved.route)],
            request=request,
            terminal=self._terminal,
            terminal_args=(kernel, resolved, visit),
        )()
        if response.getStatusCode() >= _ERROR_STATUS and (
            not response.hasHeader("x-inertia")
            and not response.hasHeader("x-inertia-location")
            and not response.hasHeader("x-inertia-redirect")
            and not response.hasHeader("precognition")
        ):
            return await error_page(visit, response)
        return normalize(visit, response)

    async def _terminal(
        self,
        kernel: object,
        resolved: ResolvedRoute,
        visit: Visit,
    ) -> Response:
        """Short-circuit validation probes only after every route middleware.

        Parameters
        ----------
        kernel : object
            HTTP kernel owning the selected action.
        resolved : ResolvedRoute
            Compiled route and matched parameters.
        visit : Visit
            Page visit that passed the middleware checks.

        Returns
        -------
        Response
            Probe result, action response or form validation redirect.
        """
        if "precognition" in visit.request.headers:
            return await probe(visit.request, self.schemas.get(id(visit.route)))
        try:
            visit.authorized = True
            return await self.handler(kernel, resolved, visit.request)
        except ValidationException as error:
            await capture(
                error,
                app=self.app,
                flow="http",
                phase="validation",
                expected=True,
            )
            return invalid(visit, error)


def _page_csrf(app: IApplication) -> CSRFTokenMiddleware:
    """Enforce distinct session and client-readable token cookies for pages.

    Parameters
    ----------
    app : IApplication
        Application providing the session and CSRF settings.

    Returns
    -------
    CSRFTokenMiddleware
        Page middleware issuing a separate readable XSRF cookie.
    """
    csrf = dict(app.config("http.csrf") or {})
    if not csrf.get("enabled", True):
        message = "Inertia requires CSRF protection."
        raise ValueError(message)
    if app.config("session.http_only") is not True or (
        app.config("session.cookie") == csrf.get("cookie_name", "XSRF-TOKEN")
    ):
        message = "Inertia requires a separate HttpOnly session cookie."
        raise ValueError(message)
    csrf["xsrf_cookie"] = True
    return CSRFTokenMiddleware(config=csrf)


async def _build_stacks(
    app: IApplication,
    routes: RouteResolver,
    web: tuple,
    cache: dict,
) -> dict[int, tuple]:
    """Reuse middleware instances except where the native challenge changes.

    Parameters
    ----------
    app : IApplication
        Application that builds page-specific middleware.
    routes : RouteResolver
        Resolver containing the compiled route inventory.
    web : tuple
        Existing web stack supplying session identity resolution.
    cache : dict
        Kernel middleware instances keyed by class sequence.

    Returns
    -------
    dict[int, tuple]
        Middleware tuples keyed by compiled page route identity.
    """
    common = (_page_csrf(app), web[2])
    overrides = {
        AuthenticateMiddleware: _PageAuth,
        AuthenticateSessionMiddleware: _PageAuth,
        GuestMiddleware: _PageGuest,
    }
    selected = {}
    stacks = {}
    for route in routes.allRoutes():
        if not isinstance(route, CompiledPageRoute):
            continue
        stack = route.compiled_middlewares
        if stack not in selected:
            instances = cache.get(stack, ())
            middleware = list(common)
            for kind, instance in zip(stack, instances, strict=True):
                middleware.append(
                    await app.build(overrides[kind]) if kind in overrides else instance,
                )
            selected[stack] = tuple(middleware)
        stacks[id(route)] = selected[stack]
    return stacks


def _form_schemas(
    routes: RouteResolver,
    functions: dict,
    controllers: dict,
) -> dict[int, type]:
    """Fail closed at startup on ambiguous action schemas or invalid GET targets.

    Parameters
    ----------
    routes : RouteResolver
        Resolver for validating the configured GET destinations.
    functions : dict
        Function actions keyed by route identity.
    controllers : dict
        Controller classes and methods keyed by route identity.

    Returns
    -------
    dict[int, type]
        Input schemas indexed by the routes supporting probes.
    """
    schemas = {}
    for route in routes.allRoutes():
        if not isinstance(route, CompiledPageRoute) or not route.page_form:
            continue
        path, enabled = route.page_form
        target = routes.resolve("GET", path.partition("?")[0]).route
        if not isinstance(target, CompiledPageRoute):
            message = "pageForm must return to an Inertia GET."
            raise TypeError(message)
        if enabled:
            action = functions.get(id(route))
            if action is None:
                controller, name = controllers[id(route)]
                action = getattr(controller, name)
            schemas[id(route)] = form_schema(action)
    return schemas


async def _asset_origin(
    app: IApplication,
    config: PageConfig,
    *,
    local: bool,
) -> str | None:
    """Select the browser asset origin before loading the page manifest.

    Parameters
    ----------
    app : IApplication
        Application owning the Vite marker.
    config : PageConfig
        Page settings for the browser and optional SSR renderer.
    local : bool
        Whether the kernel allows local Vite discovery.

    Returns
    -------
    str or None
        Explicit or discovered origin, or None for compiled assets.

    Raises
    ------
    ValueError
        If the discovered browser server overlaps the SSR renderer.
    """
    if not local or config.dev_origin is not None:
        return config.dev_origin
    origin = await asyncio.to_thread(development_origin, app)
    if origin and origin == config.ssr_url:
        message = "Use a separate SSR renderer from the detected Vite server."
        raise ValueError(message)
    return origin


async def compose(  # noqa: PLR0913
    app: IApplication,
    routes: RouteResolver,
    web: tuple,
    cache: dict,
    functions: dict,
    controllers: dict,
    catch: ICatch,
    pipeline: type,
    handler: Callable[..., Awaitable[Response]],
) -> PageRuntime:
    """Bind page resources once for an HTTP kernel with declared pages.

    Parameters
    ----------
    app : IApplication
        Application providing configuration and scoped bindings.
    routes : RouteResolver
        Compiled routes for the current kernel.
    web : tuple
        Native web stack sharing session and identity handling.
    cache : dict
        Prebuilt route middleware sequences.
    functions : dict
        Function actions keyed by route identity.
    controllers : dict
        Controller actions keyed by route identity.
    catch : ICatch
        Exception handler used before response transmission.
    pipeline : type
        Native middleware pipeline constructor.
    handler : collections.abc.Callable
        Kernel entry point that invokes the resolved action.

    Returns
    -------
    PageRuntime
        Ready dispatcher and shared dependencies for this HTTP kernel.
    """
    config = PageConfig(**(app.config("inertia") or {}))
    debug = app.isDebug() and not app.isProduction()
    local = local_development(app)
    origin = await _asset_origin(app, config, local=local)
    if config.devtools and not debug:
        message = "Inertia DevTools requires local debugging."
        raise ValueError(message)
    assets = load_assets(
        app.path("root"),
        entry=config.entry,
        manifest=config.manifest,
        build=client_build(app) if origin is None else None,
        debug=local,
        dev_origin=origin,
        version=config.version,
    )
    shared = resolve_name(config.shared) if config.shared else None
    if shared is not None and (
        not inspect.isclass(shared) or not callable(getattr(shared, "props", None))
    ):
        message = "Inertia shared must name a class with props(request)."
        raise TypeError(message)
    stacks = await _build_stacks(app, routes, web, cache)
    if not stacks:
        message = "No compiled pages in declared Inertia files."
        raise ValueError(message)
    schemas = _form_schemas(routes, functions, controllers)
    renderer = None
    if config.ssr_url:
        from orionis.http.client.contracts.manager import IHttpManager  # noqa: PLC0415
        from orionis.inertia.ssr import Renderer  # noqa: PLC0415

        http = await app.make(IHttpManager)
        renderer = Renderer(
            config.ssr_url,
            http=http,
            dev_origin=config.dev_origin,
            required=config.ssr_required,
        )
        # Keep cold transport imports outside the first page's render deadline.
        await http.preload()
    tools = None
    if config.devtools:
        from orionis.inertia.devtools import DevTools  # noqa: PLC0415

        tools = DevTools()
    root_view = None
    if config.root_view is not None:
        from orionis.inertia.root import RootView  # noqa: PLC0415
        from orionis.view.contracts.engine import IViewEngine  # noqa: PLC0415

        root_view = RootView(
            await app.make(IViewEngine),
            config.root_view,
            config.root_id,
        )
    sessions = web[0].protectSessions()
    if not app.scoped(Inertia, Inertia):
        message = "Inertia must be a request-scoped binding."
        raise RuntimeError(message)
    return PageRuntime(
        app,
        routes,
        config,
        assets,
        sessions,
        stacks,
        schemas,
        catch,
        pipeline,
        handler,
        shared,
        renderer,
        tools,
        local_files=local and origin is None,
        root_view=root_view,
    )
