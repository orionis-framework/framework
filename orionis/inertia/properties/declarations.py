"""Declare immutable Inertia property policies."""

from __future__ import annotations

from copy import replace
from dataclasses import dataclass

_MAX_DEPTH = 16
"""Maximum number of segments in a dotted property path."""
_RESERVED = frozenset(("", "__proto__", "constructor", "prototype"))
"""Path segments forbidden during property selection and assignment."""


def validate_name(value: str, *, path: bool = True) -> str:
    """
    Keep selector keys unambiguous and safe for client-side assignment.

    Parameters
    ----------
    value : str
        Property path or identifier to validate.
    path : bool
        Allow several segments separated by dots.

    Returns
    -------
    str
        The original name after validating its segments and depth.
    """
    if (
        not isinstance(value, str)
        or not value.isprintable()
        or value != value.strip()
        or "," in value
        or (not path and "." in value)
        or value.count(".") >= _MAX_DEPTH
        or _RESERVED.intersection(value.split("."))
    ):
        msg = "Invalid Inertia property path or identifier."
        raise ValueError(msg)
    return value


@dataclass(frozen=True, slots=True)
class Prop:
    """Describe one immutable value or zero-argument provider and its policies."""

    value: object
    """Declared public value or zero-argument provider."""
    mode: str = ""
    """Visibility policy for full and partial visits."""
    group: str | None = None
    """Client reload group for a deferred property."""
    rescue: bool = False
    """Whether to report transient failures and omit the failed value."""
    remember: bool = False
    """Whether the browser can reuse a previously delivered value."""
    key: str | None = None
    """Explicit client cache key, defaulting to the property path."""
    expires_at: int | None = None
    """Optional expiry instant in milliseconds since the Unix epoch."""
    fresh: bool = False
    """Whether to ignore a value already held by the browser."""
    strategy: str = ""
    """Page metadata field identifying the client merge operation."""
    path: str | None = None
    """Nested field to merge within the resolved property value."""
    match_on: str | None = None
    """Path to the identity field of each item in a merged list."""
    page_name: str | None = None
    """Query parameter used to select a page for infinite scroll."""


def as_prop(value: object) -> Prop:
    """
    Normalize one declaration before composing its policies.

    Parameters
    ----------
    value : object
        Property declaration or plain value to wrap.

    Returns
    -------
    Prop
        The existing declaration, or a new declaration wrapping the
        supplied value.
    """
    return value if isinstance(value, Prop) else Prop(value)


def _mode(value: object, mode: str) -> Prop:
    """
    Assign one visibility policy to an ordinary or decorated declaration.

    Parameters
    ----------
    value : object
        Value or property declaration to restrict.
    mode : str
        Visibility policy to apply to the property.

    Returns
    -------
    Prop
        A copy with the requested visibility mode and all compatible
        policies preserved.
    """
    prop = as_prop(value)
    if prop.mode or (mode == "always" and prop.remember):
        msg = "Inertia always, optional and deferred are mutually exclusive."
        raise ValueError(msg)
    return replace(prop, mode=mode)


def always(value: object) -> Prop:
    """
    Include this property even on partial visits that exclude its name.

    Parameters
    ----------
    value : object
        Public value, zero-argument provider or compatible declaration.

    Returns
    -------
    Prop
        A declaration that remains selected even when a partial visit
        excludes its path.

    Raises
    ------
    ValueError
        If the property already has a visibility policy or is marked once.
    """
    return _mode(value, "always")


def optional(value: object) -> Prop:
    """
    Include the property only when selected in a partial visit.

    Parameters
    ----------
    value : object
        Public value, zero-argument provider or compatible declaration.

    Returns
    -------
    Prop
        A declaration omitted from ordinary visits and evaluated only when
        a partial selection includes its path.

    Raises
    ------
    ValueError
        If another visibility policy is already set.
    """
    return _mode(value, "optional")


def defer(value: object, *, group: str = "default", rescue: bool = False) -> Prop:
    """
    Schedule a property for a deferred client reload.

    Parameters
    ----------
    value : object
        Property declaration, literal value or provider to evaluate later.
    group : str
        Name used by the client to request related properties together.
    rescue : bool
        Capture timeout and connection failures and report the omitted
        property in ``rescuedProps``.

    Returns
    -------
    Prop
        A property announced in the given reload group on full visits. A
        matching partial request resolves its value.

    Raises
    ------
    ValueError
        If the group name is invalid or a visibility policy is already
        set.
    """
    return replace(_mode(value, "deferred"), group=validate_name(group), rescue=rescue)


