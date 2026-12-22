# ruff: noqa: SLF001, TC001
# Resolve runtime types and preserve the identity of generated structured-response text.
"""Describe MCP response cache lifetime and visibility options."""

import math
from typing import TypedDict, Literal, cast
import msgspec
from orionis.mcp.protocol.content import (
    EmbeddedResource,
    PromptMessage,
    TextContent,
)
from orionis.mcp.protocol.results import (
    CallToolResult,
    GetPromptResult,
    ReadResourceResult,
)
from orionis.mcp.responses import McpResponse, Progress, _encode_payload, mime_format
from orionis.mcp.context import McpRequest
from orionis.mcp.server.compiler import CompiledPrimitive, validate_output


class CacheOptions(TypedDict):
    """Describe MCP response cache lifetime and visibility options."""

    ttlMs: int
    """Cache lifetime in milliseconds."""
    cacheScope: Literal["private", "public"]
    """Visibility of the cached response: private or public."""


def buffered_size(value: object) -> int:
    """Measure buffered JSON data without counting builder-only ownership state.

    Parameters
    ----------
    value : object
        Yielded response or typed protocol result.

    Returns
    -------
    int
        Serialized data size for early buffer admission. Final wire encoding
        separately enforces the complete response budget.
    """
    if not isinstance(value, McpResponse):
        return len(msgspec.json.encode(value))
    size = len(msgspec.json.encode(value.content)) + len(
        msgspec.json.encode(value.meta),
    )
    if value.structured_content is not msgspec.UNSET:
        size += len(msgspec.json.encode(value.structured_content))
    return size


def response_items(result: object) -> tuple[McpResponse, ...]:
    """
    Accept explicit content responses and reject accidental arbitrary objects.

    Parameters
    ----------
    result : object
        Handler output to normalize into explicit MCP responses.

    Returns
    -------
    tuple[orionis.mcp.McpResponse, ``...``]
        Result of the operation described above.
    """
    if isinstance(result, McpResponse):
        responses = (result,)
    elif isinstance(result, (list, tuple)):
        responses = tuple(result)
    else:
        message = "Handlers must return McpResponse values"
        raise TypeError(message)
    if any(
        not isinstance(item, McpResponse) or item.progress_update is not None
        for item in responses
    ):
        message = "Handlers must return content responses"
        raise TypeError(message)
    return responses


async def tool_result(
    primitive: CompiledPrimitive,
    responses: tuple[McpResponse, ...],
) -> CallToolResult:
    """
    Validate structured output before publishing a successful result.

    Parameters
    ----------
    primitive : orionis.mcp.server.compiler.CompiledPrimitive
        Compiled tool, resource or prompt declaration.
    responses : tuple[orionis.mcp.McpResponse, ``...``]
        Ordered response blocks returned by the handler.

    Returns
    -------
    orionis.mcp.protocol.results.CallToolResult
        Result of the operation described above.
    """
    values = [
        item.structured_content
        for item in responses
        if item.structured_content is not msgspec.UNSET
    ]
    if len(values) > 1:
        message = "Only one structured result is permitted"
        raise ValueError(message)
    value = values[0] if values else msgspec.UNSET
    is_error = any(item.is_error for item in responses)
    generated_text = None
    if not is_error:
        value, generated_text = await validated_output(primitive, value)
    return CallToolResult(
        content=tuple(
            msgspec.structs.replace(part, text=generated_text)
            if generated_text is not None
            and isinstance(part, TextContent)
            and part is item._structured_text
            else part
            for item in responses
            for part in item.content
        ),
        structuredContent=value,
        isError=is_error,
        meta=_metadata(responses),
    )


async def validated_output(
    primitive: CompiledPrimitive,
    value: object,
) -> tuple[object, str | None]:
    """Normalize declared structured output before publishing its wire value.

    Parameters
    ----------
    primitive : orionis.mcp.server.compiler.CompiledPrimitive
        Tool declaration supplying its output schema.
    value : object
        Handler-provided structured content.

    Returns
    -------
    tuple[object, str | None]
        Validated JSON value and its generated text, or unchanged undeclared output.
    """
    converted = await validate_output(primitive, value)
    if primitive.output_type is msgspec.UNSET or value is msgspec.UNSET:
        return value, None
    encoded = _encode_payload(converted, "json")
    return msgspec.json.decode(encoded), encoded.decode("utf-8")


