"""Resolve selected page properties and their client metadata."""

from __future__ import annotations

from inspect import isawaitable
from typing import TYPE_CHECKING

from orionis.inertia.properties.declarations import Prop, as_prop, validate_name
from orionis.inertia.properties.selection import Selection, covers

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping
    from orionis.http.payload.estructures.headers import Headers

_MAX_PROPS = 100_000
"""Maximum number of leaf declarations on a page."""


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
        path = validate_name(prefix + validate_name(key))
        if type(value) is dict and value:
            yield from _leaves(value, path + ".")
        else:
            yield path, as_prop(value)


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
    select: Selection,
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
    select : Selection
        Selection and reset rules from the current visit.

    Returns
    -------
    None
        The supplied metadata receives applicable merge paths and identity
        fields.
    """
    if not prop.strategy or covers(select.reset, name):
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
    select: Selection,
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
    select : Selection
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
    select = Selection(component, headers)
    roots = list(
        dict.fromkeys(validate_name(key).partition(".")[0] for key in shared_keys),
    )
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
            from orionis.inertia.properties.pagination import project_scroll  # noqa: PLC0415

            data, pagination = project_scroll(
                data,
                page_name=prop.page_name,
                data_key=prop.path or "data",
                reset=covers(select.reset, name),
            )
            meta.setdefault("scrollProps", {})[name] = pagination
        if prop.strategy:
            _validate_merge(prop, data)
            _merge_metadata(meta, prop, name, select)
        _assign(values, name, data)
    return values, meta
