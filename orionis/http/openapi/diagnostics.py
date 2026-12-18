"""Keep actionable export diagnostics separate from published contracts."""

from __future__ import annotations
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from orionis.http.routes.entities.compiled_route import CompiledRoute


@dataclass(frozen=True, slots=True)
class BuildResult:
    """Return a candidate contract together with its private validation report."""

    document: dict
    """OpenAPI document, suitable for publication only when validation passed."""
    report: dict
    """Inventory, operation decisions and diagnostics for the application owner."""
    has_errors: bool
    """Whether a blocking diagnostic prevents writing the document."""


_HINTS = {
    "OAS001": "Use distinct paths and unique operation IDs or hide a variant.",
    "OAS002": "Align the route converter, parameter and keyword argument.",
    "OAS003": "Check argument sources and explicitly describe the request body.",
    "OAS004": "Declare responses with the actual status, media and body.",
    "OAS005": "Use an importable action and a supported, uniquely named model.",
    "OAS006": "Review middleware, guard configuration and explicit security.",
    "OAS007": "Remove sensitive data, invalid examples or conflicting metadata.",
    "OAS008": "Check the route files, audience and approved contract.",
}
"""Remediation guidance, independent of any application values."""


def origin(route: CompiledRoute) -> str:
    """Identify an action in the private report.

    Returns
    -------
    str
        Qualified action name without a filesystem path.
    """
    return ".".join(
        route.action[key]
        for key in ("module", "class", "function", "method")
        if route.action.get(key)
    )


class Diagnostics:
    """Collect errors, uncertainties and information for one export."""

    def __init__(self, *, strict: bool) -> None:
        """Select the severity of unresolved facts.

        Returns
        -------
        None
            Start with no findings.
        """
        self.strict = strict
        """Whether unresolved facts block the contract."""
        self.items: list[dict[str, str]] = []
        """Private diagnostics in inventory order."""

    def add(
        self,
        route: CompiledRoute | None,
        code: str,
        message: str,
        *,
        severity: str = "error",
    ) -> None:
        """Record a finding without interpolating input data or exceptions.

        Returns
        -------
        None
            Append the finding with its source and suggested fix.
        """
        if severity == "uncertain":
            severity = "error" if self.strict else "warning"
        self.items.append(
            {
                "code": code,
                "severity": severity,
                "message": message,
                "method": route.method if route else "",
                "path": route.path if route else "",
                "origin": origin(route) if route else "openapi:export",
                "hint": _HINTS[code],
            },
        )
