"""Dispatch authorized Inertia page visits within HTTP request scopes."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import TYPE_CHECKING

from orionis.console.debug.dumper import HttpDump
from orionis.failure.runtime import capture
from orionis.http.request import Request
from orionis.http.responses import Response
from orionis.http.routes.entities.compiled_route import CompiledPageRoute
from orionis.http.routes.exceptions.method_not_allowed import MethodNotAllowed
from orionis.http.routes.exceptions.route_not_found import RouteNotFound
from orionis.inertia.http.errors import error_page
from orionis.inertia.http.forms import invalid, probe
from orionis.inertia.http.navigation import inherit, normalize
from orionis.inertia.properties.selection import InvalidSelector
from orionis.inertia.http.protocol import VisitError, clean_url, finish, validate_visit
from orionis.inertia.contracts import IInertia
from orionis.inertia.inertia import Inertia
from orionis.inertia.http.visit import Visit
from orionis.inertia.client.static import file_response
from orionis.schemas.exceptions.validation import ValidationException

# Load the session guard with the page runtime, before the common HTTP stack.
from orionis.session.guarded import GuardedSessions  # noqa: TC001

if TYPE_CHECKING:
    from orionis.foundation.config.inertia import InertiaConfig
    from collections.abc import Awaitable, Callable
    from orionis.failure.contracts.catch import ICatch
    from orionis.foundation.contracts.application import IApplication
    from orionis.http.adapters.request.contracts.transport import TransportAdapter
    from orionis.http.routes.entities.resolved_route import ResolvedRoute
    from orionis.http.routes.route_resolver import RouteResolver
    from orionis.inertia.client.assets import Assets
    from orionis.inertia.http.devtools import DevTools
    from orionis.inertia.rendering.ssr import Renderer
    from orionis.inertia.rendering.root import RootView
    from orionis.localization.types import TranslationCatalog

_ERROR_STATUS = 400
"""First HTTP status eligible for a restricted error page."""


@dataclass(slots=True, frozen=True)
class PageRuntime:
    """Keep immutable runtime dependencies and prebuilt route stacks."""

    app: IApplication
    """Application owning the request scope and service bindings."""
    routes: RouteResolver
    """Compiled route resolver used for page destination checks."""
    config: InertiaConfig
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
    tools: DevTools | None
    """Optional diagnostics restricted to local development."""
    local_files: bool = False
    """Serve verified browser assets from a development build only."""
    root_view: RootView | None = None
    """Wrap initial visits in a project view when configured."""
    translations: Callable[[], Awaitable[TranslationCatalog]] | None = None
    """Resolve the active public catalog only for applications that opt in."""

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
        if not isinstance(route, CompiledPageRoute):
            message = "Inertia requires a compiled page route."
            raise TypeError(message)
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
            if failure is None:
                failure = Response(status_code=500)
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
        scope = self.app.getCurrentScope()
        if scope is None or not scope.isActive or scope[Request] is not request:
            message = "Inertia requires the current HTTP request scope."
            raise RuntimeError(message)
        # Own one renderer per visit without retaining it on the request itself.
        renderer = Inertia(visit)
        scope[IInertia] = renderer
        scope[Inertia] = renderer
        if self.tools is not None:
            scope[type(self.tools)] = self.tools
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
