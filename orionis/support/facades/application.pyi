# ruff: noqa: PYI021
# Keep public facade methods documented alongside their static signatures.
"""Declare the typed facade for the application."""

from collections.abc import Awaitable, Callable, Mapping
from contextlib import AbstractAsyncContextManager
from pathlib import Path
from typing import Any, Protocol, overload, Unpack
from orionis.console.base.contracts.scheduler import IBaseScheduler
from orionis.container.context.manager import ScopeManager
from orionis.container.contracts.service_provider import IServiceProvider
from orionis.container.facades.facade import Facade
from orionis.failure.contracts.handler import IBaseExceptionHandler
from orionis.foundation.config import options
from orionis.foundation.contracts.application import IApplication
from orionis.foundation.enums.lifespan import Lifespan
from orionis.foundation.enums.runtimes import Runtime
from orionis.http.layer.contracts.middleware import IBaseMiddleware

class _ScopeDispatch(
    Awaitable[ScopeManager],
    AbstractAsyncContextManager[ScopeManager, None],
    Protocol,
):
    """Allow awaiting a service scope or entering it with an async context."""

# The unpinned facade defers service reads and calls. Await resolve() for direct access.
class Application(Facade):
    """Configure bootstrap, manage lifecycles and resolve container services."""

    @classmethod
    def getFacadeAccessor(cls) -> str:
        """Return the container key for the application.

        Returns
        -------
        str
            Binding alias ``x-orionis-IApplication``.
        """

    @classmethod
    async def resolve(cls, *args: object, **kwargs: object) -> IApplication:
        """Resolve the application registered during bootstrap.

        Parameters
        ----------
        *args : object
            Positional arguments passed to the container when resolving the service.
        **kwargs : object
            Named arguments passed to the container when resolving the service.

        Returns
        -------
        IApplication
            The active application instance.
        """

    @classmethod
    def isBooted(cls) -> Awaitable[bool]:
        """Report whether configuration and eager registration are complete.

        Returns
        -------
        Awaitable[bool]
            ``True`` after ``create()`` completes, independently of asynchronous
            provider startup and HTTP kernel readiness.
        """

    @classmethod
    def isCreated(cls) -> Awaitable[bool]:
        """Report the configuration-stage state exposed by ``isBooted``.

        Returns
        -------
        Awaitable[bool]
            Legacy creation flag, identical to ``isBooted``.
        """

    @classmethod
    def areProvidersBooted(cls) -> Awaitable[bool]:
        """Check whether all eager providers have finished booting.

        Returns
        -------
        Awaitable[bool]
            ``True`` after creation and eager startup. Deferred providers still boot
            on first resolution.
        """

    @classmethod
    def isHttpReady(cls) -> Awaitable[bool]:
        """Check whether eager providers and both HTTP handlers are ready.

        Returns
        -------
        Awaitable[bool]
            ``True`` after eager startup and handler publication. This does not
            indicate listening sockets or deployment health.
        """

    @classmethod
    def startAt(cls) -> Awaitable[int]:
        """Return the instance initialization timestamp in Unix nanoseconds.

        Returns
        -------
        Awaitable[int]
            Time recorded when this singleton was first initialized.
        """

    @classmethod
    def routeHealthCheck(cls) -> Awaitable[str]:
        """Return the configured health-check URL path.

        Returns
        -------
        Awaitable[str]
            Health-check path, or ``"/up"`` when no nonempty path is configured.
        """

    @classmethod
    def entryPoint(cls) -> Awaitable[str | None]:
        """Return the creation entry point as a module path with an app suffix.

        Returns
        -------
        Awaitable[str | None]
            Inferred ``module:app`` path, or ``None`` before creation records the
            caller's filename.
        """

    @classmethod
    def basePath(cls) -> Awaitable[Path]:
        """Return the resolved application root directory.

        Returns
        -------
        Awaitable[Path]
            Absolute root selected when this singleton was first initialized.
        """

    @classmethod
    def compiled(cls) -> Awaitable[bool]:
        """Check whether compiled bootstrap caching is enabled.

        Returns
        -------
        Awaitable[bool]
            ``True`` when compiled caching is enabled, even before a cache hit.
        """

    @classmethod
    def compiledPath(cls) -> Awaitable[Path | None]:
        """Return the configured bootstrap cache directory.

        Returns
        -------
        Awaitable[Path | None]
            Resolved cache directory, or ``None`` before caching is configured.
        """

    @classmethod
    def compiledInvalidationPathsDirs(cls) -> Awaitable[list[Path]]:
        """Return configured directories used for bootstrap cache invalidation.

        Returns
        -------
        Awaitable[list[Path]]
            Configured directory invalidation paths as a new list.
        """

    @classmethod
    def compiledInvalidationPathsFiles(cls) -> Awaitable[list[Path]]:
        """Return configured files used for bootstrap cache invalidation.

        Returns
        -------
        Awaitable[list[Path]]
            Configured file invalidation paths as a new list.
        """

    @classmethod
    def handleCommand(cls, args: list[str] | None = None) -> Awaitable[int]:
        """Run a CLI command within its startup and shutdown lifecycle.

        Parameters
        ----------
        args : list[str] | None, optional
            Command arguments, or ``None`` to pass an empty argument list.

        Returns
        -------
        Awaitable[int]
            Exit code returned by the CLI kernel.
        """

    @classmethod
    def current(cls) -> Awaitable[IApplication | None]:
        """Return this class's existing singleton without initializing it.

        Returns
        -------
        Awaitable[IApplication | None]
            Existing instance, or ``None`` before construction. Configuration may
            remain uninitialized until ``create()`` completes.
        """

    @classmethod
    def compile(
        cls,
        path: str | None = None,
        invalidation_paths: list[str] | None = None,
    ) -> Awaitable[None]:
        """Configure bootstrap caching and restore any valid compiled state.

        Parameters
        ----------
        path : str | None, optional
            Cache directory, defaulting to the application's framework cache path.
        invalidation_paths : list[str] | None, optional
            Existing files or directories monitored relative to the application
            root, or ``None`` for no additional invalidation paths.

        Returns
        -------
        Awaitable[None]
            The cache settings take effect before the application is created.
        """

    @classmethod
    def on(
        cls,
        lifespan: Lifespan,
        *callbacks: Callable[..., Any] | Callable[..., Awaitable[Any]],
        runtime: Runtime | None = None,
    ) -> Awaitable[IApplication]:
        """Register unique callbacks for a runtime's startup or shutdown event.

        Parameters
        ----------
        lifespan : Lifespan
            Lifecycle event that triggers the callbacks.
        *callbacks : Callable[..., Any] | Callable[..., Awaitable[Any]]
            Synchronous or asynchronous callbacks invoked through the container.
        runtime : Runtime | None, optional
            Target runtime, or ``None`` for callbacks shared by HTTP and CLI.

        Returns
        -------
        Awaitable[IApplication]
            The application with the supplied bootstrap settings.
        """

    @classmethod
    def withMiddleware(
        cls,
        *middleware: type[IBaseMiddleware],
    ) -> Awaitable[IApplication]:
        """Register unique middleware classes in application execution order.

        Parameters
        ----------
        *middleware : type[IBaseMiddleware]
            Middleware classes implementing ``IBaseMiddleware``.

        Returns
        -------
        Awaitable[IApplication]
            The application with the supplied bootstrap settings.
        """

    @classmethod
    def getMiddleware(cls) -> Awaitable[list[type[IBaseMiddleware]]]:
        """Resolve registered middleware classes in application execution order.

        Returns
        -------
        Awaitable[list[type[IBaseMiddleware]]]
            Registered classes in order, or an empty list when none are stored.
        """

    @classmethod
    def withProviders(
        cls,
        *providers: type[IServiceProvider],
    ) -> Awaitable[IApplication]:
        """Register eager or deferred service provider classes for bootstrap.

        Parameters
        ----------
        *providers : type[IServiceProvider]
            Provider classes implementing ``IServiceProvider``.

        Returns
        -------
        Awaitable[IApplication]
            The application with the supplied bootstrap settings.
        """

    @classmethod
    def withRouting(
        cls,
        api: str | list[str] | None = None,
        web: str | list[str] | None = None,
        console: str | list[str] | None = None,
        health: str | None = None,
        ai: str | list[str] | None = None,
        *,
        websocket: str | list[str] | None = None,
        docs: str | None = None,
        inertia: str | list[str] | None = None,
    ) -> Awaitable[IApplication]:
        """
        Configure route files and built-in endpoints before application creation.

        Use the application instance during bootstrap. Deferred dispatch
        requires resolution of the service and cannot unlock configuration.

        Parameters
        ----------
        api : str | list[str] | None, optional
            API route files relative to the application root, or ``None``.
        web : str | list[str] | None, optional
            Web route files relative to the application root, or ``None``.
        console : str | list[str] | None, optional
            CLI route files relative to the application root, or ``None``.
        health : str | None, optional
            Health-check URL path, or ``None`` to use ``"/up"``.
        ai : str | list[str] | None, optional
            MCP registration files loaded before HTTP or CLI startup.
        websocket : str | list[str] | None, optional
            WebSocket and Hub route files using the web middleware profile.
        docs : str | None, optional
            Static URL for public API documentation, disabled by default.
        inertia : str | list[str] | None, optional
            Dedicated page and action route files, disabled by default.

        Returns
        -------
        Awaitable[IApplication]
            The application with the supplied bootstrap settings.
        """

    @classmethod
    def withExceptionHandler(
        cls,
        handler: type[IBaseExceptionHandler],
    ) -> Awaitable[IApplication]:
        """Set the exception handler class used for lazy singleton resolution.

        Parameters
        ----------
        handler : type[IBaseExceptionHandler]
            Handler class implementing ``IBaseExceptionHandler``.

        Returns
        -------
        Awaitable[IApplication]
            The application with the supplied bootstrap settings.
        """

    @classmethod
    def getExceptionHandler(cls) -> Awaitable[IBaseExceptionHandler]:
        """Resolve and cache the configured exception handler instance.

        Returns
        -------
        Awaitable[IBaseExceptionHandler]
            Shared handler instance, using the core default when not overridden.
        """

    @classmethod
    def withScheduler(
        cls,
        scheduler: type[IBaseScheduler],
    ) -> Awaitable[IApplication]:
        """Set the scheduler class built by ``getScheduler``.

        Parameters
        ----------
        scheduler : type[IBaseScheduler]
            Scheduler class implementing ``IBaseScheduler``.

        Returns
        -------
        Awaitable[IApplication]
            The application with the supplied bootstrap settings.
        """

    @classmethod
    def getScheduler(cls) -> Awaitable[IBaseScheduler]:
        """Resolve the scheduler class and build its instance.

        Returns
        -------
        Awaitable[IBaseScheduler]
            Instance built from the cached configured scheduler class.
        """

    @classmethod
    def withConfigApp(
        cls,
        **app_config: Unpack[options.AppOptions],
    ) -> Awaitable[IApplication]:
        """Set application configuration overrides for bootstrap.

        Parameters
        ----------
        **app_config : options.AppOptions
            Field values for the ``app`` configuration section.

        Returns
        -------
        Awaitable[IApplication]
            The application with the supplied bootstrap settings.
        """

    @classmethod
    def withConfigAuth(
        cls,
        **auth_config: Unpack[options.AuthOptions],
    ) -> Awaitable[IApplication]:
        """Set authentication configuration overrides for bootstrap.

        Parameters
        ----------
        **auth_config : options.AuthOptions
            Field values for the ``auth`` configuration section.

        Returns
        -------
        Awaitable[IApplication]
            The application with the supplied bootstrap settings.
        """

    @classmethod
    def withConfigMcp(
        cls,
        **mcp_config: Unpack[options.McpOptions],
    ) -> Awaitable[IApplication]:
        """Set MCP protocol limits and allowed origins for bootstrap.

        Parameters
        ----------
        **mcp_config : options.McpOptions
            MCP configuration fields, including limits and the Origin allowlist.

        Returns
        -------
        Awaitable[IApplication]
            The application with the supplied bootstrap settings.
        """

    @classmethod
    def withConfigCache(
        cls,
        **cache_config: Unpack[options.CacheOptions],
    ) -> Awaitable[IApplication]:
        """Set cache configuration overrides for bootstrap.

        Parameters
        ----------
        **cache_config : options.CacheOptions
            Field values for the ``cache`` configuration section.

        Returns
        -------
        Awaitable[IApplication]
            The application with the supplied bootstrap settings.
        """

    @classmethod
    def withConfigHttp(
        cls,
        **http_config: Unpack[options.HttpOptions],
    ) -> Awaitable[IApplication]:
        """Set HTTP configuration overrides for bootstrap.

        Parameters
        ----------
        **http_config : options.HttpOptions
            Field values for the ``http`` configuration section.

        Returns
        -------
        Awaitable[IApplication]
            The application with the supplied bootstrap settings.
        """

    @classmethod
    def withConfigHttpClient(
        cls,
        **http_client_config: Unpack[options.HttpClientOptions],
    ) -> Awaitable[IApplication]:
        """Set outbound HTTP policy before configuration discovery.

        Parameters
        ----------
        **http_client_config : options.HttpClientOptions
            Field values for the outbound HTTP client configuration section.

        Returns
        -------
        Awaitable[IApplication]
            The application with the supplied bootstrap settings.
        """

    @classmethod
    def withConfigVite(
        cls,
        **vite_config: Unpack[options.ViteOptions],
    ) -> Awaitable[IApplication]:
        """Set Vite defaults before discovering the application configuration.

        Parameters
        ----------
        **vite_config : options.ViteOptions
            Browser build paths, private marker and optional development origin.

        Returns
        -------
        Awaitable[IApplication]
            The application with the supplied bootstrap settings.
        """

    @classmethod
    def withConfigInertia(
        cls,
        **inertia_config: Unpack[options.InertiaOptions],
    ) -> Awaitable[IApplication]:
        """Set page options independently of Inertia route registration.

        Parameters
        ----------
        **inertia_config : options.InertiaOptions
            Browser assets, version, rendering and optional page services.

        Returns
        -------
        Awaitable[IApplication]
            The application with the supplied bootstrap settings.
        """

    @classmethod
    def withConfigOpenAPI(
        cls,
        **openapi_config: Unpack[options.OpenAPIOptions],
    ) -> Awaitable[IApplication]:
        """Set OpenAPI defaults before configuration discovery.

        Parameters
        ----------
        **openapi_config : options.OpenAPIOptions
            Specification version and optional public information. The application
            supplies the title and version. Enable the routes with ``withRouting``.

        Returns
        -------
        Awaitable[IApplication]
            The application with the supplied bootstrap settings.
        """

    @classmethod
    def withConfigDatabase(
        cls,
        **database_config: Unpack[options.DatabaseOptions],
    ) -> Awaitable[IApplication]:
        """Set database configuration overrides for bootstrap.

        Parameters
        ----------
        **database_config : options.DatabaseOptions
            Field values for the ``database`` configuration section.

        Returns
        -------
        Awaitable[IApplication]
            The application with the supplied bootstrap settings.
        """

    @classmethod
    def withConfigFilesystems(
        cls,
        **filesystems_config: Unpack[options.FilesystemsOptions],
    ) -> Awaitable[IApplication]:
        """Set filesystem configuration overrides for bootstrap.

        Parameters
        ----------
        **filesystems_config : options.FilesystemsOptions
            Field values for the ``filesystems`` configuration section.

        Returns
        -------
        Awaitable[IApplication]
            The application with the supplied bootstrap settings.
        """

    @classmethod
    def withConfigLogging(
        cls,
        **logging_config: Unpack[options.LoggingOptions],
    ) -> Awaitable[IApplication]:
        """Set logging configuration overrides for bootstrap.

        Parameters
        ----------
        **logging_config : options.LoggingOptions
            Field values for the ``logging`` configuration section.

        Returns
        -------
        Awaitable[IApplication]
            The application with the supplied bootstrap settings.
        """

    @classmethod
    def withConfigMail(
        cls,
        **mail_config: Unpack[options.MailOptions],
    ) -> Awaitable[IApplication]:
        """Set mail configuration overrides for bootstrap.

        Parameters
        ----------
        **mail_config : options.MailOptions
            Field values for the ``mail`` configuration section.

        Returns
        -------
        Awaitable[IApplication]
            The application with the supplied bootstrap settings.
        """

    @classmethod
    def withConfigQueue(
        cls,
        **queue_config: Unpack[options.QueueOptions],
    ) -> Awaitable[IApplication]:
        """Set queue configuration overrides for bootstrap.

        Parameters
        ----------
        **queue_config : options.QueueOptions
            Field values for the ``queue`` configuration section.

        Returns
        -------
        Awaitable[IApplication]
            The application with the supplied bootstrap settings.
        """

    @classmethod
    def withConfigSession(
        cls,
        **session_config: Unpack[options.SessionOptions],
    ) -> Awaitable[IApplication]:
        """Set session configuration overrides for bootstrap.

        Parameters
        ----------
        **session_config : options.SessionOptions
            Field values for the ``session`` configuration section.

        Returns
        -------
        Awaitable[IApplication]
            The application with the supplied bootstrap settings.
        """

    @classmethod
    def withConfigTesting(
        cls,
        **testing_config: Unpack[options.TestingOptions],
    ) -> Awaitable[IApplication]:
        """Set testing configuration overrides for bootstrap.

        Parameters
        ----------
        **testing_config : options.TestingOptions
            Field values for the ``testing`` configuration section.

        Returns
        -------
        Awaitable[IApplication]
            The application with the supplied bootstrap settings.
        """

    @classmethod
    def withConfigPaths(
        cls,
        **paths: Unpack[options.PathsOptions],
    ) -> Awaitable[IApplication]:
        """Configure resolved application directories with core path overrides.

        Parameters
        ----------
        **paths : options.PathsOptions
            Application directory overrides keyed by core path name.

        Returns
        -------
        Awaitable[IApplication]
            The application with the supplied bootstrap settings.
        """

    @classmethod
    def create(cls) -> Awaitable[IApplication]:
        """Create application configuration and register eager services once.

        Returns
        -------
        Awaitable[IApplication]
            This application after configuration and registration complete.
        """

    @classmethod
    def boot(cls) -> Awaitable[IApplication]:
        """Create the application and start eager providers for headless use.

        Returns
        -------
        Awaitable[IApplication]
            This application after all eager providers finish booting.
        """

    @classmethod
    def aclose(cls) -> Awaitable[None]:
        """Close the headless reporting lifetime acquired by ``boot``.

        Returns
        -------
        Awaitable[None]
            Completion signals that headless resources have been released.
        """

    @overload
    @classmethod
    def config(cls, key: None = None) -> Awaitable[dict[str, object]]:
        """Read all runtime settings.

        Parameters
        ----------
        key : None, optional
            Omit this argument to retrieve the complete mapping.

        Returns
        -------
        Awaitable[dict[str, object]]
            The live application configuration mapping.
        """

    @overload
    @classmethod
    def config(cls, key: str) -> Awaitable[object]:
        """Read a runtime configuration value.

        Parameters
        ----------
        key : str
            Dot-separated path in the live application configuration.

        Returns
        -------
        Awaitable[object]
            The current value, or None for an unknown key.
        """

    @overload
    @classmethod
    def config[T](cls, key: str, value: T) -> Awaitable[T]:
        """Set a runtime configuration value.

        Parameters
        ----------
        key : str
            Dot-separated path in the live application configuration.
        value : T
            Replacement value, including an explicit None.

        Returns
        -------
        Awaitable[T]
            The value stored under the key.
        """

    @classmethod
    def resetRuntimeConfig(cls) -> Awaitable[bool]:
        """Restore mutable runtime settings from the bootstrap configuration.

        Returns
        -------
        Awaitable[bool]
            ``True`` after the runtime mapping has been replaced.
        """

    @overload
    @classmethod
    def path(cls, key: None = None) -> Awaitable[Mapping[str, Path]]:
        """Read all configured application directories.

        Parameters
        ----------
        key : None, optional
            Omit this argument to retrieve the complete mapping.

        Returns
        -------
        Awaitable[Mapping[str, Path]]
            A read-only mapping of names to resolved paths.
        """

    @overload
    @classmethod
    def path(cls, key: options.CorePathName) -> Awaitable[Path]:
        """Resolve an application directory by name.

        Parameters
        ----------
        key : options.CorePathName
            Name of a registered application directory.

        Returns
        -------
        Awaitable[Path]
            Resolved directory path.
        """

    @overload
    @classmethod
    def path(cls, key: str) -> Awaitable[Path | None]:
        """Resolve an application directory by name.

        Parameters
        ----------
        key : str
            Name of a registered application directory.

        Returns
        -------
        Awaitable[Path | None]
            Resolved directory path, or None for an unknown name.
        """

    @overload
    @classmethod
    def routingPaths(cls, key: None = None) -> Awaitable[options.RoutingPaths]:
        """Copy the routing configuration.

        Parameters
        ----------
        key : None, optional
            Omit this argument to retrieve the complete mapping.

        Returns
        -------
        Awaitable[options.RoutingPaths]
            A mutable copy of the registered route groups and endpoint settings.
        """

    @overload
    @classmethod
    def routingPaths(cls, key: str) -> Awaitable[list[Path] | None]:
        """Copy the files registered for a route group.

        Parameters
        ----------
        key : str
            Route group such as ``web``, ``api``, ``inertia``, ``console``, ``ai``
            or ``websocket``.

        Returns
        -------
        Awaitable[list[Path] | None]
            A list of route files, or None for an unknown or unconfigured group.
        """

    @classmethod
    def isProduction(cls) -> Awaitable[bool]:
        """Check the production flag cached during application creation.

        Returns
        -------
        Awaitable[bool]
            ``True`` when the creation-time ``app.env`` string contains ``"prod"``.
        """

    @classmethod
    def isDebug(cls) -> Awaitable[bool]:
        """Check the debug flag cached during application creation.

        Returns
        -------
        Awaitable[bool]
            ``True`` only when the creation-time ``app.debug`` value is ``True``.
        """

    @classmethod
    def underMaintenance(cls) -> Awaitable[bool]:
        """Check effective maintenance mode using a short-lived worker cache.

        Returns
        -------
        Awaitable[bool]
            ``True`` when maintenance is enabled. Marker values ``"down"`` and
            ``"up"`` override ``app.maintenance``.
        """

    @classmethod
    def instance(
        cls,
        abstract: type[Any] | None,
        instance: object,
        *,
        alias: str | None = None,
        override: bool = False,
    ) -> Awaitable[bool]:
        """Register an existing object globally or in the active scope.

        Parameters
        ----------
        abstract : type[Any] | None
            The abstract contract class to associate with the instance, or None.
        instance : object
            The initialized object to register.
        alias : str | None, optional
            An optional alias for the registration.
        override : bool, optional
            If True, override any existing registration.

        Returns
        -------
        Awaitable[bool]
            True if the instance was registered successfully.
        """

    @classmethod
    def transient(
        cls,
        abstract: type[Any] | None,
        concrete: type[Any],
        *,
        alias: str | None = None,
        override: bool = False,
    ) -> Awaitable[bool]:
        """Register a transient service binding.

        Parameters
        ----------
        abstract : type[Any] | None
            The abstract contract type to bind, or None to use the concrete type.
        concrete : type[Any]
            The concrete implementation type to register.
        alias : str | None, optional
            An optional alias for the service.
        override : bool, optional
            Whether to override an existing registration.

        Returns
        -------
        Awaitable[bool]
            True if the binding was registered successfully.
        """

    @classmethod
    def singleton(
        cls,
        abstract: type[Any] | None,
        concrete: type[Any],
        *,
        alias: str | None = None,
        override: bool = False,
    ) -> Awaitable[bool]:
        """Register a singleton service binding.

        Parameters
        ----------
        abstract : type[Any] | None
            The abstract contract type to bind, or None to use the concrete type.
        concrete : type[Any]
            The concrete implementation type to register.
        alias : str | None, optional
            An optional alias for the service.
        override : bool, optional
            Whether to override an existing registration.

        Returns
        -------
        Awaitable[bool]
            True if the binding was registered successfully.
        """

    @classmethod
    def scoped(
        cls,
        abstract: type[Any] | None,
        concrete: type[Any],
        *,
        alias: str | None = None,
        override: bool = False,
    ) -> Awaitable[bool]:
        """Register a scoped service binding.

        Parameters
        ----------
        abstract : type[Any] | None
            The abstract contract type to bind, or None to use the concrete type.
        concrete : type[Any]
            The concrete implementation type to register.
        alias : str | None, optional
            An optional alias for the service.
        override : bool, optional
            Whether to override an existing registration.

        Returns
        -------
        Awaitable[bool]
            True if the binding was registered successfully.
        """

    @classmethod
    def bound(cls, key: type[Any] | str) -> Awaitable[bool]:
        """Determine if a key is bound in the container or current scope.

        Parameters
        ----------
        key : type[Any] | str
            The abstract type or alias to check for binding.

        Returns
        -------
        Awaitable[bool]
            True if the key is bound in the current scope or container, otherwise
            False.
        """

    @classmethod
    def beginScope(cls) -> _ScopeDispatch:
        """Open a lifetime for scoped service instances.

        Returns
        -------
        _ScopeDispatch
            An awaitable scope manager that also supports asynchronous context
            entry.
        """

    @classmethod
    def getCurrentScope(cls) -> Awaitable[ScopeManager | None]:
        """Return the service scope active in this context.

        Returns
        -------
        Awaitable[ScopeManager | None]
            The active scope manager, or None outside a scope.
        """

    @overload
    @classmethod
    def make[T](
        cls,
        key: type[T],
        *args: object,
        **kwargs: object,
    ) -> Awaitable[T]:
        """Resolve and return a service instance by key.

        Parameters
        ----------
        key : type[T]
            Class or contract to resolve.
        *args : object
            Positional arguments for instantiation.
        **kwargs : object
            Keyword arguments for instantiation.

        Returns
        -------
        Awaitable[T]
            Service resolved from the current scope or application container.
        """

    @overload
    @classmethod
    def make(
        cls,
        key: str,
        *args: object,
        **kwargs: object,
    ) -> Awaitable[Any]:
        """Resolve and return a service instance by key.

        Parameters
        ----------
        key : str
            Registered service alias.
        *args : object
            Positional arguments for instantiation.
        **kwargs : object
            Keyword arguments for instantiation.

        Returns
        -------
        Awaitable[Any]
            Service resolved from the current scope or application container.
        """

    @classmethod
    def build[T](
        cls,
        type_: type[T],
        *args: object,
        **kwargs: object,
    ) -> Awaitable[T]:
        """Construct an instance with dependency injection.

        Parameters
        ----------
        type_ : type[T]
            Concrete class to instantiate through the container.
        *args : object
            Positional arguments for the constructor.
        **kwargs : object
            Keyword arguments for the constructor.

        Returns
        -------
        Awaitable[T]
            An instance constructed with the resolved dependencies.
        """

    @classmethod
    def invoke(
        cls,
        fn: Callable[..., Any],
        *args: object,
        **kwargs: object,
    ) -> Awaitable[Any]:
        """Invoke a callable with automatic dependency injection.

        Parameters
        ----------
        fn : Callable[..., Any]
            The callable to invoke. Must not be a class or type.
        *args : object
            Positional arguments for the callable.
        **kwargs : object
            Keyword arguments for the callable.

        Returns
        -------
        Awaitable[Any]
            The callable result after dependency resolution.
        """

    @classmethod
    def call(
        cls,
        instance: object,
        method_name: str,
        *args: object,
        **kwargs: object,
    ) -> Awaitable[Any]:
        """Invoke an instance method with dependency injection.

        Parameters
        ----------
        instance : object
            The object instance containing the method.
        method_name : str
            The name of the method to invoke.
        *args : object
            Positional arguments for the method.
        **kwargs : object
            Keyword arguments for the method.

        Returns
        -------
        Awaitable[Any]
            The method result after dependency resolution.
        """
