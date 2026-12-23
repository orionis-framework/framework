from __future__ import annotations
from dataclasses import dataclass, field
from orionis.environment import Env
from orionis.foundation.config.vite import ViteConfig


@dataclass(frozen=True, kw_only=True)
class BootstrapVite(ViteConfig):
    # ----------------------------------------------------------------------------------
    # build_directory : str, optional
    # --- Locate compiled template assets relative to the public disk.
    # --- Defaults to ORIONIS_VITE_BUILD_DIRECTORY or "build".
    # ----------------------------------------------------------------------------------
    build_directory: str = field(
        default_factory=lambda: Env.get("ORIONIS_VITE_BUILD_DIRECTORY", "build"),
    )

    # ----------------------------------------------------------------------------------
    # hot_file : str, optional
    # --- Keep the development server marker private inside the application.
    # --- Defaults to ORIONIS_VITE_HOT_FILE or "storage/framework/vite.hot".
    # ----------------------------------------------------------------------------------
    hot_file: str = field(
        default_factory=lambda: Env.get(
            "ORIONIS_VITE_HOT_FILE",
            "storage/framework/vite.hot",
        ),
    )

    # ----------------------------------------------------------------------------------
    # manifest_filename : str, optional
    # --- Locate the template asset manifest relative to the build directory.
    # --- Defaults to ORIONIS_VITE_MANIFEST_FILENAME or ".vite/manifest.json".
    # ----------------------------------------------------------------------------------
    manifest_filename: str = field(
        default_factory=lambda: Env.get(
            "ORIONIS_VITE_MANIFEST_FILENAME",
            ".vite/manifest.json",
        ),
    )

    # ----------------------------------------------------------------------------------
    # dev_origin : str | None, optional
    # --- Trust an exact HTTP(S) origin for a Jinja development proxy, without a path.
    # --- Defaults to ORIONIS_VITE_DEV_ORIGIN or None (loopback only).
    # ----------------------------------------------------------------------------------
    dev_origin: str | None = field(
        default_factory=lambda: Env.get("ORIONIS_VITE_DEV_ORIGIN", None),
    )
