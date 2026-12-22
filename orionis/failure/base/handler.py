# ruff: noqa: TC001
# Preserve concrete handler dependencies and callback types for runtime reflection.
"""Select default logging and deferred presentation for application failures."""

from functools import partial
from typing import ClassVar
import warnings
from orionis.auth.context.functions import current_auth_context
from orionis.auth.exceptions import (
    AuthenticationException,
    AuthorizationException,
    JwtAuthenticationException,
    JwtRefreshException,
    JwtRequestException,
    JwtStorageException,
)
from orionis.console.output.console import Console
from orionis.foundation.contracts.application import IApplication
from orionis.failure.contracts.handler import IBaseExceptionHandler
from orionis.failure.entities.context import FailureContext
from orionis.failure.entities.handling import FailureHandling
from orionis.failure.entities.throwable import Throwable
from orionis.http.adapters.request.contracts.transport import TransportAdapter
from orionis.http.default.responses import DefaultResponses
from orionis.http.layer.web.exceptions import CSRFTokenMismatchException
from orionis.http.payload.body import PayloadTooLargeException
from orionis.http.request import Request
from orionis.http.request import UnsupportedMediaTypeException
from orionis.http.responses import Response
from orionis.http.routes.exceptions.method_not_allowed import MethodNotAllowed
from orionis.http.routes.exceptions.route_not_found import RouteNotFound
from orionis.logging.contracts.logger import ILogger

# Map handled exception types to their public HTTP status and message.
_HTTP_STATUS_MAP: dict[type[BaseException], tuple[int, str]] = {
    JwtRequestException: (400, "Invalid bearer request"),
    JwtRefreshException: (400, "Invalid refresh token"),
    JwtStorageException: (503, "Authentication service temporarily unavailable"),
    AuthenticationException: (401, "Unauthenticated"),
    AuthorizationException: (403, "This action is unauthorized"),
    RouteNotFound: (404, "Route not found"),
    MethodNotAllowed: (405, "Method not allowed"),
    PayloadTooLargeException: (413, "Payload too large"),
    UnsupportedMediaTypeException: (415, "Unsupported media type"),
    CSRFTokenMismatchException: (419, "CSRF token mismatch"),
}
"""Map handled exception types to their public HTTP status and message."""


def _bearer_challenge(exception: BaseException, guard: str | None) -> str | None:
    """
    Select the HTTP authentication challenge for a bearer failure.

    Parameters
    ----------
    exception : BaseException
        Failure being presented to the HTTP client.
    guard : str or None
        Authentication guard for the current request.

    Returns
    -------
    str or None
        Value for the WWW-Authenticate header when the client needs a challenge.
    """
    if isinstance(exception, JwtRequestException):
        return 'Bearer error="invalid_request"'
    if isinstance(exception, JwtAuthenticationException):
        return 'Bearer error="invalid_token"'
    if isinstance(exception, AuthenticationException) and guard in ("token", "jwt"):
        return "Bearer"
    return None


