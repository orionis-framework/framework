"""Build an OpenAPI document from an immutable view of a compiled route table."""

from __future__ import annotations
from collections import Counter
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
) -> tuple[dict, dict, list]:
    """Assemble operations and reachable definitions after audience selection.

    Returns
    -------
    tuple
        Path items, components and private decisions.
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
    decisions = []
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
        value, decision = operation.build(security)
        paths.setdefault(item.path, {}).setdefault(route.method.lower(), value)
        decisions.append({**decision, "origin": origin(route)})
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
    return paths, components, decisions


def _sanitize_report(rows: list[dict]) -> None:
    """Keep credential-bearing paths and derived IDs out of private reports too.

    Returns
    -------
    None
        Redact affected strings before console or file output.
    """
    for row in rows:
        if sensitive(row.get("path", "")):
            row["path"] = "[redacted]"
            if "operationId" in row:
                row["operationId"] = "[redacted]"
        for key in ("origin", "message", "operationId"):
            if key in row and sensitive(row[key]):
                row[key] = "[redacted]"


def build_document(  # noqa: PLR0913 - explicit keyword-only export settings
    table: dict,
    *,
    app: IApplication | None,
    audience: str = "internal",
    strict: bool = False,
    title: str = "API",
    api_version: str = "0.0.0",
    server: str | None = None,
    allow_empty: bool = False,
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
    strict : bool
        Treat unresolved facts as errors. Public exports are always strict.
    title : str
        Public name of the application API.
    api_version : str
        Application contract version, independent of framework releases.
    server : str or None
        Optional validated deployment base URL.
    allow_empty : bool
        Allow the live reference to display an empty selection. File exports
        keep the empty-inventory diagnostic to protect approved contracts.

    Returns
    -------
    orionis.http.openapi.diagnostics.BuildResult
        Contract candidate, diagnostic report and publication status.
    """
    diagnostics = Diagnostics(strict=strict or audience == "public")
    if audience not in {"internal", "public"}:
        diagnostics.add(None, "OAS008", "Unknown audience.")
        table = {}
    routes = _snapshot(table)
    items, excluded = inventory(routes, audience, diagnostics, allow_empty=allow_empty)
    security = Security(app, diagnostics)
    paths, components, decisions = _assemble(routes, items, security, diagnostics)
    document = {
        "openapi": "3.2.1",
        "info": {"title": title, "version": api_version},
        "paths": paths,
    }
    if components:
        document["components"] = components
    if server:
        document["servers"] = [{"url": server}]
    if sensitive(document):
        diagnostics.add(None, "OAS007", "Potentially sensitive contract data.")
        document = {}
    blocked = {
        (issue["method"], issue["path"])
        for issue in diagnostics.items
        if issue["severity"] == "error"
    }
    report = {
        "audience": audience,
        "selected": len(items),
        "excluded": excluded,
        "blocked": sum((it.route.method, it.route.path) in blocked for it in items),
        "success": dict(Counter(d["success"] for d in decisions)),
        "by_code": dict(Counter(d["code"] for d in diagnostics.items)),
        "operations": decisions,
        "diagnostics": diagnostics.items,
    }
    if blocked:
        _sanitize_report(decisions)
        _sanitize_report(diagnostics.items)
    return BuildResult(document, report, bool(blocked))
