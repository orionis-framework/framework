"""Validate the settings shared by Orionis and the Vite plugin."""

import re
from dataclasses import dataclass, field
from pathlib import Path
from orionis.environment import Env
from orionis.foundation.config.validation import validate_http_origin, validate_string
from orionis.foundation.config.vite.validation import is_relative_path
from orionis.support.entities.base import BaseEntity


@dataclass(frozen=True, kw_only=True, init=False)
class ViteConfig(BaseEntity):
    """Configure the build and development marker without loading Vite."""

    build_directory: str = field(
        default_factory=lambda: Env.get("ORIONIS_VITE_BUILD_DIRECTORY", "build"),
        metadata={
            "description": "Build directory relative to the public disk.",
            "default": "build",
        },
    )
    """Locate compiled template assets under the public disk."""

    hot_file: str = field(
        default_factory=lambda: Env.get(
            "ORIONIS_VITE_HOT_FILE",
            "storage/framework/vite.hot",
        ),
        metadata={
            "description": "Private development marker within the application.",
            "default": "storage/framework/vite.hot",
        },
    )
    """Locate the private development marker relative to the application root."""

    manifest_filename: str = field(
        default_factory=lambda: Env.get(
            "ORIONIS_VITE_MANIFEST_FILENAME",
            ".vite/manifest.json",
        ),
        metadata={
            "description": "Manifest filename relative to the build directory.",
            "default": ".vite/manifest.json",
        },
    )
    """Locate the template asset manifest within the build directory."""

    dev_origin: str | None = field(
        default_factory=lambda: Env.get("ORIONIS_VITE_DEV_ORIGIN", None),
        metadata={
            "description": "Explicit HTTP(S) origin for a trusted development proxy.",
            "default": None,
        },
    )
    """Allow an explicit development origin for Jinja assets."""

    def __post_init__(self) -> None:
        """
        Validate configured asset paths and the optional development origin.

        Returns
        -------
        None
            Keep valid paths unchanged until the application resolves them.

        Raises
        ------
        TypeError
            If a path or an explicitly configured origin is not a string.
        ValueError
            If a path is ambiguous or the origin is not an exact HTTP(S) origin.
        """
        for name in ("build_directory", "manifest_filename"):
            value = getattr(self, name)
            validate_string(value, f"vite.{name}")
            if not is_relative_path(value):
                message = f"vite.{name} must be a relative POSIX path."
                raise ValueError(message)
        validate_string(self.hot_file, "vite.hot_file")
        marker = Path(self.hot_file)
        if (
            not self.hot_file.isprintable()
            or self.hot_file.endswith(("/", "\\", " ", "."))
            or ".." in marker.parts
            or "\\" in marker.as_posix()
            or not marker.name
            or any(char in self.hot_file.removeprefix(marker.drive) for char in "?#:")
            or (marker.anchor and not marker.is_absolute())
        ):
            message = "vite.hot_file must name a file within the application."
            raise ValueError(message)
        if self.dev_origin is not None:
            validate_http_origin(self.dev_origin)
            if not re.fullmatch(
                r"https?://(?:[a-zA-Z0-9._-]+|\[[0-9a-fA-F:.]+\])(?::\d{1,5})?",
                self.dev_origin,
                flags=re.ASCII,
            ):
                message = "vite.dev_origin must contain only an HTTP(S) origin."
                raise ValueError(message)
