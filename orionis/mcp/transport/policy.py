# ruff: noqa: TC001, TC003
# Runtime endpoint contracts and dependency injection need these concrete annotations.
"""Apply origin, authentication, and protocol error policies to MCP over HTTP."""

from http import HTTPStatus
from typing import ClassVar
from collections.abc import Mapping
from orionis.auth.context.functions import current_auth_context
from orionis.auth.exceptions import (
    AuthenticationException,
    AuthorizationException,
    JwtAuthenticationException,
    JwtRefreshException,
    JwtRequestException,
    JwtStorageException,
)
from orionis.failure.runtime import capture_result
from orionis.foundation.contracts.application import IApplication
from orionis.http.adapters.response.streams import close_stream
from orionis.http.contracts.endpoint_policy import IHttpEndpointPolicy
from orionis.http.layer.web.exceptions import CSRFTokenMismatchException
from orionis.http.payload.body import PayloadTooLargeException
from orionis.http.request import Request, UnsupportedMediaTypeException
from orionis.http.responses import EventStreamResponse, Response
from orionis.http.routes.exceptions.method_not_allowed import MethodNotAllowed
from orionis.http.routes.exceptions.route_not_found import RouteNotFound
from orionis.mcp.config import McpConfig
from orionis.mcp.exceptions import McpProtocolException
from orionis.mcp.reporting import report
from orionis.mcp.protocol.codecs import encode_error
from orionis.schemas.exceptions.validation import ValidationException
from orionis.http.adapters.request.contracts.transport import TransportAdapter
from orionis.http.payload.estructures.headers import Headers

_REDIRECTION_START = 300
"""Redirection start value used by ``policy``."""
_CLIENT_ERROR_START = 400
"""Client error start value used by ``policy``."""
_SERVER_ERROR_START = 500
"""Server error start value used by ``policy``."""
_JSON_MEDIA_TYPE = "application/json"
"""Json media type identifier: ``application/json``."""
_REPLACED_HEADERS = frozenset({"content-type", "content-length", "location"})
"""Replaced headers used by ``policy``."""
_AUTHENTICATION_HEADERS = frozenset({"www-authenticate", "allow"})
"""Authentication headers used by ``policy``."""
_EXCEPTION_STATUS: dict[type[BaseException], HTTPStatus] = {
    JwtRequestException: HTTPStatus.BAD_REQUEST,
    JwtRefreshException: HTTPStatus.BAD_REQUEST,
    JwtStorageException: HTTPStatus.SERVICE_UNAVAILABLE,
    AuthenticationException: HTTPStatus.UNAUTHORIZED,
    AuthorizationException: HTTPStatus.FORBIDDEN,
    RouteNotFound: HTTPStatus.NOT_FOUND,
    MethodNotAllowed: HTTPStatus.METHOD_NOT_ALLOWED,
    PayloadTooLargeException: HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
    UnsupportedMediaTypeException: HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
    CSRFTokenMismatchException: HTTPStatus.FORBIDDEN,
    ValidationException: HTTPStatus.UNPROCESSABLE_ENTITY,
}
"""Map recognized framework failures to HTTP statuses for MCP clients."""


def _exception_status(exception: BaseException) -> HTTPStatus:
    """Select the most specific HTTP status known to the endpoint policy.

    Parameters
    ----------
    exception : BaseException
        Failure being classified or presented.

    Returns
    -------
    http.HTTPStatus
        Mapped status, or an internal server error for an unknown exception.
    """
    for ancestor in type(exception).__mro__:
        if ancestor in _EXCEPTION_STATUS:
            return _EXCEPTION_STATUS[ancestor]
    return HTTPStatus.INTERNAL_SERVER_ERROR


class McpProtocolResponse(Response):
    """Mark encoded protocol output to keep adaptation constant-time."""

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    def __init__(
        self,
        content: bytes,
        status_code: int = 200,
        headers: Mapping[str, str] | None = None,
        media_type: str = _JSON_MEDIA_TYPE,
    ) -> None:
        """
        Keep preencoded bytes while emitting mandatory JSON response metadata.

        Parameters
        ----------
        content : bytes
            Preencoded MCP response bytes.
        status_code : int
            HTTP status returned with the protocol payload.
        headers : collections.abc.Mapping[str, str] | None
            Additional HTTP fields sent with the MCP response.
        media_type : str
            Content type identifying the encoded response format.

        Returns
        -------
        None
            The response retains the encoded payload and protocol headers.
        """
        super().__init__(
            content=content,
            status_code=status_code,
            headers=headers,
            media_type=media_type,
        )
        self.setHeader("Content-Type", _JSON_MEDIA_TYPE)
        self.setHeader("Content-Length", str(len(content)))


def origin_allowed(headers: Headers, origins: frozenset[str]) -> bool:
    """
    Accept absent origins and one explicitly configured serialized origin.

    Parameters
    ----------
    headers : orionis.http.payload.estructures.headers.Headers
        Incoming HTTP fields used to check the Origin header.
    origins : frozenset[str]
        Origins explicitly permitted to call the MCP server.

    Returns
    -------
    bool
        Result of the operation described above.
    """
    count = headers.count("origin")
    return count == 0 or (count == 1 and headers.get("origin") in origins)


