"""Project native authentication requirements without resolving identities."""

from __future__ import annotations
import re
from dataclasses import dataclass
from inspect import getattr_static
from typing import TYPE_CHECKING
from orionis.auth.middleware import (
    AuthenticateMiddleware,
    GuestMiddleware,
    RequirePermissionMiddleware,
    RequirePolicyMiddleware,
    RequireRoleMiddleware,
    ResolveIdentityMiddleware,
    ResolveJwtIdentityMiddleware,
    ResolveSessionIdentityMiddleware,
    ResolveTokenIdentityMiddleware,
)

if TYPE_CHECKING:
    from orionis.foundation.contracts.application import IApplication
    from orionis.http.openapi.diagnostics import Diagnostics
    from orionis.http.routes.entities.compiled_route import CompiledRoute


_GATES = (RequirePermissionMiddleware, RequireRoleMiddleware, RequirePolicyMiddleware)
"""Native authorization layers that may reject an authenticated identity."""


def _native_gate(layer: type) -> bool:
    """
    Recognize authorization middleware that retains the framework handler.

    Parameters
    ----------
    layer : type
        Middleware class registered on the route.

    Returns
    -------
    bool
        Whether the inherited handler enforces a permission, role or policy.
    """
    return any(
        issubclass(layer, base) and getattr_static(layer, "handle") is base.handle
        for base in _GATES
    )


def _configured_gate(layer: type) -> bool:
    """
    Check whether the native gate has a static requirement to enforce.

    Parameters
    ----------
    layer : type
        Middleware class registered on the route.

    Returns
    -------
    bool
        True when the gate can check a declared requirement.
    """
    if issubclass(layer, RequirePolicyMiddleware):
        ability = getattr_static(layer, "ability")
        return (
            isinstance(ability, str)
            and bool(ability)
            and isinstance(getattr_static(layer, "resource"), type)
        )
    key = "roles" if issubclass(layer, RequireRoleMiddleware) else "permissions"
    values = getattr_static(layer, key)
    return isinstance(values, tuple) and bool(values)


def _bearer_errors(route: CompiledRoute) -> dict[str, str]:
    """
    Describe standard denials without disclosing access rules or payloads.

    Parameters
    ----------
    route : CompiledRoute
        Compiled route whose contract is being inspected.

    Returns
    -------
    dict
        Standard bearer errors for native middleware. Session redirects and
        custom denial handlers require the application's own declarations.
    """
    errors = {}
    for layer in route.compiled_middlewares:
        if issubclass(layer, AuthenticateMiddleware):
            if getattr_static(layer, "_unauthenticated") is not getattr_static(
                AuthenticateMiddleware,
                "_unauthenticated",
            ):
                return {}
            errors["401"] = "Unauthenticated"
        elif issubclass(layer, _GATES):
            if not _configured_gate(layer):
                return {}
            errors["401"] = "Unauthenticated"
            errors["403"] = "This action is unauthorized"
    return errors


def _read(app: IApplication | None, key: str) -> object:
    """
    Read effective settings without building an authentication manager.

    Parameters
    ----------
    app : IApplication or None
        Application that owns the active configuration.
    key : str
        Configuration path of the requested setting.

    Returns
    -------
    object
        Configuration value or None for an absent optional setting.
    """
    if app is None:
        return None
    try:
        return app.config(key)
    except KeyError:
        return None


