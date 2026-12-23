"""Read and write compiled routing metadata for application startup."""

from __future__ import annotations

import importlib
from copy import deepcopy
from pkgutil import resolve_name
from orionis.http.routes.contracts.route_cache import IRouteCache
from orionis.http.routes.entities.compiled_route import CompiledPageRoute, CompiledRoute
from orionis.http.routes.enums.protocols import RouteProtocol
from orionis.http.routes.enums.route_types import RouteType
from orionis.http.routes.route_compiler import RouteCompiler


class RouteCache(IRouteCache):
    """Read and write compiled routing metadata for application startup."""

    VERSION = 7
    """Recompile older tables that lack the dedicated OpenAPI endpoint."""

    def toCache(
        self,
        routes: dict[str, dict],
        fallback: tuple | None,
    ) -> dict:
        """
        Serialise compiled routes and the fallback handler to a cache dict.

        Parameters
        ----------
        routes : dict[str, dict]
            Compiled routes mapping produced by ``RouteCompiler.compile``.
        fallback : tuple | None
            Raw fallback tuple stored by the loader.

        Returns
        -------
        dict
            JSON-safe representation suitable for
            ``FileBasedCache.save()``.
        """
        return {
            "version": self.VERSION,
            "fallback": self.__serializeFallback(fallback),
            "routes": {
                method: {
                    "static": {
                        path: self.__serializeCompiledRoute(cr)
                        for path, cr in bucket["static"].items()
                    },
                    "dynamic": [
                        self.__serializeCompiledRoute(cr) for cr in bucket["dynamic"]
                    ],
                }
                for method, bucket in routes.items()
            },
        }

    def fromCache(
        self,
        cached: dict,
    ) -> tuple[dict[str, dict], tuple | None]:
        """
        Rebuild compiled routes and the fallback handler from a cache dict.

        Parameters
        ----------
        cached : dict
            Dict previously produced by
            :meth:`orionis.http.routes.route_cache.RouteCache.toCache`.

        Returns
        -------
        tuple[dict[str, dict], tuple | None]
            ``(routes, fallback)`` ready to be stored on the loader.

        Raises
        ------
        ValueError
            If the cache schema version is missing or incompatible.
        """
        version = cached.get("version")
        if type(version) is not int or version != self.VERSION:
            error_msg = "Incompatible route cache version; rebuild the route cache"
            raise ValueError(error_msg)
        fallback = self.__deserializeFallback(cached["fallback"])
        routes: dict[str, dict] = {}
        resolved_classes: dict[str, type] = {}

        for method, bucket in cached["routes"].items():
            routes[method] = {"static": {}, "dynamic": []}
            for path, route_data in bucket["static"].items():
                routes[method]["static"][path] = self.__deserializeCompiledRoute(
                    route_data,
                    resolved_classes,
                    method,
                    static_path=path,
                )
            for route_data in bucket["dynamic"]:
                routes[method]["dynamic"].append(
                    self.__deserializeCompiledRoute(
                        route_data,
                        resolved_classes,
                        method,
                    ),
                )

        return routes, fallback

    # ── Compiled-route helpers ────────────────────────────────────────────────

    @staticmethod
    def __serializeCompiledRoute(cr: CompiledRoute) -> dict:
        """
        Convert a ``CompiledRoute`` to a JSON-safe dict.

        ``regex`` and ``converters`` are omitted — they are fully
        deterministic from ``path`` and recomputed on deserialisation.
        Store middleware classes by dotted import path and keep the explicit
        bearer guard with the route.

        Parameters
        ----------
        cr : orionis.http.routes.entities.compiled_route.CompiledRoute
            The compiled route to serialise.

        Returns
        -------
        dict
            JSON-safe representation of the compiled route.
        """
        return {
            "path": cr.path,
            "method": cr.method,
            "protocol": cr.protocol.value,
            "hub_protocol": cr.hub_protocol,
            "type": cr.type.value,
            "action": cr.action,
            "name": cr.name,
            "segment_count": cr.segment_count,
            "priority_score": cr.priority_score,
            "kind": cr.kind,
            **(
                {"page": True, "page_form": cr.page_form}
                if isinstance(cr, CompiledPageRoute)
                else {}
            ),
            "public": cr.public,
            "auth_guard": cr.auth_guard,
            "has_endpoint_policy": cr.has_endpoint_policy,
            "documentation": (
                deepcopy(cr.documentation) if cr.documentation is not None else None
            ),
            "middleware": [f"{m.__module__}.{m.__qualname__}" for m in cr.middleware],
            "without_middleware": [
                f"{m.__module__}.{m.__qualname__}" for m in cr.without_middleware
            ],
            "compiled_middlewares": [
                f"{m.__module__}.{m.__qualname__}" for m in cr.compiled_middlewares
            ],
        }

    @staticmethod
    def __pageArguments(route_data: dict) -> dict:
        """
        Restore the extra constructor argument that identifies a page route.

        Parameters
        ----------
        route_data : dict
            Cached fields of the compiled route.

        Returns
        -------
        dict
            An empty mapping for ordinary routes. Pages always include
            ``page_form``, even when the action has no form.

        Raises
        ------
        ValueError
            If the page marker and the presence of form metadata disagree.
        """
        page = route_data.get("page", False)
        if type(page) is not bool or ("page_form" in route_data) != page:
            message = "Inconsistent page marker in route cache."
            raise ValueError(message)
        if not page:
            return {}
        form = route_data["page_form"]
        return {"page_form": tuple(form) if form is not None else None}

    @staticmethod
    def __deserializeCompiledRoute(
        route_data: dict,
        resolved_classes: dict[str, type],
        method: str,
        *,
        static_path: str | None = None,
    ) -> CompiledRoute:
        """
        Rebuild a ``CompiledRoute`` from a cache dict.

        ``regex`` and ``converters`` are recomputed via
        :meth:`orionis.http.routes.route_compiler.RouteCompiler.compilePath` so that
        callable converters
        (including lambdas) never need to be serialised.

        Parameters
        ----------
        route_data : dict
            Dict produced by
            :meth:`orionis.http.routes.route_cache.RouteCache.__serializeCompiledRoute`.
        resolved_classes : dict[str, type]
            Class references shared across this cache load.
        method : str
            Dispatch method owning this cache bucket.
        static_path : str | None, optional
            Expected path for static entries; None selects a dynamic entry.

        Returns
        -------
        orionis.http.routes.entities.compiled_route.CompiledRoute
            Fully initialised compiled route.

        Raises
        ------
        ValueError
            If the route has inconsistent transport, path, bucket, or guard metadata.
        """
        if route_data["method"] != method:
            error_msg = "Cached route method does not match its dispatch bucket"
            raise ValueError(error_msg)
        if "documentation" not in route_data or "has_endpoint_policy" not in route_data:
            error_msg = "Cached route is missing documentation or policy metadata"
            raise ValueError(error_msg)
        protocol = RouteProtocol(route_data["protocol"])
        is_socket = route_data["method"] == "WEBSOCKET"
        if (protocol is RouteProtocol.WEBSOCKET) != is_socket:
            error_msg = "Cached route protocol does not match its dispatch method"
            raise ValueError(error_msg)
        route_type = RouteType(route_data["type"])
        hub_protocol = route_data["hub_protocol"]
        if route_type is RouteType.HUB and (
            protocol is not RouteProtocol.WEBSOCKET
            or hub_protocol not in ("json", "msgpack")
        ):
            error_msg = "Cached Hub route has invalid transport or codec metadata"
            raise ValueError(error_msg)
        is_static, regex, converters = RouteCompiler.compilePath(route_data["path"])
        if is_static != (static_path is not None) or (
            static_path is not None and static_path != route_data["path"]
        ):
            error_msg = "Cached route path does not match its static/dynamic bucket"
            raise ValueError(error_msg)
        page_arguments = RouteCache.__pageArguments(route_data)
        constructor = CompiledPageRoute if page_arguments else CompiledRoute
        return constructor(
            **page_arguments,
            path=route_data["path"],
            method=route_data["method"],
            protocol=protocol,
            hub_protocol=hub_protocol,
            type=route_type,
            action=route_data["action"],
            name=route_data["name"],
            regex=regex,
            segment_count=route_data["segment_count"],
            priority_score=route_data["priority_score"],
            kind=route_data["kind"],
            public=route_data["public"],
            auth_guard=route_data["auth_guard"],
            has_endpoint_policy=route_data["has_endpoint_policy"],
            documentation=route_data["documentation"],
            converters=converters,
            middleware=[
                RouteCache.__resolveClass(s, resolved_classes)
                for s in route_data["middleware"]
            ],
            without_middleware={
                RouteCache.__resolveClass(s, resolved_classes)
                for s in route_data["without_middleware"]
            },
            compiled_middlewares=tuple(
                RouteCache.__resolveClass(s, resolved_classes)
                for s in route_data["compiled_middlewares"]
            ),
        )

    # ── Fallback helpers ──────────────────────────────────────────────────────

    @staticmethod
    def __serializeFallback(fallback: tuple | None) -> dict | None:
        """
        Serialise the fallback tuple to a JSON-safe descriptor dict.

        Parameters
        ----------
        fallback : tuple | None
            Raw fallback tuple from the router.

        Returns
        -------
        dict | None
            Descriptor dict, or ``None`` if no fallback is registered.
        """
        if not fallback or fallback == (None, None):
            return None
        cls_ref, handler = fallback
        if cls_ref is None and callable(handler):
            return {
                "type": RouteType.FUNCTION,
                "module": handler.__module__,
                "function": handler.__qualname__,
            }
        if cls_ref is not None and handler is None:
            return {
                "type": RouteType.INVOKABLE,
                "class": f"{cls_ref.__module__}.{cls_ref.__qualname__}",
            }
        return {
            "type": RouteType.CONTROLLER,
            "class": f"{cls_ref.__module__}.{cls_ref.__qualname__}",
            "method": handler,
        }

    @staticmethod
    def __deserializeFallback(data: dict | None) -> tuple | None:
        """
        Rebuild the fallback tuple from a cache descriptor dict.

        Parameters
        ----------
        data : dict | None
            Descriptor produced by
            :meth:`orionis.http.routes.route_cache.RouteCache.__serializeFallback`.

        Returns
        -------
        tuple | None
            Fallback tuple for the dispatch engine, or ``None``.
        """
        if not data:
            return None
        route_type = RouteType(data["type"])
        if route_type == RouteType.FUNCTION:
            # Resolve the callable from its stored module and qualname
            func = RouteCache.__resolveQualname(
                module_path=data["module"],
                qualname=data["function"],
            )
            return (None, func)
        if route_type == RouteType.INVOKABLE:
            cls_ref = RouteCache.__resolveClass(data["class"])
            return (cls_ref, "__call__")
        cls_ref = RouteCache.__resolveClass(data["class"])
        return (cls_ref, data["method"])

    # ── Shared utility ────────────────────────────────────────────────────────

    @staticmethod
    def __resolveClass(
        dotted_path: str,
        resolved_classes: dict[str, type] | None = None,
    ) -> type:
        """
        Import and return a class given its fully-qualified dotted path.

        Parameters
        ----------
        dotted_path : str
            Fully-qualified class path,
            e.g. ``'app.http.middleware.Auth'``.
        resolved_classes : dict[str, type] | None, optional
            Memoized class references for one cache load.

        Returns
        -------
        type
            The imported class object.
        """
        if resolved_classes is None:
            return resolve_name(dotted_path)
        resolved = resolved_classes.get(dotted_path)
        if resolved is None:
            resolved = resolve_name(dotted_path)
            resolved_classes[dotted_path] = resolved
        return resolved

    @staticmethod
    def __resolveQualname(
        module_path: str,
        qualname: str,
    ) -> object:
        """
        Resolve a module-level qualname into its target object.

        Parameters
        ----------
        module_path : str
            Import path of the module containing the object.
        qualname : str
            Qualname to resolve, potentially with dotted nesting.

        Returns
        -------
        object
            Resolved target object.

        Raises
        ------
        ValueError
            If the qualname contains ``<locals>``, which cannot be
            safely restored from cache.
        """
        if "<locals>" in qualname:
            error_msg = (
                "Cannot restore cached fallback callable with <locals> "
                f"qualname: {module_path}.{qualname}"
            )
            raise ValueError(error_msg)

        target: object = importlib.import_module(module_path)
        for part in qualname.split("."):
            target = getattr(target, part)
        return target
