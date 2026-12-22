# ruff: noqa: TC001
# Resolve metadata-builder annotations during runtime API reflection.
"""Provide mcp operations through ``mime_format``, ``Progress``, ``McpResponse``."""

import base64
from dataclasses import dataclass, field, replace
import math
from typing import Literal, Self
import msgspec
from orionis.mcp.protocol.content import (
    Annotations,
    AudioContent,
    BlobResourceContents,
    ContentBlock,
    EmbeddedResource,
    ImageContent,
    ResourceLink,
    TextContent,
    TextResourceContents,
)
from orionis.mcp.protocol.metavalidation import validate_metadata
from orionis.mcp.protocol.validation import validate_json
from orionis.mcp.protocol.metadata import ContentAnnotations

_JSON_MIME_TYPE = "application/json"
"""Json mime type identifier: ``application/json``."""
_MSGPACK_MIME_TYPES = frozenset(
    {
        "application/msgpack",
        "application/x-msgpack",
        "application/vnd.msgpack",
    },
)
"""Msgpack mime types used by ``responses``."""


def mime_format(mime_type: str | None) -> Literal["json", "msgpack"] | None:
    """
    Select a structured content codec without changing the declared MIME type.

    Parameters
    ----------
    mime_type : str | None
        Media type, optionally containing parameters or a structured suffix.

    Returns
    -------
    typing.Literal["``json``", "``msgpack``"] | None
        Supported codec, JSON by default, or None for another media type.
    """
    if mime_type is None:
        return "json"
    media_type = mime_type.partition(";")[0].strip().lower()
    if media_type == _JSON_MIME_TYPE or (
        media_type.startswith("application/") and media_type.endswith("+json")
    ):
        return "json"
    if media_type in _MSGPACK_MIME_TYPES or (
        media_type.startswith("application/") and media_type.endswith("+msgpack")
    ):
        return "msgpack"
    return None


def _encode_payload(
    value: object,
    payload_format: Literal["json", "msgpack"] | None,
) -> bytes:
    """
    Serialize application data with the selected native msgspec codec.

    Parameters
    ----------
    value : object
        Application data to serialize without modifying the original value.
    payload_format : typing.Literal["``json``", "``msgpack``"] | None
        Codec selected from the response MIME type.

    Returns
    -------
    bytes
        Encoded JSON or MessagePack content.

    Raises
    ------
    ValueError
        If JSON data is unsupported or invalid, or the MIME type has no
        structured codec.
    """
    if payload_format == "json":
        try:
            value = msgspec.to_builtins(
                value,
                builtin_types=(bytes, bytearray, memoryview),
            )
        except TypeError as exc:
            raise ValueError(str(exc)) from exc
        validate_json(value)
        return msgspec.json.encode(value)
    if payload_format == "msgpack":
        return msgspec.msgpack.encode(value)
    message = "Structured MCP data requires a JSON or MessagePack MIME type"
    raise ValueError(message)


@dataclass(frozen=True, slots=True)
class Progress:
    """Represent progress sent only when the request includes a token."""

    current: float
    """Amount of work completed so far."""
    total: float | None = None
    """Total amount of work, when known."""
    message: str | None = None
    """Human-readable message associated with this operation or result."""


