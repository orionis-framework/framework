"""Project native authentication requirements without resolving identities."""

from __future__ import annotations
import re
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
    """Recognize authorization middleware that retains the framework handler.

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
    """Check whether the native gate has a static requirement to enforce.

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
    """Describe standard denials without disclosing access rules or payloads.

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
                AuthenticateMiddleware, "_unauthenticated",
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
    """Read effective settings without building an authentication manager.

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


class Security:
    """Evaluate compiled middleware using a fixed configuration snapshot."""

    def __init__(self, app: IApplication | None, diagnostics: Diagnostics) -> None:
        """Read only the names and switches needed for security schemes.

        Returns
        -------
        None
            Retain no application credentials.
        """
        self._api = _read(app, "auth.api_guard")
        """Default API bearer guard."""
        if self._api is None:
            self._api = "token"
        self._default = _read(app, "auth.default")
        """Initial guard for an explicit unpinned resolver on a public route."""
        self._jwt = _read(app, "auth.jwt.enabled") is True
        """Whether JWT is enabled."""
        self._cookie = _read(app, "session.cookie")
        """Session cookie name."""
        self._diagnostics = diagnostics
        """Private findings."""
        self.schemes: dict[str, dict] = {}
        """Only schemes referenced by selected operations."""

    def _initialGuard(self, route: CompiledRoute) -> str | None:
        """Apply the kernel's automatic identity selection.

        Returns
        -------
        str or None
            Guard name or no initial identity layer.
        """
        if route.public:
            return None
        if route.kind == "api":
            return route.auth_guard or self._api
        return "session"

    def _resolverGuard(
        self, layer: type, route: CompiledRoute, current: str | None,
    ) -> str | None:
        """Read a guard declaration without invoking application descriptors.

        Returns
        -------
        str or None
            Statically configured guard or the current identity selection.
        """
        guard = getattr_static(layer, "guard", None)
        if guard is not None and not isinstance(guard, str):
            self._diagnostics.add(route, "OAS006", "Cannot inspect a dynamic guard.")
            return None
        return guard or current or self._default

    def _native(self, route: CompiledRoute) -> tuple[set[str], bool, bool]:
        """Follow identity changes in effective middleware order.

        Returns
        -------
        tuple
            Required schemes, custom layers and guest-only restriction.
        """
        guard = self._initialGuard(route)
        jwt_route = guard == "jwt"
        if self._api not in ("token", "jwt") or (
            (jwt_route or self._api == "jwt") and not self._jwt
        ):
            self._diagnostics.add(route, "OAS006", "Invalid or disabled API guard.")
        custom = guest = False
        required = set()
        for layer in route.compiled_middlewares:
            if issubclass(layer, ResolveIdentityMiddleware):
                guard = self._resolverGuard(layer, route, guard)
                if (guard == "jwt") != jwt_route:
                    self._diagnostics.add(route, "OAS006", "Conflicting JWT resolver.")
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
                route, "OAS006", "Incompatible identity requirements.",
            )
            required.clear()
        return required, custom, guest

    def _define(self, route: CompiledRoute, name: str) -> None:
        """Register a referenced scheme with no credentials or application secrets.

        Returns
        -------
        None
            Record unsupported or disabled schemes as contract errors.
        """
        if name == "session":
            if not isinstance(self._cookie, str) or not re.fullmatch(
                r"[!#$%&'*+.^_`|~0-9A-Za-z-]+",
                self._cookie,
            ):
                self._diagnostics.add(route, "OAS006", "Invalid session cookie name.")
                return
            self.schemes[name] = {
                "type": "apiKey",
                "in": "cookie",
                "name": self._cookie,
            }
        elif name == "token":
            self.schemes[name] = {"type": "http", "scheme": "bearer"}
        elif name == "jwt" and self._jwt:
            self.schemes[name] = {
                "type": "http",
                "scheme": "bearer",
                "bearerFormat": "JWT",
            }
        else:
            self._diagnostics.add(route, "OAS006", "Unknown or disabled scheme.")

    def requirements(
        self,
        route: CompiledRoute,
        explicit: list[dict] | None,
    ) -> tuple[list[dict] | None, dict[str, str]]:
        """Reconcile every declared alternative with required native middleware.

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
            if not required.issubset(alternative) or (guest and alternative):
                self._diagnostics.add(route, "OAS006", "Access contradicts middleware.")
            if "jwt" in alternative and "token" in alternative:
                self._diagnostics.add(
                    route, "OAS006", "Bearer schemes share one Authorization header.",
                )
            for name, scopes in alternative.items():
                if scopes:
                    self._diagnostics.add(
                        route, "OAS006", "Native schemes have no scopes.",
                    )
                self._define(route, name)
        errors = {}
        if not custom and required.intersection(("token", "jwt")):
            errors = _bearer_errors(route)
        return explicit, errors