@dataclass(frozen=True, slots=True)
class SecuritySettings:
    """Keep only the guard choices and cookie name used by the booted HTTP worker."""

    api: str
    """Default bearer guard for API routes."""
    default: str | None
    """Initial identity guard for unpinned resolvers."""
    jwt: bool
    """Whether the JWT guard is available."""
    cookie: str | None
    """Public name of the session cookie."""

    @classmethod
    def capture(cls, app: IApplication | None) -> SecuritySettings:
        """
        Read only nonsecret settings without resolving any guards.

        Parameters
        ----------
        app : IApplication or None
            Application that owns the active configuration.

        Returns
        -------
        SecuritySettings
            Guard configuration shared across builds in the same worker.
        """
        api = _read(app, "auth.api_guard")
        if api is None:
            api = "token"
        default = _read(app, "auth.default")
        cookie = _read(app, "session.cookie")
        return cls(
            api=api if isinstance(api, str) else "",
            default=default if isinstance(default, str) else None,
            jwt=_read(app, "auth.jwt.enabled") is True,
            cookie=cookie if isinstance(cookie, str) else None,
        )


class Security:
    """Evaluate compiled middleware using a fixed configuration snapshot."""

    def __init__(
        self,
        settings: SecuritySettings,
        diagnostics: Diagnostics,
    ) -> None:
        """
        Initialize security analysis for the selected operations.

        Parameters
        ----------
        settings : SecuritySettings
            Effective guard and credential transport configuration.
        diagnostics : Diagnostics
            Collector for findings about the generated contract.

        Returns
        -------
        None
            Collect schemes for this build only.
        """
        self._settings = settings
        """Nonsecret settings captured when the router was bound."""
        self._diagnostics = diagnostics
        """Private findings."""
        self.schemes: dict[str, dict] = {}
        """Only schemes referenced by selected operations."""

    def _initialGuard(self, route: CompiledRoute) -> str | None:
        """
        Apply the kernel's automatic identity selection.

        Parameters
        ----------
        route : CompiledRoute
            Compiled route whose contract is being inspected.

        Returns
        -------
        str or None
            Guard name or no initial identity layer.
        """
        if route.public:
            guard = None
        elif route.kind == "api":
            guard = route.auth_guard or self._settings.api
        else:
            guard = "session"
        if self._settings.api not in ("token", "jwt") or (
            (guard == "jwt" or self._settings.api == "jwt") and not self._settings.jwt
        ):
            self._diagnostics.add(route, "OAS006", "Invalid or disabled API guard.")
        return guard

    def _resolverGuard(
        self,
        layer: type,
        route: CompiledRoute,
        current: str | None,
        *,
        jwt_route: bool,
    ) -> str | None:
        """
        Read a guard declaration without invoking application descriptors.

        Parameters
        ----------
        layer : type
            Middleware class registered on the route.
        route : CompiledRoute
            Compiled route whose contract is being inspected.
        current : str or None
            Guard selected before this middleware runs.
        jwt_route : bool
            Whether the route was configured to use the JWT guard.

        Returns
        -------
        str or None
            Statically configured guard or the current identity selection.
        """
        guard = getattr_static(layer, "guard", None)
        if guard is not None and not isinstance(guard, str):
            self._diagnostics.add(route, "OAS006", "Cannot inspect a dynamic guard.")
            guard = None
        else:
            guard = guard or current or self._settings.default
        if (guard == "jwt") != jwt_route:
            self._diagnostics.add(route, "OAS006", "Conflicting JWT resolver.")
        return guard

    def _native(self, route: CompiledRoute) -> tuple[set[str], bool, bool]:
        """
        Follow identity changes in effective middleware order.

        Parameters
        ----------
        route : CompiledRoute
            Compiled route whose contract is being inspected.

        Returns
        -------
        tuple
            Required schemes, custom layers and guest-only restriction.
        """
        guard = self._initialGuard(route)
        jwt_route = guard == "jwt"
        custom = guest = False
        required = set()
        for layer in route.compiled_middlewares:
            if issubclass(layer, ResolveIdentityMiddleware):
                guard = self._resolverGuard(layer, route, guard, jwt_route=jwt_route)
                if (
                    issubclass(layer, AuthenticateMiddleware)
                    and getattr_static(layer, "handle") is AuthenticateMiddleware.handle
                ):
                    required.add(guard)
                elif issubclass(layer, GuestMiddleware):
                    guest = True
                elif layer not in (
                    ResolveIdentityMiddleware,
                    ResolveSessionIdentityMiddleware,
                    ResolveTokenIdentityMiddleware,
                    ResolveJwtIdentityMiddleware,
                ):
                    custom = True
            elif _native_gate(layer):
                required.add(guard)
            else:
                custom = True
        if None in required or len(required) > 1 or (guest and required):
            self._diagnostics.add(
                route,
                "OAS006",
                "Incompatible identity requirements.",
            )
            required.clear()
        return required, custom, guest

    def _define(self, route: CompiledRoute, name: str) -> None:
        """
        Register a referenced scheme with no credentials or application secrets.

        Parameters
        ----------
        route : CompiledRoute
            Compiled route whose contract is being inspected.
        name : str
            Name of the referenced security scheme.

        Returns
        -------
        None
            Record unsupported or disabled schemes as contract errors.
        """
        if name == "session":
            if not isinstance(self._settings.cookie, str) or not re.fullmatch(
                r"[!#$%&'*+.^_`|~0-9A-Za-z-]+",
                self._settings.cookie,
            ):
                self._diagnostics.add(route, "OAS006", "Invalid session cookie name.")
                return
            self.schemes[name] = {
                "type": "apiKey",
                "in": "cookie",
                "name": self._settings.cookie,
            }
        elif name == "token":
            self.schemes[name] = {"type": "http", "scheme": "bearer"}
        elif name == "jwt" and self._settings.jwt:
            self.schemes[name] = {
                "type": "http",
                "scheme": "bearer",
                "bearerFormat": "JWT",
            }
        else:
            self._diagnostics.add(route, "OAS006", "Unknown or disabled scheme.")

    def _registerAlternative(
        self,
        route: CompiledRoute,
        alternative: dict,
        required: set[str],
        *,
        guest: bool,
    ) -> None:
        """
        Validate one security alternative against the native middleware.

        Parameters
        ----------
        route : CompiledRoute
            Compiled route whose contract is being inspected.
        alternative : dict
            Security schemes and scopes in one declared alternative.
        required : set[str]
            Scheme names enforced by native middleware.
        guest : bool
            Whether the route requires unauthenticated access.

        Returns
        -------
        None
            Record conflicts and register the referenced schemes.
        """
        if not required.issubset(alternative) or (guest and alternative):
            self._diagnostics.add(route, "OAS006", "Access contradicts middleware.")
        if "jwt" in alternative and "token" in alternative:
            self._diagnostics.add(
                route,
                "OAS006",
                "Bearer schemes share one Authorization header.",
            )
        for name, scopes in alternative.items():
            if scopes:
                self._diagnostics.add(
                    route,
                    "OAS006",
                    "Native schemes have no scopes.",
                )
            self._define(route, name)

    def requirements(
        self,
        route: CompiledRoute,
        explicit: list[dict] | None,
    ) -> tuple[list[dict] | None, dict[str, str]]:
        """
        Reconcile every declared alternative with required native middleware.

        Parameters
        ----------
        route : CompiledRoute
            Compiled route whose contract is being inspected.
        explicit : list[dict] or None
            Security alternatives supplied by the route declaration.

        Returns
        -------
        tuple
            Effective OpenAPI security and inferred status descriptions.
        """
        required, custom, guest = self._native(route)
        if explicit is None:
            if custom or not required:
                self._diagnostics.add(
                    route,
                    "OAS006",
                    "Review access and declare security explicitly.",
                    severity="uncertain",
                )
            if not required:
                return None, {}
            explicit = [{name: [] for name in sorted(required)}]
        for alternative in explicit or [{}]:
            self._registerAlternative(route, alternative, required, guest=guest)
        errors = {}
        if not custom and required.intersection(("token", "jwt")):
            errors = _bearer_errors(route)
        return explicit, errors
