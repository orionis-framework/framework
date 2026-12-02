"""
Prepare a bounded HTTP request.

The prepared payload owns the headers and bytes submitted to the transport.
"""

from __future__ import annotations

import json as jsonlib
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from email.message import Message
from sys import float_info
from typing import TypedDict
from urllib.parse import quote_plus

from orionis.http.client.exceptions import HttpRequestException, HttpSizeLimitException
from orionis.http.client.urls import MAX_URL_BYTES, destination

type Pairs = Mapping[str, str] | Sequence[tuple[str, str]]
"""
Represent input fields as a mapping or an ordered sequence of key-value pairs.
"""
type Headers = tuple[tuple[str, str], ...]
"""
Keep immutable header name-value pairs in transmission order.
"""
type Timeouts = tuple[float, float, float, float]
"""
Group connect, read, write and pool timeouts in seconds, in that order.
"""


class RequestOptions(TypedDict, total=False):
    """
    Describe the options accepted by HTTP terminal methods.

    Select at most one body representation per request.

    Attributes
    ----------
    params : Pairs
        Query fields appended to the URL in transmission order.
    headers : collections.abc.Mapping[str, str]
        Additional header fields supplied for this request.
    json : object
        JSON value to serialize as the request body.
    data : Pairs
        Fields to serialize as a URL-encoded form.
    content : bytes
        Raw body to send verbatim.
    """

    params: Pairs
    headers: Mapping[str, str]
    json: object
    data: Pairs
    content: bytes


@dataclass(frozen=True, slots=True, repr=False)
class Settings:
    """
    Store an immutable snapshot of request-chain settings.

    Per-request timeouts remain bounded by the configured ceilings.

    Attributes
    ----------
    client : str
        Name of the configured integration used for diagnostics.
    base : str or None
        Canonical base URL bound to this chain, if configured.
    headers : Headers
        Header fields inherited by the next request.
    timeouts : Timeouts
        Timeouts applied to each phase of the next request.
    ceilings : Timeouts
        Maximum permitted values for the four phase timeouts.
    deadline : float
        Overall time budget for the next request in seconds.
    deadline_ceiling : float
        Maximum permitted overall request time in seconds.
    max_request_bytes : int
        Maximum number of bytes in the serialized request body.
    max_response_bytes : int
        Maximum number of bytes collected from a response.
    form : bool
        Whether the chain requires a form-encoded request body.
    """

    client: str
    base: str | None
    headers: Headers
    timeouts: Timeouts
    ceilings: Timeouts
    deadline: float
    deadline_ceiling: float
    max_request_bytes: int
    max_response_bytes: int
    form: bool = False


@dataclass(frozen=True, slots=True, repr=False)
class PreparedRequest:
    """
    Describe one authorized outbound attempt.

    The transport receives the serialized body and final wire headers.

    Attributes
    ----------
    method : str
        Uppercase HTTP method sent on the wire.
    url : str
        Authorized absolute URL including the encoded query.
    headers : Headers
        Final header fields supplied to the transport.
    body : bytes or None
        Serialized request body, or None when omitted.
    timeouts : Timeouts
        Connect, read, write and pool timeouts in seconds.
    max_response_bytes : int
        Maximum body size accepted from the transport.
    client : str
        Name of the configured integration for this request.
    """

    method: str
    url: str
    headers: Headers
    body: bytes | None
    timeouts: Timeouts
    max_response_bytes: int
    client: str


_PAIR_LENGTH = 2
"""
Require exactly two elements in each query or form field pair.
"""
MAX_HEADER_BYTES = 16384
"""
Limit the combined size of request headers in bytes, including separators.
"""
_MAX_JSON_DEPTH = 64
"""
Limit the nesting depth of a JSON request body.
"""
_MAX_JSON_VALUES = 65536
"""
Limit the number of JSON values visited in a single request body.
"""
_METHODS = frozenset(
    {"GET", "HEAD", "OPTIONS", "QUERY", "POST", "PUT", "PATCH", "DELETE"},
)
"""
Define the HTTP methods accepted by the outgoing request builder.
"""
_HEADER_NAME = re.compile(r"[!#$%&'*+\-.^_|\x60~0-9A-Za-z]+\Z")
"""
Match ASCII token characters permitted in HTTP header names and media types.
"""
_RESERVED = frozenset(
    {
        "authorization",
        "cookie",
        "cookie2",
        "host",
        "content-length",
        "transfer-encoding",
        "connection",
        "keep-alive",
        "proxy-authorization",
        "proxy-authenticate",
        "proxy-connection",
        "te",
        "trailer",
        "upgrade",
        "accept-encoding",
        "expect",
    },
)
"""
Reserve these header names for the transport and credential binding methods.
"""
_UNBOUND = frozenset({"accept", "content-type"})
"""
Allow these headers before a chain is bound to an origin.
"""


