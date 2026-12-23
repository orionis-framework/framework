"""Encode the same finite, public JSON tree for navigation, HTML and SSR."""

from __future__ import annotations

import math
import msgspec

_MAX_SAFE_INTEGER = (1 << 53) - 1
"""Largest integer safely represented by a JavaScript Number."""
_MAX_DEPTH = 64
"""Maximum number of containers on the active traversal path."""
_MAX_NODES = 100_000
"""Maximum number of values visited while encoding a page."""
_UNSAFE_KEYS = frozenset(("__proto__", "constructor", "prototype"))
"""Object keys that could alter a JavaScript prototype."""


class _Tree:
    """Validate before encoding and bound work even for repeated subtrees."""

    __slots__ = ("active", "big", "budget", "remaining")
    """Per-page counters, active containers and integer policy."""

    def __init__(self, budget: int, *, big: bool) -> None:
        """
        Allocate per-encoding traversal state with no shared mutable state.

        Parameters
        ----------
        budget : int
            Initial work allowance derived from the byte limit.
        big : bool
            Allow integers outside the safe JavaScript range.

        Returns
        -------
        None
            The instance is ready to validate one page.
        """
        self.active: set[int] = set()
        """Identities of containers on the current traversal path."""
        self.big = big
        """Whether to encode large integers with the BigInt marker."""
        self.budget = budget
        """Remaining work allowance before the final UTF-8 size check."""
        self.remaining = _MAX_NODES
        """Number of additional values the serializer may visit."""

    def visit(self, value: object) -> object:
        """
        Accept only exact JSON types and explicitly marked large integers.

        Parameters
        ----------
        value : object
            Public value to validate and project into JSON.

        Returns
        -------
        object
            The validated scalar, BigInt marker or projected container.
        """
        self.remaining -= 1
        self.budget -= 1
        if self.remaining < 0 or self.budget < 0:
            msg = "Inertia page exceeds the serialization budget."
            raise ValueError(msg)
        if value is None or type(value) is bool:
            return value
        if type(value) is str:
            self.budget -= len(value)
            return value
        if type(value) is int:
            if -_MAX_SAFE_INTEGER <= value <= _MAX_SAFE_INTEGER:
                return value
            if not self.big:
                msg = "Unsafe Inertia integer. Project to text or enable BigInt."
                raise ValueError(msg)
            digits = str(value)
            self.budget -= len(digits)
            return {"$bigint": digits}
        if type(value) is float:
            if not math.isfinite(value):
                msg = "Non-finite number in Inertia page."
                raise ValueError(msg)
            return value
        if type(value) is not list and type(value) is not dict:
            msg = "Inertia requires explicit JSON projection for non-JSON values."
            raise TypeError(msg)
        return self.container(value)

    def container(self, value: list | dict) -> list | dict:
        """
        Reject unsafe keys, circular references and deeply nested data.

        Parameters
        ----------
        value : list or dict
            JSON array or object validated by the visitor.

        Returns
        -------
        list or dict
            A new container with recursively validated children.
        """
        ref = id(value)
        if ref in self.active or len(self.active) >= _MAX_DEPTH:
            msg = "Inertia page is cyclic or too deeply nested."
            raise ValueError(msg)
        self.active.add(ref)
        if isinstance(value, list):
            result = [self.visit(element) for element in value]
        else:
            result = {}
            for name, item in value.items():
                if type(name) is not str:
                    msg = "Inertia object keys must be strings."
                    raise TypeError(msg)
                if name in _UNSAFE_KEYS or (self.big and name == "$bigint"):
                    msg = "Reserved key in Inertia page."
                    raise ValueError(msg)
                self.budget -= len(name)
                result[name] = self.visit(item)
        self.active.remove(ref)
        return result


def encode_page(
    page: dict[str, object],
    *,
    max_bytes: int = 1_048_576,
    preserve_big_integers: bool = False,
) -> bytes:
    """
    Encode a public Page with strict JSON types and resource limits.

    Parameters
    ----------
    page : dict
        Authorized data projected by the application.
    max_bytes : int
        Maximum size of the encoded representation.
    preserve_big_integers : bool
        Enable the Inertia BigInt marker for values outside the JS safe range.

    Returns
    -------
    bytes
        Compact UTF-8 JSON for this page.

    Raises
    ------
    TypeError
        If an opaque value or non-string key occurs.
    ValueError
        If the representation is unsafe or exceeds a configured limit.
    """
    if type(page) is not dict:
        msg = "An Inertia page must be an object."
        raise TypeError(msg)
    if "preserveBigIntegers" in page:
        msg = "The serializer owns the preserveBigIntegers flag."
        raise ValueError(msg)
    if preserve_big_integers:
        page = {**page, "preserveBigIntegers": True}
    tree = _Tree(max_bytes, big=preserve_big_integers)
    value = tree.visit(page)
    if tree.budget < 0:
        msg = "Inertia page exceeds the serialization budget."
        raise ValueError(msg)
    payload = msgspec.json.encode(value)
    if len(payload) > max_bytes:
        msg = "Encoded Inertia page exceeds max_page_bytes."
        raise ValueError(msg)
    return payload
