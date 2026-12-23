"""Declare field conversion markers and documentation metadata."""

from __future__ import annotations
from dataclasses import dataclass
from orionis.schemas.meta.document import DocumentMetadata
from orionis.schemas.meta.validation import ValidationMetadata


@dataclass(frozen=True)
class Coerce(ValidationMetadata):
    """
    Convert a field to its declared type before validating its constraints.

    Conversion follows the native non-strict conversion rules. On collections
    and nested schemas, the marker also applies to their values and fields;
    dictionary keys remain strict. Unmarked siblings are unaffected.

    Invalid input is reported through the normal validation errors rather
    than replaced with a default. Direct construction does not run coercion.
    """

    # On CPython 3.14.4, slots=True leaves the frozen setter bound to the
    # original class. Declare empty slots here to preserve class identity.
    __slots__ = ()
    """Keep the conversion marker stateless."""

    def __setstate__(self, state: object) -> None:
        """Accept the empty field list saved by earlier slotted dataclasses.

        Parameters
        ----------
        state : object
            Serialized field values from an earlier marker.

        Returns
        -------
        None
            Leave the marker stateless.

        Raises
        ------
        ValueError
            If the state differs from the original empty list.
        """
        if not isinstance(state, list) or state:
            message = "Coerce cannot restore nonempty or invalid field data."
            raise ValueError(message)


@dataclass(frozen=True, slots=True)
class Title(DocumentMetadata):
    """
    Provide a human-readable title for the field in JSON Schema / OpenAPI.

    Attributes
    ----------
    value : str
        The field title shown in generated schema output.
    """

    value: str


@dataclass(frozen=True, slots=True)
class Description(DocumentMetadata):
    """
    Provide a human-readable description for the field in JSON Schema / OpenAPI.

    Attributes
    ----------
    value : str
        The field description shown in generated schema output.
    """

    value: str


@dataclass(frozen=True, slots=True)
class Examples(DocumentMetadata):
    """
    Provide example values for the field in JSON Schema / OpenAPI.

    Attributes
    ----------
    values : list[object]
        A list of example values; each must be JSON-serialisable.
    """

    values: list[object]


@dataclass(frozen=True, slots=True)
class ExtraJsonSchema(DocumentMetadata):
    """
    Inject additional raw JSON Schema properties for the field.

    The ``data`` mapping is merged directly into the generated JSON Schema
    object, allowing arbitrary schema extensions (e.g. ``readOnly``,
    ``deprecated``, vendor-specific ``x-`` properties).

    Attributes
    ----------
    data : dict[str, object]
        Key/value pairs to merge into the JSON Schema object.
    """

    data: dict[str, object]


@dataclass(frozen=True, slots=True)
class Extra(DocumentMetadata):
    """
    Attach arbitrary extra data to the field metadata.

    The ``data`` mapping is passed through as-is and is not interpreted
    by the schema generation pipeline. Use it for application-specific
    annotations that do not belong in the JSON Schema output.

    Attributes
    ----------
    data : dict[str, object]
        Arbitrary key/value pairs to attach to the field.
    """

    data: dict[str, object]


@dataclass(frozen=True, slots=True)
class Message(DocumentMetadata):
    """
    Attach a custom type-mismatch error message to a field.

    Use this inside ``Annotated`` to override the default msgspec
    "Expected <type>" error when the field value has the wrong type.
    It is the only way to provide a custom message for plain-type fields
    (e.g. ``code: Annotated[str, Message("Must be a string.")]``).

    It may also be combined with constraint metadata to cover both
    type errors and constraint errors on the same field.

    Attributes
    ----------
    text : str
        The custom error message shown when type validation fails.
    """

    text: str


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

__all__: list[str] = [
    "Coerce",
    "Description",
    "DocumentMetadata",
    "Examples",
    "Extra",
    "ExtraJsonSchema",
    "Message",
    "Title",
]