def user_headers(values: Mapping[str, str], *, bound: bool) -> Headers:
    """
    Validate application-supplied headers and copy their names and values.

    Parameters
    ----------
    values : Mapping[str, str]
        User-supplied HTTP header mapping.
    bound : bool
        Whether credentials may be scoped to a known origin.

    Returns
    -------
    Headers
        Validated header pairs in transmission order.
    """
    if not isinstance(values, Mapping):
        msg = "Headers must be a mapping."
        raise HttpRequestException(msg)
    result = []
    size = 0
    for name, value in values.items():
        if not isinstance(name, str) or not isinstance(value, str):
            msg = "HTTP headers must be text."
            raise HttpRequestException(msg)
        size += len(name) + len(value) + 4
        if size > MAX_HEADER_BYTES:
            msg = "request"
            raise HttpSizeLimitException(msg)
        if (
            not _HEADER_NAME.fullmatch(name)
            or not value.isascii()
            or not value.isprintable()
            or value != value.strip(" ")
        ):
            msg = "Invalid HTTP header."
            raise HttpRequestException(msg)
        key = name.lower()
        if key in _RESERVED or (not bound and key not in _UNBOUND):
            msg = "Header unavailable for this destination."
            raise HttpRequestException(msg)
        result.append((name, value))
    return tuple(result)


def merge_headers(*groups: Headers) -> Headers:
    """
    Replace names case-insensitively and enforce the merged wire budget.

    Parameters
    ----------
    *groups : Headers
        Header layers in ascending order of precedence.

    Returns
    -------
    Headers
        Validated header pairs in transmission order.
    """
    result = {name.lower(): (name, value) for group in groups for name, value in group}
    headers = tuple(result.values())
    if sum(len(k) + len(v) + 4 for k, v in headers) > MAX_HEADER_BYTES:
        msg = "request"
        raise HttpSizeLimitException(msg)
    return headers


def seconds(value: float) -> float:
    """
    Accept positive and finite time values expressed in seconds.

    Parameters
    ----------
    value : float
        Requested duration in seconds.

    Returns
    -------
    float
        Validated duration in seconds.
    """
    if type(value) not in (float, int) or not 0 < value <= float_info.max:
        msg = "Expected a positive finite timeout."
        raise HttpRequestException(msg)
    return float(value)


def _escaped_field(text: str) -> bytes:
    """
    Percent-encode one query or form field as ASCII.

    Parameters
    ----------
    text : str
        Text to encode using form percent-escaping.

    Returns
    -------
    bytes
        ASCII form-encoded field.
    """
    try:
        return quote_plus(text).encode("ascii")
    except UnicodeError:
        msg = "Invalid form or query encoding."
    raise HttpRequestException(msg)


def _urlencoded(values: Pairs, limit: int) -> bytes:
    """
    Serialize ordered field pairs within the byte limit.

    Parameters
    ----------
    values : Pairs
        Form or query pairs, including any repeated keys.
    limit : int
        Maximum byte count allowed for this operation.

    Returns
    -------
    bytes
        Form-encoded fields in input order.
    """
    output = bytearray()
    for key, value in _copy_pairs(values, limit):
        for delimiter, field in ((b"&" if output else b"", key), (b"=", value)):
            output.extend(delimiter)
            for start in range(0, len(field), 1024):
                chunk = _escaped_field(field[start : start + 1024])
                if len(chunk) > limit - len(output):
                    msg = "request"
                    raise HttpSizeLimitException(msg)
                output.extend(chunk)
            if len(output) > limit:
                msg = "request"
                raise HttpSizeLimitException(msg)
    return bytes(output)


