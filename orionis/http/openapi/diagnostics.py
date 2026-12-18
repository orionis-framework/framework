"""Separate schema diagnostics from live HTTP responses."""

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
    report: tuple[dict[str, str], ...]
    """Static diagnostics with no action names, examples or request data."""

    has_errors: bool
    """Whether any finding blocks HTTP publication."""


def origin(route: CompiledRoute) -> str:
    """Identify a handler to inspect its signature only once per build.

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
    """Collect errors, uncertainties and information for one build."""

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
            Append the issue without reporting URLs or action identities.
        """
        if severity == "uncertain":
            severity = "error" if self.strict else "warning"
        self.items.append(
            {
                "code": code,
                "severity": severity,
                "message": message,
                "method": route.method if route else "",
            },
        )
