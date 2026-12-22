"""Select page properties before invoking any application code."""

from __future__ import annotations

from copy import replace
from dataclasses import dataclass
from inspect import isawaitable
from time import time_ns
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping
    from orionis.http.payload.estructures.headers import Headers

_MAX_FIELDS = 128
"""Maximum number of comma-separated entries in one selector."""
_MAX_DEPTH = 16
"""Maximum number of segments in a dotted property path."""
_MAX_BYTES = 8192
"""Combined UTF-8 byte limit for the Inertia header values."""
_MAX_PROPS = 100_000
"""Maximum number of leaf declarations on a page."""
_RESERVED = frozenset(("", "__proto__", "constructor", "prototype"))
"""Path segments forbidden during property selection and assignment."""
_PREFIX = "x-inertia-"
"""Header prefix stripped before reading the visit selectors."""


class InvalidSelector(ValueError):
    """Signal an invalid client selection before evaluating any properties."""


def _name(value: str, *, path: bool = True) -> str:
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


def _prop(value: object) -> Prop:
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
    prop = _prop(value)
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
    return replace(_mode(value, "deferred"), group=_name(group), rescue=rescue)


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
    prop = _prop(value)
    if prop.remember or prop.mode == "always":
        msg = "An always or remembered property cannot be marked once."
        raise ValueError(msg)
    if key is not None:
        _name(key)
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
    prop = _prop(value)
    if prop.strategy:
        msg = "Inertia allows only one combination strategy per property."
        raise ValueError(msg)
    if path is not None:
        _name(path)
    if match_on is not None:
        _name(match_on)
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
    name = _name(page_name, path=False)
    target = _name(data_key, path=False)
    return replace(_strategy(value, "mergeProps", target, match_on), page_name=name)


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
        return {_name(key.strip()) for key in raw.split(",")}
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


def _covers(keys: set[str], name: str) -> bool:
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


class _Selection:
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
        selected = not self.only or name in self.branches or _covers(self.only, name)
        return selected and not _covers(self.exclude, name)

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


def _leaves(
    group: Mapping[str, object],
    prefix: str = "",
) -> Iterator[tuple[str, Prop]]:
    """
    Expand declared subtrees without evaluating application providers.

    Parameters
    ----------
    group : Mapping[str, object]
        Mapping of page and shared property declarations.
    prefix : str, optional
        Dotted path of the enclosing group.

    Yields
    ------
    tuple[str, Prop]
        The complete dotted path and its unevaluated declaration.
    """
    for key, value in group.items():
        path = _name(prefix + _name(key))
        if type(value) is dict and value:
            yield from _leaves(value, path + ".")
        else:
            yield path, _prop(value)


def _claim_branches(
    path: str,
    leaves: dict[str, Prop],
    branches: set[str],
) -> None:
    """Reserve each ancestor and reject declarations beneath a scalar leaf.

    Parameters
    ----------
    path : str
        Dotted name of the new property.
    leaves : dict[str, Prop]
        Properties already registered.
    branches : set[str]
        Paths that must remain available for nested properties.

    Returns
    -------
    None
        Register ancestors in the supplied set of branches.
    """
    ancestor = path.rpartition(".")[0]
    while ancestor:
        if ancestor in leaves:
            msg = "A scalar Inertia property cannot also have children."
            raise ValueError(msg)
        branches.add(ancestor)
        ancestor = ancestor.rpartition(".")[0]


def _definitions(values: Mapping[str, object]) -> dict[str, Prop]:
    """
    Validate the declaration tree before evaluating any application code.

    Parameters
    ----------
    values : Mapping[str, object]
        Combined page and shared property definitions.

    Returns
    -------
    dict[str, Prop]
        The leaf declarations indexed by their validated dotted paths.
    """
    leaves: dict[str, Prop] = {}
    branches: set[str] = set()
    remembered: set[str] = set()

    for path, prop in _leaves(values):
        if path in leaves or path in branches:
            msg = "Conflicting Inertia property paths."
            raise ValueError(msg)
        _claim_branches(path, leaves, branches)
        if prop.remember:
            identity = prop.key or path
            if identity in remembered:
                msg = "Duplicate Inertia once key."
                raise ValueError(msg)
            remembered.add(identity)
        leaves[path] = prop
        if len(leaves) > _MAX_PROPS:
            msg = "Too many Inertia properties."
            raise ValueError(msg)
    return leaves


def _assign(target: dict, name: str, value: object) -> None:
    """
    Reconstruct selected paths without assigning through object attributes.

    Parameters
    ----------
    target : dict
        Destination mapping for the selected properties.
    name : str
        Dotted name of the current property.
    value : object
        Resolved public value to store at the specified path.

    Returns
    -------
    None
        The selected value is stored in the target mapping at the supplied
        dotted path.
    """
    parts = name.split(".")
    for branch in parts[:-1]:
        target = target.setdefault(branch, {})
    target[parts[-1]] = value


def _field(data: object, path: str) -> object:
    """
    Look up an explicitly declared merge path in public DTOs.

    Parameters
    ----------
    data : object
        Public property value returned by the provider.
    path : str
        Dotted field path used for merging or matching.

    Returns
    -------
    object
        The value reached by following the declared dictionary keys.
    """
    for item in path.split("."):
        if type(data) is not dict or item not in data:
            msg = "Declared Inertia merge or identity path is missing."
            raise ValueError(msg)
        data = data[item]
    return data


