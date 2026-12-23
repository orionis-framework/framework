"""Select eligible compiled routes before importing application actions."""

from __future__ import annotations
import hashlib
import re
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


def _eligible(route: CompiledRoute, audience: str) -> bool:
    """
    Filter using cached primitives, without loading handlers.

    Parameters
    ----------
    route : CompiledRoute
        Compiled route whose contract is being inspected.
    audience : str
        Visibility level requested for the document.

    Returns
    -------
    bool
        Whether the operation is visible to this audience.
    """
    if route.protocol != RouteProtocol.HTTP or route.type == RouteType.HUB:
        return False
    if route.type == RouteType.VIEW:
        return False
    action = route.action
    if (action.get("module"), action.get("class"), action.get("method")) == (
        "orionis.mcp.routing",
        "McpController",
        "handle",
    ):
        return False
    module = action.get("module", "")
    if module.startswith("orionis.http.default.controllers.") or (
        module == "orionis.http.default.responses"
        and action.get("class") == "DefaultResponses"
    ):
        return False
    visibility = (route.documentation or {}).get("visibility")
    if audience == "public":
        return visibility == "public"
    return visibility != "hidden" and (
        route.kind == "api" or visibility in {"internal", "public"}
    )


def _normalize(value: str) -> str:
    """
    Normalize a derived identifier.

    Parameters
    ----------
    value : str
        Candidate operation identifier before normalization.

    Returns
    -------
    str
        Lowercase ASCII words separated by underscores.
    """
    return re.sub("[^a-z0-9]+", "_", value.lower()).strip("_")


def _operation(route: CompiledRoute) -> tuple[Operation, str]:
    """
    Retain literal spans and converter names from the compiler's tokens.

    Parameters
    ----------
    route : CompiledRoute
        Compiled route whose contract is being inspected.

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


def _report_conflict(
    diagnostics: Diagnostics,
    first: Operation,
    current: Operation,
    message: str,
) -> None:
    """
    Report both operations in registration order.

    Parameters
    ----------
    diagnostics : Diagnostics
        Collector for findings about the generated contract.
    first : Operation
        Operation that first claimed the path or identifier.
    current : Operation
        Operation that conflicts with the earlier declaration.
    message : str
        Explanation recorded in the private build report.

    Returns
    -------
    None
        Record one diagnostic per conflicting route.
    """
    for conflict in (first, current):
        diagnostics.add(conflict.route, "OAS001", message)


def inventory(
    routes: tuple[CompiledRoute, ...],
    audience: str,
    diagnostics: Diagnostics,
) -> list[Operation]:
    """
    Reject ambiguous paths across verbs and duplicate operation identities.

    Parameters
    ----------
    routes : tuple of CompiledRoute
        Compiled routes available to the document builder.
    audience : str
        Visibility level requested for the document.
    diagnostics : Diagnostics
        Collector for findings about the generated contract.

    Returns
    -------
    list
        Ordered candidates for this audience, possibly empty.
    """
    shapes = {}
    methods = {}
    identifiers = {}
    selected = []
    for route in routes:
        if not _eligible(route, audience):
            continue
        item, shape = _operation(route)
        # Unicode whitespace already includes ASCII controls 09-0D and 1C-1F.
        if not item.path.startswith("/") or re.search(
            r"[\s?#\\\x00-\x08\x0e-\x1b\x7f]",
            item.path,
        ):
            diagnostics.add(route, "OAS002", "Invalid literal URL path.")
        previous = shapes.setdefault(shape, item)
        same_method = methods.setdefault((route.method, item.path), item)
        same_id = identifiers.setdefault(item.identifier, item)
        if previous.path != item.path or same_method is not item:
            other = previous if previous.path != item.path else same_method
            _report_conflict(diagnostics, other, item, "Conflicting route templates.")
        elif same_id is not item:
            _report_conflict(diagnostics, same_id, item, "Duplicate operationId.")
        elif not re.fullmatch(r"[A-Za-z0-9_.-]+", item.identifier):
            diagnostics.add(route, "OAS001", "Invalid operationId.")
        selected.append(item)
    return selected