def _error(status: int) -> McpProtocolResponse:
    """
    Use public status names rather than exception messages or middleware bodies.

    Parameters
    ----------
    status : int
        HTTP error status used to choose the public reason phrase.

    Returns
    -------
    orionis.mcp.transport.policy.McpProtocolResponse
        Result of the operation described above.
    """
    try:
        message = HTTPStatus(status).phrase
    except ValueError:
        message = "Request failed"
    exception = McpProtocolException(
        -32603 if status >= _SERVER_ERROR_START else -32600,
        message,
        status=status,
    )
    response = McpProtocolResponse(
        content=encode_error(exception),
        status_code=status,
        media_type=_JSON_MEDIA_TYPE,
    )
    if status == HTTPStatus.METHOD_NOT_ALLOWED:
        response.setHeader("Allow", "POST")
    if status == HTTPStatus.UNAUTHORIZED:
        response.setHeader("WWW-Authenticate", "Bearer")
    return response


class McpHttpPolicy(IHttpEndpointPolicy):
    """Enforce MCP origin and error rules around the existing HTTP pipeline."""

    __slots__ = ("_app", "_origins")
    """Declare the instance attribute slots reserved by this class."""
    monitor_disconnects: ClassVar[bool] = True
    """Monitor disconnects flag used by ``McpHttpPolicy``."""

    def __init__(self, app: IApplication, config: McpConfig) -> None:
        """
        Compile an origin set without capturing any request or identity.

        Parameters
        ----------
        app : orionis.IApplication
            Application container supplying configuration and dependencies.
        config : orionis.mcp.config.McpConfig
            Validated configuration controlling this component.

        Returns
        -------
        None
            The policy retains the configured set of permitted origins.
        """
        self._app = app
        """Application container supplying configuration and dependencies."""
        self._origins = frozenset(config.allowed_origins)
        """Origins produced by ``frozenset``."""

    def before(self, adapter: TransportAdapter) -> Response | None:
        """
        Validate Origin for preflight and unsupported methods as well as POST.

        Parameters
        ----------
        adapter : orionis.http.adapters.request.contracts.transport.TransportAdapter
            HTTP transport adapter exposing the incoming request headers.

        Returns
        -------
        orionis.http.Response | None
            Result of the operation described above.
        """
        return None if origin_allowed(adapter.headers(), self._origins) else _error(403)

    async def response(self, response: Response) -> Response:
        """
        Preserve protocol output and replace browser bodies with safe errors.

        Parameters
        ----------
        response : orionis.http.Response
            HTTP response to check before sending it to the MCP client.

        Returns
        -------
        orionis.http.Response
            Result of the operation described above.
        """
        if isinstance(response, McpProtocolResponse):
            return response
        status = response.getStatusCode()
        if status < _REDIRECTION_START and (
            isinstance(response, EventStreamResponse) or not response.getBody()
        ):
            return response
        if status < _CLIENT_ERROR_START:
            await capture_result(
                "response_rejected",
                app=self._app,
                flow="mcp",
                phase="policy",
                expected=True,
                metadata={"transport": "http", "status": status},
            )
            status = HTTPStatus.FORBIDDEN
        replacement = _error(status)
        replaced: set[str] = set()
        for name, value in response.getStringHeaders():
            key = name.lower()
            if key not in _REPLACED_HEADERS:
                if key in _AUTHENTICATION_HEADERS and key not in replaced:
                    replacement.removeHeader(name)
                    replaced.add(key)
                replacement.addHeader(name, value)
        await close_stream(response.getStream(), None)
        return replacement

    def isExpectedFailure(self, exception: BaseException) -> bool:
        """
        Identify expected MCP protocol and mapped HTTP policy failures.

        Parameters
        ----------
        exception : BaseException
            Failure to classify before HTTP observation.

        Returns
        -------
        bool
            True for MCP protocol or mapped HTTP client errors, including subclasses.
        """
        if isinstance(exception, McpProtocolException):
            return exception.status < _SERVER_ERROR_START
        return _exception_status(exception) < _SERVER_ERROR_START

    async def exception(
        self,
        exception: Exception,
        request: Request | TransportAdapter,
    ) -> Response:
        """
        Report an HTTP failure and render its MCP response.

        Parameters
        ----------
        exception : Exception
            Exception being inspected or reported.
        request : Request | TransportAdapter
            Current request and its trusted execution context.

        Returns
        -------
        orionis.http.Response
            Encoded protocol error or HTTP error with the applicable bearer challenge.
        """
        del request
        await report(
            exception,
            self._app,
            transport="http",
            phase="policy",
            expected=self.isExpectedFailure(exception),
        )
        if isinstance(exception, McpProtocolException):
            return McpProtocolResponse(
                content=encode_error(exception),
                status_code=exception.status,
                media_type=_JSON_MEDIA_TYPE,
            )
        response = _error(_exception_status(exception))
        if isinstance(exception, JwtRequestException):
            response.setHeader("WWW-Authenticate", 'Bearer error="invalid_request"')
        elif isinstance(exception, JwtAuthenticationException):
            response.setHeader("WWW-Authenticate", 'Bearer error="invalid_token"')
        if (
            isinstance(
                exception,
                (
                    JwtAuthenticationException,
                    JwtRefreshException,
                    JwtRequestException,
                    JwtStorageException,
                ),
            )
            or current_auth_context().guard == "jwt"
        ):
            response.setHeader("Cache-Control", "no-store, private")
        return response
