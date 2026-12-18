"""Select eligible compiled routes before importing application actions."""

from __future__ import annotations
import hashlib
import re
from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING
from orionis.http.routes.enums.protocols import RouteProtocol
from orionis.http.routes.enums.route_types import RouteType
from orionis.http.routes.params_types import path_tokens

if TYPE_CHECKING:
    from orionis.http.openapi.diagnostics import Diagnostics
    from orionis.http.routes.entities.compiled_route import CompiledRoute


@dataclass(frozen=True, slots=True)
class Operation:
    """Preserve the original route alongside its published identity."""

    route: CompiledRoute
    """Compiled route including converters and middleware."""
    path: str
    """OpenAPI path without converter suffixes."""
    identifier: str
    """Unique operation identifier."""
    converters: dict[str, str]
    """Converter names in path order."""


def _exclusion(route: CompiledRoute, audience: str) -> str | None:
    """Filter using cached primitives, without loading handlers.

    Returns
    -------
    str or None
        The first exclusion reason, or None for an eligible route.
    """
    if route.protocol != RouteProtocol.HTTP or route.type == RouteType.HUB:
        return "websocket"
    if route.type == RouteType.VIEW:
        return "view"
    action = route.action
    if (action.get("module"), action.get("class"), action.get("method")) == (
        "orionis.mcp.routing",
        "McpController",
        "handle",
    ):
        return "mcp"
    module = action.get("module", "")
    if module.startswith("orionis.http.default.controllers.") or (
        module == "orionis.http.default.responses"
        and action.get("class") == "DefaultResponses"
    ):
        return "system"
    return _visibility(route, audience)


def _visibility(route: CompiledRoute, audience: str) -> str | None:
    """Require explicit opt-in for web routes and public contracts.

    Returns
    -------
    str or None
        Reason for omitting an application action, if any.
    """
    visibility = (route.documentation or {}).get("visibility")
    if visibility == "hidden":
        return "hidden"
    if route.kind != "api" and visibility not in {"internal", "public"}:
        return "web"
    if audience == "public" and visibility != "public":
        return "internal"
    return None


def _normalize(value: str) -> str:
    """Normalize a derived identifier.

    Returns
    -------
    str
        Lowercase ASCII words separated by underscores.
    """
    return re.sub("[^a-z0-9]+", "_", value.lower()).strip("_")


def _operation(route: CompiledRoute) -> tuple[Operation, str]:
    """Retain literal spans and converter names from the compiler's tokens.

    Returns
    -------
    tuple
        Operation and its name-independent path shape.
    """
    segments = []
    shape = []
    converters = {}
    start = 0
    for match in path_tokens(route.path):
        label = match[1]
        literal = route.path[start : match.start()]
        converters[label] = match[2] or "str"
        segments.extend((literal, "{" + label + "}"))
        shape.extend((literal, "{}"))
        start = match.end()
    path = "".join([*segments, route.path[start:]])
    identifier = (route.documentation or {}).get("operation_id")
    if not identifier:
        suffix = _normalize(route.name or "")
        if not suffix:
            digest = hashlib.sha256(f"{route.method} {path}".encode()).hexdigest()
            suffix = f"{_normalize(path) or 'root'}_{digest[:10]}"
        identifier = f"{route.method.lower()}_{suffix}"
    shape.append(route.path[start:])
    return Operation(route, path, identifier, converters), "".join(shape)


def inventory(
    routes: tuple[CompiledRoute, ...],
    audience: str,
    diagnostics: Diagnostics,
    *,
    allow_empty: bool = False,
) -> tuple[list[Operation], dict[str, int]]:
    """Reject ambiguous paths across verbs and duplicate operation identities.

    Returns
    -------
    tuple
        Ordered candidates and exclusion counts. Conflicts identify both sources.
    """
    excluded = Counter()
    shapes = {}
    methods = {}
    identifiers = {}
    selected = []
    for route in routes:
        reason = _exclusion(route, audience)
        if reason:
            excluded[reason] += 1
            continue
        item, shape = _operation(route)
        if not item.path.startswith("/") or re.search(
            r"[\s?#\\\x00-\x1f\x7f]", item.path,
        ):
            diagnostics.add(route, "OAS002", "Invalid literal URL path.")
        previous = shapes.setdefault(shape, item)
        same_method = methods.setdefault((route.method, item.path), item)
        same_id = identifiers.setdefault(item.identifier, item)
        if previous.path != item.path or same_method is not item:
            other = previous if previous.path != item.path else same_method
            for conflict in (other, item):
                diagnostics.add(
                    conflict.route,
                    "OAS001",
                    "Conflicting route templates.",
                )
        elif same_id is not item:
            for conflict in (same_id, item):
                diagnostics.add(conflict.route, "OAS001", "Duplicate operationId.")
        elif not re.fullmatch(r"[A-Za-z0-9_.-]+", item.identifier):
            diagnostics.add(route, "OAS001", "Invalid operationId.")
        selected.append(item)
    if not selected and not allow_empty:
        diagnostics.add(None, "OAS008", "No selected operations.", severity="uncertain")
    return selected, dict(excluded)
