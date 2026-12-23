# ruff: noqa: ANN401, BLE001, PLC0415, PLR0913, SLF001, TC003
# Keep runtime reflection annotations and intentionally deferred imports.
# Keep established public and external protocol names and signatures.
# Preserve error ownership, cleanup, and non-recursive failure reporting.
"""Configure the container and serve requests within one worker event loop."""

from __future__ import annotations
import asyncio
import inspect
import locale
import os
import sys
import time
from collections import OrderedDict, deque
from contextlib import nullcontext, suppress
from dataclasses import asdict
from functools import lru_cache
from importlib import import_module
from pathlib import Path
from threading import Lock
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, Unpack, cast, overload
from orionis.cache import FileBasedCache
from orionis.console.base.contracts.scheduler import IBaseScheduler
from orionis.console.contracts.kernel import IKernelCLI
from orionis.console.stdio import protocol_stdio
from orionis.container.container import Container
from orionis.container.contracts.service_provider import IServiceProvider
from orionis.container.providers.deferrable_provider import DeferrableProvider
from orionis.container.providers.service_provider import ServiceProvider
from orionis.failure.contracts.handler import IBaseExceptionHandler
from orionis.failure.runtime import (
    _handler_dependencies,
    _reporting,
    capture,
    operation,
    prepare,
)
from orionis.foundation.config import options
from orionis.foundation.contracts.application import IApplication
from orionis.foundation.core_config import CORE_CONFIG_SECTIONS, get_core_config_mapping
from orionis.foundation.core_exception_handler import CORE_EXCEPTION_HANDLER
from orionis.foundation.core_kernels import CORE_KERNELS
from orionis.foundation.core_paths import CORE_APP_PATHS
from orionis.foundation.core_providers import (
    CORE_PROVIDER_METADATA,
    get_core_providers_mapping,
)
from orionis.foundation.core_scheduler import CORE_SCHEDULER
from orionis.foundation.enums.lifespan import Lifespan
from orionis.foundation.enums.runtimes import Runtime
from orionis.http.client.runtime import HttpRuntime
from orionis.http.contracts.kernel import IKernelHTTP
from orionis.http.layer.contracts.middleware import IBaseMiddleware
from orionis.http.routes.functions import normalize_path, normalize_request_path
from orionis.introspection.modules.inspector import ModuleInspector
from orionis.metadata.framework import PYTHON_REQUIRES
from orionis.support.structures.freezer import FreezeThaw
from orionis.support.concurrency import complete_on_cancel

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Coroutine
    from granian.rsgi import (
        HTTPProtocol,
        ProtocolClosed,
        ProtocolError,
        Scope,
        WebsocketProtocol,
    )
    from orionis.cache.contracts.file_based_cache import IFileBasedCache
    from orionis.container.contracts.deferrable_provider import IDeferrableProvider
    from orionis.failure.runtime import FailureRuntime

_SENTINEL = object()
"""Sentinel distinguishing sentinel from ordinary values."""
_ASGI_BODY_QUEUE_SIZE = 8
"""Asgi body queue size value used by ``application``."""
_CWD = Path.cwd()
"""Cwd used by ``application``."""
_CORE_PATHS_PATH = Path(__file__).with_name("core_paths.py").resolve()
"""Core paths path used by ``application``."""
_CORE_REGISTRY_PATHS = (
    _CORE_PATHS_PATH.with_name("core_config.py"),
    _CORE_PATHS_PATH.with_name("core_providers.py"),
)
"""
Invalidate compiled state when the built-in configuration or providers change.
"""
_CONFIG_KEY_CACHE_SIZE = 256
"""Config key cache size value used by ``application``."""
_MAINTENANCE_REFRESH_NS = 100_000_000
"""Maintenance refresh ns value used by ``application``."""
_HTTP_FAILURE_OWNER = object()
"""Owner retaining failure reporting for the HTTP server lifetime."""
_HEADLESS_FAILURE_OWNER = object()
"""Owner retaining failure reporting after explicit headless boot."""
_ROUTER_FACADE_MODULE = "orionis.support.facades"
"""Router facade module identifier: ``orionis.support.facades``."""
_ERR_NOT_CONFIGURED: str = (
    "Application configuration is not initialized. Please call create() first."
)
"""
Error text for not configured: ``Application configuration is not initialized.
Please call create() first.``.
"""


def _normalize_docs_path(path: str | None) -> str | None:
    """
    Validate a static route for the built-in API documentation.

    Parameters
    ----------
    path : str | None
        Configured documentation path or ``None`` to disable the route.

    Returns
    -------
    str | None
        Canonical route path or ``None`` when disabled.

    Raises
    ------
    TypeError
        If the path is neither a string nor ``None``.
    ValueError
        If the path is empty or contains unsafe or dynamic path segments.
    """
    if path is None:
        return None
    if not isinstance(path, str):
        error_msg = f"Expected str for 'docs' routing, got {type(path).__name__}."
        raise TypeError(error_msg)
    if (
        not path
        or any(not (char.isalnum() or char in "/-._~") for char in path)
        or {".", ".."}.intersection(path.split("/"))
    ):
        error_msg = "Expected a nonempty static path for 'docs' routing."
        raise ValueError(error_msg)
    return normalize_path(path)


def _has_core_config(sections: object) -> bool:
    """
    Check whether a cached configuration uses the current built-in sections.

    Parameters
    ----------
    sections : object
        Configuration sections restored from the bootstrap cache.

    Returns
    -------
    bool
        True when the snapshot includes current asset settings and API metadata.
    """
    if not isinstance(sections, dict) or not CORE_CONFIG_SECTIONS.issubset(sections):
        return False
    # Older snapshots could store only a few custom page or plugin settings.
    for key, schema in (
        ("inertia", options.InertiaOptions),
        ("vite", options.ViteOptions),
    ):
        settings = sections[key]
        if (
            not isinstance(settings, dict)
            or schema.__annotations__.keys() - settings.keys()
        ):
            return False
    app = sections["app"]
    openapi = sections["openapi"]
    if not isinstance(app, dict) or not isinstance(openapi, dict):
        return False
    info = openapi.get("info")
    return (
        "version" in app
        and isinstance(info, dict)
        and "title" not in info
        and "version" not in info
    )


def _has_core_bootstrap(snapshot: dict[str, Any]) -> bool:
    """
    Check whether compiled state covers the installed framework registries.

    Parameters
    ----------
    snapshot : dict[str, typing.Any]
        Decoded bootstrap state from the local compiled cache.

    Returns
    -------
    bool
        Whether the built-in sections and provider descriptors are available.
    """
    # Older snapshots stored "/docs" even when no path was requested.
    routing = snapshot.get("routing", {})
    if not isinstance(routing, dict) or (
        routing.get("docs") is not None and snapshot.get("docs_opt_in") is not True
    ):
        return False
    sections = snapshot.get("config")
    providers = snapshot.get("providers")
    if not _has_core_config(sections):
        return False
    if not isinstance(providers, dict):
        return False
    eager = providers.get("eager")
    deferred = providers.get("deferred")
    if not isinstance(eager, dict) or not isinstance(deferred, dict):
        return False
    registered = {
        (descriptor["module"], descriptor["class"])
        for registry in (eager, deferred)
        for descriptor in registry.values()
        if isinstance(descriptor, dict)
        and isinstance(descriptor.get("module"), str)
        and isinstance(descriptor.get("class"), str)
    }
    return registered.issuperset(CORE_PROVIDER_METADATA)


@lru_cache(maxsize=_CONFIG_KEY_CACHE_SIZE)
def _parse_config_key(key: str) -> tuple[str, ...]:
    """
    Split a dot-notated configuration key into immutable path components.

    Parameters
    ----------
    key : str
        Validated configuration key, including any empty path segments.

    Returns
    -------
    tuple of str
        Cached components independent of application configuration values.
    """
    return tuple(key.split("."))


def _create_http_handler_task(
    loop: asyncio.AbstractEventLoop,
    coroutine: Coroutine,
) -> asyncio.Task:
    """
    Schedule an HTTP handler through the event loop's task factory.

    Parameters
    ----------
    loop : asyncio.AbstractEventLoop
        Event loop serving the request.
    coroutine : collections.abc.Coroutine
        Handler coroutine to schedule.

    Returns
    -------
    asyncio.Task
        Scheduled handler, started eagerly only on a native loop without a
        custom task factory.
    """
    try:
        if (
            type(loop).create_task is asyncio.BaseEventLoop.create_task
            and loop.get_task_factory() is None
        ):
            return loop.create_task(coroutine, eager_start=True)
        return loop.create_task(coroutine)
    except BaseException:
        coroutine.close()
        raise


async def _asgi_receive_dispatcher(
    receive: Callable[[], Awaitable[dict[str, Any]]],
    request_queue: asyncio.Queue,
    handler_task: asyncio.Task,
) -> bool:
    """
    Dispatch ASGI body messages and cancel the handler on disconnect.

    Pause receive calls while the bounded queue is full. Cancel the handler
    before propagating a receive-channel failure.

    Parameters
    ----------
    receive : collections.abc.Callable
        Asynchronous callable yielding ASGI request messages.
    request_queue : asyncio.Queue
        Bounded message queue consumed by the handler.
    handler_task : asyncio.Task
        Handler task to cancel when the client disconnects.

    Returns
    -------
    bool
        Whether the disconnect message requested handler cancellation.
    """
    if handler_task.done():
        return False
    try:
        while True:
            message = await receive()
            await request_queue.put(message)
            if message.get("type") == "http.disconnect":
                return handler_task.cancel("client_disconnect")
    except BaseException:
        # Stop the handler when the server receive channel fails.
        handler_task.cancel()
        raise


async def _rsgi_disconnect_watcher(
    protocol: HTTPProtocol,
    handler_task: asyncio.Task,
) -> bool:
    """
    Cancel the RSGI handler when the client disconnects.

    Parameters
    ----------
    protocol : ``granian.rsgi.HTTPProtocol``
        Protocol exposing the client-disconnect awaitable.
    handler_task : asyncio.Task
        Handler task associated with the connection.

    Returns
    -------
    bool
        Whether the disconnect requested handler cancellation.
    """
    if handler_task.done():
        return False
    try:
        await protocol.client_disconnect()
    except BaseException:
        # Stop the handler when the disconnect channel fails.
        handler_task.cancel()
        raise
    return handler_task.cancel("client_disconnect")


async def _await_http_tasks(
    handler_task: asyncio.Task,
    disconnect_task: asyncio.Task[bool],
    transport: str | None = None,
) -> Any:
    """
    Await an HTTP handler and clean up its disconnect monitor.

    Parameters
    ----------
    handler_task : asyncio.Task
        Task executing the kernel handler.
    disconnect_task : asyncio.Task[bool]
        Monitor indicating whether it requested disconnect cancellation.
    transport : str | None, optional
        Transport identifier included in failure-reporting metadata.

    Returns
    -------
    typing.Any
        Handler result, or ``None`` after disconnect-driven cancellation.

    Raises
    ------
    asyncio.CancelledError
        If the caller or handler is cancelled independently of a disconnect.
    Exception
        If the handler or disconnect monitor fails.
    """
    parent_task = asyncio.current_task()
    primary_error = None
    try:
        try:
            return await handler_task
        except Exception as error:
            primary_error = error
            await capture(
                error,
                flow="http",
                phase="execution",
                metadata={"transport": transport},
            )
            raise
    except asyncio.CancelledError:  # NOSONAR
        if parent_task.cancelling() or not disconnect_task.done():
            raise
        if not disconnect_task.result():
            raise
        return None
    finally:
        if not disconnect_task.done():
            disconnect_task.cancel()
        try:
            await disconnect_task
        except asyncio.CancelledError:
            # Preserve cancellation of the request during monitor cleanup.
            if parent_task.cancelling():
                raise
        except Exception as error:
            await capture(
                error,
                flow="http",
                phase="disconnect",
                metadata={"transport": transport},
            )
            if primary_error is None and not parent_task.cancelling():
                raise


async def _monitor_http_handler(
    loop: asyncio.AbstractEventLoop,
    handler_task: asyncio.Task,
    monitor: Coroutine,
    transport: str,
) -> Any:
    """
    Admit a disconnect monitor or roll back the already admitted handler.

    Parameters
    ----------
    loop : asyncio.AbstractEventLoop
        Loop owning both request tasks.
    handler_task : asyncio.Task
        Already admitted kernel handler.
    monitor : collections.abc.Coroutine
        Disconnect monitor awaiting admission.
    transport : str
        Transport identifier for cleanup diagnostics.

    Returns
    -------
    typing.Any
        Handler result after normal monitor admission.

    Raises
    ------
    BaseException
        Original admission or request failure after owned cleanup.
    """
    try:
        disconnect_task = loop.create_task(monitor)
    except BaseException:
        monitor.close()
        handler_task.cancel()
        outcomes = await complete_on_cancel(
            asyncio.gather(handler_task, return_exceptions=True),
        )
        for error in outcomes:
            if isinstance(error, Exception):
                await capture(
                    error,
                    flow="http",
                    phase="cleanup",
                    metadata={"transport": transport},
                )
        raise
    return await _await_http_tasks(handler_task, disconnect_task, transport)


def _retire_shared_runtime(
    runtime: FailureRuntime | None,
    owner: object | None,
) -> bool:
    """
    Retire a shared runtime owner under the caller's lifecycle lock.

    Parameters
    ----------
    runtime : orionis.failure.runtime.FailureRuntime or None
        Failure runtime to inspect, or ``None`` when reporting is unavailable.
    owner : object or None
        Ownership token to release, or ``None`` to leave ownership unchanged.

    Returns
    -------
    bool
        Whether shared resources must remain available to another owner.
    """
    if runtime is None or runtime.ownerCount <= 1:
        return False
    if owner is not None:
        runtime.deactivate(owner)
    return True


