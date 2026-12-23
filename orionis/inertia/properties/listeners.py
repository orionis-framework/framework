"""Declare Live page listeners without opening or authorizing a transport."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from orionis.inertia.rendering.serialization import encode_page

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

_MAX_DEPTH = 64
"""Maximum nesting depth for live property declarations."""


@dataclass(slots=True, frozen=True)
class Live:
    """Pair a property declaration with its public listener metadata."""

    value: object
    """Underlying page property or provider used for normal visits."""
    listeners: tuple[dict, ...]
    """Public channel and event declarations sent to the browser."""
    throttle: int | None
    """Optional interval in milliseconds between client reloads."""


def _identifier(name: object) -> bool:
    """
    Reject empty, padded and control-bearing channel identifiers.

    Parameters
    ----------
    name : object
        Candidate channel name, event name, channel type or socket ID.

    Returns
    -------
    bool
        True for a nonempty printable name without surrounding whitespace.
    """
    return (
        isinstance(name, str)
        and bool(name)
        and name.strip() == name
        and name.isprintable()
    )


def live(
    value: object,
    *,
    listeners: Sequence[Mapping],
    throttle: int | None = None,
) -> Live:
    """
    Declare events that can refresh a property through the client transport.

    Parameters
    ----------
    value : object
        Property declaration or value to update after an event.
    listeners : collections.abc.Sequence[collections.abc.Mapping]
        Channel descriptors and the event names to observe on each
        channel.
    throttle : int | None
        Minimum interval in milliseconds between reloads, or None to use
        the client default.

    Returns
    -------
    Live
        A declaration pairing the property with its validated listener
        metadata. The transport remains responsible for authorizing
        subscriptions.

    Raises
    ------
    ValueError
        If the throttle is invalid or a declared channel or event list is
        malformed.
    """
    if not listeners or (
        throttle is not None and (type(throttle) is not int or throttle < 0)
    ):
        message = "Live requires listeners and an optional nonnegative throttle."
        raise ValueError(message)
    validated = []
    for listener in listeners:
        channel, events = listener["channel"], listener["events"]
        if (
            not isinstance(channel, dict)
            or not _identifier(channel.get("name"))
            or not _identifier(channel.get("type", "public"))
            or not isinstance(channel.get("params", {}), dict)
            or channel.keys() - {"type", "name", "params"}
            or not isinstance(events, (tuple, list))
            or not events
            or not all(map(_identifier, events))
        ):
            message = "Expected a named Live channel and a list of event names."
            raise ValueError(message)
        validated.append({"channel": dict(channel), "events": list(events)})
    return Live(value, tuple(validated), throttle)


def extract_live(values: dict) -> dict:
    """
    Separate listener metadata from the per-visit prop definitions.

    Parameters
    ----------
    values : dict
        Per-visit property mapping. Live declarations are replaced in
        place by their underlying values.

    Returns
    -------
    dict
        Listener metadata indexed by dotted property paths under
        ``liveProps``, or an empty dictionary when no listeners are
        declared.
    """
    metadata = {}
    remaining = 100_000

    def visit(group: dict, prefix: str, depth: int) -> None:
        """
        Unwrap nested mappings without modifying shared definitions.

        Parameters
        ----------
        group : dict
            Nested listener definitions at this level.
        prefix : str
            Dotted path of the enclosing group.
        depth : int
            Current nesting level of the listener definitions.

        Returns
        -------
        None
            The traversal updates the current group and collects listeners for
            the enclosing page.
        """
        nonlocal remaining
        remaining -= len(group)
        if depth > _MAX_DEPTH or remaining < 0:
            message = "Live definitions exceed the page traversal budget."
            raise ValueError(message)
        for key, prop in group.items():
            name = prefix + key
            if isinstance(prop, Live):
                descriptor: dict[str, object] = {"listeners": list(prop.listeners)}
                if prop.throttle is not None:
                    descriptor["throttle"] = prop.throttle
                metadata[name] = descriptor
                group[key] = prop.value
            elif isinstance(prop, dict):
                group[key] = prop.copy()
                visit(group[key], f"{name}.", depth + 1)

    visit(values, "", 0)
    return {"liveProps": metadata} if metadata else {}


def event_payload(
    event: str,
    *,
    props: Mapping[str, object],
    socket_id: str | None = None,
) -> dict:
    """
    Build an event for an already authorized recipient set using public DTOs.

    Parameters
    ----------
    event : str
        Public event name matching a listener declaration.
    props : Mapping[str, object]
        Public values authorized for every recipient of this event.
    socket_id : str | None
        Optional connection ID used by the client to ignore its own
        updates.

    Returns
    -------
    dict
        A JSON-compatible ``__inertia`` envelope with the event name,
        projected values and optional sender ID.
    """
    if not _identifier(event) or (socket_id is not None and not _identifier(socket_id)):
        message = "Invalid Live event or socket identifier."
        raise ValueError(message)
    body = {"event": event, "props": dict(props)}
    if socket_id is not None:
        body["socketId"] = socket_id
    result: dict[str, object] = {"__inertia": body}
    encode_page(result)
    return result