def prompt_result(
    description: str,
    responses: tuple[McpResponse, ...],
) -> GetPromptResult:
    """
    Preserve role and individual content-block boundaries.

    Parameters
    ----------
    description : str
        Prompt description included with the generated messages.
    responses : tuple[orionis.mcp.McpResponse, ``...``]
        Ordered response blocks returned by the handler.

    Returns
    -------
    orionis.mcp.protocol.results.GetPromptResult
        Result of the operation described above.
    """
    return GetPromptResult(
        messages=tuple(
            PromptMessage(role=item.role, content=part)
            for item in responses
            for part in item.content
        ),
        description=description or msgspec.UNSET,
        meta=_metadata(responses),
    )


def resource_result(
    primitive: CompiledPrimitive,
    request: McpRequest,
    responses: tuple[McpResponse, ...],
    cache: CacheOptions,
) -> ReadResourceResult:
    """
    Use only text/blob contents permitted by resources/read.

    Parameters
    ----------
    primitive : orionis.mcp.server.compiler.CompiledPrimitive
        Compiled tool, resource or prompt declaration.
    request : orionis.mcp.McpRequest
        Current request and its trusted execution context.
    responses : tuple[orionis.mcp.McpResponse, ``...``]
        Ordered response blocks returned by the handler.
    cache : orionis.mcp.normalization.CacheOptions
        Lifetime and visibility hints attached to the resource result.

    Returns
    -------
    orionis.mcp.protocol.results.ReadResourceResult
        Result of the operation described above.
    """
    contents = []
    for item in responses:
        for part in item.content:
            if isinstance(part, EmbeddedResource):
                contents.append(part.resource)
            elif isinstance(part, TextContent):
                value = (
                    item.structured_content
                    if mime_format(primitive.mime_type) == "msgpack"
                    and item.structured_content is not msgspec.UNSET
                    else part.text
                )
                response = McpResponse.resource(
                    cast("str", request.uri),
                    value,
                    primitive.mime_type,
                )
                contents.append(
                    cast("EmbeddedResource", response.content[0]).resource,
                )
            else:
                message = "resources/read requires text or blob contents"
                raise TypeError(message)
    return ReadResourceResult(
        contents=tuple(contents),
        meta=_metadata(responses),
        **cache,
    )


def _metadata(responses: tuple[McpResponse, ...]) -> dict[str, object]:
    """
    Merge response metadata while rejecting conflicting result values.

    Parameters
    ----------
    responses : tuple[orionis.mcp.McpResponse, ``...``]
        Ordered response blocks returned by the handler.

    Returns
    -------
    dict[str, object]
        Result of the operation described above.
    """
    metadata = {}
    for response in responses:
        for key, value in response.meta.items():
            if key in metadata and metadata[key] != value:
                message = "Conflicting MCP result metadata"
                raise ValueError(message)
            metadata[key] = value
    return metadata


def progress_params(
    update: Progress,
    token: str | int,
    previous: float,
) -> dict[str, object]:
    """
    Enforce monotonic progress and retain the caller's correlation token.

    Parameters
    ----------
    update : orionis.mcp.responses.Progress
        Progress report emitted by the running handler.
    token : str | int
        Client token that correlates notifications with this operation.
    previous : float
        Last progress value emitted for the same operation.

    Returns
    -------
    dict[str, object]
        Result of the operation described above.
    """
    for value in (update.current, update.total):
        if value is not None and (
            type(value) not in (int, float) or not math.isfinite(value)
        ):
            message = "Progress must contain finite JSON numbers"
            raise ValueError(message)
    if update.current is None or (
        update.message is not None and not isinstance(update.message, str)
    ):
        message = "Invalid progress update"
        raise ValueError(message)
    if update.current <= previous:
        message = "Progress must increase"
        raise ValueError(message)
    params = {"progressToken": token, "progress": update.current}
    if update.total is not None:
        params["total"] = update.total
    if update.message is not None:
        params["message"] = update.message
    return params
