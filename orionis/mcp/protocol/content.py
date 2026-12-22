# ruff: noqa: N815
# Protocol fields retain the official MCP property names.
"""Provide mcp protocol operations.

Includes ``Annotations``, ``Content``, ``TextContent``, ``ImageContent``.
"""

from typing import Literal
import msgspec


class Annotations(msgspec.Struct, frozen=True, kw_only=True):
    """Describe audience, priority and modification hints."""

    audience: tuple[Literal["user", "assistant"], ...] | msgspec.UnsetType = (
        msgspec.UNSET
    )
    priority: float | msgspec.UnsetType = msgspec.UNSET
    lastModified: str | msgspec.UnsetType = msgspec.UNSET


class Content(msgspec.Struct, frozen=True, kw_only=True):
    """Describe metadata common to MCP content."""

    meta: dict[str, object] | msgspec.UnsetType = msgspec.field(
        name="_meta",
        default=msgspec.UNSET,
    )
    """Meta produced by ``msgspec.field``."""
    annotations: Annotations | msgspec.UnsetType = msgspec.UNSET


class TextContent(Content, tag="text", kw_only=True, frozen=True):
    """Represent UTF-8 text content."""

    text: str
    """Text content carried by this protocol value."""


class ImageContent(Content, tag="image", kw_only=True, frozen=True):
    """Represent a base64-encoded image."""

    data: str
    """Decoded content carried by this message or request."""
    mimeType: str
    """Media type of the encoded image content."""


class AudioContent(Content, tag="audio", kw_only=True, frozen=True):
    """Represent base64-encoded audio."""

    data: str
    """Decoded content carried by this message or request."""
    mimeType: str
    """Media type of the encoded audio content."""


class TextResourceContents(msgspec.Struct, frozen=True, kw_only=True):
    """Associate text with a resource URI."""

    uri: str
    """Resource URI identifying the requested or returned content."""
    text: str
    """Text content carried by this protocol value."""
    mimeType: str | msgspec.UnsetType = msgspec.UNSET
    meta: dict[str, object] | msgspec.UnsetType = msgspec.field(
        name="_meta",
        default=msgspec.UNSET,
    )
    """Meta produced by ``msgspec.field``."""


class BlobResourceContents(msgspec.Struct, frozen=True, kw_only=True):
    """Represent a binary resource encoded once in base64."""

    uri: str
    """Resource URI identifying the requested or returned content."""
    blob: str
    """Base64-encoded binary resource content."""
    mimeType: str | msgspec.UnsetType = msgspec.UNSET
    meta: dict[str, object] | msgspec.UnsetType = msgspec.field(
        name="_meta",
        default=msgspec.UNSET,
    )
    """Meta produced by ``msgspec.field``."""


class EmbeddedResource(Content, tag="resource", kw_only=True, frozen=True):
    """Embed a resource in tool or prompt content."""

    resource: TextResourceContents | BlobResourceContents
    """Embedded resource contents included in the response."""


class ResourceLink(Content, tag="resource_link", kw_only=True, frozen=True):
    """Describe a discoverable resource without reading its contents."""

    name: str
    """Name identifying this declaration within its containing registry."""
    uri: str
    """Resource URI identifying the requested or returned content."""
    title: str | msgspec.UnsetType = msgspec.UNSET
    description: str | msgspec.UnsetType = msgspec.UNSET
    mimeType: str | msgspec.UnsetType = msgspec.UNSET
    size: int | msgspec.UnsetType = msgspec.UNSET
    icons: tuple[dict[str, object], ...] | msgspec.UnsetType = msgspec.UNSET


type ContentBlock = (
    TextContent | ImageContent | AudioContent | EmbeddedResource | ResourceLink
)
"""
Type alias for ``TextContent | ImageContent | AudioContent | EmbeddedResource |
ResourceLink``.
"""


class PromptMessage(msgspec.Struct, frozen=True):
    """Associate a prompt message with its protocol role."""

    role: Literal["user", "assistant"]
    """Role assigned to this message in the conversation."""
    content: ContentBlock
    """Content blocks carried by this protocol value."""
