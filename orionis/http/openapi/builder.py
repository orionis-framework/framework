"""Build an OpenAPI document from an immutable view of a compiled route table."""

from __future__ import annotations
from typing import TYPE_CHECKING
from orionis.http.openapi.checks import Schemas, sensitive, validation_error
from orionis.http.openapi.descriptors import resolve_documentation
from orionis.http.openapi.diagnostics import BuildResult, Diagnostics, origin
from orionis.http.openapi.inspection import inspect_action
from orionis.http.openapi.inventory import inventory
from orionis.http.openapi.operations import OperationBuilder
from orionis.http.openapi.security import Security

if TYPE_CHECKING:
    from orionis.foundation.contracts.application import IApplication
    from orionis.http.openapi.inventory import Operation
    from orionis.http.routes.entities.compiled_route import CompiledRoute


def _snapshot(table: dict) -> tuple[CompiledRoute, ...]:
    """Detach the inventory before any action module can register new routes.

    Returns
    -------
    tuple
        Selected and excluded routes sorted by stable runtime facts.
    """
    routes = []
    for bucket in table.values():
        routes.extend(bucket["static"].values())
        routes.extend(bucket["dynamic"])
    return tuple(sorted(routes, key=lambda r: (r.path, r.method, origin(r))))


def _inspect(items: list[Operation], diagnostics: Diagnostics) -> dict:
    """Resolve each selected action once, reporting failures without trace data.

    Returns
    -------
    dict
        Inspection results keyed by the qualified action identity.
    """
    actions = {}
    for item in items:
        route = item.route
        key = origin(route)
        if key not in actions:
            try:
                actions[key] = inspect_action(route)
            except (
                AttributeError,
                ImportError,
                KeyError,
                NameError,
                SyntaxError,
                TypeError,
                ValueError,
            ):
                actions[key] = None
        if actions[key] is None:
            diagnostics.add(route, "OAS005", "Cannot resolve the selected action.")
    return actions


def _assemble(
    routes: tuple[CompiledRoute, ...],
    items: list[Operation],
    security: Security,
    diagnostics: Diagnostics,
) -> tuple[dict, dict]:
    """Assemble operations and reachable definitions after audience selection.

    Returns
    -------
    tuple
        Path items and their reachable components.
    """
    actions = _inspect(items, diagnostics)
    policies = {route.path for route in routes if route.has_endpoint_policy}
    policies.update(
        item.route.path
        for item in items
        if (action := actions[origin(item.route)]) is not None and action.policy
    )
    schemas = Schemas(diagnostics)
    paths = {}
    validation = False
    for item in items:
        route = item.route
        action = actions[origin(route)]
        if action is None:
            continue
        try:
            docs = resolve_documentation(route.documentation)
        except ValueError:
            diagnostics.add(route, "OAS005", "Cannot resolve a declared model.")
            continue
        operation = OperationBuilder(
            item,
            action,
            docs,
            diagnostics,
            schemas,
            policy=route.path in policies,
        )
        value = operation.build(security)
        paths.setdefault(item.path, {}).setdefault(route.method.lower(), value)
        validation |= operation.validation
    definitions = schemas.finalize()
    if validation:
        if "OrionisValidationError" in definitions:
            diagnostics.add(None, "OAS005", "Reserved validation component name.")
        definitions["OrionisValidationError"] = validation_error()
    components = {}
    if definitions:
        components["schemas"] = definitions
    if security.schemes:
        components["securitySchemes"] = security.schemes
    return paths, components


def build_document(
    table: dict,
    *,
    app: IApplication | None,
    audience: str = "internal",
    title: str = "API",
    api_version: str = "unversioned",
) -> BuildResult:
    """Generate an application contract without dispatching a request.

    Parameters
    ----------
    table : dict
        Compiled method buckets returned by the application's route loader.
    app : orionis.IApplication or None
        Source of effective authentication and cookie settings.
    audience : str
        Internal inventory or explicitly approved public operations.
    title : str
        Public name of the application API.
    api_version : str
        Application contract version, independent of framework releases.

    Returns
    -------
    orionis.http.openapi.diagnostics.BuildResult
        Contract candidate, diagnostic report and publication status.
    """
    diagnostics = Diagnostics(strict=audience == "public")
    if audience not in {"internal", "public"}:
        diagnostics.add(None, "OAS008", "Unknown audience.")
        table = {}
    routes = _snapshot(table)
    items = inventory(routes, audience, diagnostics)
    security = Security(app, diagnostics)
    paths, components = _assemble(routes, items, security, diagnostics)
    document = {
        "openapi": "3.2.1",
        "info": {"title": title, "version": api_version},
        "paths": paths,
    }
    if components:
        document["components"] = components
    if sensitive(document):
        diagnostics.add(None, "OAS007", "Potentially sensitive contract data.")
        document = {}
    return BuildResult(
        document, tuple(diagnostics.items),
        any(issue["severity"] == "error" for issue in diagnostics.items),
    )