def once(
    value: object,
    *,
    key: str | None = None,
    expires_at: int | None = None,
    fresh: bool = False,
) -> Prop:
    """
    Let the client remember public data under a stable property key.

    Parameters
    ----------
    value : object
        Public value, provider or compatible declaration.
    key : str | None
        Client cache identity. Defaults to the dotted property path.
    expires_at : int | None
        Optional absolute expiry in milliseconds since the Unix epoch.
    fresh : bool
        Force a refresh even when the client reports a remembered value.

    Returns
    -------
    Prop
        A property that publishes its cache identity and expiry in
        ``onceProps``.

    Raises
    ------
    ValueError
        If the key or expiry is invalid, or the property is already
        remembered or always included.
    """
    prop = as_prop(value)
    if prop.remember or prop.mode == "always":
        msg = "An always or remembered property cannot be marked once."
        raise ValueError(msg)
    if key is not None:
        validate_name(key)
    if expires_at is not None and (type(expires_at) is not int or expires_at < 0):
        msg = "Inertia once expiry must be Unix milliseconds."
        raise ValueError(msg)
    return replace(prop, remember=True, key=key, expires_at=expires_at, fresh=fresh)


def _strategy(
    value: object,
    strategy: str,
    path: str | None,
    match_on: str | None,
) -> Prop:
    """
    Attach one consistent merge policy to the declaration.

    Parameters
    ----------
    value : object
        Property declaration or value to combine across visits.
    strategy : str
        Client merge strategy to advertise in the page metadata.
    path : str or None
        Nested collection to merge, or None for the entire property.
    match_on : str or None
        Field path that identifies each item in the collection.

    Returns
    -------
    Prop
        A copy with one merge instruction and its validated target and
        identity paths.
    """
    prop = as_prop(value)
    if prop.strategy:
        msg = "Inertia allows only one combination strategy per property."
        raise ValueError(msg)
    if path is not None:
        validate_name(path)
    if match_on is not None:
        validate_name(match_on)
    return replace(prop, strategy=strategy, path=path, match_on=match_on)


def merge(
    value: object,
    *,
    path: str | None = None,
    match_on: str | None = None,
    prepend: bool = False,
) -> Prop:
    """
    Append or prepend a collection, optionally matching items by identity.

    Parameters
    ----------
    value : object
        Collection, provider or property declaration to merge.
    path : str | None
        Optional dotted path to the target inside the resolved value.
    match_on : str | None
        Optional field path identifying each list item by a unique string
        or integer.
    prepend : bool
        Place incoming items before existing items instead of appending
        them.

    Returns
    -------
    Prop
        A declaration instructing the client to combine the selected
        collection with the previous value.

    Raises
    ------
    ValueError
        If the property has a merge strategy or a supplied path is
        invalid.
    """
    field = "prependProps" if prepend else "mergeProps"
    return _strategy(value, field, path, match_on)


def deep_merge(value: object, *, match_on: str | None = None) -> Prop:
    """
    Request a recursive client-side merge of the property.

    Parameters
    ----------
    value : object
        Public collection, provider or compatible property declaration.
    match_on : str | None
        Optional field path identifying items when the merge target is a
        list.

    Returns
    -------
    Prop
        A declaration that requests a recursive merge through
        ``deepMergeProps``.

    Raises
    ------
    ValueError
        If a strategy is already set or the identity path is invalid.
    """
    return _strategy(value, "deepMergeProps", None, match_on)


def scroll(
    value: object,
    *,
    page_name: str = "page",
    data_key: str = "data",
    match_on: str | None = None,
) -> Prop:
    """
    Adapt a native Paginator or cursor envelope for infinite scroll.

    Parameters
    ----------
    value : object
        Projected paginator, cursor envelope or provider returning either
        form.
    page_name : str
        Query parameter used to request another page.
    data_key : str
        Collection field in the returned page data.
    match_on : str | None
        Optional identity field for matching items across pages.

    Returns
    -------
    Prop
        A declaration that combines collection merging with navigation
        metadata for the selected page.

    Raises
    ------
    ValueError
        If the page or data key is invalid, the identity path is unsafe or
        another strategy is already set.
    """
    name = validate_name(page_name, path=False)
    target = validate_name(data_key, path=False)
    return replace(_strategy(value, "mergeProps", target, match_on), page_name=name)
