"""Compose one page dispatch function per active HTTP kernel."""

from __future__ import annotations

import asyncio
import inspect
from collections.abc import Mapping
from dataclasses import fields
from pkgutil import resolve_name
from typing import TYPE_CHECKING

from orionis.auth.middleware.authenticate import (
    AuthenticateMiddleware,
    AuthenticateSessionMiddleware,
)
from orionis.auth.middleware.guest import GuestMiddleware
from orionis.http.layer.web.csrf_token import CSRFTokenMiddleware
from orionis.http.routes.entities.compiled_route import CompiledPageRoute
from orionis.inertia.client.assets import load_assets
from orionis.foundation.config.inertia import InertiaConfig
from orionis.inertia.client.paths import (
    client_build,
    development_origin,
)
from orionis.vite.assets.paths import local_development
from orionis.inertia.http.forms import form_schema
from orionis.inertia.http.dispatcher import PageRuntime


if TYPE_CHECKING:
    from typing import Any
    from orionis.http.responses import Response
    from collections.abc import Awaitable, Callable
    from orionis.failure.contracts.catch import ICatch
    from orionis.foundation.contracts.application import IApplication
    from orionis.http.request import Request
    from orionis.http.routes.route_resolver import RouteResolver
    from orionis.localization.types import TranslationCatalog


class _BrowserPage:
    """Treat both guest and protected page visits as browser navigation."""

    __slots__ = ()
    """Keep middleware instances stateless across requests."""

    def _browserRequest(self, request: Request) -> bool:  # noqa: ARG002 - middleware API
        """Use browser redirects for both document and XHR visits.

        Parameters
        ----------
        request : Request
            Request already matched to a compiled Inertia page.

        Returns
        -------
        bool
            True to select the configured browser redirect.
        """
        return True


class _PageAuth(_BrowserPage, AuthenticateSessionMiddleware):
    """Require an authenticated session for a protected page."""

    __slots__ = ()


class _PageGuest(_BrowserPage, GuestMiddleware):
    """Redirect signed-in visitors away from guest pages."""

    __slots__ = ()


def _settings(app: IApplication, key: str) -> dict[str, Any]:
    """Copy a configuration section before applying page-specific settings.

    Parameters
    ----------
    app : IApplication
        Application providing the configured settings.
    key : str
        Section name for page settings or CSRF.

    Returns
    -------
    dict[str, Any]
        Options for the current page kernel.

    Raises
    ------
    TypeError
        If the configured section is not a mapping.
    """
    values = app.config(key)
    if values is None:
        return {}
    if not isinstance(values, Mapping):
        message = f"Expected a configuration mapping for {key}."
        raise TypeError(message)
    return dict(values)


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
    csrf = _settings(app, "http.csrf")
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
    config: InertiaConfig,
    *,
    local: bool,
) -> str | None:
    """Select the browser asset origin before loading the page manifest.

    Parameters
    ----------
    app : IApplication
        Application owning the Vite marker.
    config : InertiaConfig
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
    options = _settings(app, "inertia")
    if options.keys() - {field.name for field in fields(InertiaConfig)}:
        message = "Unknown option for native Inertia pages."
        raise TypeError(message)
    config = InertiaConfig(**options)
    local = local_development(app)
    if config.devtools and not local:
        message = "Inertia DevTools requires local debugging."
        raise ValueError(message)
    origin = await _asset_origin(app, config, local=local)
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
        from orionis.inertia.rendering.ssr import Renderer  # noqa: PLC0415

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
        from orionis.inertia.http.devtools import DevTools  # noqa: PLC0415

        tools = DevTools()
    root_view = None
    if config.root_view is not None:
        from orionis.inertia.rendering.root import RootView  # noqa: PLC0415
        from orionis.view.contracts.engine import IViewEngine  # noqa: PLC0415

        root_view = RootView(
            await app.make(IViewEngine),
            config.root_view,
            config.root_id,
        )
    sessions = web[0].protectSessions()
    translations = None
    if config.translations:
        from orionis.localization.contracts.translator import ITranslator  # noqa: PLC0415

        translator = await app.make(ITranslator)
        groups = tuple(config.translation_groups)

        def catalog() -> Awaitable[TranslationCatalog]:
            """Capture the active locale before offloading file access.

            Returns
            -------
            Awaitable[TranslationCatalog]
                Isolated public lines for this visit.
            """
            return asyncio.to_thread(
                translator.catalog,
                groups,
                translator.getLocale(),
                refresh=local,
                max_bytes=config.max_page_bytes,
            )

        translations = catalog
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
        translations=translations,
    )
