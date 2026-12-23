"""Parse request selectors before evaluating page properties."""

from __future__ import annotations

from time import time_ns
from typing import TYPE_CHECKING
from orionis.inertia.properties.declarations import validate_name

if TYPE_CHECKING:
    from collections.abc import Mapping
    from orionis.http.payload.estructures.headers import Headers
    from orionis.inertia.properties.declarations import Prop

_MAX_FIELDS = 128
"""Maximum number of comma-separated entries in one selector."""
_MAX_BYTES = 8192
"""Combined UTF-8 byte limit for the Inertia header values."""
_PREFIX = "x-inertia-"
"""Header prefix stripped before reading the visit selectors."""


class InvalidSelector(ValueError):
    """Signal an invalid client selection before evaluating any properties."""


def _tokens(raw: str) -> set[str]:
    """
    Limit the size and depth of each CSV selector sent by the client.

    Parameters
    ----------
    raw : str
        Comma-separated selectors from a partial visit header.

    Returns
    -------
    set[str]
        The distinct validated paths, or an empty set for an absent
        selector.
    """
    if not raw:
        return set()
    if raw.count(",") >= _MAX_FIELDS:
        msg = "Too many Inertia selector fields."
        raise InvalidSelector(msg)
    try:
        return {validate_name(key.strip()) for key in raw.split(",")}
    except ValueError as exc:
        msg = "Invalid Inertia selection."
        raise InvalidSelector(msg) from exc


def _branches(keys: set[str]) -> set[str]:
    """
    Precompute requested branches to recognize atomic provider values.

    Parameters
    ----------
    keys : set[str]
        Property paths selected by the client.

    Returns
    -------
    set[str]
        Every strict ancestor of the selected dotted paths.
    """
    parents = set()
    for key in keys:
        ancestor = key.rpartition(".")[0]
        while ancestor:
            parents.add(ancestor)
            ancestor = ancestor.rpartition(".")[0]
    return parents


def covers(keys: set[str], name: str) -> bool:
    """
    Check for the property itself or a selected ancestor.

    Parameters
    ----------
    keys : set[str]
        Property paths selected by the client.
    name : str
        Dotted name of the current property.

    Returns
    -------
    bool
        True if the selection contains the given path or any of its
        ancestors.
    """
    while name:
        if name in keys:
            return True
        name = name.rpartition(".")[0]
    return False


class Selection:
    """Hold only validated selectors for the final component."""

    __slots__ = (
        "branches",
        "except_once",
        "exclude",
        "only",
        "partial",
        "prepend",
        "reset",
    )
    """Validated selection state for a single component visit."""

    def __init__(self, component: str, headers: Mapping[str, str] | Headers) -> None:
        """
        Read Inertia-specific headers once without retaining a Request.

        Parameters
        ----------
        component : str
            Final page component used to decide whether partial headers apply.
        headers : Mapping[str, str] | Headers
            Request headers containing client selection and merge preferences.

        Returns
        -------
        None
            The instance retains validated selectors for this component visit.
        """
        fields = {
            key.lower().removeprefix(_PREFIX): value
            for key, value in headers.items()
            if key.lower().startswith(_PREFIX)
        }
        if sum(len(value.encode()) for value in fields.values()) > _MAX_BYTES:
            msg = "Inertia selectors exceed their byte limit."
            raise InvalidSelector(msg)
        matching = fields.get("partial-component") == component
        self.only = _tokens(fields.get("partial-data", "")) if matching else set()
        """Selected paths, including roots requested for reset."""
        self.exclude = _tokens(fields.get("partial-except", "")) if matching else set()
        """Paths excluded by a matching partial visit."""
        self.reset = _tokens(fields.get("reset", "")) if matching else set()
        """Paths that replace previously merged client data."""
        self.only.update(self.reset)
        self.partial = bool(self.only or self.exclude)
        """Whether inclusion or exclusion filters apply to this visit."""
        self.branches = _branches(self.only)
        """Ancestors of explicitly requested paths."""
        self.except_once = _tokens(fields.get("except-once-props", ""))
        """Cache keys the browser reports as already remembered."""
        intent = fields.get("infinite-scroll-merge-intent", "append")
        if intent not in ("append", "prepend"):
            msg = "Invalid Inertia scroll merge direction."
            raise InvalidSelector(msg)
        self.prepend = intent == "prepend"
        """Whether scroll results should precede the existing items."""

    def includes(self, name: str, prop: Prop) -> bool:
        """
        Evaluate the final include/exclude decision before invoking code.

        Parameters
        ----------
        name : str
            Dotted path of the property being considered.
        prop : Prop
            Declaration carrying the visibility policy.

        Returns
        -------
        bool
            True if the visibility policy and the current partial selection
            permit evaluation.
        """
        if prop.mode == "always":
            return True
        if not self.partial:
            return prop.mode != "optional"
        selected = not self.only or name in self.branches or covers(self.only, name)
        return selected and not covers(self.exclude, name)

    def remembers(self, key: str, prop: Prop) -> bool:
        """
        Honor a client-held value until expiry or an explicit reload.

        Parameters
        ----------
        key : str
            Stable cache identity supplied by the property or its path.
        prop : Prop
            Declaration carrying the expiry and refresh policy.

        Returns
        -------
        bool
            True if a full visit can reuse a client-held value without
            evaluating the provider.
        """
        return (
            not self.partial
            and not prop.fresh
            and key in self.except_once
            and (prop.expires_at is None or prop.expires_at > time_ns() // 1_000_000)
        )
