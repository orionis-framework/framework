"""Build an OpenAPI document from an immutable view of a compiled route table."""

from __future__ import annotations
from typing import TYPE_CHECKING
from orionis.foundation.config.app import App
from orionis.foundation.config.openapi import Info, OpenAPIConfig
from orionis.http.openapi.checks import Schemas, validation_error
from orionis.http.openapi.descriptors import resolve_documentation
from orionis.http.openapi.diagnostics import BuildResult, Diagnostics
from orionis.http.openapi.inspection import inspect_action
from orionis.http.openapi.inventory import inventory
from orionis.http.openapi.operations import OperationBuilder
from orionis.http.openapi.privacy import sensitive
from orionis.http.openapi.security import Security, SecuritySettings

if TYPE_CHECKING:
    from collections.abc import Iterator
    from orionis.foundation.contracts.application import IApplication
    from orionis.http.openapi.inspection import Action
    from orionis.http.openapi.inventory import Operation
    from orionis.http.routes.entities.compiled_route import CompiledRoute


def _snapshot(table: dict) -> tuple[CompiledRoute, ...]:
    """
    Detach the inventory before any action module can register new routes.

    Parameters
    ----------
    table : dict
        Static and dynamic routes grouped by HTTP method.

    Returns
    -------
    tuple
        Selected and excluded routes sorted by stable runtime facts.
    """
    routes = []
    for bucket in table.values():
        routes.extend(bucket["static"].values())
        routes.extend(bucket["dynamic"])
    routes.sort(key=lambda route: (route.path, route.method))
    return tuple(routes)


def _inspect(
    items: list[Operation],
    diagnostics: Diagnostics,
) -> Iterator[tuple[Operation, Action]]:
    """
    Resolve each selected action once, reporting failures without trace data.

    Parameters
    ----------
    items : list[Operation]
        Operations selected for the current audience.
    diagnostics : Diagnostics
        Collector for findings about the generated contract.

    Yields
    ------
    tuple
        Selected operation and its resolved signature, in inventory order.
    """
    actions = {}
    for item in items:
        route = item.route
        # A bare function and a bound method can have the same dotted name.
        descriptor = route.action
        key = (
            descriptor.get("module"),
            descriptor.get("class"),
            descriptor.get("method"),
            descriptor.get("function"),
        )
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
        action = actions[key]
        if action is None:
            diagnostics.add(route, "OAS005", "Cannot resolve the selected action.")
        else:
            yield item, action


def _assemble(
    routes: tuple[CompiledRoute, ...],
    items: list[Operation],
    security: Security,
    diagnostics: Diagnostics,
    spec_version: str,
) -> tuple[dict, dict]:
    """
    Assemble operations and reachable definitions after audience selection.

    Parameters
    ----------
    routes : tuple of CompiledRoute
        Compiled routes available to the document builder.
    items : list[Operation]
        Operations selected for the current audience.
    security : Security
        Native authentication and authorization policy for the contract.
    diagnostics : Diagnostics
        Collector for findings about the generated contract.
    spec_version : str
        OpenAPI specification version to emit.

    Returns
    -------
    tuple
        Path items and their reachable components.
    """
    # A hidden verb may own the policy for every operation on this path.
    policies = {route.path for route in routes if route.has_endpoint_policy}
    schemas = Schemas(diagnostics)
    paths = {}
    validation = False
    for item, action in _inspect(items, diagnostics):
        route = item.route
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
        method = route.method.lower()
        # QUERY only became a standard Path Item field in OpenAPI 3.2.
        if method == "query" and spec_version == "3.1.0":
            method = "x-query"
        paths.setdefault(item.path, {}).setdefault(method, value)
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


def _info(info: Info, title: str, api_version: str) -> dict:
    """
    Project only declared public fields onto the OpenAPI Info Object.

    Parameters
    ----------
    info : Info
        Configured public API metadata.
    title : str
        Application name to use as the API title.
    api_version : str
        Application release identifier shown to API consumers.

    Returns
    -------
    dict
        Public API metadata with application defaults and no null placeholders.
    """
    result = {
        "title": title,
        "version": api_version,
        "summary": info.summary,
        "description": info.description,
        "termsOfService": info.terms_of_service,
    }
    if info.contact is not None:
        contact = {
            "name": info.contact.name,
            "url": info.contact.url,
            "email": info.contact.email,
        }
        result["contact"] = {k: v for k, v in contact.items() if v is not None}
    if info.license is not None:
        license_info = {
            "name": info.license.name,
            "identifier": info.license.identifier,
            "url": info.license.url,
        }
        result["license"] = {k: v for k, v in license_info.items() if v is not None}
    return {k: v for k, v in result.items() if v}


def build_document(  # noqa: PLR0913 - preserve existing keyword overrides
    table: dict,
    *,
    app: IApplication | SecuritySettings | None,
    audience: str = "internal",
    title: str = "API",
    api_version: str = App.DEFAULT_VERSION,
    settings: OpenAPIConfig | None = None,
) -> BuildResult:
    """Generate an application contract without dispatching a request.

    Parameters
    ----------
    table : dict
        Compiled method buckets returned by the application's route loader.
    app : orionis.IApplication or SecuritySettings or None
        Source of guard settings or an immutable snapshot from worker startup.
    audience : str
        Internal inventory or explicitly approved public operations.
    title : str
        Public name of the application API.
    api_version : str
        Application contract version, independent of framework releases.
    settings : OpenAPIConfig or None
        Specification version and optional public metadata.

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
    auth = app if isinstance(app, SecuritySettings) else SecuritySettings.capture(app)
    security = Security(auth, diagnostics)
    spec_version = (
        settings.spec_version if settings else OpenAPIConfig.DEFAULT_SPEC_VERSION
    )
    paths, components = _assemble(
        routes,
        items,
        security,
        diagnostics,
        spec_version,
    )
    document = {
        "openapi": spec_version,
        "info": _info(settings.info if settings else Info(), title, api_version),
        "paths": paths,
    }
    if components:
        document["components"] = components
    if sensitive(document):
        diagnostics.add(None, "OAS007", "Potentially sensitive contract data.")
        document = {}
    return BuildResult(
        document,
        tuple(diagnostics.items),
        any(issue["severity"] == "error" for issue in diagnostics.items),
    )
