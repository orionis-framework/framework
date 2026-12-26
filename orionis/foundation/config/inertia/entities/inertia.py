"""Define page settings without loading the renderer or the browser adapter."""

from dataclasses import dataclass, field
from typing import cast
from orionis.environment import Env
from orionis.foundation.config.validation import (
    validate_boolean,
    validate_http_origin,
    validate_inertia_root,
    validate_integer,
    validate_string,
)
from orionis.support.entities.base import BaseEntity

CLIENT_MANIFEST = "storage/inertia/client/manifest.json"
"""Locate the private browser manifest relative to the application root."""


@dataclass(frozen=True, init=False)
class InertiaConfig(BaseEntity):
    """Configure page assets and optional services independently of page routing."""

    entry: str = field(
        default_factory=lambda: cast(
            "str",
            Env.get("INERTIA_ENTRY", "resources/js/app.ts"),
        ),
        metadata={
            "description": "Vite entry key in the client manifest.",
            "default": "resources/js/app.ts",
        },
    )
    """Vite entry key in the client manifest. Use resources/js/app.tsx for React."""

    manifest: str = field(
        default_factory=lambda: cast(
            "str",
            Env.get("INERTIA_MANIFEST", CLIENT_MANIFEST),
        ),
        metadata={
            "description": "Private client manifest relative to the application root.",
            "default": CLIENT_MANIFEST,
        },
    )
    """Client manifest path relative to the application root."""

    dev_origin: str | None = field(
        default_factory=lambda: cast("str | None", Env.get("INERTIA_DEV_ORIGIN", None)),
        metadata={
            "description": "Local Vite origin with an explicit port.",
            "default": None,
        },
    )
    """Local Vite origin with an explicit port. Leave unset in production."""

    root_id: str = field(
        default_factory=lambda: cast("str", Env.get("INERTIA_ROOT_ID", "app")),
        metadata={
            "description": "Shared DOM mount identifier.",
            "default": "app",
        },
    )
    """DOM mount ID shared by the browser and the server renderer."""

    root_view: str | None = field(
        kw_only=True,
        default_factory=lambda: cast("str | None", Env.get("INERTIA_ROOT_VIEW", None)),
        metadata={
            "description": "Optional view wrapping the initial HTML document.",
            "default": None,
        },
    )
    """Select a trusted root view or keep the built-in HTML document."""

    version: str | None = field(
        default_factory=lambda: cast("str | None", Env.get("INERTIA_VERSION", None)),
        metadata={
            "description": "Asset version sent with visits.",
            "default": None,
        },
    )
    """Asset version sent with visits. Leave unset to derive it from the build."""

    shared: str | None = field(
        default_factory=lambda: cast("str | None", Env.get("INERTIA_SHARED", None)),
        metadata={
            "description": "Shared prop provider class path.",
            "default": None,
        },
    )
    """Dotted path to a class that provides shared props through props(request)."""

    translations: bool = field(
        default_factory=lambda: cast("bool", Env.get("INERTIA_TRANSLATIONS", False)),
        metadata={
            "description": "Share a public translation catalog with Inertia pages.",
            "default": False,
        },
    )
    """Include the public i18n property on page visits."""

    translation_groups: tuple[str, ...] | list[str] = field(
        default_factory=lambda: cast(
            "tuple[str, ...] | list[str]",
            Env.get("INERTIA_TRANSLATION_GROUPS", ()),
        ),
        metadata={
            "description": "Explicit public translation group names.",
            "default": tuple,
        },
    )
    """Select public JSON groups under the configured language directory."""

    encrypt_history: bool = field(
        default_factory=lambda: cast("bool", Env.get("INERTIA_ENCRYPT_HISTORY", False)),
        metadata={
            "description": "Browser history encryption.",
            "default": False,
        },
    )
    """Request encryption of browser history entries on supported clients."""

    preserve_big_integers: bool = field(
        default_factory=lambda: cast(
            "bool",
            Env.get("INERTIA_PRESERVE_BIG_INTEGERS", False),
        ),
        metadata={
            "description": "BigInt markers for large integers.",
            "default": False,
        },
    )
    """Use BigInt markers for integers outside the JavaScript safe range."""

    external_origins: tuple[str, ...] | list[str] = field(
        default_factory=lambda: cast(
            "tuple[str, ...] | list[str]",
            Env.get("INERTIA_EXTERNAL_ORIGINS", ()),
        ),
        metadata={
            "description": "Trusted HTTPS redirect origins.",
            "default": tuple,
        },
    )
    """Exact HTTPS origins allowed for external visits, without paths or wildcards."""

    ssr_url: str | None = field(
        default_factory=lambda: cast("str | None", Env.get("INERTIA_SSR_URL", None)),
        metadata={
            "description": "Private renderer origin.",
            "default": None,
        },
    )
    """Private renderer origin. Also allow it in the HTTP client configuration."""

    ssr_required: bool = field(
        default_factory=lambda: cast("bool", Env.get("INERTIA_SSR_REQUIRED", False)),
        metadata={
            "description": "Return 503 if rendering fails.",
            "default": False,
        },
    )
    """Return 503 if rendering fails. Requires a configured private renderer."""

    live: bool = field(
        default_factory=lambda: cast("bool", Env.get("INERTIA_LIVE", False)),
        metadata={
            "description": "Include listener metadata for live page properties.",
            "default": False,
        },
    )
    """Include listener metadata for live page properties."""

    devtools: bool = field(
        default_factory=lambda: cast("bool", Env.get("INERTIA_DEVTOOLS", False)),
        metadata={
            "description": "Enable session-local diagnostics only in local debug mode.",
            "default": False,
        },
    )
    """Enable session-local diagnostics only in local debug mode."""

    max_page_bytes: int = field(
        default_factory=lambda: cast(
            "int",
            Env.get("INERTIA_MAX_PAGE_BYTES", 1_048_576),
        ),
        metadata={
            "description": "Maximum size in bytes of the authorized JSON page.",
            "default": 1_048_576,
        },
    )
    """Maximum size in bytes of the authorized JSON page. Must be positive."""

    transfer_ttl: int = field(
        default_factory=lambda: cast("int", Env.get("INERTIA_TRANSFER_TTL", 120)),
        metadata={
            "description": "Lifetime in seconds of a one-use redirect transfer.",
            "default": 120,
        },
    )
    """Lifetime in seconds of a one-use redirect transfer. Must be positive."""

    client_path: str = field(
        default_factory=lambda: cast("str", Env.get("INERTIA_CLIENT_PATH", ".")),
        metadata={
            "description": "Frontend source directory relative to the application.",
            "default": ".",
        },
    )
    """Locate the directory containing the client package and lockfile."""

    auto_build: bool = field(
        default_factory=lambda: cast("bool", Env.get("INERTIA_AUTO_BUILD", True)),
        metadata={
            "description": "Prepare locked Orionis Vite clients in local debug mode.",
            "default": True,
        },
    )
    """Allow local builds for trusted npm projects using the Orionis Vite plugin."""

    def _validateTranslations(self) -> None:
        """Require explicit public groups before sharing translations.

        Returns
        -------
        None
            Store the normalized group names on this configuration.
        """
        if not self.translations and self.translation_groups == ():
            return
        from orionis.localization.validators import validate_groups  # noqa: PLC0415

        groups = validate_groups(self.translation_groups)
        if self.translations and not groups:
            message = "Inertia translations require explicit translation_groups."
            raise ValueError(message)
        object.__setattr__(self, "translation_groups", groups)

    def __post_init__(self) -> None:
        """Validate page settings without resolving files or starting services.

        Returns
        -------
        None
            Normalize external origins and reject inconsistent settings.
        """
        validate_string(self.entry, "inertia.entry")
        validate_string(self.manifest, "inertia.manifest")
        validate_string(self.client_path, "inertia.client_path")
        validate_inertia_root(self.root_id)
        for key in ("root_view", "version", "shared"):
            value = getattr(self, key)
            if value is not None:
                validate_string(value, f"inertia.{key}")
        for url in (self.dev_origin, self.ssr_url):
            if url is not None:
                validate_http_origin(url)
        for key in (
            "translations",
            "encrypt_history",
            "preserve_big_integers",
            "ssr_required",
            "live",
            "devtools",
            "auto_build",
        ):
            validate_boolean(getattr(self, key), f"inertia.{key}")
        self._validateTranslations()
        if self.ssr_required and not self.ssr_url:
            message = "Required SSR needs a private ssr_url."
            raise ValueError(message)
        validate_integer(self.max_page_bytes, "inertia.max_page_bytes", minimum=1)
        validate_integer(self.transfer_ttl, "inertia.transfer_ttl", minimum=1)
        if not isinstance(self.external_origins, (tuple, list)):
            message = "inertia.external_origins must be a list or tuple."
            raise TypeError(message)
        for origin in self.external_origins:
            validate_http_origin(origin)
            if not origin.startswith("https://"):
                message = "External redirect origins must be exact HTTPS origins."
                raise ValueError(message)
        object.__setattr__(self, "external_origins", tuple(self.external_origins))