class Application(Container, IApplication):
    """
    Configure the container and serve requests within one worker event loop.

    Attributes
    ----------
    __start_at
        Store the application startup timestamp in nanoseconds.
    __basePath
        Validate and store the basePath as the application root.
    __is_compiled
        Flag to determine if working with previously compiled state.
    __compiled_state_store
        Cache driver for storing compiled configuration.
    __hook_events
        Lifecycle event callbacks for each runtime (HTTP/CLI/global). These are not
        cached and execute on each lifecycle event.
    __scheduler_resolved
        Initialize references to resolved service classes.
    __exception_handler_resolved
        Exception-handler instance cached after its first resolution.
    __booted
        Initialize application state flags.
    __configured
        Configured flag used by ``Application``.
    __runtime_config_initialized
        Runtime config initialized flag used by ``Application``.
    __is_production_cache
        Is production cache flag used by ``Application``.
    __is_debug_cache
        Is debug cache flag used by ``Application``.
    __maintenance_marker
        Store the shared maintenance marker and its last observed state.
    __maintenance_cache
        Most recently observed maintenance-mode state.
    __maintenance_lock
        Synchronization primitive controlling access to maintenance lock.
    __bootstrap
        Initialize configuration dictionaries.
    __runtime_config
        Mutable runtime view of the committed application configuration.
    __applied_timezone : str or None
        Most recent IANA timezone applied to the date facade and process.
    __http_disconnect_monitoring
        Http disconnect monitoring flag used by ``Application``.
    __kernel_http_lock
        Synchronization primitive controlling access to kernel http lock.
    __kernel_cli_lock
        Synchronization primitive controlling access to kernel cli lock.
    __cache_resolved_providers
        Initialize deferred providers cache.
    __pending_boot_providers
        Pending boot providers produced by ``deque``.
    __provider_boot_lock
        Synchronization primitive controlling access to provider boot lock.
    __providers_registry_initialized
        Initialize providers registry sentinel.
    __entry_point
        Store the file path where the application was started.
    _deferred_providers
        Initialize deferred providers storage for tracking.
    __compiled
        Compilation and configuration caching logic.
    __compiled_path
        Directory containing compiled application bootstrap metadata.
    __compiled_invalidation_paths_dirs
        Compiled invalidation paths dirs produced by ``set``.
    __compiled_invalidation_paths_files
        Compiled invalidation paths files produced by ``set``.
    _Application__initialized
        Mark the Application as initialized to enforce singleton behavior.

    Notes
    -----
    Concurrent tasks share kernel initialization and provider startup locks.
    Mutable application state is not synchronized across threads or event loops.
    Python and RSGI special methods retain their protocol-defined names.
    """

    # --- ASGI Application Handling ---

    async def __call__(
        self: Self,
        scope: dict,
        receive: Callable[[], Awaitable[dict[str, Any]]],
        send: Callable[[dict[str, Any]], Awaitable[None]],
    ) -> Any | None:
        """
        Route ASGI HTTP, WebSocket, and lifespan scopes to their handlers.

        Parameters
        ----------
        scope : dict
            Connection metadata, including the ASGI scope type.
        receive : collections.abc.Callable
            Asynchronous callable receiving connection messages.
        send : collections.abc.Callable
            Asynchronous callable sending connection messages.

        Returns
        -------
        typing.Any | None
            Handler result, or ``None`` for an unsupported scope type.
        """
        scope_type: str = scope["type"]

        # Route lifespan events to the dedicated handler
        if scope_type == "lifespan":
            return await self.__asgiLifespan(receive, send)

        # Route HTTP requests to the kernel handler.
        if scope_type in {"http", "websocket"}:
            with self._outbound_http_runtime.dispatch():
                return await self.__handleHttpAsgi(scope, receive, send)

        # Ignore unsupported scopes per ASGI specification
        return None

    async def __asgiLifespan(
        self: Self,
        receive: Callable[[], Awaitable[dict]],
        send: Callable[[dict], Awaitable[None]],
    ) -> None:
        """
        Receive ASGI lifespan messages until shutdown or disconnect.

        Parameters
        ----------
        receive : collections.abc.Callable
            Asynchronous callable receiving lifespan messages.
        send : collections.abc.Callable
            Asynchronous callable sending lifespan acknowledgements.

        Returns
        -------
        None
            Finish after shutdown, disconnect, or a reported lifecycle failure.
        """
        async with self._outbound_http_runtime.scope("http"):
            await self.__receiveLifespanEvents(receive, send)

    async def __receiveLifespanEvents(
        self: Self,
        receive: Callable[[], Awaitable[dict]],
        send: Callable[[dict], Awaitable[None]],
    ) -> None:
        """
        Process events while the worker owns its outbound HTTP pool.

        Parameters
        ----------
        receive : collections.abc.Callable
            Receive the next ASGI lifespan message.
        send : collections.abc.Callable
            Acknowledge the event after its lifecycle work has completed.

        Returns
        -------
        None
            Finish after shutdown, failure or disconnect.
        """
        started: bool = False

        try:
            while True:
                try:
                    message: dict = await receive()
                except Exception as error:
                    await capture(error, app=self, flow="lifecycle", phase="receive")
                    raise
                message_type: str | None = message.get("type")

                # Exit on client lifespan disconnect
                if message_type == "lifespan.disconnect":
                    return

                # Validate and convert message type to Lifespan enum
                try:
                    event: Lifespan = Lifespan(message_type)
                except ValueError:
                    continue

                if not await self.__handleLifespanEvent(event, send, started=started):
                    return
                started = True
        finally:
            if started:
                await self.__releaseInterruptedLifespan()

    async def __releaseInterruptedLifespan(self: Self) -> None:
        """
        Drain an HTTP owner interrupted before the shutdown event.

        Returns
        -------
        None
            Retire reporting and preserve an active protocol or cancellation error.
        """
        failure_runtime = self._failure_runtime
        if failure_runtime is None or not failure_runtime.hasOwner(_HTTP_FAILURE_OWNER):
            return
        primary = sys.exception()
        try:
            await complete_on_cancel(
                self.__closeRuntimeResources(
                    _HTTP_FAILURE_OWNER,
                    owner_task=asyncio.current_task(),
                ),
            )
        except Exception:
            if primary is None:
                raise
        finally:
            failure_runtime.deactivate(_HTTP_FAILURE_OWNER)

    async def __handleLifespanEvent(
        self: Self,
        event: Lifespan,
        send: Callable[[dict], Awaitable[None]],
        *,
        started: bool,
    ) -> bool:
        """
        Process one ASGI lifespan event and report its outcome.

        Parameters
        ----------
        event : orionis.foundation.enums.lifespan.Lifespan
            Startup or shutdown event to process.
        send : collections.abc.Callable
            Asynchronous callable sending the event acknowledgement.
        started : bool
            Whether an earlier startup event completed successfully.

        Returns
        -------
        bool
            ``True`` after successful startup; ``False`` after shutdown or failure.
        """
        with operation(self, flow="lifecycle", operation=event.value):
            try:
                if event is Lifespan.STARTUP and started:
                    await send({"type": "lifespan.startup.complete"})
                    return True
                await self.__runLifespanEvent(event, send)
                return event is Lifespan.STARTUP
            except Exception as error:
                await self._outbound_http_runtime.abortHttp()
                if not await self.__sendLifespanFailure(event, send, error):
                    raise
                return False
            finally:
                if event is Lifespan.SHUTDOWN and self._failure_runtime is not None:
                    self._failure_runtime.deactivate(_HTTP_FAILURE_OWNER)

    async def __runLifespanEvent(
        self: Self,
        event: Lifespan,
        send: Callable[[dict], Awaitable[None]],
    ) -> None:
        """
        Run lifespan callbacks and acknowledge successful completion.

        Activate HTTP failure reporting only after startup acknowledgement.

        Parameters
        ----------
        event : orionis.foundation.enums.lifespan.Lifespan
            Startup or shutdown event whose callbacks should run.
        send : collections.abc.Callable
            Asynchronous callable sending the completion message.

        Returns
        -------
        None
            Complete the event callbacks and send their acknowledgement.
        """
        if event is Lifespan.STARTUP:
            await self.__onStartup(runtime=Runtime.HTTP)
            failure_runtime = await prepare(self)
            if failure_runtime is not None:
                async with failure_runtime.lifecycle_lock:
                    await send({"type": "lifespan.startup.complete"})
                    failure_runtime.activate(_HTTP_FAILURE_OWNER)
                return
        else:
            # Retire the outbound pool before acknowledging a successful shutdown.
            async with self._outbound_http_runtime.ending("http"):
                await complete_on_cancel(
                    self.__onShutdown(
                        runtime=Runtime.HTTP,
                        owner_task=asyncio.current_task(),
                    ),
                )
        await send({"type": f"{event.value}.complete"})

    async def __sendLifespanFailure(
        self: Self,
        event: Lifespan,
        send: Callable[[dict], Awaitable[None]],
        error: Exception,
    ) -> bool:
        """
        Report a lifespan failure and send the ASGI failure response.

        Parameters
        ----------
        event : orionis.foundation.enums.lifespan.Lifespan
            Lifecycle event that failed.
        send : collections.abc.Callable
            Asynchronous callable sending the failure response.
        error : Exception
            Original lifecycle exception to report.

        Returns
        -------
        bool
            Whether the failure response was sent. A failed send is observed
            separately so the caller can propagate the original lifecycle error.
        """
        await capture(
            error,
            app=self,
            flow="lifecycle",
            phase="startup" if event is Lifespan.STARTUP else "shutdown",
        )
        try:
            await send({"type": f"{event.value}.failed", "message": str(error)})
        except Exception as send_error:
            await capture(send_error, app=self, flow="lifecycle", phase="send")
            return False
        return True

    async def __handleHttpAsgi(
        self: Self,
        scope: dict,
        receive: Callable[[], Awaitable[dict[str, Any]]],
        send: Callable[[dict[str, Any]], Awaitable[None]],
    ) -> Any | None:
        """
        Dispatch ASGI connections under the configured disconnect policy.

        Monitor HTTP disconnects when enabled globally or by an endpoint.
        Buffer at most nine body messages: eight queued and one pending.
        Pause receive calls while the queue is full. Dispatch WebSockets
        directly in the server task without a disconnect monitor.

        Parameters
        ----------
        scope : dict
            ASGI HTTP or WebSocket connection metadata.
        receive : collections.abc.Callable
            Asynchronous callable receiving connection messages.
        send : collections.abc.Callable
            Asynchronous callable transmitting response messages.

        Returns
        -------
        typing.Any | None
            Kernel result, or ``None`` after disconnect-driven cancellation.
        """
        handler = self.__kernel_http_asgi
        if handler is None:
            await self.__initializeHttpKernel("asgi", start_runtime=True)
            handler = self.__kernel_http_asgi

        with operation(self, runtime=self._failure_runtime, flow="http", isolated=True):
            try:
                monitoring = self.__http_disconnect_monitoring
                if not monitoring and self.__http_disconnect_paths:
                    monitoring = (
                        normalize_request_path(scope.get("path", ""))
                        in self.__http_disconnect_paths
                    )
                if not monitoring or scope.get("type") == "websocket":
                    return await handler(scope, receive, send)

                loop = asyncio.get_running_loop()
                request_queue: asyncio.Queue = asyncio.Queue(
                    maxsize=_ASGI_BODY_QUEUE_SIZE,
                )
                handler_task = _create_http_handler_task(
                    loop,
                    handler(scope, request_queue.get, send),
                )
                if handler_task.done():
                    return handler_task.result()
                return await _monitor_http_handler(
                    loop,
                    handler_task,
                    _asgi_receive_dispatcher(receive, request_queue, handler_task),
                    "asgi",
                )
            except Exception as error:
                await capture(
                    error,
                    app=self,
                    flow="http",
                    phase="dispatch",
                    metadata={"transport": "asgi"},
                )
                raise

    # --- RSGI Application Handling ---

    async def __rsgi__(
        self: Self,
        scope: Scope,
        protocol: HTTPProtocol | WebsocketProtocol | ProtocolError | ProtocolClosed,
    ) -> object:
        """
        Route RSGI HTTP and WebSocket connections to the HTTP kernel.

        Parameters
        ----------
        scope : ``granian.rsgi.Scope``
            Connection metadata, including the RSGI protocol type.
        protocol : object
            RSGI HTTP, WebSocket, error, or closed-connection protocol instance.

        Returns
        -------
        object
            Kernel result, or ``None`` for an unsupported protocol.
        """
        # Delegate to the appropriate kernel handler based on protocol type.
        if scope.proto in {"http", "ws"}:
            with self._outbound_http_runtime.dispatch():
                return await self.__handleHttpRsgi(scope, protocol)

        # Unsupported protocol; return None per RSGI specification.
        return None

    def __rsgi_init__(
        self: Self,
        loop: asyncio.AbstractEventLoop,
    ) -> None:
        """
        Run RSGI startup on the server's event loop.

        Parameters
        ----------
        loop : asyncio.AbstractEventLoop
            Server event loop used to complete startup synchronously.

        Returns
        -------
        None
            Complete provider, kernel, and startup-hook initialization.
        """
        # Trigger application startup lifecycle and run all startup callbacks.
        loop.run_until_complete(
            self.__startRsgi(),
        )

    async def __startRsgi(self: Self) -> None:
        """
        Complete RSGI startup before activating failure reporting.

        Returns
        -------
        None
            Acquire HTTP reporting ownership after successful initialization.
        """
        async with self._outbound_http_runtime.starting("http"):
            await self.__onStartup(runtime=Runtime.HTTP, http_interface="rsgi")
            failure_runtime = await prepare(self)
            if failure_runtime is not None:
                await failure_runtime.start(_HTTP_FAILURE_OWNER)

    def __rsgi_del__(
        self: Self,
        loop: asyncio.AbstractEventLoop,
    ) -> None:
        """
        Run RSGI shutdown on the server's event loop.

        Parameters
        ----------
        loop : asyncio.AbstractEventLoop
            Server event loop used to complete shutdown synchronously.

        Returns
        -------
        None
            Complete shutdown hooks and release HTTP reporting ownership.
        """
        # Trigger application shutdown lifecycle and run all shutdown callbacks.
        loop.run_until_complete(
            self.__stopRsgi(),
        )

    async def __stopRsgi(self: Self) -> None:
        """
        Run RSGI shutdown before releasing failure-reporting ownership.

        Returns
        -------
        None
            Release HTTP ownership even if shutdown raises an exception.
        """
        try:
            async with self._outbound_http_runtime.ending("http"):
                with operation(self, flow="lifecycle", operation="http.shutdown"):
                    await complete_on_cancel(
                        self.__onShutdown(
                            runtime=Runtime.HTTP,
                            owner_task=asyncio.current_task(),
                        ),
                    )
        finally:
            if self._failure_runtime is not None:
                self._failure_runtime.deactivate(_HTTP_FAILURE_OWNER)

    async def __handleHttpRsgi(
        self: Self,
        scope: Scope,
        protocol: HTTPProtocol,
    ) -> object:
        """
        Dispatch RSGI connections under the configured disconnect policy.

        Monitor HTTP disconnects when enabled globally or by an endpoint,
        and finish the watcher before returning. Dispatch WebSockets directly.

        Parameters
        ----------
        scope : ``granian.rsgi.Scope``
            RSGI connection metadata.
        protocol : ``granian.rsgi.HTTPProtocol``
            Connection protocol exposing a ``client_disconnect`` awaitable
            when HTTP disconnect monitoring is enabled.

        Returns
        -------
        object
            Kernel result, or ``None`` after disconnect-driven cancellation.

        Raises
        ------
        TypeError
            If the configured kernel does not implement the HTTP interface.
        """
        handler = self.__kernel_http_rsgi
        if handler is None:
            await self.__initializeHttpKernel("rsgi", start_runtime=True)
            handler = self.__kernel_http_rsgi

        with operation(self, runtime=self._failure_runtime, flow="http", isolated=True):
            try:
                monitoring = self.__http_disconnect_monitoring
                if not monitoring and self.__http_disconnect_paths:
                    monitoring = (
                        normalize_request_path(scope.path)
                        in self.__http_disconnect_paths
                    )
                if not monitoring or scope.proto == "ws":
                    return await handler(scope, protocol)

                loop = asyncio.get_running_loop()
                handler_task = _create_http_handler_task(loop, handler(scope, protocol))
                if handler_task.done():
                    return handler_task.result()
                return await _monitor_http_handler(
                    loop,
                    handler_task,
                    _rsgi_disconnect_watcher(protocol, handler_task),
                    "rsgi",
                )
            except Exception as error:
                await capture(
                    error,
                    app=self,
                    flow="http",
                    phase="dispatch",
                    metadata={"transport": "rsgi"},
                )
                raise

    # --- Kernel Handling Methods ---

    async def __initializeHttpKernel(
        self: Self,
        interface: str,
        *,
        start_runtime: bool = False,
    ) -> None:
        """
        Initialize both HTTP handlers under a shared startup lock.

        Parameters
        ----------
        interface : str
            Transport identifier recorded as ``app.interface``.
        start_runtime : bool, optional
            Start HTTP failure reporting for requests without lifespan startup.

        Returns
        -------
        None
            Publish handlers after kernel boot and failure-runtime preparation.
        """
        async with self.__kernel_http_lock:
            if self.__kernel_http_asgi is not None:
                return
            if start_runtime:
                # Lazy dispatch still needs the eager facade boots: Route registers
                # endpoints while the kernel loads route files, and those endpoints
                # can start with a fluent Http call.
                await self.__bootEagerProviders()
            self.config("app.interface", interface)
            kernel = await self.__loadHTTPKernel()
            disconnect_paths = kernel.disconnectPaths()
            asgi_handler = kernel.handleASGI
            rsgi_handler = kernel.handleRSGI
            # Prepare the shared handler before publishing either entry point.
            # Concurrent first requests must not bypass an unfinished prepare.
            failure_runtime = await prepare(self)
            if start_runtime and failure_runtime is not None:
                await failure_runtime.start(_HTTP_FAILURE_OWNER)
            self.__http_disconnect_paths = disconnect_paths
            """Http disconnect paths produced by ``kernel.disconnectPaths``."""
            self.__kernel_http_asgi = asgi_handler
            """Kernel http asgi supplied through ``asgi_handler``."""
            self.__kernel_http_rsgi = rsgi_handler
            """Kernel http rsgi supplied through ``rsgi_handler``."""

    async def __loadHTTPKernel(
        self: Self,
    ) -> IKernelHTTP:
        """
        Build and boot the configured HTTP kernel.

        Returns
        -------
        orionis.http.contracts.kernel.IKernelHTTP
            Validated kernel after its boot method completes.

        Raises
        ------
        TypeError
            If the configured kernel does not implement ``IKernelHTTP``.
        """
        # Retrieve HTTP kernel configuration from bootstrap
        kernel_metadata = self.__bootstrap["kernels"]["KernelHTTP"]

        # Load the configured HTTP kernel class.
        kernel_cls = ModuleInspector.loadClass(metadata=kernel_metadata)
        kernel_instance = await self.build(kernel_cls)

        # Validate that the loaded kernel implements the IKernelHTTP interface
        if not isinstance(kernel_instance, IKernelHTTP):
            error_msg = (
                f"Loaded HTTP kernel does not implement IKernelHTTP: {kernel_cls}"
            )
            raise TypeError(error_msg)

        # Boot the HTTP kernel before publishing its handlers.
        await kernel_instance.boot()

        # Return the loaded HTTP kernel instance
        return kernel_instance

    async def __loadCLIKernel(
        self: Self,
    ) -> IKernelCLI:
        """
        Build and validate the configured CLI kernel.

        Returns
        -------
        orionis.console.contracts.kernel.IKernelCLI
            Validated kernel awaiting command-handler initialization.

        Raises
        ------
        RuntimeError
            If no CLI kernel metadata is configured.
        TypeError
            If the configured kernel does not implement ``IKernelCLI``.
        """
        # Try to retrieve CLI kernel configuration from bootstrap
        try:
            kernel_metadata = self.__bootstrap["kernels"]["KernelCLI"]
        except KeyError:
            error_msg = "CLI Kernel is not configured in the application."
            raise RuntimeError(error_msg) from None

        # Load the configured CLI kernel class.
        kernel_cls = ModuleInspector.loadClass(metadata=kernel_metadata)
        kernel_instance = await self.build(kernel_cls)

        # Validate that the loaded kernel implements the IKernelCLI interface
        if not isinstance(kernel_instance, IKernelCLI):
            error_msg = f"Loaded CLI kernel does not implement IKernelCLI: {kernel_cls}"
            raise TypeError(error_msg)

        # Return the loaded CLI kernel instance
        return kernel_instance

    # --- CLI Application Handling ---

    async def handleCommand(
        self: Self,
        args: list[str] | None = None,
    ) -> int:
        """
        Run a CLI command within its startup and shutdown lifecycle.

        Parameters
        ----------
        args : list of str or None, optional
            Command arguments, or ``None`` to pass an empty argument list.

        Returns
        -------
        int
            Exit code returned by the CLI kernel.

        Raises
        ------
        RuntimeError
            If no CLI kernel is configured.
        TypeError
            If the configured kernel does not implement the CLI interface.
        """
        async with self._outbound_http_runtime.scope("cli"):
            return await self.__handleScopedCommand(args)

    async def __handleScopedCommand(self, args: list[str] | None) -> int:
        """
        Run a command and its hooks within its independent HTTP ownership.

        Parameters
        ----------
        args : list of str or None
            Command arguments passed to the CLI kernel.

        Returns
        -------
        int
            The kernel's exit code.
        """
        with protocol_stdio(args):
            # Reserve protocol output before providers or lifecycle hooks execute.
            if self.__kernel_cli is None:
                await self.__initializeCliKernel()

            await self.__onStartup(runtime=Runtime.CLI)
            failure_runtime = await prepare(self)
            failure_owner = object()
            if failure_runtime is not None:
                await failure_runtime.start(failure_owner)
            try:
                with operation(self, flow="cli", isolated=True):
                    primary_error = None
                    primary_receipt = None
                    try:
                        response = await self.__kernel_cli(args or [])
                    except BaseException as error:
                        primary_error = error
                        if isinstance(error, Exception):
                            primary_receipt = await capture(
                                error,
                                app=self,
                                flow="cli",
                                phase="execution",
                            )
                        raise
                    finally:
                        try:
                            shutdown = self.__onShutdown(
                                runtime=Runtime.CLI,
                                failure_owner=failure_owner,
                                owner_task=asyncio.current_task(),
                                parent_event_id=(
                                    primary_receipt.event_id
                                    if primary_receipt is not None
                                    else None
                                ),
                            )
                            await complete_on_cancel(shutdown)
                        except Exception as error:
                            await capture(
                                error,
                                app=self,
                                flow="lifecycle",
                                phase="shutdown",
                            )
                            if primary_error is None:
                                raise
            finally:
                if failure_runtime is not None:
                    failure_runtime.deactivate(failure_owner)
            return response

    async def __initializeCliKernel(self: Self) -> None:
        """
        Boot the CLI kernel and cache its handler under a shared lock.

        Returns
        -------
        None
            Publish the command handler only after kernel boot completes.
        """
        async with self.__kernel_cli_lock:
            if self.__kernel_cli is not None:
                return
            kernel = await self.__loadCLIKernel()
            boot_result = kernel.boot(self)
            if inspect.isawaitable(boot_result):
                await boot_result
            self.__kernel_cli = kernel.handle
            """Kernel cli obtained from ``kernel.handle``."""

    # --- Application Properties ---

    @classmethod
    def current(cls: type[Self]) -> Self | None:
        """
        Return this class's existing singleton without initializing it.

        Returns
        -------
        typing.Self or None
            Existing instance, or ``None`` before construction. Configuration
            may remain uninitialized until ``create()`` completes.
        """
        return cls._instances.get(cls)

    @property
    def isBooted(self: Self) -> bool:
        """
        Report whether configuration and eager registration are complete.

        Returns
        -------
        bool
            ``True`` after ``create()`` completes, independently of asynchronous
            provider startup and HTTP kernel readiness.
        """
        return self.__booted

    @property
    def isCreated(self: Self) -> bool:
        """
        Report the configuration-stage state exposed by ``isBooted``.

        Returns
        -------
        bool
            Legacy creation flag, identical to ``isBooted``.
        """
        return self.__booted

    @property
    def areProvidersBooted(self: Self) -> bool:
        """
        Check whether all eager providers have finished booting.

        Returns
        -------
        bool
            ``True`` after creation and eager startup. Deferred providers
            still boot on first resolution.
        """
        return self.__booted and not self.__pending_boot_providers

    @property
    def isHttpReady(self: Self) -> bool:
        """
        Check whether eager providers and both HTTP handlers are ready.

        Returns
        -------
        bool
            ``True`` after eager startup and handler publication; this does not
            indicate listening sockets or deployment health.
        """
        return (
            self.areProvidersBooted
            and self.__kernel_http_asgi is not None
            and self.__kernel_http_rsgi is not None
        )

    @property
    def startAt(self: Self) -> int:
        """
        Return the instance initialization timestamp in Unix nanoseconds.

        Returns
        -------
        int
            Time recorded when this singleton was first initialized.
        """
        return self.__start_at

    @property
    def routeHealthCheck(self: Self) -> str:
        """
        Return the configured health-check URL path.

        Returns
        -------
        str
            Health-check path, or ``"/up"`` when no nonempty path is configured.
        """
        # Get health check route from routing config, default to "/up"
        routing_config: dict = self.__bootstrap.get("routing", {})
        return routing_config.get("health") or "/up"

    @property
    def routePages(self: Self) -> tuple[Path, ...]:
        """Return the page declarations used for HTTP route cache selection.

        Returns
        -------
        tuple
            Resolved page paths in registration order or an empty tuple.
        """
        return tuple(self.__bootstrap.get("routing", {}).get("inertia", ()))

    @property
    def routeDocs(self: Self) -> str | None:
        """
        Return the configured public API documentation path.

        Returns
        -------
        str | None
            The explicitly configured path or ``None`` when disabled.
        """
        return self.__bootstrap.get("routing", {}).get("docs")

    @property
    def entryPoint(self: Self) -> str | None:
        """
        Return the creation entry point as a module path with an app suffix.

        Returns
        -------
        str | None
            Inferred ``module:app`` path, or ``None`` before creation records
            the caller's filename.
        """
        # Return None if the creation stack is not set
        if not self.__entry_point:
            return None

        # Get absolute path to the entry point file
        abs_path = Path(self.__entry_point).resolve()

        # Compute the relative path from the root to the entry point
        try:
            rel_path = abs_path.relative_to(self.basePath)
        except ValueError:
            rel_path = abs_path.name

        # Remove file extension and convert to module path notation
        if isinstance(rel_path, Path) and rel_path.suffix:
            rel_path = rel_path.with_suffix("")

        # Convert the relative path to module notation (dot-separated)
        module_path: str = (
            ".".join(rel_path.parts)
            if isinstance(rel_path, Path)
            else ".".join(Path(rel_path).parts)
        )

        # Return the module path in dot notation, or None if not available
        return f"{module_path}:app"

    @property
    def basePath(self: Self) -> Path:
        """
        Return the resolved application root directory.

        Returns
        -------
        pathlib.Path
            Absolute root selected when this singleton was first initialized.
        """
        return self.__basePath

    @property
    def compiled(self: Self) -> bool:
        """
        Check whether compiled bootstrap caching is enabled.

        Returns
        -------
        bool
            ``True`` when compiled caching is enabled, even before a cache hit.
        """
        return self.__compiled

    @property
    def compiledPath(self: Self) -> Path | None:
        """
        Return the configured bootstrap cache directory.

        Returns
        -------
        pathlib.Path or None
            Resolved cache directory, or ``None`` before caching is configured.
        """
        return self.__compiled_path

    @property
    def compiledInvalidationPathsDirs(self: Self) -> list[Path]:
        """
        Return configured directories used for bootstrap cache invalidation.

        Returns
        -------
        list of pathlib.Path
            Configured directory invalidation paths as a new list.
        """
        return list(self.__compiled_invalidation_paths_dirs)

    @property
    def compiledInvalidationPathsFiles(self: Self) -> list[Path]:
        """
        Return configured files used for bootstrap cache invalidation.

        Returns
        -------
        list of pathlib.Path
            Configured file invalidation paths as a new list.
        """
        return list(self.__compiled_invalidation_paths_files)

    # --- Application Initialization ---

    __page_routes: dict | None = None
    """Explicit page registration used to validate a cached bootstrap."""
    __page_options: dict | None = None
    """Page settings supplied by the current bootstrap, before cache restoration."""

    def __init__(
        self: Self,
        base_path: Path = _CWD,
    ) -> None:
        """
        Initialize the application singleton and its lifecycle state once.

        Parameters
        ----------
        base_path : pathlib.Path, optional
            Application root, defaulting to the working directory at import time.

        Returns
        -------
        None
            Initialize container, configuration, and lifecycle state in place.

        Raises
        ------
        RuntimeError
            If the Python runtime is below the framework's minimum version.
        TypeError
            If the root is neither a path object nor a string.
        """
        # Ensure the application is initialized only once (singleton pattern).
        if not hasattr(self, "_Application__initialized"):
            # Call the base Container constructor to initialize dependency injection.
            super().__init__()

            # Store the application startup timestamp in nanoseconds.
            self.__start_at = time.time_ns()

            # Ensure the minimum required Python version.
            self.__assertPythonVersion()

            # Validate and store the basePath as the application root.
            self.__basePath = self.__validateAndReturnPath(base_path)

            # Flag to determine if working with previously compiled state.
            self.__is_compiled: bool = False

            # Cache driver for storing compiled configuration.
            self.__compiled_state_store: IFileBasedCache | None = None

            # Lifecycle event callbacks for each runtime (HTTP/CLI/global).
            # These are not cached and execute on each lifecycle event.
            self.__hook_events: dict = {
                Runtime.HTTP: {Lifespan.STARTUP: set(), Lifespan.SHUTDOWN: set()},
                Runtime.CLI: {Lifespan.STARTUP: set(), Lifespan.SHUTDOWN: set()},
                None: {Lifespan.STARTUP: set(), Lifespan.SHUTDOWN: set()},
            }

            # Initialize references to resolved service classes.
            self.__scheduler_resolved: type[IBaseScheduler] | None = None
            self.__exception_handler_resolved: type[IBaseExceptionHandler] | None = None
            self.__exception_handler_instance: IBaseExceptionHandler | None = None
            """Shared handler constructed outside request and operation scopes."""
            self.__exception_handler_lock = asyncio.Lock()
            """Serialize construction of the application exception handler."""
            self.__headless_close_lock = asyncio.Lock()
            """Coordinate explicit headless startup and final resource closure."""
            self._outbound_http_runtime = HttpRuntime()
            """
            Coordinate outbound HTTP ownership without creating a transport.
            """
            self._failure_runtime = None
            """Prepared coordinator activated by successful runtime owners."""

            # Initialize application state flags.
            self.__booted: bool = False
            self.__configured: bool = False
            self.__runtime_config_initialized: bool = False
            self.__is_production_cache: bool = False
            self.__is_debug_cache: bool = False

            # Store the shared maintenance marker and its last observed state.
            self.__maintenance_marker: Path | None = None
            self.__maintenance_cache: tuple[int, bool] = (0, False)
            self.__maintenance_lock = Lock()

            # Initialize configuration dictionaries.
            self.__bootstrap: dict[str, Any] = {}
            self.__runtime_config: dict[str, Any] = {}
            self.__applied_timezone: str | None = None

            # Initialize kernel caches.
            self.__kernel_cli: Callable | None = None
            self.__kernel_http_rsgi: Callable | None = None
            self.__kernel_http_asgi: Callable | None = None
            self.__http_disconnect_monitoring: bool = False
            self.__http_disconnect_paths: frozenset[str] = frozenset()
            self.__kernel_http_lock = asyncio.Lock()
            self.__kernel_cli_lock = asyncio.Lock()

            # Initialize deferred providers cache.
            self.__cache_resolved_providers: set[str] = set()
            self.__pending_boot_providers: deque[IServiceProvider] = deque()
            self.__provider_boot_lock = asyncio.Lock()

            # Initialize providers registry sentinel.
            self.__providers_registry_initialized: bool = False

            # Store the file path where the application was started.
            self.__entry_point: str | None = None

            # Initialize deferred providers storage for tracking.
            self._deferred_providers: dict = {}

            # Compilation and configuration caching logic.
            self.__compiled: bool = False
            self.__compiled_path: Path | None = None
            self.__compiled_invalidation_paths_dirs: set[Path] = set()
            self.__compiled_invalidation_paths_files: set[Path] = set()

            # Mark the Application as initialized to enforce singleton behavior.
            self._Application__initialized = True

    def compile(
        self: Self,
        path: str | None = None,
        invalidation_paths: list[str] | None = None,
    ) -> None:
        """
        Configure bootstrap caching and restore any valid compiled state.

        Parameters
        ----------
        path : str | None, optional
            Cache directory, defaulting to the application's framework cache path.
        invalidation_paths : list[str] | None, optional
            Existing files or directories monitored relative to the application
            root, or ``None`` for no additional invalidation paths.

        Returns
        -------
        None
            Configure the cache and commit a valid restored snapshot, if present.

        Notes
        -----
        Core application path definitions are always monitored so framework
        updates invalidate outdated snapshots. Configuration setters leave
        restored snapshots unchanged.
        """
        self.__bootCompiledState(
            compiled_path=path,
            compiled_invalidation_paths=invalidation_paths,
        )

    def __assertPythonVersion(self: Self) -> None:
        """
        Reject Python runtimes below the framework's minimum version.

        Returns
        -------
        None
            Leave application state unchanged when the runtime is supported.

        Raises
        ------
        RuntimeError
            If the interpreter version is below ``PYTHON_REQUIRES``.
        """
        # Compare current Python version with the required minimum version.
        if sys.version_info < PYTHON_REQUIRES:
            error_msg = (
                f"Python {PYTHON_REQUIRES[0]}.{PYTHON_REQUIRES[1]} or higher is "
                f"required to run this application. Current version: "
                f"{sys.version_info.major}.{sys.version_info.minor}"
            )
            raise RuntimeError(error_msg)

    def __validateAndReturnPath(
        self: Self,
        path: Path | str,
    ) -> Path:
        """
        Resolve a supported path to an absolute filesystem path.

        Parameters
        ----------
        path : pathlib.Path or str
            Path to resolve. Relative strings use the application root, or the
            import-time working directory before the root is initialized.
            Relative path objects use the current working directory.

        Returns
        -------
        pathlib.Path
            Resolved absolute path.

        Raises
        ------
        TypeError
            If ``path`` is neither a path object nor a string.
        """
        # Convert string to Path. basePath may not be set yet (e.g. during __init__),
        # so fall back to the process working directory for relative strings.
        if isinstance(path, str):
            base = getattr(self, "_Application__basePath", _CWD)
            path = (base / path).resolve()
        elif isinstance(path, Path):
            path = path.resolve()
        else:
            error_msg = "Path must be a Path or str."
            raise TypeError(error_msg)

        # Return the path
        return path

    # --- Lifecycle Callbacks Registration Methods ---

    def on(
        self: Self,
        lifespan: Lifespan,
        *callbacks: Callable[..., Any] | Callable[..., Awaitable[Any]],
        runtime: Runtime | None = None,
    ) -> Self:
        """
        Register unique callbacks for a runtime's startup or shutdown event.

        Parameters
        ----------
        lifespan : orionis.foundation.enums.lifespan.Lifespan
            Lifecycle event that triggers the callbacks.
        *callbacks : collections.abc.Callable
            Synchronous or asynchronous callbacks invoked through the container.
        runtime : orionis.foundation.enums.runtimes.Runtime or None, optional
            Target runtime, or ``None`` for callbacks shared by HTTP and CLI.

        Returns
        -------
        typing.Self
            This application for method chaining.

        Raises
        ------
        TypeError
            If the event/runtime type is invalid or a callback is not callable.
        ValueError
            If no callbacks are provided or the runtime selector is unknown.

        Notes
        -----
        Callbacks are deduplicated in sets; execution order is unspecified.
        """
        # Validate that lifespan is a Lifespan enum instance
        if not isinstance(lifespan, Lifespan):
            error_msg = (
                f"Expected lifespan to be an instance of Lifespan enum, got "
                f"{type(lifespan).__name__}"
            )
            raise TypeError(error_msg)

        # Ensure at least one callback is provided
        if not callbacks:
            error_msg = "At least one callback must be provided."
            raise ValueError(error_msg)

        # Validate that all callbacks are callable
        for cb in callbacks:
            if not callable(cb):
                error_msg = f"{cb!r} is not callable."
                raise TypeError(error_msg)

        if runtime is not None and not isinstance(runtime, str):
            error_msg = "Runtime must be a Runtime value or None."
            raise TypeError(error_msg)
        if runtime not in self.__hook_events:
            error_msg = f"Unknown runtime: {runtime!r}."
            raise ValueError(error_msg)

        # Register callbacks in the appropriate set for the event and runtime
        self.__hook_events[runtime][lifespan].update(callbacks)

        # Return self to allow method chaining
        return self

    async def __onStartup(
        self: Self,
        runtime: Runtime,
        http_interface: str = "asgi",
    ) -> None:
        """
        Boot eager providers and run runtime-specific startup hooks.

        Parameters
        ----------
        runtime : orionis.foundation.enums.runtimes.Runtime
            HTTP or CLI runtime whose startup hooks should run.
        http_interface : str, optional
            Transport recorded when HTTP startup initializes the kernel.

        Returns
        -------
        None
            Complete hooks and, for HTTP, publish both kernel handlers.
        """
        # Ensure all pending eager providers are booted before startup hooks
        await self.__bootEagerProviders()

        # Collect startup callbacks for the given runtime and global scope
        callbacks = (
            self.__hook_events[None][Lifespan.STARTUP]
            | self.__hook_events[runtime][Lifespan.STARTUP]
        )

        # Trigger startup lifecycle events and execute registered startup callbacks
        if runtime == Runtime.HTTP:
            # Start the Orionis startup generator.
            startup_gen = import_module(
                "orionis.foundation.lifespan.startup",
            ).startup_orionis_generator(self)
            next(startup_gen)

            # Execute all registered startup callbacks (sync or async).
            for func in callbacks:
                await self.invoke(func)

            # Publish both HTTP handlers before the server acknowledges readiness.
            await self.__initializeHttpKernel(http_interface)

            # Finalize the startup generator.
            with suppress(StopIteration):
                next(startup_gen)

        elif runtime == Runtime.CLI:
            # Execute all registered startup callbacks (sync or async).
            for func in callbacks:
                await self.invoke(func)

    async def __onShutdown(
        self: Self,
        runtime: Runtime,
        *,
        failure_owner: object | None = None,
        owner_task: asyncio.Task | None = None,
        parent_event_id: str | None = None,
    ) -> None:
        """
        Run shutdown hooks before draining runtime resources.

        Parameters
        ----------
        runtime : orionis.foundation.enums.runtimes.Runtime
            HTTP or CLI runtime whose shutdown hooks should run.
        failure_owner : object | None, optional
            Reporting ownership token; HTTP uses its shared owner when omitted.
        owner_task : asyncio.Task or None, optional
            Lifecycle owner awaiting protected cleanup from another task.
        parent_event_id : str or None, optional
            Primary incident from the lifecycle owner before cleanup started.

        Returns
        -------
        None
            Finish resource cleanup even when a shutdown hook fails.
        """
        # Collect shutdown callbacks for the given runtime and global scope
        callbacks = (
            self.__hook_events[None][Lifespan.SHUTDOWN]
            | self.__hook_events[runtime][Lifespan.SHUTDOWN]
        )

        with operation(self, flow="lifecycle"):
            primary_error = None
            try:
                # Run application hooks before draining queued logging sinks.
                if runtime == Runtime.HTTP:
                    shutdown_gen = import_module(
                        "orionis.foundation.lifespan.shutdown",
                    ).shutdown_orionis_generator(self)
                    next(shutdown_gen)
                    await Application.__runShutdownCallbacks(
                        self,
                        callbacks,
                        parent_event_id,
                    )
                    with suppress(StopIteration):
                        next(shutdown_gen)
                elif runtime == Runtime.CLI:
                    await Application.__runShutdownCallbacks(
                        self,
                        callbacks,
                        parent_event_id,
                    )
            except BaseException as error:
                primary_error = error
                if isinstance(error, Exception):
                    await capture(
                        error,
                        app=self,
                        flow="lifecycle",
                        phase="shutdown",
                        parent_event_id=parent_event_id,
                    )
                raise
            finally:
                if failure_owner is None and runtime is Runtime.HTTP:
                    failure_owner = _HTTP_FAILURE_OWNER
                try:
                    await Application.__closeRuntimeResources(
                        self,
                        failure_owner,
                        owner_task=owner_task,
                        parent_event_id=parent_event_id,
                    )
                except Exception:
                    if primary_error is None:
                        raise

    async def __runShutdownCallbacks(
        self: Self,
        callbacks: set[Callable],
        parent_event_id: str | None,
    ) -> None:
        """
        Attempt every shutdown callback and propagate its first failure.

        Parameters
        ----------
        callbacks : set of collections.abc.Callable
            Independent resource cleanup hooks in unspecified execution order.
        parent_event_id : str or None
            Primary execution incident linked to subsequent cleanup failures.

        Returns
        -------
        None
            Complete every callback, observing each operational failure once.

        Raises
        ------
        Exception
            The first callback failure, after attempting the remaining hooks.
        """
        primary_error = None
        for callback in callbacks:
            try:
                await self.invoke(callback)
            except Exception as error:
                await capture(
                    error,
                    app=self,
                    flow="lifecycle",
                    phase="shutdown",
                    parent_event_id=parent_event_id,
                )
                if primary_error is None:
                    primary_error = error
        if primary_error is not None:
            raise primary_error

    async def __closeRuntimeResources(
        self: Self,
        owner: object | None = None,
        *,
        owner_task: asyncio.Task | None = None,
        parent_event_id: str | None = None,
    ) -> None:
        """
        Drain runtime tasks and close the logging sink for its final owner.

        Parameters
        ----------
        owner : object | None, optional
            Ownership token to retire, or ``None`` to check shared ownership
            without releasing a token.
        owner_task : asyncio.Task or None, optional
            Lifecycle task to exclude from the shutdown it is awaiting.
        parent_event_id : str or None, optional
            Primary execution incident linked to resource cleanup failures.

        Returns
        -------
        None
            Finish shared work and retain the sink while another owner needs it.
        """
        failure_runtime = getattr(self, "_failure_runtime", None)
        if failure_runtime is not None:
            try:
                await failure_runtime.drain()
                async with failure_runtime.lifecycle_lock:
                    if _retire_shared_runtime(failure_runtime, owner):
                        return
                await failure_runtime.shutdown(exclude=owner_task)
            except Exception as error:
                await capture(
                    error,
                    app=self,
                    flow="lifecycle",
                    phase="cleanup",
                    parent_event_id=parent_event_id,
                )
                raise
        lifecycle_lock = (
            failure_runtime.lifecycle_lock
            if failure_runtime is not None
            else nullcontext()
        )
        try:
            async with lifecycle_lock:
                if _retire_shared_runtime(failure_runtime, owner):
                    return
                if failure_runtime is not None and owner is not None:
                    failure_runtime.beginClosing(owner)
                await Application.__closeRuntimeLogger(self, failure_runtime)
        except Exception as error:
            await capture(
                error,
                app=self,
                flow="logging",
                phase="shutdown",
                parent_event_id=parent_event_id,
            )
            raise
        finally:
            if failure_runtime is not None:
                await failure_runtime.drain()

    async def __closeRuntimeLogger(
        self: Self,
        failure_runtime: FailureRuntime | None,
    ) -> None:
        """
        Close the bound logger under the final owner's lifecycle lock.

        Parameters
        ----------
        failure_runtime : orionis.failure.runtime.FailureRuntime or None
            Runtime whose automatic reporting must stop before logger cleanup.

        Returns
        -------
        None
            Disable failure reporting and close the logger when configured.
        """
        if not self.__configured:
            return
        from orionis.logging.contracts.logger import ILogger

        bound = getattr(self, "bound", None)
        if bound is not None and not bound(ILogger):
            return
        if failure_runtime is not None:
            failure_runtime.stopReporting()
        logger = await self.make(ILogger)
        await logger.aclose()

    # --- Default Configuration Setup Methods ---

    def __defaultBootstrap(
        self: Self,
    ) -> dict[str, Any]:
        """
        Build a fresh bootstrap mapping from core framework metadata.

        Returns
        -------
        dict[str, typing.Any]
            Mutable configuration, path, provider, routing, and kernel sections.
        """
        # Build and return the default bootstrap dictionary
        return {
            "config": {},
            "exception_handler": dict(CORE_EXCEPTION_HANDLER),
            "kernels": {
                name: dict(metadata) for name, metadata in CORE_KERNELS.items()
            },
            "paths": {},
            "providers": {},
            "routing": {},
            "scheduler": dict(CORE_SCHEDULER),
            "middleware": [],
        }

    def __ensureDefaultBootstrap(
        self: Self,
    ) -> None:
        """
        Populate an empty bootstrap mapping with core defaults.

        Returns
        -------
        None
            Initialize defaults only when the bootstrap mapping is empty.
        """
        # If bootstrap is not empty, return immediately
        if self.__bootstrap:
            return

        # Initialize bootstrap configuration if not already set
        self.__bootstrap = self.__defaultBootstrap()

    def __ensureDefaultPaths(
        self: Self,
    ) -> None:
        """
        Populate missing bootstrap paths from the application defaults.

        Returns
        -------
        None
            Resolve default paths only when no path mapping is configured.
        """
        # If paths exist and are not empty, return immediately
        if self.__bootstrap.get("paths"):
            return

        # Set default paths if not already present in bootstrap configuration
        self.withConfigPaths()

    # --- Utility Functions for Application Loading ---

    def __assertConfigMutable(
        self: Self,
    ) -> None:
        """
        Reject locked bootstrap changes and initialize mutable defaults.

        Returns
        -------
        None
            Prepare a mutable bootstrap mapping for configuration updates.

        Raises
        ------
        RuntimeError
            If creation has already locked the bootstrap configuration.
        """
        # Prevent configuration changes after boot
        if self.__booted:
            error_msg = "Cannot modify configuration after application has been booted."
            raise RuntimeError(error_msg)

        # Initialize bootstrap configuration if not already set
        self.__ensureDefaultBootstrap()

    def __lockConfig(
        self: Self,
    ) -> None:
        """
        Recursively freeze the bootstrap configuration.

        Returns
        -------
        None
            Replace mutable containers without changing the creation flag.
        """
        # Deep freeze the bootstrap configuration to make it immutable
        self.__bootstrap = FreezeThaw.freeze(self.__bootstrap)

    # --- Application Compilation Methods ---

    def __bootCompiledState(
        self: Self,
        compiled_path: str | None = None,
        compiled_invalidation_paths: list[str] | None = None,
    ) -> None:
        """
        Configure bootstrap caching and restore a valid cached snapshot.

        Parameters
        ----------
        compiled_path : str | None, optional
            Cache directory, or ``None`` to use the framework cache path.
        compiled_invalidation_paths : list[str] | None, optional
            Existing files and directories whose changes invalidate the snapshot.

        Returns
        -------
        None
            Initialize cache metadata and commit any valid restored configuration.

        Notes
        -----
        Always monitor core path definitions. Skip snapshot loading during
        Reactor bootstrap recovery.
        """
        # Load lightweight recovery state without expanding cold import paths.
        from orionis.console.bootstrap import bootstrap_recovery_active

        # Mark the application as compiled to activate caching logic.
        self.__compiled = True

        # Resolve and set the cache directory path if provided.
        if compiled_path is not None:
            self.__compiled_path = self.__validateAndReturnPath(compiled_path)

        # Monitor specified paths for cache invalidation.
        if compiled_invalidation_paths:
            for path_str in compiled_invalidation_paths:
                abs_path = (self.__basePath / path_str).resolve()
                if abs_path.is_dir():
                    self.__compiled_invalidation_paths_dirs.add(abs_path)
                elif abs_path.is_file():
                    self.__compiled_invalidation_paths_files.add(abs_path)

        # Fall back to a default cache path when none was provided.
        if self.__compiled_path is None:
            self.__compiled_path = (
                self.__basePath / "storage" / "framework" / "cache"
            ).resolve()

        # Initialize the cache driver for configuration caching.
        self.__compiled_state_store = FileBasedCache(
            path=self.__compiled_path,
            filename="config",
            monitored_dirs=self.compiledInvalidationPathsDirs,
            monitored_files=[
                *self.compiledInvalidationPathsFiles,
                _CORE_PATHS_PATH,
                *_CORE_REGISTRY_PATHS,
            ],
        )

        # Keep the effective cache path so successful bootstrap commands can
        # invalidate it, without loading or storing transient recovery state.
        if bootstrap_recovery_active():
            return

        # Retrieve the current cache if available.
        snapshot = self.__compiled_state_store.get()
        if snapshot is not None and _has_core_bootstrap(snapshot):
            self.__bootstrap = snapshot
            self.__is_compiled = True
            self.__commitConfig()

    def __persistCompiledState(self: Self) -> None:
        """
        Save bootstrap metadata when compiled caching is active.

        Skip writes during Reactor bootstrap recovery.

        Returns
        -------
        None
            Persist state only when a cache driver is available.
        """
        # Inspect scoped recovery state before persisting compiled configuration.
        from orionis.console.bootstrap import bootstrap_recovery_active

        # Skip transient recovery state as well as uncompiled applications.
        if not self.__compiled or bootstrap_recovery_active():
            return

        # Save the current bootstrap configuration to cache if cache driver exists
        if self.__compiled_state_store is not None:
            self.__compiled_state_store.save(self.__bootstrap)

    # --- Service Provider Bootstrapping Logic ---

    def withMiddleware(
        self: Self,
        *middleware: type[IBaseMiddleware],
    ) -> Self:
        """
        Register unique middleware classes in application execution order.

        Parameters
        ----------
        *middleware : type[IBaseMiddleware]
            Middleware classes implementing ``IBaseMiddleware``.

        Returns
        -------
        typing.Self
            This application for method chaining.

        Raises
        ------
        TypeError
            If an argument is not a middleware class.
        RuntimeError
            If bootstrap configuration is locked.
        """
        # Return early if configuration is already cached: middleware is
        # stored inside __bootstrap["middleware"], which is serialised to
        # the compiled cache, so it is already present on cache hit.
        if self.__is_compiled:
            return self

        # Ensure configuration is not locked before modification
        self.__assertConfigMutable()

        # Store unique middleware metadata in registration order.
        mw_list: list = self.__bootstrap["middleware"]
        for mw in middleware:
            if not isinstance(mw, type) or not issubclass(mw, IBaseMiddleware):
                error_msg = (
                    f"Expected middleware to be a class inheriting from "
                    f"IBaseMiddleware, got {type(mw).__name__}"
                )
                raise TypeError(error_msg)
            mw_entry = {"module": mw.__module__, "class": mw.__name__}
            if mw_entry not in mw_list:
                mw_list.append(mw_entry)

        # Return self instance for method chaining
        return self

    def getMiddleware(self: Self) -> list[type[IBaseMiddleware]]:
        """
        Resolve registered middleware classes in application execution order.

        Returns
        -------
        list[type[orionis.http.layer.contracts.middleware.IBaseMiddleware]]
            Registered classes in order, or an empty list when none are stored.
        """
        # Resolve and return middleware classes from bootstrap metadata.
        # Falls back to an empty list if the key is missing (e.g. old cache).
        middleware_classes = []
        for mw_metadata in self.__bootstrap.get("middleware", []):
            mw_cls = ModuleInspector.loadClass(metadata=mw_metadata)
            middleware_classes.append(mw_cls)
        return middleware_classes

    def withProviders(
        self: Self,
        *providers: type[IServiceProvider],
    ) -> Self:
        """
        Register eager or deferred service provider classes for bootstrap.

        Parameters
        ----------
        *providers : type[IServiceProvider]
            Provider classes implementing ``IServiceProvider``.

        Returns
        -------
        typing.Self
            This application for method chaining.

        Raises
        ------
        TypeError
            If a provider class or deferred service identifier is invalid.
        RuntimeError
            If bootstrap configuration is locked.
        """
        # Return early if configuration is already cached
        if self.__is_compiled:
            return self

        # Ensure configuration is not locked before modification
        self.__assertConfigMutable()

        # Register each provider using the internal storage method
        for provider in providers:
            self.__storeProviderClass(provider)

        # Return self instance for method chaining
        return self

    def __loadCoreProviders(self: Self) -> None:
        """
        Register the framework's core service provider classes.

        Returns
        -------
        None
            Add core provider metadata to the bootstrap registries.
        """
        # Register each core provider in the providers registry
        for provider in get_core_providers_mapping():
            self.__storeProviderClass(provider)

    def __ensureProvidersRegistryStructure(self: Self) -> None:
        """
        Initialize eager and deferred provider registries once.

        Returns
        -------
        None
            Create missing registry mappings and mark their structure initialized.
        """
        # Ensure eager and deferred provider registries exist
        if not self.__providers_registry_initialized:
            if "eager" not in self.__bootstrap["providers"]:
                self.__bootstrap["providers"]["eager"] = OrderedDict()
            if "deferred" not in self.__bootstrap["providers"]:
                self.__bootstrap["providers"]["deferred"] = {}
            self.__providers_registry_initialized = True

    def __validateProviderClass(
        self: Self,
        provider_class: type[IServiceProvider],
    ) -> None:
        """
        Require a service provider class implementing ``IServiceProvider``.

        Parameters
        ----------
        provider_class : type[IServiceProvider]
            Provider class to validate before storing its metadata.

        Returns
        -------
        None
            Accept a class that satisfies the provider contract.

        Raises
        ------
        TypeError
            If the value is not a class implementing ``IServiceProvider``.
        """
        # Validate that the provider is a class
        if not isinstance(provider_class, type):
            error_msg = (
                f"Expected IServiceProvider class, got {type(provider_class).__name__}"
            )
            raise TypeError(error_msg)

        # Validate that the provider is a subclass of IServiceProvider
        if not issubclass(provider_class, IServiceProvider):
            error_msg = (
                f"Expected IServiceProvider subclass, got "
                f"{type(provider_class).__name__}"
            )
            raise TypeError(error_msg)

    def __storeEagerProviderClass(
        self: Self,
        provider: type[IServiceProvider],
    ) -> None:
        """
        Prepend validated provider metadata to the eager registry.

        Parameters
        ----------
        provider : type[IServiceProvider]
            Validated eager provider class.

        Returns
        -------
        None
            Store module and class names with highest registration priority.
        """
        # Direct reference to the registry for in-place mutation
        eager: OrderedDict = self.__bootstrap["providers"]["eager"]

        # Extract module and class name for storage
        module: str = provider.__module__
        class_name: str = provider.__name__
        provider_full_path: str = f"{module}.{class_name}"

        # Insert metadata and move to front to maintain priority ordering
        eager[provider_full_path] = {"module": module, "class": class_name}
        eager.move_to_end(provider_full_path, last=False)

    def __storeDeferredProviderClass(
        self: Self,
        provider: type[IDeferrableProvider],
    ) -> None:
        """
        Map each deferred service identifier to its provider metadata.

        Parameters
        ----------
        provider : type[IDeferrableProvider]
            Validated deferred provider class declaring its provided services.

        Returns
        -------
        None
            Replace deferred bindings for the provider's declared services.

        Raises
        ------
        TypeError
            If a provided service is neither a string identifier nor a class.
        """
        # Prepare deferred provider registry
        deferred: dict = self.__bootstrap["providers"]["deferred"]

        # Extract module and class name for storage
        module = provider.__module__
        class_name = provider.__name__

        # Register each service provided by the deferred provider
        provided_services = provider.provides()
        for service in provided_services:
            if isinstance(service, str):
                service_full_path = service
            elif isinstance(service, type):
                service_full_path = f"{service.__module__}.{service.__name__}"
            else:
                error_msg = (
                    f"Service provided by {provider.__name__} must be a string or "
                    f"class type, got {type(service).__name__}"
                )
                raise TypeError(error_msg)
            deferred.pop(service_full_path, None)
            deferred[service_full_path] = {
                "module": module,
                "class": class_name,
            }

    def __storeProviderClass(
        self: Self,
        provider: type[IServiceProvider],
    ) -> None:
        """
        Validate and store a provider class in its matching registry.

        Parameters
        ----------
        provider : type[IServiceProvider]
            Eager or deferred provider class to register.

        Returns
        -------
        None
            Record eager metadata or deferred service bindings.

        Raises
        ------
        TypeError
            If the provider class or a deferred service identifier is invalid.
        """
        # Ensure providers registry structure is initialized
        self.__ensureProvidersRegistryStructure()

        # Validate the provider class meets requirements
        self.__validateProviderClass(provider)

        # Register as deferred or eager based on provider inheritance
        if issubclass(provider, DeferrableProvider):
            self.__storeDeferredProviderClass(provider)
        else:
            self.__storeEagerProviderClass(provider)

    def __discoverProviders(
        self: Self,
        modules: set[str],
    ) -> None:
        """
        Import concrete providers declared by the discovered modules.

        Parameters
        ----------
        modules : set[str]
            Dotted module names searched in sorted order.

        Returns
        -------
        None
            Register nonabstract provider classes defined by each module.
        """
        # Register concrete provider classes defined by each discovered module.
        for module_name in sorted(modules):
            module = import_module(module_name)
            for attribute in vars(module).values():
                if (
                    isinstance(attribute, type)
                    and issubclass(attribute, ServiceProvider)
                    and attribute is not ServiceProvider
                    and attribute.__module__ == module_name
                    and not attribute.__abstractmethods__
                ):
                    self.__storeProviderClass(attribute)

    def __loadProviders(self: Self) -> None:
        """
        Discover application providers, then register core framework providers.

        Returns
        -------
        None
            Populate registries from application and core provider classes.
        """
        # Discover provider modules in the providers directory.
        config_paths: dict[str, Any] = self.__bootstrap["paths"]

        # Register discovered provider classes from modules.
        self.__discoverProviders(
            ModuleInspector.discoverModules(
                base_path=self.__basePath,
                target_path=config_paths["app_providers"],
            ),
        )

        # Load and register core framework providers.
        self.__loadCoreProviders()

    def __resolveEagerProvider(self: Self) -> None:
        """
        Register eager providers and queue their asynchronous boot methods.

        Run synchronous boot methods immediately and skip resolved providers.

        Returns
        -------
        None
            Record resolved providers and retain asynchronous boots for startup.
        """
        eager_providers: dict = self.__bootstrap.get("providers", {}).get("eager", {})

        # Iterate and resolve each eager provider class
        for full_path_provider, provider_metadata in eager_providers.items():
            # Skip if this provider has already been resolved to prevent duplicates
            if full_path_provider in self.__cache_resolved_providers:
                continue

            # Resolve the provider class using the module engine and register it
            provider = ModuleInspector.loadClass(metadata=provider_metadata)
            instance: IServiceProvider = provider(self)
            register = getattr(instance, "register", None)
            if callable(register):
                register()

            # Schedule boot for async providers, call directly for sync
            boot_fn = getattr(instance, "boot", None)
            if boot_fn is not None and callable(boot_fn):
                if inspect.iscoroutinefunction(boot_fn):
                    self.__pending_boot_providers.append(instance)
                else:
                    boot_fn()

            # Add to resolved providers cache to prevent duplicate resolution
            self.__cache_resolved_providers.add(full_path_provider)

    async def __bootEagerProviders(self: Self) -> None:
        """
        Await pending eager providers under a shared startup lock.

        Process providers in registration order. Keep an unfinished provider
        queued so a subsequent startup can retry it.

        Returns
        -------
        None
            Remove each provider only after its boot method completes.
        """
        # Skip startup coordination when every provider has finished booting.
        if not self.__pending_boot_providers:
            return

        # Keep each provider pending until its boot method completes.
        async with self.__provider_boot_lock:
            pending = self.__pending_boot_providers
            while pending:
                await pending[0].boot()
                pending.popleft()

    # --- Routing Configuration and Validation ---

    def withRouting(
        self: Self,
        api: str | list[str] | None = None,
        web: str | list[str] | None = None,
        console: str | list[str] | None = None,
        health: str | None = None,
        ai: str | list[str] | None = None,
        *,
        websocket: str | list[str] | None = None,
        docs: str | None = None,
        inertia: str | list[str] | None = None,
    ) -> Self:
        """
        Configure route files and the built-in HTTP endpoints.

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
            Static path for public API documentation, such as ``"/docs"``.
            Omit this option or pass ``None`` to keep the route disabled.
        inertia : str | list[str] | None, optional
            Dedicated HTTP page and action files. Omit to disable Inertia.

        Returns
        -------
        typing.Self
            This application for method chaining.

        Raises
        ------
        TypeError
            If an argument has an invalid type or a route file lacks valid imports.
        ValueError
            If the documentation path is empty or is not a static route.
        FileNotFoundError
            If a route file is missing outside an active recovery context.
        RuntimeError
            If bootstrap configuration is locked.
        """
        if inertia is not None or self.__bootstrap.get("routing", {}).get("inertia"):
            self.__page_routes = {
                "api": api,
                "web": web,
                "console": console,
                "health": health,
                "ai": ai,
                "websocket": websocket,
                "docs": docs,
                "inertia": inertia,
            }
        if self.__is_compiled:
            return self
        self.__assertConfigMutable()

        # Resolve and validate API routing files
        api_routers = self.__resolveAndValidateRoutingFiles(
            api,
            {_ROUTER_FACADE_MODULE},
            context="api",
        )

        # Resolve and validate web routing files
        web_routers = self.__resolveAndValidateRoutingFiles(
            web,
            {_ROUTER_FACADE_MODULE},
            context="web",
        )

        # Resolve and validate console routing files
        console_routers = self.__resolveAndValidateRoutingFiles(
            console,
            {_ROUTER_FACADE_MODULE},
            context="console",
        )
        ai_routers = self.__resolveAndValidateRoutingFiles(
            ai,
            {_ROUTER_FACADE_MODULE},
            context="ai",
        )
        websocket_routers = self.__resolveAndValidateRoutingFiles(
            websocket,
            {_ROUTER_FACADE_MODULE},
            context="websocket",
        )

        # Validate health route type
        if health is not None and not isinstance(health, str):
            error_msg = (
                f"Expected str for 'health' routing, got {type(health).__name__}."
            )
            raise TypeError(error_msg)

        # Store routing configuration in bootstrap
        self.__bootstrap["routing"] = {
            "api": api_routers,
            "web": web_routers,
            "console": console_routers,
            "ai": ai_routers,
            "websocket": websocket_routers,
            "health": health,
            "docs": _normalize_docs_path(docs),
        }
        if inertia is not None:
            self.__bootstrap["routing"]["inertia"] = self.__resolveInertiaRoutes(
                inertia,
                api_routers,
                web_routers,
                console_routers,
                ai_routers,
                websocket_routers,
            )
            self.__bootstrap["page_routes"] = self.__page_routes
        else:
            self.__bootstrap.pop("page_routes", None)
        self.__bootstrap["docs_opt_in"] = docs is not None

        # Return self for method chaining
        return self

    def __resolveInertiaRoutes(
        self: Self,
        paths: str | list[str],
        *other_routes: list[Path],
    ) -> list[Path]:
        """
        Resolve page files and verify that no other route group uses them.

        Parameters
        ----------
        paths : str or list[str]
            Inertia route files relative to the application root.
        *other_routes : list[``Path``]
            Resolved paths already registered under other route groups.

        Returns
        -------
        list[pathlib.Path]
            Dedicated Inertia files in registration order.

        Raises
        ------
        ValueError
            If the page files are empty, shared, repeated or outside the project.
        """
        pages = self.__resolveAndValidateRoutingFiles(
            paths,
            {_ROUTER_FACADE_MODULE},
            context="inertia",
        )
        unique = set(pages)
        if (
            not pages
            or len(unique) != len(pages)
            or any(not unique.isdisjoint(group) for group in other_routes)
        ):
            message = "Inertia requires distinct, dedicated route files."
            raise ValueError(message)
        for page in pages:
            if not page.is_relative_to(self.__basePath) or not page.is_file():
                message = "Inertia route files must be inside the application."
                raise ValueError(message)
        return pages

    def __resolveAndValidateRoutingFiles(
        self: Self,
        paths: str | list[str] | None,
        required_imports: set[str],
        *,
        context: str = "",
    ) -> list[Path]:
        """
        Resolve route files and verify their required imports.

        Parameters
        ----------
        paths : str | list[str] | None
            Route files relative to the application root, or ``None``.
        required_imports : set[str]
            Module names accepted as routing imports.
        context : str, optional
            Routing context whose missing files Reactor may explicitly recover.

        Returns
        -------
        list[pathlib.Path]
            Resolved route files in input order, including recoverable missing
            files when recovery is active for this context.

        Raises
        ------
        TypeError
            If path input is invalid or a nonempty file lacks required imports.
        FileNotFoundError
            If a file is missing outside an active recovery context.
        """
        # Keep missing-file recovery scoped to the explicitly requested context.
        from orionis.console.bootstrap import recovering_route

        # Ensure the routing argument is of the expected type
        if not isinstance(paths, (str, list, type(None))):
            error_msg = "Expected str, list[str], or None for routing paths"
            raise TypeError(error_msg)

        # Convert to list if a single string is provided
        if isinstance(paths, str):
            paths = [paths]

        # Final list to hold resolved Path objects for valid routing files
        final_paths: list[Path] = []

        # Iterate through each provided path, validate existence and required imports
        for path in paths or []:
            # Resolve the absolute path for the routing file
            file_path = (self.__basePath / path).resolve()

            # Check if the file exists before validating its contents
            if not file_path.exists():
                if recovering_route(context):
                    final_paths.append(file_path)
                    continue
                error_msg = f"Routing file does not exist: {file_path}"
                raise FileNotFoundError(error_msg)

            # Check if the file contains required routing imports
            if not ModuleInspector.fileImportsAny(
                file_path,
                required_imports,
                allow_empty=True,
            ):
                error_msg = (
                    f"The file '{path}' does not contain valid routing definitions."
                )
                raise TypeError(error_msg)

            # Append the valid routing file path to the final list
            final_paths.append(file_path)

        # Return the list of resolved Path objects for valid routing files
        return final_paths

    # --- Exception Handler Configuration ---

    def withExceptionHandler(
        self: Self,
        handler: type[IBaseExceptionHandler],
    ) -> Self:
        """
        Set the exception handler class used for lazy singleton resolution.

        Parameters
        ----------
        handler : type[orionis.failure.contracts.handler.IBaseExceptionHandler]
            Handler class implementing ``IBaseExceptionHandler``.

        Returns
        -------
        typing.Self
            This application for method chaining.

        Raises
        ------
        TypeError
            If ``handler`` is not a class implementing the handler contract.
        RuntimeError
            If bootstrap configuration is locked.
        """
        # Return early if configuration is already cached
        if self.__is_compiled:
            return self

        # Ensure configuration is not locked before modification
        self.__assertConfigMutable()

        # Validate handler is a class
        if not isinstance(handler, type):
            error_msg = (
                f"Expected exception handler class, got {type(handler).__name__}"
            )
            raise TypeError(error_msg)

        # Validate handler is a subclass of BaseExceptionHandler
        if not issubclass(handler, IBaseExceptionHandler):
            error_msg = (
                f"Expected BaseExceptionHandler subclass, got {type(handler).__name__}"
            )
            raise TypeError(error_msg)

        # Store the exception handler class metadata
        self.__bootstrap["exception_handler"] = {
            "module": handler.__module__,
            "class": handler.__name__,
        }

        return self

    async def getExceptionHandler(
        self: Self,
    ) -> IBaseExceptionHandler:
        """
        Resolve and cache the configured exception handler instance.

        Construct shared dependencies outside request and operation scopes.

        Returns
        -------
        orionis.failure.contracts.handler.IBaseExceptionHandler
            Shared handler instance, using the core default when not overridden.

        Raises
        ------
        RuntimeError
            If application creation has not completed.
        """
        # Ensure the application is booted before accessing the exception handler
        if not self.__booted:
            error_msg = (
                "Cannot retrieve exception handler before application is booted."
            )
            raise RuntimeError(error_msg)

        handler = self.__exception_handler_instance
        if handler is None:
            async with self.__exception_handler_lock:
                handler = self.__exception_handler_instance
                if handler is None:
                    if self.__exception_handler_resolved is None:
                        metadata = self.__bootstrap.get("exception_handler")
                        self.__exception_handler_resolved = ModuleInspector.loadClass(
                            metadata=metadata,
                        )
                    with _handler_dependencies():
                        handler = await self.build(self.__exception_handler_resolved)
                    self.__exception_handler_instance = handler
        return handler

    # --- Scheduler Configuration ---

    def withScheduler(
        self: Self,
        scheduler: type[IBaseScheduler],
    ) -> Self:
        """
        Set the scheduler class built by ``getScheduler``.

        Parameters
        ----------
        scheduler : type[orionis.console.base.contracts.scheduler.IBaseScheduler]
            Scheduler class implementing ``IBaseScheduler``.

        Returns
        -------
        typing.Self
            This application for method chaining.

        Raises
        ------
        RuntimeError
            If bootstrap configuration is locked.
        TypeError
            If ``scheduler`` is not a class implementing ``IBaseScheduler``.
        """
        # Return early if configuration is already cached
        if self.__is_compiled:
            return self

        # Ensure configuration is not locked before modification
        self.__assertConfigMutable()

        # Validate that the scheduler is a class and a subclass of IBaseScheduler
        if not isinstance(scheduler, type) or not issubclass(scheduler, IBaseScheduler):
            error_msg = (
                f"Expected IBaseScheduler subclass, got {type(scheduler).__name__}"
            )
            raise TypeError(error_msg)

        # Store the scheduler class metadata for later instantiation
        self.__bootstrap["scheduler"] = {
            "module": scheduler.__module__,
            "class": scheduler.__name__,
        }

        # Return the application instance for method chaining
        return self

    async def getScheduler(
        self: Self,
    ) -> IBaseScheduler:
        """
        Resolve the scheduler class and build its instance.

        Returns
        -------
        orionis.console.base.contracts.scheduler.IBaseScheduler
            Instance built from the cached configured scheduler class.

        Raises
        ------
        RuntimeError
            If application creation has not completed.
        """
        # Ensure the application is booted before accessing the scheduler
        if not self.__booted:
            error_msg = "Cannot retrieve scheduler before application is booted."
            raise RuntimeError(error_msg)

        # Resolve and cache the scheduler class.
        if self.__scheduler_resolved is None:
            scheduler = self.__bootstrap.get("scheduler")
            concrete_scheduler = ModuleInspector.loadClass(metadata=scheduler)
            self.__scheduler_resolved = concrete_scheduler

        # Return the scheduler instance
        return await self.build(self.__scheduler_resolved)

    # --- Configuration Subsystem Setup Methods ---

    def withConfigApp(
        self: Self,
        **app_config: Unpack[options.AppOptions],
    ) -> Self:
        """
        Set application configuration overrides for bootstrap.

        Parameters
        ----------
        **app_config : object
            Field values for the ``app`` configuration section.

        Returns
        -------
        typing.Self
            This application for method chaining.

        Raises
        ------
        RuntimeError
            If bootstrap configuration is locked.
        """
        # Return early if configuration is already cached
        if self.__is_compiled:
            return self

        # Ensure configuration is not locked before modification
        self.__assertConfigMutable()

        # Store the provided application configuration
        self.__bootstrap["config"]["app"] = app_config

        # Return the application instance for method chaining
        return self

    def withConfigAuth(
        self: Self,
        **auth_config: Unpack[options.AuthOptions],
    ) -> Self:
        """
        Set authentication configuration overrides for bootstrap.

        Parameters
        ----------
        **auth_config : object
            Field values for the ``auth`` configuration section.

        Returns
        -------
        typing.Self
            This application for method chaining.

        Raises
        ------
        RuntimeError
            If bootstrap configuration is locked.
        """
        # Return early if configuration is already cached
        if self.__is_compiled:
            return self

        # Ensure configuration is not locked before modification
        self.__assertConfigMutable()

        # Store the provided authentication configuration
        self.__bootstrap["config"]["auth"] = auth_config

        # Return the application instance for method chaining
        return self

    def withConfigMcp(self: Self, **mcp_config: Unpack[options.McpOptions]) -> Self:
        """
        Set MCP protocol limits and allowed origins for bootstrap.

        Parameters
        ----------
        **mcp_config : object
            MCP configuration fields, including limits and the Origin allowlist.

        Returns
        -------
        typing.Self
            This application for method chaining.

        Raises
        ------
        RuntimeError
            If bootstrap configuration is locked.
        """
        if self.__is_compiled:
            return self
        self.__assertConfigMutable()
        self.__bootstrap["config"]["mcp"] = mcp_config
        return self

    def withConfigCache(
        self: Self,
        **cache_config: Unpack[options.CacheOptions],
    ) -> Self:
        """
        Set cache configuration overrides for bootstrap.

        Parameters
        ----------
        **cache_config : object
            Field values for the ``cache`` configuration section.

        Returns
        -------
        typing.Self
            This application for method chaining.

        Raises
        ------
        RuntimeError
            If bootstrap configuration is locked.
        """
        # Return early if configuration is already cached
        if self.__is_compiled:
            return self

        # Ensure configuration is not locked before modification
        self.__assertConfigMutable()

        # Store the provided cache configuration in the bootstrap config
        self.__bootstrap["config"]["cache"] = cache_config

        # Return the application instance for method chaining
        return self

    def withConfigHttp(
        self: Self,
        **http_config: Unpack[options.HttpOptions],
    ) -> Self:
        """
        Set HTTP configuration overrides for bootstrap.

        Parameters
        ----------
        **http_config : object
            Field values for the ``http`` configuration section.

        Returns
        -------
        typing.Self
            This application for method chaining.

        Raises
        ------
        RuntimeError
            If bootstrap configuration is locked.
        """
        # Return early if configuration is already cached
        if self.__is_compiled:
            return self

        # Ensure configuration is not locked before modification
        self.__assertConfigMutable()

        # Store the provided HTTP configuration in the bootstrap config
        self.__bootstrap["config"]["http"] = http_config

        # Return the application instance for method chaining
        return self

    def withConfigHttpClient(
        self: Self,
        **http_client_config: Unpack[options.HttpClientOptions],
    ) -> Self:
        """
        Set outbound HTTP policy before configuration discovery.

        Parameters
        ----------
        **http_client_config : object
            Field values for the outbound HTTP client configuration section.

        Returns
        -------
        typing.Self
            This application for method chaining.

        Raises
        ------
        RuntimeError
            If bootstrap configuration is locked.
        """
        if self.__is_compiled:
            return self
        self.__assertConfigMutable()
        self.__bootstrap["config"]["http_client"] = http_client_config
        return self

    def withConfigVite(
        self: Self,
        **vite_config: Unpack[options.ViteOptions],
    ) -> Self:
        """Set Vite defaults before discovering the application configuration.

        Parameters
        ----------
        **vite_config : object
            Browser build paths, private marker and optional development origin.

        Returns
        -------
        typing.Self
            This application for method chaining.

        Raises
        ------
        RuntimeError
            If bootstrap configuration is locked.
        """
        if self.__is_compiled:
            return self
        self.__assertConfigMutable()
        self.__bootstrap["config"]["vite"] = vite_config
        return self

    def withConfigInertia(
        self: Self,
        **inertia_config: Unpack[options.InertiaOptions],
    ) -> Self:
        """Set page options without enabling a renderer or importing the adapter.

        Parameters
        ----------
        **inertia_config : object
            Browser assets, version, rendering and optional page services.

        Returns
        -------
        typing.Self
            This application for method chaining.

        Raises
        ------
        RuntimeError
            If bootstrap configuration is locked.
        """
        self.__page_options = inertia_config
        if not self.__is_compiled:
            self.__assertConfigMutable()
            self.__bootstrap["config"]["inertia"] = inertia_config
            self.__bootstrap["page_options"] = inertia_config
        return self

    def __refreshPages(self: Self) -> None:
        """Reconcile explicit page opt-in before reusing a compiled bootstrap.

        Returns
        -------
        None
            Rebuild the stored configuration only if the declaration changed.
        """
        routes = self.__bootstrap.get("page_routes")
        inertia_config = self.__bootstrap.get("page_options")
        if (
            FreezeThaw.thaw(routes) == self.__page_routes
            and FreezeThaw.thaw(inertia_config) == self.__page_options
        ):
            return
        self.__bootstrap = FreezeThaw.thaw(self.__bootstrap)
        self.__configured = self.__is_compiled = False
        if self.__page_routes is not None:
            self.withRouting(**self.__page_routes)
        else:
            self.__bootstrap["routing"].pop("inertia", None)
            self.__bootstrap.pop("page_routes", None)
        self.__bootstrap["config"].pop("inertia", None)
        self.__bootstrap.pop("page_options", None)
        if self.__page_options is not None:
            self.withConfigInertia(**self.__page_options)
        self.__loadConfig()
        self.__persistCompiledState()
        self.__commitConfig()
        self.__is_compiled = True

    def withConfigOpenAPI(
        self: Self,
        **openapi_config: Unpack[options.OpenAPIOptions],
    ) -> Self:
        """
        Set OpenAPI defaults before configuration discovery.

        Parameters
        ----------
        **openapi_config : object
            Specification version and optional public information. The application
            supplies the title and version. Enable the routes with ``withRouting``.

        Returns
        -------
        typing.Self
            This application for method chaining.

        Raises
        ------
        RuntimeError
            If bootstrap configuration is locked.
        """
        if self.__is_compiled:
            return self
        self.__assertConfigMutable()
        self.__bootstrap["config"]["openapi"] = openapi_config
        return self

    def withConfigDatabase(
        self: Self,
        **database_config: Unpack[options.DatabaseOptions],
    ) -> Self:
        """
        Set database configuration overrides for bootstrap.

        Parameters
        ----------
        **database_config : object
            Field values for the ``database`` configuration section.

        Returns
        -------
        typing.Self
            This application for method chaining.

        Raises
        ------
        RuntimeError
            If bootstrap configuration is locked.
        """
        # Return early if configuration is already cached
        if self.__is_compiled:
            return self

        # Ensure configuration is not locked before modification
        self.__assertConfigMutable()

        # Store the provided database configuration in the bootstrap config
        self.__bootstrap["config"]["database"] = database_config

        # Return the application instance for method chaining
        return self

    def withConfigFilesystems(
        self: Self,
        **filesystems_config: Unpack[options.FilesystemsOptions],
    ) -> Self:
        """
        Set filesystem configuration overrides for bootstrap.

        Parameters
        ----------
        **filesystems_config : object
            Field values for the ``filesystems`` configuration section.

        Returns
        -------
        typing.Self
            This application for method chaining.

        Raises
        ------
        RuntimeError
            If bootstrap configuration is locked.
        """
        # Return early if already cached
        if self.__is_compiled:
            return self

        # Ensure configuration is not locked before modification
        self.__assertConfigMutable()

        # Store the provided filesystems configuration
        self.__bootstrap["config"]["filesystems"] = filesystems_config

        # Return the application instance for method chaining
        return self

    def withConfigLogging(
        self: Self,
        **logging_config: Unpack[options.LoggingOptions],
    ) -> Self:
        """
        Set logging configuration overrides for bootstrap.

        Parameters
        ----------
        **logging_config : object
            Field values for the ``logging`` configuration section.

        Returns
        -------
        typing.Self
            This application for method chaining.

        Raises
        ------
        RuntimeError
            If bootstrap configuration is locked.
        """
        # Return early if already cached
        if self.__is_compiled:
            return self

        # Ensure configuration is not locked before modification
        self.__assertConfigMutable()

        # Store the provided logging configuration in the bootstrap config
        self.__bootstrap["config"]["logging"] = logging_config

        # Return the application instance for method chaining
        return self

    def withConfigMail(
        self: Self,
        **mail_config: Unpack[options.MailOptions],
    ) -> Self:
        """
        Set mail configuration overrides for bootstrap.

        Parameters
        ----------
        **mail_config : object
            Field values for the ``mail`` configuration section.

        Returns
        -------
        typing.Self
            This application for method chaining.

        Raises
        ------
        RuntimeError
            If bootstrap configuration is locked.
        """
        # Return early if configuration is already cached
        if self.__is_compiled:
            return self

        # Ensure configuration is not locked before modification
        self.__assertConfigMutable()

        # Store the provided mail configuration in the bootstrap config
        self.__bootstrap["config"]["mail"] = mail_config

        # Return the application instance for method chaining
        return self

    def withConfigQueue(
        self: Self,
        **queue_config: Unpack[options.QueueOptions],
    ) -> Self:
        """
        Set queue configuration overrides for bootstrap.

        Parameters
        ----------
        **queue_config : object
            Field values for the ``queue`` configuration section.

        Returns
        -------
        typing.Self
            This application for method chaining.

        Raises
        ------
        RuntimeError
            If bootstrap configuration is locked.
        """
        # Return early if configuration is already cached
        if self.__is_compiled:
            return self

        # Ensure configuration is not locked before modification
        self.__assertConfigMutable()

        # Store the provided queue configuration in the bootstrap config
        self.__bootstrap["config"]["queue"] = queue_config

        # Return the application instance for method chaining
        return self

    def withConfigSession(
        self: Self,
        **session_config: Unpack[options.SessionOptions],
    ) -> Self:
        """
        Set session configuration overrides for bootstrap.

        Parameters
        ----------
        **session_config : object
            Field values for the ``session`` configuration section.

        Returns
        -------
        typing.Self
            This application for method chaining.

        Raises
        ------
        RuntimeError
            If bootstrap configuration is locked.
        """
        # Return early if configuration is already cached
        if self.__is_compiled:
            return self

        # Ensure configuration is not locked before modification
        self.__assertConfigMutable()

        # Store the provided session configuration in the bootstrap config
        self.__bootstrap["config"]["session"] = session_config

        # Return the application instance for method chaining
        return self

    def withConfigTesting(
        self: Self,
        **testing_config: Unpack[options.TestingOptions],
    ) -> Self:
        """
        Set testing configuration overrides for bootstrap.

        Parameters
        ----------
        **testing_config : object
            Field values for the ``testing`` configuration section.

        Returns
        -------
        typing.Self
            This application for method chaining.

        Raises
        ------
        RuntimeError
            If bootstrap configuration is locked.
        """
        # Return early if configuration is already cached
        if self.__is_compiled:
            return self

        # Ensure configuration is not locked before modification
        self.__assertConfigMutable()

        # Store the provided testing configuration in the bootstrap config
        self.__bootstrap["config"]["testing"] = testing_config

        # Return the application instance for method chaining
        return self

    def withConfigPaths(
        self: Self,
        **paths: Unpack[options.PathsOptions],
    ) -> Self:
        """
        Configure resolved application directories with core path overrides.

        Parameters
        ----------
        **paths : str | pathlib.Path | None
            Overrides keyed by core path names such as ``app_providers``,
            ``config``, and ``storage_framework``. Relative strings use the root;
            path objects use the working directory. ``None`` uses defaults.
            Unknown keys are ignored, and ``root`` remains ``basePath``.

        Returns
        -------
        typing.Self
            This application for method chaining.

        Raises
        ------
        RuntimeError
            If bootstrap configuration is locked.
        TypeError
            If a known directory override is not a string, path, or ``None``.
        """
        # Return early if configuration is already cached
        if self.__is_compiled:
            return self

        # Ensure configuration is not locked before modification
        self.__assertConfigMutable()

        # Initialize final paths with the root path
        base_path = self.__basePath
        final_paths: dict = {
            "root": base_path,
        }

        # Iterate over valid keys and resolve paths, using provided values or defaults
        for key, default in CORE_APP_PATHS.items():
            path = paths.get(key)
            if isinstance(path, Path):
                final_paths[key] = path.resolve()
            elif isinstance(path, str):
                final_paths[key] = (base_path / path).resolve()
            elif path is None:
                final_paths[key] = (base_path / default).resolve()
            else:
                error_msg = f"Path override {key!r} must be a string, Path, or None."
                raise TypeError(error_msg)

        # Store the resolved paths in the application configuration
        self.__bootstrap["paths"] = final_paths

        # Return the application instance for method chaining
        return self

    # --- Configuration Loading Methods ---

    def __loadCustomConfig(
        self: Self,
        default_config: dict[str, Any],
        custom_config: dict[str, Any],
        dataclasses: set[tuple[str, str, str, type[Any]]] | None = None,
    ) -> dict[str, Any]:
        """
        Merge custom sections and discovered dataclasses into the defaults.

        Parameters
        ----------
        default_config : dict[str, typing.Any]
            Mutable defaults updated in place.
        custom_config : dict[str, typing.Any]
            Section dictionaries merged before discovered dataclass values.
        dataclasses : set[tuple[str, str, str, type[typing.Any]]] | None, optional
            Entries containing section name, module, class name, and dataclass
            type, or ``None`` to skip discovered configuration.

        Returns
        -------
        dict[str, typing.Any]
            Input defaults mapping after both merge stages.

        Raises
        ------
        RuntimeError
            If a configuration dataclass cannot be instantiated or serialized.
        """

        # Helper function to update a config section
        def update_section(
            section: str,
            values: dict[str, Any],
            base: dict[str, Any],
        ) -> None:
            """
            Update a dictionary section or replace a non-dictionary value.

            Parameters
            ----------
            section : str
                Name of the configuration section.
            values : dict[str, typing.Any]
                Section values used to update or replace the existing entry.
            base : dict[str, typing.Any]
                Destination configuration mapping modified in place.

            Returns
            -------
            None
                Store the supplied values under the requested section.
            """
            # Merge values into the base config section
            current = base.get(section)
            if isinstance(current, dict):
                current.update(values)
            else:
                base[section] = values.copy()

        # Merge custom config sections into defaults
        for section, values in custom_config.items():
            if isinstance(values, dict):
                update_section(section, values, default_config)

        # Merge dataclass config sections into defaults
        if dataclasses:
            for section, _, _, cls in dataclasses:
                try:
                    instance = cls()
                    value: dict = (
                        instance.toDict()
                        if hasattr(instance, "toDict")
                        else asdict(instance)
                    )
                    update_section(section, value, default_config)
                except Exception as e:
                    error_msg = str(e)
                    raise RuntimeError(error_msg) from e

        # Return merged configuration dictionary
        return default_config

    def __loadConfig(self: Self) -> None:
        """
        Load core defaults, custom sections, and discovered configuration data.

        Apply programmatic overrides before discovered dataclass values.

        Returns
        -------
        None
            Replace bootstrap configuration with the merged section mapping.
        """
        # Discover configuration modules in the config directory
        config_paths: dict = self.__bootstrap["paths"]

        # Discover frozen dataclasses in the discovered modules
        config_dataclasses: set = ModuleInspector.discoverFrozenDataclasses(
            ModuleInspector.discoverModules(
                base_path=self.__basePath,
                target_path=config_paths["config"],
            ),
        )

        # Read overrides while merging into independent core defaults.
        custom_config: dict = self.__bootstrap.get("config", {})

        # Gather effective fields before constructing each core entity once.
        overrides = self.__loadCustomConfig(
            default_config={},
            custom_config=custom_config,
            dataclasses=config_dataclasses,
        )
        self.__bootstrap["config"] = dict(get_core_config_mapping(overrides))

    def __commitConfig(
        self: Self,
    ) -> None:
        """
        Freeze bootstrap metadata and mark configuration initialized.

        Returns
        -------
        None
            Lock bootstrap containers and enable runtime configuration access.
        """
        # Deep freeze the configuration to prevent further modifications
        self.__lockConfig()

        # Mark configuration as initialized
        self.__configured = True

    # --- Bootstrap Application Methods ---

    def __applyTimezone(self, timezone: object) -> None:
        """
        Apply the configured IANA timezone to the date facade and process.

        Parameters
        ----------
        timezone : object
            IANA timezone name from the application configuration.

        Returns
        -------
        None
            Set ``TZ`` and refresh process-local time conversion where supported.

        Raises
        ------
        ValueError
            If the value is not a recognized timezone name.
        """
        if timezone == self.__applied_timezone and timezone is not None:
            return
        if not isinstance(timezone, str) or not timezone:
            message = "'app.timezone' must identify a valid timezone."
            raise ValueError(message)

        from orionis.support.facades import DateTime

        DateTime._setTimezone(timezone)
        os.environ["TZ"] = timezone
        if hasattr(time, "tzset"):
            time.tzset()
        self.__applied_timezone = timezone

    def __refreshTimezone(self) -> None:
        """
        Synchronize the runtime timezone with the current application settings.

        Returns
        -------
        None
            Use UTC when the settings omit the timezone.

        Raises
        ------
        ValueError
            If the configured value is not a recognized timezone name.
        """
        settings = self.__runtime_config.get("app")
        timezone = (
            settings.get("timezone", "UTC") if isinstance(settings, dict) else "UTC"
        )
        self.__applyTimezone(timezone)

    def __setTimezoneAndLocale(self: Self) -> None:
        """
        Apply the timezone and locale before registering eager providers.

        Returns
        -------
        None
            Bind date handling to the live timezone and set the configured locale.

        Raises
        ------
        ValueError
            If the timezone or the Pendulum locale is invalid.
        """
        from orionis.support.facades import DateTime

        lc = self.config("app.locale")
        self.__refreshTimezone()
        DateTime._refresh_timezone = self.__refreshTimezone
        if lc:
            DateTime._loadConfig(locale=lc)
            os.environ["LC_ALL"] = lc
            os.environ["LANG"] = lc
            with suppress(locale.Error):
                locale.setlocale(locale.LC_ALL, lc)

    def __load(self: Self) -> None:
        """
        Load bootstrap state and register providers without awaiting async boots.

        Reuse compiled metadata when available. Apply the configured timezone
        and locale before registering providers.

        Returns
        -------
        None
            Publish deferred bindings and register eager providers for startup.

        Raises
        ------
        ValueError
            If the configured timezone or Pendulum locale is invalid.
        """
        # Skip loading if already cached
        if not self.__is_compiled:
            # Ensure bootstrap configuration is initialized
            self.__ensureDefaultBootstrap()

            # Ensure default application paths are set
            self.__ensureDefaultPaths()

            # Load the final application configuration
            self.__loadConfig()

            # Load all service providers
            self.__loadProviders()

            # Save configuration to cache if enabled
            self.__persistCompiledState()

            # Lock and commit the configuration
            self.__commitConfig()

        self.__setTimezoneAndLocale()

        # Expose deferred services while eager providers register their bindings.
        providers: dict = self.__bootstrap.get("providers", {})
        self._deferred_providers = providers.get("deferred", {})

        # Register and boot all service providers.
        self.__resolveEagerProvider()

    def create(self: Self) -> Self:
        """
        Create application configuration and register eager services once.

        Apply the timezone and locale before eager registration and cache runtime
        flags for the worker.

        Returns
        -------
        typing.Self
            This application after configuration and registration complete.

        Raises
        ------
        TypeError
            If ``http.monitor_disconnects`` is neither a boolean nor ``None``.
        ValueError
            If the configured timezone or Pendulum locale is invalid.
        """
        # Prevent duplicate initialization if already booted
        if not self.__booted:
            # Store the file path where the application was started.
            try:
                self.__entry_point = sys._getframe(1).f_code.co_filename
            except AttributeError:
                self.__entry_point = inspect.stack(context=0)[1].filename

            # Register application instance in the container
            self.instance(IApplication, self, alias="x-orionis-IApplication")

            if self.__is_compiled and (
                self.__page_routes is not None
                or self.__page_options is not None
                or "page_routes" in self.__bootstrap
                or "page_options" in self.__bootstrap
            ):
                self.__refreshPages()
            # Load and initialize all application components
            self.__load()

            # Pre-compute and cache frequently accessed environment flags
            self.__is_production_cache = "prod" in str(self.config("app.env") or "")
            self.__is_debug_cache = self.config("app.debug") is True

            # Store the HTTP policy used throughout this worker's lifetime.
            monitoring = self.config("http.monitor_disconnects")
            if monitoring is not None and not isinstance(monitoring, bool):
                error_msg = "http.monitor_disconnects must be a bool."
                raise TypeError(error_msg)
            self.__http_disconnect_monitoring = monitoring is True

            # Resolve the shared maintenance marker once after paths are loaded.
            self.__maintenance_marker = self.path("storage_framework") / "maintenance"

            # Mark configuration and provider registration as complete.
            self.__booted = True

        # Return the application instance for method chaining
        return self

    async def boot(self: Self) -> Self:
        """
        Create the application and start eager providers for headless use.

        Coordinate repeated calls and acquire headless reporting ownership.
        Leave HTTP and CLI kernels and lifecycle callbacks to their runtimes.

        Returns
        -------
        typing.Self
            This application after all eager providers finish booting.

        Raises
        ------
        Exception
            If creation, provider boot, or reporting startup fails. Unfinished
            providers remain pending for a later retry.
        """
        async with (
            self.__headless_close_lock,
            self._outbound_http_runtime.starting("headless"),
        ):
            self.create()
            await self.__bootEagerProviders()
            failure_runtime = await prepare(self)
            if failure_runtime is not None:
                await failure_runtime.start(_HEADLESS_FAILURE_OWNER)
        self._outbound_http_runtime.inheritHeadless()
        return self

    async def aclose(self: Self) -> None:
        """
        Close the headless reporting lifetime acquired by ``boot``.

        Do not run HTTP or CLI hooks. Preserve shared tasks and the logging
        sink while another owner remains active.

        Ignore reentrant calls from reporting hooks; the external lifecycle
        owner performs closure after those hooks finish.

        Returns
        -------
        None
            Drain final resources and release headless ownership when present.
        """
        if (
            self._failure_runtime is not None
            and _reporting.get() is self._failure_runtime
        ):
            return
        async with (
            self._outbound_http_runtime.ending("headless") as owns_generation,
            self.__headless_close_lock,
        ):
            if not owns_generation:
                return
            failure_runtime = self._failure_runtime
            if failure_runtime is None or not failure_runtime.hasOwner(
                _HEADLESS_FAILURE_OWNER,
            ):
                return
            try:
                if failure_runtime.ownerCount == 1:
                    with operation(self, flow="lifecycle", operation="headless.close"):
                        await complete_on_cancel(
                            self.__closeRuntimeResources(
                                _HEADLESS_FAILURE_OWNER,
                                owner_task=asyncio.current_task(),
                            ),
                        )
            finally:
                failure_runtime.deactivate(_HEADLESS_FAILURE_OWNER)

    # --- Runtime Configuration Access Methods ---

    @overload
    def config(self, key: None = None) -> dict[str, object]: ...

    @overload
    def config(self, key: str) -> object: ...

    @overload
    def config[T](self, key: str, value: T) -> T: ...

    def config(
        self: Self,
        key: str | None = None,
        value: object = _SENTINEL,
    ) -> object:
        """
        Read or update the mutable runtime configuration.

        Parameters
        ----------
        key : str or None, optional
            Dot-separated key, or ``None`` with no value to return all settings.
        value : object, optional
            Replacement value for a write. Omit to read the key.

        Returns
        -------
        object
            Requested value, assigned value, or the full mutable mapping.
            Missing keys and non-dictionary parents return ``None`` on reads.

        Raises
        ------
        RuntimeError
            If the application configuration is not initialized.
        TypeError
            If a keyed read or write uses a non-string key.
        ValueError
            If a live timezone update supplies an invalid name or a nested key.
        """
        # Ensure configuration is initialized before accessing or modifying it
        if not self.__configured:
            error_msg = _ERR_NOT_CONFIGURED
            raise RuntimeError(error_msg)

        # Initialize runtime configuration from bootstrap on first access
        if not self.__runtime_config_initialized:
            self.resetRuntimeConfig()

        # Return the entire configuration if no key or value is provided
        if key is None and value is _SENTINEL:
            return self.__runtime_config

        # Ensure the key is a string
        if not isinstance(key, str):
            error_msg = "Configuration key must be a string."
            raise TypeError(error_msg)

        key_parts = _parse_config_key(key)

        # If value is not provided, retrieve the configuration value
        if value is _SENTINEL:
            return self.__getRuntimeConfigValue(key_parts)

        # Otherwise, set the configuration value and return it
        return self.__setRuntimeConfigValue(key_parts, value)

    def resetRuntimeConfig(self: Self) -> bool:
        """
        Restore mutable runtime settings from the bootstrap configuration.

        Replace runtime containers with an isolated copy and reapply the
        bootstrap timezone if date handling has been initialized.

        Returns
        -------
        bool
            ``True`` after the runtime mapping has been replaced.

        Raises
        ------
        ValueError
            If the timezone being restored is invalid.
        """
        # Obtain current bootstrap configuration for runtime use
        bootstrap_config: dict = self.__bootstrap.get("config", {})

        # Recreate mutable containers from the frozen bootstrap configuration.
        self.__runtime_config = FreezeThaw.thaw(bootstrap_config)

        # Mark runtime configuration as ready for access
        self.__runtime_config_initialized = True
        if self.__applied_timezone is not None:
            self.__refreshTimezone()

        # Indicate successful reset
        return True

    def __getRuntimeConfigValue(
        self: Self,
        key_parts: tuple[str, ...],
    ) -> object:
        """
        Read a runtime value through pre-parsed configuration components.

        Parameters
        ----------
        key_parts : tuple of str
            Configuration path components, including any empty-string keys.

        Returns
        -------
        object
            Resolved value, or ``None`` for a missing key or non-dictionary parent.
        """
        cfg: object = self.__runtime_config
        for part in key_parts:
            # Traverse nested dictionaries using the provided key parts
            if not isinstance(cfg, dict):
                return None
            cfg = cfg.get(part)
        return cfg

    def __setRuntimeConfigValue(
        self: Self,
        key_parts: tuple[str, ...],
        value: object,
    ) -> object:
        """
        Write a runtime value, replacing non-dictionary parents as needed.

        Parameters
        ----------
        key_parts : tuple of str
            Nonempty sequence of configuration path components.
        value : object
            Value stored at the final path component.

        Returns
        -------
        object
            The assigned value, unchanged.

        Raises
        ------
        ValueError
            If a live timezone update supplies an invalid name or a nested key.
        """
        if self.__applied_timezone is not None and key_parts[0] == "app":
            if len(key_parts) == 1:
                timezone = (
                    value.get("timezone", "UTC") if isinstance(value, dict) else "UTC"
                )
                self.__applyTimezone(timezone)
            elif key_parts[1] == "timezone":
                if key_parts != ("app", "timezone"):
                    message = "'app.timezone' cannot contain nested settings."
                    raise ValueError(message)
                self.__applyTimezone(value)

        # Traverse the nested dictionary structure, creating intermediate
        # dictionaries as needed, and set the value at the specified path.
        current = self.__runtime_config
        parts = iter(key_parts)
        part = next(parts)
        for next_part in parts:
            child = current.get(part)
            if not isinstance(child, dict):
                child = {}
                current[part] = child
            current = child
            part = next_part
        current[part] = value
        return value

    # --- Application Path Access Method ---

    @overload
    def path(self, key: None = None) -> Mapping[str, Path]: ...

    @overload
    def path(self, key: options.CorePathName) -> Path: ...

    @overload
    def path(self, key: str) -> Path | None: ...

    def path(
        self: Self,
        key: str | None = None,
    ) -> Path | Mapping[str, Path] | None:
        """
        Return one configured application path or the read-only path mapping.

        Parameters
        ----------
        key : str | None, optional
            Core path name, or ``None`` to return the complete path mapping.

        Returns
        -------
        pathlib.Path | collections.abc.Mapping[str, pathlib.Path] | None
            Resolved path, read-only mapping when omitted, or ``None`` for an
            unknown key.

        Raises
        ------
        RuntimeError
            If the application configuration is not initialized.
        TypeError
            If a supplied key is not a string.
        """
        # Ensure configuration is initialized before accessing paths
        if not self.__configured:
            error_msg = _ERR_NOT_CONFIGURED
            raise RuntimeError(error_msg)

        # Retrieve the paths configuration from bootstrap
        paths: dict = self.__bootstrap.get("paths", {})

        # Return all paths if no key is provided
        if key is None:
            return paths

        # Validate key type
        if not isinstance(key, str):
            error_msg = (
                "Key must be a string. Use path() without arguments to get all paths."
            )
            raise TypeError(error_msg)

        # Return the requested path or None if not found
        return paths.get(key)

    @overload
    def routingPaths(self, key: None = None) -> options.RoutingPaths: ...

    @overload
    def routingPaths(self, key: str) -> list[Path] | None: ...

    def routingPaths(
        self: Self,
        key: str | None = None,
    ) -> list[Path] | options.RoutingPaths | None:
        """
        Return mutable copies of configured routing paths.

        Parameters
        ----------
        key : str | None, optional
            Route group such as ``api``, ``web``, ``inertia``, ``console``, ``ai``
            or ``websocket``.
            Use ``None`` to return the complete routing dictionary.

        Returns
        -------
        list[pathlib.Path] | dict | None
            Copied route list, full mutable routing dictionary, or ``None`` for
            an unsupported or unconfigured type. The full dictionary may also
            contain the health-check and documentation settings.

        Raises
        ------
        RuntimeError
            If the application configuration is not initialized.
        TypeError
            If a supplied key is neither a string nor ``None``.
        """
        # Ensure configuration is initialized before accessing routing
        if not self.__configured:
            error_msg = (
                "Application configuration is not initialized. "
                "Please call create() before accessing routing paths."
            )
            raise RuntimeError(error_msg)

        # Validate key type if provided
        if key is not None and not isinstance(key, str):
            error_msg = (
                f"Routing key must be a string or None. Got {type(key).__name__}"
            )
            raise TypeError(error_msg)

        # Retrieve the routing configuration from bootstrap
        routing: dict = self.__bootstrap.get("routing", {})

        # Return complete routing configuration if no key specified
        if key is None:
            return cast("options.RoutingPaths", FreezeThaw.thaw(routing))

        # Validate key exists in valid routing types
        if key not in {"api", "web", "console", "ai", "websocket", "inertia"}:
            return None

        # Thaw before returning: freeze converts lists→tuples; callers expect list[Path]
        return cast("list[Path] | None", FreezeThaw.thaw(routing.get(key)))

    # --- Environment Check Methods ---

    def isProduction(self: Self) -> bool:
        """
        Check the production flag cached during application creation.

        Returns
        -------
        bool
            ``True`` when the creation-time ``app.env`` string contains ``"prod"``.

        Raises
        ------
        RuntimeError
            If application creation has not completed.
        """
        # Guard against access before application bootstrap is complete
        if not self.__booted:
            error_msg = _ERR_NOT_CONFIGURED
            raise RuntimeError(error_msg)
        # Return pre-computed production environment flag cached at boot time
        return self.__is_production_cache

    def isDebug(self: Self) -> bool:
        """
        Check the debug flag cached during application creation.

        Returns
        -------
        bool
            ``True`` only when the creation-time ``app.debug`` value is ``True``.

        Raises
        ------
        RuntimeError
            If application creation has not completed.
        """
        # Guard against access before application bootstrap is complete
        if not self.__booted:
            error_msg = _ERR_NOT_CONFIGURED
            raise RuntimeError(error_msg)
        # Return pre-computed debug mode flag cached at boot time
        return self.__is_debug_cache

    def underMaintenance(self: Self) -> bool:
        """
        Check effective maintenance mode using a short-lived worker cache.

        Refresh the shared marker at most every 100 ms. Treat unreadable markers
        as maintenance mode; use configuration for missing or unrecognized values.

        Returns
        -------
        bool
            ``True`` when maintenance is enabled. Marker values ``"down"`` and
            ``"up"`` override ``app.maintenance``.

        Raises
        ------
        RuntimeError
            If application creation has not completed.
        """
        # Guard against access before application bootstrap is complete
        if not self.__booted:
            error_msg = _ERR_NOT_CONFIGURED
            raise RuntimeError(error_msg)

        cached = self.__maintenance_cache
        if time.monotonic_ns() < cached[0]:
            return cached[1]

        # Refresh the shared state once when concurrent callers reach expiry.
        with self.__maintenance_lock:
            cached = self.__maintenance_cache
            if time.monotonic_ns() < cached[0]:
                return cached[1]

            marker = self.__maintenance_marker
            try:
                state = marker.read_text(encoding="utf-8").strip().lower()
            except FileNotFoundError:
                maintenance = self.config("app.maintenance") is True
            except OSError, UnicodeError:
                maintenance = True
            else:
                if state == "down":
                    maintenance = True
                elif state == "up":
                    maintenance = False
                else:
                    maintenance = self.config("app.maintenance") is True

            self.__maintenance_cache = (
                time.monotonic_ns() + _MAINTENANCE_REFRESH_NS,
                maintenance,
            )
            return maintenance
