"""Represent the immutable result of a successful route resolution."""

from __future__ import annotations
from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Mapping
    from orionis.http.routes.entities.compiled_route import CompiledRoute

_EMPTY_PARAMS = MappingProxyType({})
"""Empty params used by ``resolved_route``."""


@dataclass(slots=True, frozen=True)
class ResolvedRoute:
    """
    Represent the immutable result of a successful route resolution.

    Attributes
    ----------
    route : orionis.http.routes.entities.compiled_route.CompiledRoute
        The matched compiled route descriptor.
    params : collections.abc.Mapping[str, typing.Any]
        Path parameters extracted and type-converted from the URL.
        Empty for static routes.
    """

    route: CompiledRoute
    params: Mapping[str, Any]

    def __post_init__(self) -> None:
        """
        Freeze parameters so cached results can be shared across requests.

        Returns
        -------
        None
            Replace the supplied parameters with a read-only snapshot.
        """
        params = MappingProxyType(dict(self.params)) if self.params else _EMPTY_PARAMS
        object.__setattr__(self, "params", params)

    @classmethod
    def _fromOwnedParams(
        cls,
        route: CompiledRoute,
        params: dict[str, Any],
    ) -> ResolvedRoute:
        """
        Freeze a parameter dict exclusively owned by the route resolver.

        Callers must discard all mutable references to the supplied dict.
        The public constructor continues to copy externally owned mappings.

        Parameters
        ----------
        route : orionis.http.routes.entities.compiled_route.CompiledRoute
            Compiled route matched by the resolver for these parameters.
        params : dict[str, typing.Any]
            Parameters decoded for the requested operation.

        Returns
        -------
        orionis.http.routes.entities.resolved_route.ResolvedRoute
            A route result wrapping the transferred parameter mapping.
        """
        result = object.__new__(cls)
        object.__setattr__(result, "route", route)
        object.__setattr__(result, "params", MappingProxyType(params))
        return result

    @property
    def kind(self) -> str:
        """
        Return the route group kind (``'web'`` or ``'api'``).

        Delegates to the underlying ``route.kind`` field so that
        callers never need to reach into the compiled route directly.

        Returns
        -------
        str
            Either ``'web'`` or ``'api'``.
        """
        return self.route.kind
