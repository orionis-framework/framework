"""
Keep HTTP options separate from the fields of a returned schema.

The request scope owns each binding until the HTTP exchange finishes.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from orionis.background.task import BackgroundTask
from orionis.container.context.manager import ScopeManager
from orionis.container.context.scope import get_current_scope
from orionis.http.enums.status import HTTPStatus
from orionis.http.payload.estructures.headers import _validate_header
from orionis.http.payload.parsers import parse_content_type
from orionis.http.request import Request
from orionis.schemas.schema import Schema

_BODYLESS = (HTTPStatus.NO_CONTENT, HTTPStatus.RESET_CONTENT, HTTPStatus.NOT_MODIFIED)
"""Identify final status codes that cannot carry a JSON representation."""
_MAX_STATUS = 599
"""Define the upper bound for an HTTP status code."""


def _copy_headers(headers: Mapping[str, str] | None) -> dict[str, str] | None:
    """
    Snapshot and validate headers before the controller returns.

    Parameters
    ----------
    headers : collections.abc.Mapping[str, str] or None
        Developer-supplied response headers.

    Returns
    -------
    dict[str, str] or None
        Detached header values suitable for both HTTP transports.

    Raises
    ------
    TypeError
        If the supplied value is not a mapping of strings.
    ValueError
        If a header is invalid or overrides transport framing.
    """
    if headers is None:
        return None
    if not isinstance(headers, Mapping):
        message = "headers must be a mapping"
        raise TypeError(message)
    snapshot: dict[str, str] = {}
    for name, value in headers.items():
        _validate_header(name, value)
        key = name.lower()
        if key in snapshot:
            message = "Duplicate schema response header"
            raise ValueError(message)
        if key in {"content-length", "transfer-encoding"}:
            message = "The HTTP transport controls response framing."
            raise ValueError(message)
        if key == "content-type":
            media, params = parse_content_type(value)
            if (
                media != "application/json"
                or params.get("charset", "utf-8").lower() != "utf-8"
            ):
                message = "Schema responses require UTF-8 application/json."
                raise ValueError(message)
        value.encode("latin-1")
        snapshot[key] = value
    return snapshot


@dataclass(frozen=True, slots=True)
class SchemaResponseOptions:
    """
    Associate a schema instance with the options for its direct HTTP response.

    Retain the original instance so its identity cannot be reused in this scope.
    """

    content: Schema
    """
    Retain the original schema instance returned by the controller.
    """

    status_code: int
    """
    Specify the final HTTP status for the JSON response.
    """

    headers: dict[str, str] | None
    """
    Store a validated copy of the response headers when supplied.
    """

    background: BackgroundTask | None
    """
    Identify the optional task to run after sending the response.
    """

    @classmethod
    def bind(
        cls,
        content: Schema,
        status_code: int,
        headers: Mapping[str, str] | None,
        background: BackgroundTask | None,
    ) -> None:
        """
        Register options for this exact result in the active HTTP request.

        Parameters
        ----------
        content : orionis.schemas.Schema
            Instance the controller will return directly.
        status_code : int
            Final status that permits a JSON body.
        headers : collections.abc.Mapping[str, str] or None
            Headers to copy for this response.
        background : orionis.background.BackgroundTask or None
            Task to run after delivery.

        Returns
        -------
        None
            Replace any previous binding for this instance.

        Raises
        ------
        RuntimeError
            If there is no active HTTP request.
        TypeError
            If an argument has an unsupported type.
        ValueError
            If a status or header cannot be used for this JSON response.
        """
        if not isinstance(content, Schema):
            message = "content must be an Orionis Schema instance"
            raise TypeError(message)
        if isinstance(status_code, bool) or not isinstance(status_code, int):
            message = "status_code must be an integer"
            raise TypeError(message)
        if not HTTPStatus.OK <= status_code <= _MAX_STATUS or status_code in _BODYLESS:
            message = "status_code must allow a JSON response body"
            raise ValueError(message)
        if background is not None and not isinstance(background, BackgroundTask):
            message = "background must be a BackgroundTask or None"
            raise TypeError(message)
        scope = get_current_scope()
        if (
            not isinstance(scope, ScopeManager)
            or not scope.isActive
            or not isinstance(scope[Request], Request)
        ):
            message = "response.schema() requires an active HTTP request."
            raise RuntimeError(message)
        scope[cls, id(content)] = cls(
            content,
            status_code,
            _copy_headers(headers),
            background,
        )

    @classmethod
    def forResult(cls, content: Schema) -> SchemaResponseOptions | None:
        """
        Find the options attached to the original controller result.

        Parameters
        ----------
        content : orionis.schemas.Schema
            Direct result before validation reconstructs the schema.

        Returns
        -------
        SchemaResponseOptions or None
            Options for this exact object in the current request, if configured.
        """
        scope = get_current_scope()
        if isinstance(scope, ScopeManager):
            options = scope[cls, id(content)]
            if isinstance(options, cls) and options.content is content:
                return options
        return None
