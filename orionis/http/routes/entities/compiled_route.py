"""Represent a runtime-ready compiled HTTP or WebSocket route."""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import TYPE_CHECKING
from orionis.http.routes.enums.protocols import RouteProtocol

if TYPE_CHECKING:
    from collections.abc import Callable
    from re import Pattern
    from orionis.http.routes.enums.route_types import RouteType


@dataclass(slots=True, frozen=True)
class CompiledRoute:
    """
    Represent a runtime-ready compiled HTTP or WebSocket route.

    Attributes
    ----------
    path : str
        The original route path, e.g. ``'/users/{id:int}'``.
    method : str
        HTTP method in uppercase, or the reserved ``'WEBSOCKET'`` table key.
    type : orionis.http.routes.enums.route_types.RouteType
        How the handler will be resolved at dispatch time.
    protocol : orionis.http.routes.enums.protocols.RouteProtocol
        Transport used for this route, independently of the action type.
    hub_protocol : str | None
        Realtime codec name for Hub actions; None for ordinary routes.
    action : dict
        Resolved handler descriptor containing ``module`` and either
        ``function`` (for functions) or ``class`` + ``method``
        (for controllers and invokable classes).
    name : str | None
        Optional route name used for URL generation.
    regex : re.Pattern | None
        Compiled regex for dynamic routes; ``None`` for static routes.
    segment_count : int
        Number of non-empty path segments, e.g. ``2`` for
        ``'/users/{id}'``. Used to narrow dynamic route matching to
        candidates of the same depth.
    priority_score : int
        Specificity score used to order dynamic routes during dispatch.
        Higher scores are matched first. Computed as
        ``static_segments * 10 - dynamic_segments``.
    kind : str
        Route group kind; either ``'web'`` or ``'api'``.
        Set by the loader when importing route files.
    public : bool
        Whether automatic session, CSRF, and identity context are omitted.
    auth_guard : str | None
        Select the bearer guard for a non-public API route or inherit the default.
    converters : dict[str, collections.abc.Callable]
        Maps each path parameter name to its converter function.
        Empty for static routes.
    middleware : list
        Middleware classes attached to this route.
    without_middleware : set
        Middleware classes explicitly excluded from this route.
    compiled_middlewares : tuple
        Tuple of resolved middleware classes for efficient dispatch.
    documentation : dict or None
        Independent OpenAPI metadata, never used in request dispatch.
    has_endpoint_policy : bool
        Presence of a path-level controller policy, including on excluded routes.
    """

    path: str
    method: str
    type: RouteType
    action: dict
    name: str | None
    regex: Pattern | None
    segment_count: int
    priority_score: int = 0
    kind: str = "web"
    public: bool = False
    converters: dict[str, Callable] = field(default_factory=dict)
    middleware: list = field(default_factory=list)
    without_middleware: set = field(default_factory=set)
    compiled_middlewares: tuple = field(default_factory=tuple)
    protocol: RouteProtocol = RouteProtocol.HTTP
    hub_protocol: str | None = None
    auth_guard: str | None = None
    documentation: dict[str, object] | None = field(default=None, repr=False)
    has_endpoint_policy: bool = False

    def __post_init__(self) -> None:
        """
        Validate guard and policy metadata and snapshot optional documentation.

        Returns
        -------
        None
            Accept the route's declared execution profile.

        Raises
        ------
        ValueError
            If the guard or policy marker contradicts the route profile.
        """
        if self.auth_guard is not None and (
            self.auth_guard not in ("token", "jwt")
            or self.protocol is not RouteProtocol.HTTP
            or self.kind != "api"
            or self.public
        ):
            error_msg = "An explicit bearer guard requires a non-public HTTP API route."
            raise ValueError(error_msg)
        if type(self.has_endpoint_policy) is not bool or (
            self.has_endpoint_policy
            and (
                self.protocol is not RouteProtocol.HTTP
                or self.regex is not None
                or self.type not in ("controller", "invokable")
            )
        ):
            error_msg = "An endpoint policy marker requires a static HTTP controller."
            raise ValueError(error_msg)
        if self.documentation is not None:
            from orionis.http.openapi.descriptors import copy_documentation  # noqa: PLC0415

            object.__setattr__(
                self,
                "documentation",
                copy_documentation(self.documentation),
            )


_FORM_SIZE = 2
"""Number of entries in a compiled form declaration."""


@dataclass(slots=True, frozen=True, kw_only=True)
class CompiledPageRoute(CompiledRoute):
    """Mark a session-backed HTTP page without changing ordinary route instances."""

    page_form: tuple[str, bool] | None = None
    """Local return path and Precognition flag, or None for ordinary actions."""

    def __post_init__(self) -> None:
        """Reject incompatible guards and unsafe or ambiguous form destinations.

        Returns
        -------
        None
            Validate that the action can run within the web session profile.
        """
        CompiledRoute.__post_init__(self)
        if (
            self.kind != "web"
            or self.public
            or self.protocol is not RouteProtocol.HTTP
            or self.has_endpoint_policy
            or self.type == "view"
            or self.documentation
        ):
            message = "Inertia pages require a web HTTP action with the session stack."
            raise ValueError(message)
        if self.page_form is None:
            return
        if (
            self.method in {"GET", "HEAD", "OPTIONS"}
            or len(self.page_form) != _FORM_SIZE
        ):
            message = "pageForm requires a form action."
            raise ValueError(message)
        back, precognition = self.page_form
        if (
            not isinstance(back, str)
            or not back.startswith("/")
            or back.startswith("//")
            or "\\" in back
            or "#" in back
            or not back.isprintable()
            or type(precognition) is not bool
        ):
            message = "pageForm requires a local path and boolean precognition."
            raise ValueError(message)
