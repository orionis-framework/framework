"""Keep the page runtime's strict configuration separate from application extras."""

from dataclasses import dataclass
from orionis.foundation.config.inertia import InertiaConfig


@dataclass(frozen=True, slots=True)
class PageConfig(InertiaConfig):
    """Accept only declared page settings when the HTTP adapter is active."""
