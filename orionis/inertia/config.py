"""Validate page configuration only when HTTP loads page routes."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlsplit

from orionis.inertia.document import validate_root


@dataclass(slots=True, frozen=True)
class PageConfig:
    """Keep immutable rendering options for a single HTTP application."""

    entry: str = "resources/js/app.ts"
    """Vite client entry key in the production manifest."""
    manifest: str = "public/build/.vite/manifest.json"
    """Manifest path relative to the application root."""
    dev_origin: str | None = None
    """Optional loopback development server origin."""
    root_id: str = "app"
    """Shared browser and server mount identifier."""
    version: str | None = None
    """Explicit release identifier overriding the asset digest."""
    shared: str | None = None
    """Dotted class path of the request-level shared prop provider."""
    encrypt_history: bool = False
    """Request encrypted history entries in the browser."""
    preserve_big_integers: bool = False
    """Represent integers outside the JavaScript safe range with a BigInt marker."""
    external_origins: tuple[str, ...] = ()
    """Exact HTTPS origins permitted for outgoing document navigation."""
    ssr_url: str | None = None
    """Trusted private origin of the optional server-side renderer."""
    ssr_required: bool = False
    """Fail with HTTP 503 when rendering cannot complete."""
    live: bool = False
    """Enable client event listener metadata for live properties."""
    devtools: bool = False
    """Enable session-local diagnostics in local debug mode."""
    max_page_bytes: int = 1_048_576
    """Maximum byte length of the authorized JSON page."""
    transfer_ttl: int = 120
    """Lifetime in seconds of a one-use redirect transfer."""

    def __post_init__(self) -> None:
        """Reject insecure combinations before the first request.

        Returns
        -------
        None
            Validate flags, redirect origins and resource limits at startup.
        """
        validate_root(self.root_id)
        for flag in (
            self.encrypt_history,
            self.preserve_big_integers,
            self.ssr_required,
            self.live,
            self.devtools,
        ):
            if type(flag) is not bool:
                message = "Inertia flags must be booleans."
                raise TypeError(message)
        if self.ssr_required and not self.ssr_url:
            message = "Required SSR needs a private ssr_url."
            raise ValueError(message)
        for size in (self.max_page_bytes, self.transfer_ttl):
            if type(size) is not int or size <= 0:
                message = "Page and transfer limits must be positive integers."
                raise ValueError(message)
        if not isinstance(self.external_origins, (tuple, list)):
            message = "external_origins must be a list of exact HTTPS origins."
            raise TypeError(message)
        for origin in self.external_origins:
            parsed = urlsplit(origin)
            if (
                parsed.scheme != "https"
                or not parsed.hostname
                or origin != f"https://{parsed.netloc}"
                or parsed.username is not None
                or "\\" in origin
                or not origin.isascii()
                or not origin.isprintable()
            ):
                message = "External redirect origins must be exact HTTPS origins."
                raise ValueError(message)
        object.__setattr__(self, "external_origins", tuple(self.external_origins))