def _validate_merge(prop: Prop, data: object) -> None:
    """
    Check merge targets before emitting any instructions to the client.

    Parameters
    ----------
    prop : Prop
        Property declaration and its combination or delivery policy.
    data : object
        Public property value returned by the provider.

    Returns
    -------
    None
        A valid collection and its item identities are left unchanged.
    """
    target = _field(data, prop.path) if prop.path else data
    if type(target) not in (list, dict):
        msg = "An Inertia merge target must be a collection or object."
        raise TypeError(msg)
    if prop.match_on:
        if not isinstance(target, list):
            msg = "Inertia matching requires a list."
            raise TypeError(msg)
        identities = set()
        for row in target:
            identity = _field(row, prop.match_on)
            if type(identity) not in (int, str) or identity in identities:
                msg = "Inertia matching needs unique scalar identities in the batch."
                raise ValueError(msg)
            identities.add(identity)


def _merge_metadata(
    meta: dict,
    prop: Prop,
    name: str,
    select: _Selection,
) -> None:
    """
    Publish client-side instructions unless the root was explicitly reset.

    Parameters
    ----------
    meta : dict
        Page metadata to update with client instructions.
    prop : Prop
        Property declaration and its combination or delivery policy.
    name : str
        Dotted name of the current property.
    select : _Selection
        Selection and reset rules from the current visit.

    Returns
    -------
    None
        The supplied metadata receives applicable merge paths and identity
        fields.
    """
    if not prop.strategy or _covers(select.reset, name):
        return
    target = f"{name}.{prop.path}" if prop.path else name
    field = "prependProps" if select.prepend and prop.page_name else prop.strategy
    meta.setdefault(field, []).append(target)
    if prop.match_on:
        meta.setdefault("matchPropsOn", []).append(f"{target}.{prop.match_on}")


def _skip(
    meta: dict,
    prop: Prop,
    name: str,
    select: _Selection,
) -> bool:
    """
    Announce once and deferred properties independently of returned values.

    Parameters
    ----------
    meta : dict
        Page metadata to update with client instructions.
    prop : Prop
        Property declaration and its combination or delivery policy.
    name : str
        Dotted name of the current property.
    select : _Selection
        Selection and reset rules from the current visit.

    Returns
    -------
    bool
        True when selection, client reuse or deferred loading avoids
        evaluating this value on the current visit.
    """
    if not select.includes(name, prop):
        return True
    if prop.remember:
        key = prop.key or name
        meta.setdefault("onceProps", {})[key] = {
            "prop": name,
            "expiresAt": prop.expires_at,
        }
        if select.remembers(key, prop):
            return True
    if prop.group and not select.partial:
        meta.setdefault("deferredProps", {}).setdefault(prop.group, []).append(name)
        _merge_metadata(meta, prop, name, select)
        return True
    return False


async def _evaluate(value: object) -> object:
    """
    Invoke a selected zero-argument provider once in the owning task.

    Parameters
    ----------
    value : object
        Literal property value or zero-argument provider.

    Returns
    -------
    object
        The literal value or the provider result after awaiting it when
        needed.
    """
    if isinstance(value, type):
        msg = "Inertia properties must not invoke classes."
        raise TypeError(msg)
    if not callable(value):
        return value
    result = value()
    return await result if isawaitable(result) else result


async def resolve_props(
    component: str,
    props: Mapping[str, object],
    headers: Mapping[str, str] | Headers,
    *,
    shared_keys: Iterable[str] = (),
) -> tuple[dict[str, object], dict[str, object]]:
    """
    Resolve the public properties and associated page metadata.

    Parameters
    ----------
    component : str
        Final component after authorization.
    props : Mapping
        Combined declaration tree, including shared and always properties.
    headers : Mapping or Headers
        Navigation headers, or an empty mapping for ordinary document visits.
    shared_keys : Iterable[str]
        Unique root names to preserve on instant visits.

    Returns
    -------
    tuple[dict, dict]
        Selected property values and metadata for the root of the page.

    Raises
    ------
    InvalidSelector
        If the client selection is malformed or unbounded.
    ValueError
        If declaration paths, identities or merge policies conflict.
    """
    select = _Selection(component, headers)
    roots = list(dict.fromkeys(_name(key).partition(".")[0] for key in shared_keys))
    meta: dict = {"sharedProps": roots} if roots else {}
    values = {}
    for name, prop in _definitions(props).items():
        if _skip(meta, prop, name, select):
            continue
        try:
            data = await _evaluate(prop.value)
        except (TimeoutError, ConnectionError) as exc:
            if not prop.rescue:
                raise
            from orionis.failure.runtime import capture  # noqa: PLC0415

            await capture(exc, flow="http", phase="inertia.deferred", expected=True)
            meta.setdefault("rescuedProps", []).append(name)
            continue
        if prop.page_name:
            from orionis.inertia.pagination import project_scroll  # noqa: PLC0415

            data, pagination = project_scroll(
                data,
                page_name=prop.page_name,
                data_key=prop.path or "data",
                reset=_covers(select.reset, name),
            )
            meta.setdefault("scrollProps", {})[name] = pagination
        if prop.strategy:
            _validate_merge(prop, data)
            _merge_metadata(meta, prop, name, select)
        _assign(values, name, data)
    return values, meta
