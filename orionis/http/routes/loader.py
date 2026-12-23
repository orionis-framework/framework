# ruff: noqa: SLF001, TC001
# Keep runtime reflection annotations and intentionally deferred imports.
"""Load route declarations from configured application modules."""

import importlib
import sys
from typing import TYPE_CHECKING
from orionis.cache.file_based_cache import FileBasedCache
from orionis.foundation.contracts.application import IApplication
from orionis.http.routes.contracts.loader import IRouteLoader
from orionis.http.routes.contracts.router import IRouter
from orionis.http.routes.functions import system_route_paths
from orionis.http.routes.route_cache import RouteCache
from orionis.http.routes.route_compiler import RouteCompiler

if TYPE_CHECKING:
    from pathlib import Path
    from orionis.cache.contracts.file_based_cache import IFileBasedCache
    from orionis.http.layer.contracts.middleware import IBaseMiddleware


def _page_inventory(snapshot: dict) -> list:
    """
    Bind each cached page declaration to a concrete action and form.

    Parameters
    ----------
    snapshot : dict
        Serialized route table from the application cache.

    Returns
    -------
    list
        Compiled page descriptors used to verify a cached route table.
    """
    return [
        [method, item["path"], item["action"], list(item.get("page_form") or ())]
        for method, bucket in snapshot["routes"].items()
        for item in (*bucket["static"].values(), *bucket["dynamic"])
        if item.get("page") is True
    ]