@dataclass(frozen=True, slots=True)
class McpResponse:
    """Compose protocol content without knowing the transport or DI container."""

    content: tuple[ContentBlock, ...] = ()
    """Content blocks carried by this protocol value."""
    structured_content: object = msgspec.UNSET
    is_error: bool = False
    """Is error flag used by ``McpResponse``."""
    role: Literal["user", "assistant"] = "user"
    """Role identifier: ``user``."""
    progress_update: Progress | None = None
    """Progress notification emitted independently of response content."""
    meta: dict[str, object] = field(default_factory=dict)
    """Meta produced by ``field``."""
    _structured_text: TextContent | None = field(
        default=None,
        kw_only=True,
        repr=False,
        compare=False,
    )
    """Generated text block owned by structured content, excluding manual text."""

    @classmethod
    def text(cls, value: str) -> Self:
        """
        Return text content.

        Parameters
        ----------
        value : str
            Value to inspect, transform or validate.

        Returns
        -------
        typing.Self
            Text content.
        """
        return cls(content=(TextContent(text=value),))

    @classmethod
    def image(cls, value: bytes, mime_type: str) -> Self:
        """
        Encode raw image bytes once.

        Parameters
        ----------
        value : bytes
            Value to inspect, transform or validate.
        mime_type : str
            Media type that identifies the encoded content.

        Returns
        -------
        typing.Self
            Result of the operation described above.
        """
        return cls(
            content=(
                ImageContent(
                    data=base64.b64encode(value).decode("ascii"),
                    mimeType=mime_type,
                ),
            ),
        )

    @classmethod
    def audio(cls, value: bytes, mime_type: str) -> Self:
        """
        Encode raw audio bytes once.

        Parameters
        ----------
        value : bytes
            Value to inspect, transform or validate.
        mime_type : str
            Media type that identifies the encoded content.

        Returns
        -------
        typing.Self
            Result of the operation described above.
        """
        return cls(
            content=(
                AudioContent(
                    data=base64.b64encode(value).decode("ascii"),
                    mimeType=mime_type,
                ),
            ),
        )

    @classmethod
    def resource(
        cls,
        uri: str,
        value: object,
        mime_type: str | None = None,
    ) -> Self:
        """
        Serialize and embed resource content according to its MIME type.

        Parameters
        ----------
        uri : str
            URI identifying the resource in the response.
        value : object
            Native msgspec-compatible data, or already encoded content.
            JSON data is normalized to builtins before strict validation.
            JSON strings and binary buffers are retained without re-encoding.
        mime_type : str | None
            Declared media type. Structured data defaults to application/json;
            MessagePack is emitted as Base64 binary resource content.

        Returns
        -------
        typing.Self
            Embedded content usable by tools, resources and prompts.
        """
        payload_format = mime_format(mime_type)
        mime = mime_type if mime_type is not None else msgspec.UNSET
        if isinstance(value, (bytes, bytearray, memoryview)):
            data = bytes(value)
        elif isinstance(value, str) and payload_format != "msgpack":
            data = value
        else:
            encoded = _encode_payload(value, payload_format)
            data = encoded.decode("utf-8") if payload_format == "json" else encoded
            if mime_type is None:
                mime = _JSON_MIME_TYPE
        contents = (
            TextResourceContents(uri=uri, text=data, mimeType=mime)
            if isinstance(data, str)
            else BlobResourceContents(
                uri=uri,
                blob=base64.b64encode(data).decode("ascii"),
                mimeType=mime,
            )
        )
        return cls(content=(EmbeddedResource(resource=contents),))

    @classmethod
    def resourceLink(
        cls,
        uri: str,
        name: str,
        *,
        title: str | None = None,
        description: str | None = None,
        mime_type: str | None = None,
    ) -> Self:
        """
        Link to a resource without loading it.

        Parameters
        ----------
        uri : str
            URI identifying the resource in the response.
        name : str
            Resource name exposed to clients.
        title : str | None
            Optional display title for the resource link.
        description : str | None
            Optional explanation of the linked resource.
        mime_type : str | None
            Optional media type of the linked resource.

        Returns
        -------
        typing.Self
            Result of the operation described above.
        """
        return cls(
            content=(
                ResourceLink(
                    uri=uri,
                    name=name,
                    title=title if title is not None else msgspec.UNSET,
                    description=description
                    if description is not None
                    else msgspec.UNSET,
                    mimeType=mime_type if mime_type is not None else msgspec.UNSET,
                ),
            ),
        )

    @classmethod
    def structured(cls, value: object) -> Self:
        """
        Return any JSON value and the recommended serialized text content.

        Parameters
        ----------
        value : object
            Native msgspec-compatible data normalized to a finite JSON value.

        Returns
        -------
        typing.Self
            Any JSON value and the recommended serialized text content.
        """
        encoded = _encode_payload(value, "json")
        text = TextContent(text=encoded.decode("utf-8"))
        return cls(
            content=(text,),
            structured_content=msgspec.json.decode(encoded),
            _structured_text=text,
        )

    @classmethod
    def error(cls, message: str) -> Self:
        """
        Return an application-visible tool error, with an explicit safe message.

        Parameters
        ----------
        message : str
            Public explanation of the tool failure.

        Returns
        -------
        typing.Self
            An application-visible tool error, with an explicit safe message.
        """
        return cls(content=(TextContent(text=message),), is_error=True)

    @classmethod
    def progress(
        cls,
        current: float,
        total: float | None = None,
        message: str | None = None,
    ) -> Self:
        """
        Yield progress; the dispatcher suppresses it without client opt-in.

        Parameters
        ----------
        current : float
            Amount of work completed so far.
        total : float | None
            Expected total work in the same units as the current value.
        message : str | None
            Optional status text accompanying the progress update.

        Returns
        -------
        typing.Self
            Result of the operation described above.
        """
        if (
            type(current) not in (int, float)
            or not math.isfinite(current)
            or (
                total is not None
                and (type(total) not in (int, float) or not math.isfinite(total))
            )
        ):
            error = "Progress values must be finite"
            raise ValueError(error)
        return cls(progress_update=Progress(current, total, message))

    def asAssistant(self) -> Self:
        """
        Assign the assistant role for a prompt response.

        Returns
        -------
        typing.Self
            Result of the operation described above.
        """
        return replace(self, role="assistant")

    def asUser(self) -> Self:
        """
        Assign the user role for a prompt response.

        Returns
        -------
        typing.Self
            Result of the operation described above.
        """
        return replace(self, role="user")

    def withMeta(self, metadata: dict[str, object]) -> Self:
        """
        Attach result metadata without allowing reserved protocol keys.

        Parameters
        ----------
        metadata : dict[str, object]
            Metadata associated with the current operation.

        Returns
        -------
        typing.Self
            Result of the operation described above.
        """
        validate_metadata(metadata, allow_reserved=False)
        validate_json(metadata)
        return replace(self, meta={**self.meta, **metadata})

    def withContentMeta(self, metadata: dict[str, object]) -> Self:
        """
        Attach application metadata to each content block.

        Parameters
        ----------
        metadata : dict[str, object]
            Metadata associated with the current operation.

        Returns
        -------
        typing.Self
            Result of the operation described above.
        """
        validate_metadata(metadata, allow_reserved=False)
        validate_json(metadata)
        return self._copyContent(
            content=tuple(
                msgspec.structs.replace(
                    part,
                    meta={
                        **({} if part.meta is msgspec.UNSET else part.meta),
                        **metadata,
                    },
                )
                for part in self.content
            ),
        )

    def withAnnotations(self, annotations: ContentAnnotations) -> Self:
        """
        Set audience, priority and modification hints on content blocks.

        Parameters
        ----------
        annotations : orionis.mcp.ContentAnnotations
            Audience, priority and modification hints for the content.

        Returns
        -------
        typing.Self
            Result of the operation described above.
        """
        value = msgspec.convert(msgspec.to_builtins(annotations), type=Annotations)
        return self._copyContent(
            content=tuple(
                msgspec.structs.replace(part, annotations=value)
                for part in self.content
            ),
        )

    def _copyContent(self, content: tuple[ContentBlock, ...]) -> Self:
        """Retain generated-text ownership when cloning content metadata.

        Parameters
        ----------
        content : tuple[orionis.mcp.protocol.content.ContentBlock, ``...``]
            Transformed content preserving the original blocks' order.

        Returns
        -------
        typing.Self
            Independent response retaining the corresponding generated block.
        """
        generated = next(
            (
                updated
                for original, updated in zip(self.content, content, strict=True)
                if original is self._structured_text
                and isinstance(updated, TextContent)
            ),
            None,
        )
        return replace(self, content=content, _structured_text=generated)