class _Snapshot:
    """
    Copy only bounded JSON-native containers before handing work to a thread.

    Mutable caller data is detached before the request first yields control.

    Attributes
    ----------
    remaining : int
        Number of bytes left in the snapshot budget.
    count : int
        Number of JSON values visited during the copy.
    """

    def __init__(self, limit: int) -> None:
        """
        Initialize the byte and element budgets for the snapshot.

        Parameters
        ----------
        limit : int
            Maximum byte count allowed for this operation.

        Returns
        -------
        None
            Initialize the remaining byte budget and reset the visited-value count.
        """
        self.remaining = limit
        self.count = 0

    def charge(self, size: int) -> None:
        """
        Consume part of the remaining snapshot budget.

        Parameters
        ----------
        size : int
            Number of bytes to charge.

        Returns
        -------
        None
            Deduct the supplied number of bytes from the snapshot budget.
        """
        self.remaining -= size
        if self.remaining < 0:
            msg = "request"
            raise HttpSizeLimitException(msg)

    def copy(self, item: object, depth: int = 0) -> object:
        """
        Detach a JSON-native value within the size and nesting limits.

        Parameters
        ----------
        item : object
            JSON value at the current nesting level.
        depth : int
            Current nesting level, counted from the root.

        Returns
        -------
        object
            Detached value with its JSON-native type preserved.
        """
        self.count += 1
        if depth > _MAX_JSON_DEPTH or self.count > _MAX_JSON_VALUES:
            msg = "request"
            raise HttpSizeLimitException(msg)
        if item is not None and type(item) not in (str, list, dict, bool, int, float):
            msg = "Unsupported JSON value."
            raise HttpRequestException(msg)
        if isinstance(item, str):
            self.charge(len(item) + 2)
        elif isinstance(item, list):
            self.charge(max(0, len(item) - 1) + 2)
            return [self.copy(child, depth + 1) for child in item]
        elif isinstance(item, dict):
            return self.mapping(item, depth)
        else:
            self.charge(1)
        return item

    def mapping(self, value: dict, depth: int) -> dict:
        """
        Copy a JSON object and account for its keys and delimiters.

        Parameters
        ----------
        value : dict
            JSON object with string keys.
        depth : int
            Current nesting level, counted from the root.

        Returns
        -------
        dict
            Detached JSON object.
        """
        self.charge(max(0, len(value) - 1) + 2)
        copy = {}
        for key, child in value.items():
            if type(key) is not str:
                msg = "JSON keys must be strings."
                raise HttpRequestException(msg)
            self.charge(len(key) + 3)
            copy[key] = self.copy(child, depth + 1)
        return copy


def _copy_pairs(value: Pairs, limit: int) -> tuple[tuple[str, str], ...]:
    """
    Copy text pairs while enforcing the unencoded size budget.

    Parameters
    ----------
    value : Pairs
        Mapping or ordered sequence of text pairs.
    limit : int
        Maximum byte count allowed for this operation.

    Returns
    -------
    tuple of tuple[str, str]
        Detached field pairs preserving ordering and duplicate keys.
    """
    if isinstance(value, Mapping):
        items = value.items()
    elif isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        items = value
    else:
        msg = "Expected form or query pairs."
        raise HttpRequestException(msg)
    result = []
    for pair in items:
        if (
            not isinstance(pair, (list, tuple))
            or len(pair) != _PAIR_LENGTH
            or not all(type(part) is str for part in pair)
        ):
            msg = "Expected pairs of text values."
            raise HttpRequestException(msg)
        key, text = pair
        limit -= len(key) + len(text) + 1 + bool(result)
        if limit < 0:
            msg = "request"
            raise HttpSizeLimitException(msg)
        result.append((key, text))
    return tuple(result)


def snapshot_options(options: RequestOptions, settings: Settings) -> RequestOptions:
    """
    Own mutable arguments before queueing or passing them to a worker.

    Parameters
    ----------
    options : RequestOptions
        Query, headers and body arguments supplied to the terminal.
    settings : Settings
        Immutable policy of the selected request chain.

    Returns
    -------
    RequestOptions
        Options detached from caller-owned mutable data.
    """
    owned = options.copy()
    if "json" in owned:
        owned["json"] = _Snapshot(settings.max_request_bytes).copy(owned["json"])
    if "data" in owned:
        owned["data"] = _copy_pairs(owned["data"], settings.max_request_bytes)
    if "params" in owned:
        owned["params"] = _copy_pairs(owned["params"], MAX_URL_BYTES)
    if "headers" in owned:
        owned["headers"] = dict(user_headers(owned["headers"], bound=True))
    return owned