class BaseExceptionHandler(IBaseExceptionHandler):
    """Select logging and protocol presentation through one failure hook."""

    dont_catch: ClassVar[frozenset[type[BaseException]]] = frozenset()
    """Exceptions that should not be caught by the handler."""

    def __init__(
        self,
        default_responses: DefaultResponses,
        application: IApplication,
    ) -> None:
        """
        Initialize the BaseExceptionHandler instance.

        Parameters
        ----------
        default_responses : orionis.http.default.responses.DefaultResponses
            Default responses for HTTP error handling.
        application : orionis.IApplication
            The application instance containing configuration and context.

        Returns
        -------
        None
            This method does not return a value.
        """
        # Default responses for HTTP error handling
        self.__default_responses = default_responses
        """Default responses for HTTP error handling."""
        self.__application = application
        """The application instance containing configuration and context."""

    async def handleFailure(
        self,
        exception: BaseException,
        context: FailureContext,
    ) -> FailureHandling:
        """
        Select default effects without logging or rendering during observation.

        Parameters
        ----------
        exception : BaseException
            Original exception, including expected failures.
        context : FailureContext
            Immutable origin, phase and correlation of the failure.

        Returns
        -------
        FailureHandling
            Logging and presentation owned by this incident's execution.

        Notes
        -----
        Return this plan from application overrides to preserve default effects.
        Logging runs after the hook returns; presentation runs only when the
        protocol owner requests it. Neither operation invokes this hook again.
        """
        if self.isExceptionIgnored(exception):
            return FailureHandling()
        return FailureHandling(
            logging=(
                partial(self.__log, exception)
                if not context.expected and context.reporting_allowed
                else None
            ),
            presentation=partial(self.__present, exception),
        )

    async def handleResult(
        self,
        value: object,
        context: FailureContext,
    ) -> FailureHandling | None:
        """
        Observe a declared failed result without creating an exception.

        Parameters
        ----------
        value : object
            Failed outcome supplied by its execution owner.
        context : FailureContext
            Immutable origin, phase and correlation of the outcome.

        Returns
        -------
        None
            No return value.

        Notes
        -----
        This default hook does not log or render. Application handlers may
        override it to apply policy without observing the outcome a second time.
        """
        del value, context

    def toThrowable(
        self,
        exception: BaseException,
    ) -> Throwable:
        """
        Convert an exception to a structured Throwable object.

        Parameters
        ----------
        exception : BaseException
            Exception instance to be converted.

        Returns
        -------
        orionis.failure.entities.Throwable
            Structured Throwable object containing class, message, arguments,
            and traceback.
        """
        # Preserve the original argument count while exposing text values.
        str_args = tuple(map(str, exception.args))

        # Create and return the Throwable object
        return Throwable(
            classtype=type(exception),
            message=str(exception),
            args=str_args,
            traceback=exception.__traceback__,
        )

    def isExceptionIgnored(
        self,
        exception: BaseException,
    ) -> bool:
        """
        Determine whether the given exception should be ignored.

        Parameters
        ----------
        exception : BaseException
            The exception instance to check.

        Returns
        -------
        bool
            True if the exception should be ignored, otherwise False.

        Raises
        ------
        TypeError
            If the supplied value is not an exception instance.
        """
        # Ensure the input is an exception instance
        if not isinstance(exception, BaseException):
            error_msg = f"Expected BaseException, got {type(exception).__name__}"
            raise TypeError(error_msg)

        # Check whether the exact exception class is configured to be ignored.
        return type(exception) in self.dont_catch

    async def __log(
        self,
        exception: BaseException,
        log: ILogger | None = None,
    ) -> Throwable:
        """
        Log an exception and its traceback as a single error record.

        Preserve chained exceptions and notes using the original exception
        information, even when reporting outside an active ``except`` block.

        Parameters
        ----------
        exception : BaseException
            The exception instance that was caught.
        log : ILogger, optional
            Existing logger supplied by a legacy caller.

        Returns
        -------
        Throwable
            The same structured exception that was logged.
        """
        # Convert the exception into a structured Throwable object
        throwable = self.toThrowable(exception)
        if log is None:
            log = await self.__application.make(ILogger)
        log.getLogger().error(
            "[%s] %s",
            throwable.classtype.__name__,
            throwable.message,
            exc_info=(type(exception), exception, throwable.traceback),
        )
        return throwable

    async def __presentCLI(
        self,
        exception: BaseException,
        console: Console | None = None,
    ) -> None:
        """Print an exception on the supplied console or the application console.

        Parameters
        ----------
        exception : BaseException
            The failure selected for presentation.
        console : Console, optional
            Existing console supplied by a legacy caller.

        Returns
        -------
        None
            Write the exception to the selected console.
        """
        if console is None:
            console = await self.__application.make(Console)
        console.exception(exception)

    async def __present(
        self,
        exception: BaseException,
        *,
        flow: str,
        request: Request | TransportAdapter | None = None,
    ) -> Response | None:
        """
        Present the exception only when its HTTP or CLI owner requests it.

        Parameters
        ----------
        exception : BaseException
            The exception instance that was caught.
        flow : str
            Protocol whose execution owner requested presentation.
        request : Request or TransportAdapter or None, optional
            Request that supplies the response format and HTTP debug context.

        Returns
        -------
        orionis.http.Response | None
            Rendered HTTP response, or ``None`` for CLI output or an absent request.
        """
        if flow == "cli":
            await self.__presentCLI(exception)
            return None
        if flow != "http" or request is None:
            return None

        # Determine if the client expects a JSON response
        wants_json: bool = request.wantsJson()

        # Preserve defined HTTP statuses in both debug and production modes.
        exc_type = type(exception)

        for ancestor in exc_type.__mro__:
            mapped = _HTTP_STATUS_MAP.get(ancestor)
            if mapped is None:
                continue
            status_code, content = mapped
            guard = current_auth_context().guard
            jwt_failure = guard == "jwt" or isinstance(
                exception,
                (
                    JwtAuthenticationException,
                    JwtRefreshException,
                    JwtRequestException,
                    JwtStorageException,
                ),
            )
            response = await self.__default_responses.error(
                status_code=status_code,
                content=content,
                expects_json=wants_json or jwt_failure,
            )
            challenge = _bearer_challenge(exception, guard)
            if challenge is not None:
                response.setHeader("WWW-Authenticate", challenge)
            if jwt_failure:
                response.setHeader("Cache-Control", "no-store, private")
            return response

        # Hide unhandled exception details when the application is not in debug mode.
        if not self.__application.config("app.debug"):
            return await self.__default_responses.error(
                status_code=500,
                content="Internal Server Error",
                expects_json=wants_json,
            )

        # Build the debug response with the request details and exception.
        is_adapter: bool = isinstance(request, TransportAdapter)
        return await self.__default_responses.exception(
            request_path=request.path() if is_adapter else request.path,
            request_method=request.method() if is_adapter else request.method,
            exception=exception,
            status_code=500,
        )

    # Deprecated compatibility methods. Keep last for removal in a future version.

    async def report(
        self,
        exception: BaseException,
        log: ILogger,
    ) -> Throwable | None:
        """
        Log an exception immediately using the supplied logger.

        Parameters
        ----------
        exception : BaseException
            The exception instance that was caught.
        log : orionis.logging.contracts.ILogger
            The logger instance for error reporting.

        Returns
        -------
        orionis.failure.entities.Throwable or None
            The structured exception if reported, otherwise None when ignored.

        Warnings
        --------
        Deprecated and will be removed in a future version. Override
        ``handleFailure`` and return a ``FailureHandling`` plan instead.
        Calling this method emits ``DeprecationWarning``.
        """
        warnings.warn(
            "BaseExceptionHandler.report() is deprecated and will be removed "
            "in a future version. Override handleFailure() and return a "
            "FailureHandling plan instead.",
            DeprecationWarning,
            stacklevel=2,
        )
        if self.isExceptionIgnored(exception):
            return None

        return await self.__log(exception, log)

    async def handleCLI(
        self,
        exception: BaseException,
        console: Console,
    ) -> None:
        """
        Render an exception immediately using the supplied console.

        Parameters
        ----------
        exception : BaseException
            The exception instance that was caught.
        console : orionis.console.output.console.Console
            The console instance for output.

        Returns
        -------
        None
            This method does not return a value.

        Warnings
        --------
        Deprecated and will be removed in a future version. Override
        ``handleFailure`` and return a ``FailureHandling`` plan instead.
        Calling this method emits ``DeprecationWarning``.
        """
        warnings.warn(
            "BaseExceptionHandler.handleCLI() is deprecated and will be removed "
            "in a future version. Override handleFailure() and return a "
            "FailureHandling plan instead.",
            DeprecationWarning,
            stacklevel=2,
        )
        if self.isExceptionIgnored(exception):
            return

        await self.__presentCLI(exception, console)

    async def handleHTTP(
        self,
        exception: BaseException,
        request: Request | TransportAdapter,
    ) -> Response | None:
        """
        Render an exception immediately as an HTTP response.

        Parameters
        ----------
        exception : BaseException
            The exception instance that was caught.
        request : Request | TransportAdapter
            The HTTP request instance or transport adapter that was being processed.

        Returns
        -------
        orionis.http.Response | None
            The HTTP response if handled, otherwise None when ignored.

        Warnings
        --------
        Deprecated and will be removed in a future version. Override
        ``handleFailure`` and return a ``FailureHandling`` plan instead.
        Calling this method emits ``DeprecationWarning``.
        """
        warnings.warn(
            "BaseExceptionHandler.handleHTTP() is deprecated and will be removed "
            "in a future version. Override handleFailure() and return a "
            "FailureHandling plan instead.",
            DeprecationWarning,
            stacklevel=2,
        )
        if self.isExceptionIgnored(exception):
            return None

        return await self.__present(exception, flow="http", request=request)
