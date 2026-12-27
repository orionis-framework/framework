# ruff: noqa: ANN401, PLR0911, PLC0415
"""Encode and decode cache values with the configured serialization format."""

from __future__ import annotations
import base64
import datetime as dt
import decimal
import enum
import json
import secrets
import sys
import uuid
from pathlib import Path
from pkgutil import resolve_name
from time import sleep
from typing import TYPE_CHECKING, Any
from zoneinfo import ZoneInfo
import msgspec.json as _msgjson
from orionis.support.types.sentinel import _MISSING_TYPE, MISSING

if TYPE_CHECKING:
    from collections.abc import Callable

# Keys for type-discriminated payloads in the encoder output
_TK: str = "__type__"
"""Keys for type-discriminated payloads in the encoder output."""
_VK: str = "__value__"
"""Vk identifier: ``__value__``."""

_WINDOWS_REPLACE_ERRORS = frozenset({5, 32, 33})
"""Identify Windows access, sharing and lock violations during replacement."""
_REPLACE_ATTEMPTS = 6
"""Limit replacement to one immediate attempt and five retries."""


def _replace_artifact(staged: Path, target: Path) -> None:
    """Publish a staged artifact despite short-lived Windows file locks.

    Parameters
    ----------
    staged : pathlib.Path
        Closed file containing the encoded artifact.
    target : pathlib.Path
        Destination in the same directory.

    Returns
    -------
    None
        Replace the destination atomically without removing it first.

    Raises
    ------
    OSError
        If replacement fails permanently or the lock persists.
    """
    for attempt in range(_REPLACE_ATTEMPTS):
        try:
            staged.replace(target)
        except PermissionError as error:
            retryable = getattr(error, "winerror", None) in _WINDOWS_REPLACE_ERRORS
            if not retryable or attempt == _REPLACE_ATTEMPTS - 1:
                raise
            from orionis.failure.runtime import capture_nowait

            capture_nowait(
                error,
                flow="cache",
                phase="retry",
                expected=True,
                operation="serializer.write",
                metadata={"attempt": attempt + 1},
            )
            sleep(0.005 * 2**attempt)
        else:
            return


def _identity(o: Any) -> Any:
    """
    Return *o* unchanged.

    Used as the encoder for primitive types (``str``, ``int``, ``float``,
    ``bool``, ``None``) that need no transformation before JSON serialisation.

    Parameters
    ----------
    o : typing.Any
        Value to pass through.

    Returns
    -------
    typing.Any
        The same object *o*, unmodified.
    """
    return o


def _encode_temporal(value: dt.datetime | dt.time) -> dict[str, Any]:
    """
    Encode a datetime or time with its timezone and fold.

    Parameters
    ----------
    value : datetime.datetime or datetime.time
        Calendar value to persist.

    Returns
    -------
    dict[str, typing.Any]
        Tagged ISO value with its IANA zone when known and its fold when set.
    """
    encoded: dict[str, Any] = {
        _TK: "datetime" if isinstance(value, dt.datetime) else "time",
        _VK: value.isoformat(),
    }
    if isinstance(value.tzinfo, ZoneInfo) and value.tzinfo.key is not None:
        encoded["timezone"] = value.tzinfo.key
    if value.fold:
        encoded["fold"] = value.fold
    return encoded