class _JsonBody:
    """
    Write strict JSON directly into a size-limited buffer.

    The byte budget also applies while escaping individual strings.

    Attributes
    ----------
    output : bytearray
        UTF-8 bytes accumulated during serialization.
    limit : int
        Maximum number of bytes the buffer may hold.
    count : int
        Number of JSON values visited during serialization.
    """

    def __init__(self, limit: int) -> None:
        """
        Allocate an empty buffer with a fixed byte ceiling.

        Parameters
        ----------
        limit : int
            Maximum byte count allowed for this operation.

        Returns
        -------
        None
            Initialize the output buffer and its byte and element counters.
        """
        self.output = bytearray()
        self.limit = limit
        self.count = 0

    def append(self, chunk: bytes) -> None:
        """
        Append bytes only when they fit the remaining budget.

        Parameters
        ----------
        chunk : bytes
            Bytes to append to the output.

        Returns
        -------
        None
            Extend the output buffer by the accepted bytes.
        """
        if len(self.output) + len(chunk) > self.limit:
            msg = "request"
            raise HttpSizeLimitException(msg)
        self.output.extend(chunk)

    def string(self, value: str) -> None:
        """
        Write an escaped JSON string in bounded chunks.

        Parameters
        ----------
        value : str
            String whose escapes and quotes are written to the buffer.

        Returns
        -------
        None
            Append the quoted UTF-8 representation to the output buffer.
        """
        if len(value) + 2 > self.limit - len(self.output):
            msg = "request"
            raise HttpSizeLimitException(msg)
        self.append(b'"')
        for start in range(0, len(value), 2048):
            part = jsonlib.encoder.encode_basestring(value[start : start + 2048])
            self.append(part[1:-1].encode())
        self.append(b'"')

    def members(self, obj: dict | list, depth: int) -> None:
        """
        Encode the members and delimiters of a JSON object or array.

        Parameters
        ----------
        obj : dict | list
            Container whose children are being serialized.
        depth : int
            Current nesting level, counted from the root.

        Returns
        -------
        None
            Append the container and its encoded children to the output buffer.
        """
        mapping = type(obj) is dict
        self.append(b"{" if mapping else b"[")
        children = obj.items() if mapping else enumerate(obj)
        for index, (key, child) in enumerate(children):
            if index:
                self.append(b",")
            if mapping:
                if type(key) is not str:
                    msg = "JSON keys must be strings."
                    raise HttpRequestException(msg)
                self.string(key)
                self.append(b":")
            self.visit(child, depth + 1)
        self.append(b"}" if mapping else b"]")

    def visit(self, item: object, depth: int) -> None:
        """
        Encode one JSON value within the depth and element limits.

        Parameters
        ----------
        item : object
            JSON value at the current nesting level.
        depth : int
            Current nesting level, counted from the root.

        Returns
        -------
        None
            Append the encoded value to the output buffer.
        """
        self.count += 1
        if depth > _MAX_JSON_DEPTH or self.count > _MAX_JSON_VALUES:
            msg = "request"
            raise HttpSizeLimitException(msg)
        if type(item) is str:
            self.string(item)
        elif type(item) in (dict, list):
            self.members(item, depth)
        elif item is None or type(item) in (int, bool, float):
            if type(item) is int and item.bit_length() > self.limit * 4:
                msg = "request"
                raise HttpSizeLimitException(msg)
            self.append(jsonlib.dumps(item, allow_nan=False).encode("ascii"))
        else:
            msg = "Unsupported JSON value."
            raise HttpRequestException(msg)


def _json_content(value: object, limit: int) -> bytes:
    """
    Encode JSON into a bounded UTF-8 buffer.

    Parameters
    ----------
    value : object
        JSON-native value to encode.
    limit : int
        Maximum byte count allowed for this operation.

    Returns
    -------
    bytes
        Strict UTF-8 JSON representation.
    """
    writer = _JsonBody(limit)
    try:
        writer.visit(value, 0)
    except HttpRequestException:
        raise
    except ValueError:
        msg = "Invalid JSON representation."
    else:
        return bytes(writer.output)
    raise HttpRequestException(msg)


def _body(
    method: str,
    options: RequestOptions,
    settings: Settings,
) -> tuple[bytes | None, str | None]:
    """
    Resolve the body encoder and its implied media type.

    Parameters
    ----------
    method : str
        HTTP method for this attempt.
    options : RequestOptions
        Query, headers and body arguments supplied to the terminal.
    settings : Settings
        Immutable policy of the selected request chain.

    Returns
    -------
    tuple[bytes | None, str | None]
        Encoded bytes and implied media type, when supplied.
    """
    kinds = options.keys() & {"json", "data", "content"}
    if len(kinds) > 1 or (kinds and method in {"GET", "HEAD"}):
        msg = "Incompatible HTTP method or body options."
        raise HttpRequestException(msg)
    if settings.form and kinds - {"data"}:
        msg = "A form request requires form data."
        raise HttpRequestException(msg)
    if "json" in options:
        return _json_content(
            options["json"],
            settings.max_request_bytes,
        ), "application/json"
    if "data" in options:
        return _urlencoded(
            options["data"],
            settings.max_request_bytes,
        ), "application/x-www-form-urlencoded"
    if "content" in options:
        content = options["content"]
        if type(content) is not bytes:
            msg = "Raw content must be bytes."
            raise HttpRequestException(msg)
        if len(content) > settings.max_request_bytes:
            msg = "request"
            raise HttpSizeLimitException(msg)
        return content, None
    return None, "application/x-www-form-urlencoded" if settings.form else None


