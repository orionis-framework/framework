"""Expose page configuration independently of the Inertia HTTP adapter."""

from orionis.foundation.config.inertia.entities.inertia import (
    CLIENT_MANIFEST,
    InertiaConfig,
)

__all__ = ["CLIENT_MANIFEST", "InertiaConfig"]