def _encode_subclass(obj: Any, t: type) -> Any:
    """
    Encode subclass instances not covered by the exact-type dispatch table.

    Parameters
    ----------
    obj : typing.Any
        Object whose type is not present in ``_ENCODE_EXACT``.
    t : type
        ``type(obj)``, passed by the caller to avoid recomputing it.

    Returns
    -------
    typing.Any
        JSON-compatible representation with deterministic ordering for sets.

    Raises
    ------
    TypeError
        If *obj* does not match any supported subclass or singleton.
    """
    # Preserve datetime-before-date precedence for subclasses.
    for base in (Path, dt.datetime, dt.date, dt.time):
        if isinstance(obj, base):
            return _ENCODE_EXACT[base](obj)
    # dict/list subclasses: OrderedDict, defaultdict, UserList, etc.
    if isinstance(obj, dict):
        return {k: _encode(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_encode(v) for v in obj]
    # Remaining subclasses and special singletons
    if isinstance(obj, type):
        return {
            _TK: "type",
            _VK: f"{obj.__module__}.{obj.__qualname__}",
        }
    if obj is MISSING or isinstance(obj, _MISSING_TYPE):
        return {
            _TK: "missing",
            _VK: None,
        }
    for base in (tuple, frozenset, set):
        if isinstance(obj, base):
            items = [_encode(v) for v in obj]
            return {
                _TK: base.__name__,
                _VK: items if base is tuple else sorted(items, key=_msgjson.encode),
            }
    if isinstance(obj, enum.Enum):
        et = type(obj)
        class_path = f"{et.__module__}.{et.__qualname__}"
        return {
            _TK: "enum",
            _VK: {"class": class_path, "value": _encode(obj.value)},
        }
    error_msg = f"Unsupported type for serialization: {t}"
    raise TypeError(error_msg)


# Map supported types to their encoder functions.
_ENCODE_EXACT: dict[type, Callable[[Any], Any]] = {
    str: _identity,
    int: _identity,
    float: _identity,
    bool: _identity,
    type(None): _identity,
    Path: lambda o: {
        _TK: "path",
        _VK: str(o),
    },
    bytes: lambda o: {
        _TK: "bytes",
        _VK: base64.b64encode(o).decode(),
    },
    dt.datetime: _encode_temporal,
    dt.date: lambda o: {
        _TK: "date",
        _VK: o.isoformat(),
    },
    dt.time: _encode_temporal,
    dt.timedelta: lambda o: {
        _TK: "timedelta",
        _VK: {"days": o.days, "seconds": o.seconds, "microseconds": o.microseconds},
    },
    decimal.Decimal: lambda o: {
        _TK: "decimal",
        _VK: str(o),
    },
    uuid.UUID: lambda o: {
        _TK: "uuid",
        _VK: str(o),
    },
    complex: lambda o: {
        _TK: "complex",
        _VK: {"real": o.real, "imag": o.imag},
    },
}
"""Map supported types to their encoder functions."""


def _encode(obj: Any) -> Any:
    """
    Encode a Python object into a JSON-compatible structure.

    Dispatch to ``_ENCODE_EXACT`` for known types via O(1) hash lookup;
    fall back to fast-path dict/list handling, then ``_encode_subclass``
    for all remaining cases.

    Parameters
    ----------
    obj : typing.Any
        The Python object to encode.

    Returns
    -------
    typing.Any
        A JSON-serialisable representation of *obj*.

    Raises
    ------
    TypeError
        If *obj* is of an unsupported type.
    """
    t = type(obj)
    handler = _ENCODE_EXACT.get(t)
    if handler is not None:
        return handler(obj)
    # Fast-path for the two dominant exact collection types
    if t is dict:
        return {k: _encode(v) for k, v in obj.items()}
    if t is list:
        return [_encode(v) for v in obj]
    # Delegate all subclass/singleton cases to keep cognitive complexity low
    return _encode_subclass(obj, t)


def _dec_missing(_: Any) -> Any:
    """
    Return the singleton marker for missing values.

    Parameters
    ----------
    _ : typing.Any
        Ignored encoded payload.

    Returns
    -------
    typing.Any
        The ``MISSING`` sentinel.
    """
    return MISSING


def _dec_type(val: str) -> Any:
    """
    Resolve a dotted class path to the corresponding type object.

    Parameters
    ----------
    val : str
        Fully qualified class name, e.g. ``"module.submodule.ClassName"``.

    Returns
    -------
    typing.Any
        The class object referenced by *val*.
    """
    module_name, _, attribute = val.rpartition(".")
    module = sys.modules.get(module_name)
    if module is not None:
        return getattr(module, attribute)
    return resolve_name(val)


def _dec_enum(val: dict) -> Any:
    """
    Reconstruct an enum member from its serialized class path and value.

    Parameters
    ----------
    val : dict
        Mapping with ``"class"`` (dotted class path) and ``"value"`` keys.

    Returns
    -------
    typing.Any
        The enum member corresponding to the encoded value.
    """
    return _dec_type(val["class"])(_decode(val["value"]))


def _dec_timedelta(v: Any) -> dt.timedelta:
    """
    Decode a mapping into a ``datetime.timedelta``.

    Parameters
    ----------
    v : typing.Any
        Mapping of timedelta constructor fields.

    Returns
    -------
    datetime.timedelta
        Decoded time delta value.
    """
    return dt.timedelta(**v)


def _dec_tuple(v: Any) -> tuple:
    """
    Decode an iterable payload into a tuple.

    Parameters
    ----------
    v : typing.Any
        Encoded iterable of tuple elements.

    Returns
    -------
    tuple
        Tuple with recursively decoded elements.
    """
    return tuple(_decode(x) for x in v)


def _dec_set(v: Any) -> set:
    """
    Decode an iterable payload into a set.

    Parameters
    ----------
    v : typing.Any
        Encoded iterable of set elements.

    Returns
    -------
    set
        Set with recursively decoded elements.
    """
    return {_decode(x) for x in v}


def _dec_frozenset(v: Any) -> frozenset:
    """
    Decode an iterable payload into a frozenset.

    Parameters
    ----------
    v : typing.Any
        Encoded iterable of frozenset elements.

    Returns
    -------
    frozenset
        Frozen set with recursively decoded elements.
    """
    return frozenset(_decode(x) for x in v)


def _dec_complex(v: Any) -> complex:
    """
    Decode a mapping payload into a complex number.

    Parameters
    ----------
    v : typing.Any
        Mapping with ``real`` and ``imag`` components.

    Returns
    -------
    complex
        Decoded complex value.
    """
    return complex(v["real"], v["imag"])


# Dispatch table: keyed by the type string written by the encoder.
_DECODE_DISPATCH: dict[str, Callable[[Any], Any]] = {
    "missing": _dec_missing,
    "path": Path,
    "bytes": base64.b64decode,
    "datetime": dt.datetime.fromisoformat,
    "date": dt.date.fromisoformat,
    "time": dt.time.fromisoformat,
    "timedelta": _dec_timedelta,
    "decimal": decimal.Decimal,
    "uuid": uuid.UUID,
    "tuple": _dec_tuple,
    "set": _dec_set,
    "frozenset": _dec_frozenset,
    "complex": _dec_complex,
    "type": _dec_type,
    "enum": _dec_enum,
}
"""Dispatch table: keyed by the type string written by the encoder."""


def _decode(obj: Any) -> Any:
    """
    Restore Python values from a typed cache payload.

    Parameters
    ----------
    obj : typing.Any
        Value produced by the serializer, including nested lists and mappings.

    Returns
    -------
    typing.Any
        Decoded value, including the original IANA timezone and fold when stored.

    Raises
    ------
    ValueError
        If a type tag is unknown or a temporal value is malformed.
    zoneinfo.ZoneInfoNotFoundError
        If the stored timezone is absent from the installed IANA database.
    """
    if type(obj) is list:
        return [_decode(v) for v in obj]
    if type(obj) is not dict:
        return obj
    if _TK not in obj:
        return {k: _decode(v) for k, v in obj.items()}

    handler = _DECODE_DISPATCH.get(obj[_TK])
    if handler is None:
        error_msg = f"Unknown serialized type: {obj[_TK]}"
        raise ValueError(error_msg)
    value = handler(obj[_VK])
    if isinstance(value, (dt.datetime, dt.time)) and (
        "timezone" in obj or "fold" in obj
    ):
        zone = ZoneInfo(obj["timezone"]) if "timezone" in obj else value.tzinfo
        return value.replace(tzinfo=zone, fold=obj.get("fold", 0))
    return value


class Serializer:
    """
    Encode and restore typed cache values.

    Preserve named timezones and folds when serializing datetimes and times.
    """

    @staticmethod
    def equivalent(left: Any, right: Any) -> bool:
        """
        Compare two values using their persisted representations.

        Parameters
        ----------
        left : typing.Any
            First cache value.
        right : typing.Any
            Second cache value.

        Returns
        -------
        bool
            Whether the encoded fields match, including named timezones and folds.

        Raises
        ------
        TypeError
            If either value contains an unsupported type.
        """
        return _encode(left) == _encode(right)

    @staticmethod
    def dumps(data: Any, indent: int | None = None) -> str:
        """
        Serialize an object to a JSON-formatted string.

        Parameters
        ----------
        data : typing.Any
            The object to serialize.
        indent : int or None, optional
            Number of spaces for indentation in the output JSON string.

        Returns
        -------
        str
            The JSON-formatted string representing the serialized object.
        """
        encoded = _encode(data)
        if indent is not None:
            return json.dumps(encoded, indent=indent, separators=(",", ":"))
        return _msgjson.encode(encoded).decode()

    @staticmethod
    def loads(raw: str | bytes) -> Any:
        """
        Deserialize a JSON-formatted string to a Python object.

        Parameters
        ----------
        raw : str or bytes
            JSON-formatted string to deserialize.

        Returns
        -------
        typing.Any
            The deserialized Python object.
        """
        return _decode(_msgjson.decode(raw))

    @staticmethod
    def dumpToFile(data: Any, file_path: Path) -> None:
        """
        Write serialized data to a file atomically.

        Parameters
        ----------
        data : typing.Any
            The object to serialize and write.
        file_path : pathlib.Path
            The file path where the serialized data will be written.

        Returns
        -------
        None
            This method does not return a value.

        Raises
        ------
        OSError
            If the payload cannot be staged or renamed into place.
        """
        # Stage in a unique sibling so concurrent writers never share it
        tmp_file = file_path.with_name(
            f"{file_path.name}.{secrets.token_hex(8)}.tmp",
        )
        try:
            tmp_file.write_bytes(_msgjson.encode(_encode(data)))
            _replace_artifact(tmp_file, file_path)
        except OSError:
            try:
                tmp_file.unlink(missing_ok=True)
            except OSError as cleanup_error:
                from orionis.failure.runtime import capture_nowait

                capture_nowait(
                    cleanup_error,
                    flow="cache",
                    phase="cleanup",
                    operation="serializer.write",
                )
            raise

    @staticmethod
    def loadFromFile(file_path: Path) -> Any:
        """
        Load and deserialize data from a file.

        Parameters
        ----------
        file_path : pathlib.Path
            Path to the file from which to load and deserialize data.

        Returns
        -------
        typing.Any
            The deserialized Python object, or None if the file does not exist or is
            empty.
        """
        # Read the file and handle a missing path below.
        try:
            content = file_path.read_bytes()
        except FileNotFoundError:
            return None
        except OSError as error:
            from orionis.failure.runtime import capture_nowait

            capture_nowait(
                error,
                flow="cache",
                phase="read",
                operation="serializer.read",
            )
            return None
        if not content:
            return None
        return _decode(_msgjson.decode(content))