def _content_type(headers: Headers, media: str) -> Headers:
    """
    Validate or supply the media type for the chosen encoder.

    Parameters
    ----------
    headers : Headers
        Header fields in request or wire order.
    media : str
        Media type implied by the body encoder.

    Returns
    -------
    Headers
        Validated header pairs in transmission order.
    """
    declared = next((v for k, v in headers if k.lower() == "content-type"), None)
    if declared is None:
        return merge_headers(headers, (("Content-Type", media),))
    message = Message()
    message["Content-Type"] = declared
    actual = message.get_content_type()
    charset = message.get_content_charset()
    compatible = actual == media or (
        media == "application/json"
        and actual.startswith("application/")
        and actual.endswith("+json")
    )
    if not compatible or (charset is not None and charset.lower() != "utf-8"):
        msg = "Content-Type conflicts with the body encoder."
        raise HttpRequestException(msg)
    return headers


def _validate_query(body: bytes | None, headers: Headers) -> None:
    """
    Require explicit query content and a concrete media type for RFC 10008.

    Parameters
    ----------
    body : bytes | None
        Explicitly supplied QUERY content.
    headers : Headers
        Header fields in request or wire order.

    Returns
    -------
    None
        Complete validation of the query representation.
    """
    if body is None:
        msg = "QUERY requires an explicit body."
        raise HttpRequestException(msg)
    declared = next((v for k, v in headers if k.lower() == "content-type"), "")
    media = declared.partition(";")[0].strip()
    major, _, minor = media.partition("/")
    if "*" in media or not all(_HEADER_NAME.fullmatch(part) for part in (major, minor)):
        msg = "QUERY requires a concrete Content-Type for its body."
        raise HttpRequestException(msg)


def prepare(
    settings: Settings,
    allowed: frozenset[str],
    method: str,
    url: str,
    options: RequestOptions,
) -> PreparedRequest:
    """
    Snapshot a request with an authorized URL, bounded body and fresh headers.

    Parameters
    ----------
    settings : Settings
        Immutable policy of the selected request chain.
    allowed : frozenset[str]
        Canonical HTTP and HTTPS origins permitted by the application.
    method : str
        HTTP method for this attempt.
    url : str
        Absolute URL or path relative to the bound base URL.
    options : RequestOptions
        Query, headers and body arguments supplied to the terminal.

    Returns
    -------
    PreparedRequest
        Authorized, serialized request ready for transport.
    """
    if (
        not isinstance(method, str)
        or not method.isascii()
        or len(method) > len("OPTIONS")
        or method.upper() not in _METHODS
    ):
        msg = "Unsupported HTTP method."
        raise HttpRequestException(msg)
    if options.keys() - RequestOptions.__annotations__.keys():
        msg = "Unknown HTTP request option."
        raise HttpRequestException(msg)
    method = method.upper()
    url = destination(url, settings.base, allowed)
    if "params" in options:
        query = _urlencoded(options["params"], MAX_URL_BYTES - len(url) - 1)
        if query:
            url += ("&" if "?" in url else "?") + query.decode("ascii")
    body, media = _body(method, options, settings)
    headers = merge_headers(
        settings.headers,
        user_headers(options.get("headers", {}), bound=True),
        (("Accept-Encoding", "identity"),),
    )
    if media is not None:
        headers = _content_type(headers, media)
    if method == "QUERY":
        _validate_query(body, headers)
    # Host and framing contribute to the header limit even when synthesized.
    host = url.partition("://")[2].partition("/")[0]
    framing = (("Host", host),)
    if body is not None or method in {"POST", "PUT", "PATCH"}:
        framing += (("Content-Length", str(len(body or b""))),)
    headers = merge_headers(headers, framing)
    return PreparedRequest(
        method,
        url,
        headers,
        body,
        settings.timeouts,
        settings.max_response_bytes,
        settings.client,
    )