class RouteLoader(IRouteLoader):
    # Keep a deterministic import order so route registration is stable.
    """Load route declarations from configured application modules."""

    _KINDS: tuple[str, ...] = ("web", "api")
    """Keep a deterministic import order so route registration is stable."""

    def __init__(
        self,
        app: IApplication,
        router: IRouter,
        compiler: RouteCompiler,
        cache: RouteCache,
    ) -> None:
        """
        Initialise the RouteLoader with its required collaborators.

        Parameters
        ----------
        app : orionis.IApplication
            Application instance used to resolve paths and settings.
        router : orionis.http.routes.contracts.router.IRouter
            Router that holds the raw registered routes.
        compiler : orionis.http.routes.route_compiler.RouteCompiler
            Compiler that converts raw routes to ``CompiledRoute`` objects.
        cache : orionis.http.routes.route_cache.RouteCache
            Serialiser/deserialiser for the compiled route cache.

        Returns
        -------
        None
            The instance is initialised; no value is returned.
        """
        self.__router = router
        """Router that holds the raw registered routes."""
        self.__app = app
        """Application instance used to resolve paths and settings."""
        self.__app_middleware: list[type[IBaseMiddleware]] = app.getMiddleware()
        """App middleware produced by ``app.getMiddleware``."""
        self.__routes: dict[str, dict] = {}
        """Route definitions registered in this routing context."""
        self.__loaded = False
        """Loaded flag used by ``RouteLoader``."""
        self.__fallback: tuple | None = None
        """Handler or route selected when no ordinary route matches."""
        self.__pages = getattr(app, "routePages", ())
        """Registered page modules to monitor alongside the ordinary routes."""
        self.__use_cache = False
        """Use cache flag used by ``RouteLoader``."""
        self.__persistence: IFileBasedCache | None = self.__getCachePersistence()
        """Persistence produced by ``self.__getCachePersistence``."""
        self.__compiler = compiler
        """Compiler that converts raw routes to ``CompiledRoute`` objects."""
        self.__cache = cache
        """Serialiser/deserialiser for the compiled route cache."""

    def load(self) -> dict[str, dict]:
        """
        Return all compiled routes, loading them first if necessary.

        Returns
        -------
        dict[str, dict]
            Mapping of HTTP method to a dict with keys ``'static'``
            (``{path: CompiledRoute}``) and ``'dynamic'``
            (``[CompiledRoute, ...]``).
        """
        self.__loadRoutes()
        return self.__routes

    @property
    def fallback(self) -> tuple | None:
        """
        Return the registered fallback handler, if any.

        The fallback is used when no route matches the incoming request.
        Accessing this property triggers route loading if it has not
        already occurred.

        Returns
        -------
        tuple | None
            ``(class, method_name)`` for controller-based fallbacks,
            ``(None, callable)`` for callable-based fallbacks, or
            ``None`` if no fallback has been registered, whether routes are
            compiled on demand or restored from cache.
        """
        self.__loadRoutes()
        return self.__fallback

    def __getCachePersistence(self) -> IFileBasedCache | None:
        """
        Build the cache persistence handle for compiled routes.

        Returns
        -------
        orionis.cache.contracts.IFileBasedCache | None
            A ``FileBasedCache`` instance when the application has a
            compiled cache directory configured, ``None`` otherwise.
        """
        compiled = self.__app.compiled
        if not compiled:
            return None
        self.__use_cache = True
        return FileBasedCache(
            path=self.__app.compiledPath,
            filename="routes",
            monitored_dirs=self.__app.compiledInvalidationPathsDirs,
            monitored_files=[*self.__app.compiledInvalidationPathsFiles, *self.__pages],
        )

    def __importFluentRoutes(self, kind: str) -> None:
        """
        Import a route file by kind so its fluent registrations run.

        Parameters
        ----------
        kind : str
            Route group kind, e.g. ``'web'`` or ``'api'``.

        Returns
        -------
        None
            Imports the module as a side-effect; no value is returned.
        """
        routes_path: list[Path] | Path = self.__app.routingPaths(kind)
        if not routes_path:
            return
        routes_path = routes_path if isinstance(routes_path, list) else [routes_path]
        app_root: Path = self.__app.path("root")
        for route_file in routes_path:
            relative_path = route_file.relative_to(app_root)
            full_module_path = ".".join(relative_path.with_suffix("").parts)
            if self.__pages and full_module_path in sys.modules:
                message = f"Route file imported outside the loader: {full_module_path}"
                raise RuntimeError(message)
            count = self.__router._routeCount() if kind == "inertia" else 0
            importlib.import_module(full_module_path)
            if kind == "inertia" and self.__router._routeCount() <= count:
                message = f"No page routes declared by {full_module_path}"
                raise ValueError(message)

    def __restoreRoutes(
        self,
        health: str,
        docs: str | None,
        pages: list[str],
        *,
        diagnostics: bool,
    ) -> bool:
        """
        Restore routes only when the cached endpoints and page inventory match.

        Parameters
        ----------
        health : str
            Configured health endpoint.
        docs : str or None
            Documentation endpoint, or None when disabled.
        pages : list[str]
            Registered Inertia page route files.
        diagnostics : bool
            Whether local page diagnostics are enabled.

        Returns
        -------
        bool
            True if the cache supplied the routes and fallback for this application.
        """
        if not self.__use_cache or not self.__persistence:
            return False
        cached = self.__persistence.get()
        if (
            not cached
            or type(cached.get("version")) is not int
            or cached["version"] != RouteCache.VERSION
            or cached.get("health") != health
            or "docs" not in cached
            or cached["docs"] != docs
            or cached.get("pages", []) != pages
            or cached.get("diagnostics", False) != diagnostics
        ):
            return False
        if pages:
            inventory = cached.get("page_inventory")
            if not inventory or inventory != _page_inventory(cached):
                return False
        self.__routes, self.__fallback = self.__cache.fromCache(cached)
        return True

    def __loadRoutes(self) -> None:
        """
        Load compiled routes, using the persistent cache when available.

        On a cache hit the routes and fallback are deserialised directly.
        On a cache miss all route files are imported (which registers
        routes in the router), the compiler builds ``CompiledRoute``
        objects, and the result is persisted for subsequent requests. An
        absent fallback is normalized to None before persistence, matching
        the representation restored from cache.

        Returns
        -------
        None
            Populates ``self.__routes`` and ``self.__fallback`` in place;
            no value is returned.
        """
        if self.__loaded:
            return

        # ── Cache hit ────────────────────────────────────────────────────────
        health, docs = system_route_paths(self.__app)
        pages = [str(path) for path in self.__pages]
        diagnostics = bool(pages and self.__app.config("inertia.devtools"))
        if diagnostics:
            from orionis.vite.assets.paths import local_development  # noqa: PLC0415

            if not local_development(self.__app):
                message = "Inertia DevTools requires local debugging."
                raise ValueError(message)
        if self.__restoreRoutes(health, docs, pages, diagnostics=diagnostics):
            self.__loaded = True
            return

        # ── Cache miss: import → compile → persist ───────────────────────────
        try:
            kinds = (*self._KINDS, "inertia") if pages else self._KINDS
            for kind in kinds:
                self.__router._setKind(kind)
                self.__importFluentRoutes(kind)
            if diagnostics:
                from orionis.inertia.http.devtools import BASE, entries, entry  # noqa: PLC0415

                self.__router.get(BASE, entries)
                self.__router.get(BASE + "/{entry_id:str}", entry)
        finally:
            self.__router._setKind("web")
        self.__importFluentRoutes("websocket")

        exported = self.__router.export()
        self.__routes, self.__fallback = self.__compiler.compile(
            exported.get("routes", []),
            exported.get("fallback", None),
            self.__app_middleware,
        )
        match self.__fallback:
            case (None, None):
                self.__fallback = None

        if self.__use_cache and self.__persistence:
            snapshot = self.__cache.toCache(self.__routes, self.__fallback)
            snapshot.update(health=health, docs=docs)
            if pages:
                snapshot.update(
                    pages=pages,
                    page_inventory=_page_inventory(snapshot),
                    diagnostics=diagnostics,
                )
            self.__persistence.save(snapshot)
        self.__loaded = True
