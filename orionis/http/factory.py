# ruff: noqa: ANN401, PLR0913
# Keep established public and external protocol names and signatures.
"""Build every kind of HTTP response from a single entry-point."""

from __future__ import annotations
from collections.abc import Mapping  # noqa: TC003 - Resolve schema() at runtime.
from typing import TYPE_CHECKING, Any
from orionis.background.task import BackgroundTask  # noqa: TC001 - Runtime type hints.
from orionis.http._schema_response import SchemaResponseOptions
from orionis.http.enums.status import HTTPStatus  # noqa: TC001 - Runtime type hints.
from orionis.http.responses import (
    EventStreamResponse,
    FileResponse,
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    Response,
    StreamingResponse,
)
from orionis.schemas.schema import Schema
from orionis.support.facades.view import View

if TYPE_CHECKING:
    from collections.abc import AsyncIterable, Iterable
    from pathlib import Path
    from orionis.http.sse import ServerSentEvent
    from orionis.view.pending import PendingView


class ResponseFactory:
    """
    Build every kind of HTTP response from a single entry-point.

    Controllers use the module-level :data:`orionis.http.response` instance so they do
    not need to import a different class for each response type::

        return response.view("users.index", users=users)
        return response.json({"ok": True})
        return response.redirect("/login")
    """

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    def view(
        self,
        template: str,
        *,
        status_code: HTTPStatus | int = 200,
        headers: Mapping[str, str] | None = None,
        background: BackgroundTask | None = None,
        context: Mapping[str, Any] | None = None,
        **variables: Any,
    ) -> PendingView:
        """
        Render a template as an awaitable, chainable HTML response.

        Parameters
        ----------
        template : str
            Template name using dot notation (e.g. ``'users.index'``) or a
            relative path (e.g. ``'users/index.html'``).
        status_code : orionis.http.enums.HTTPStatus | int, optional
            HTTP status code for the rendered response.
        headers : collections.abc.Mapping[str, str] | None, optional
            Response headers. The SSR marker is added when not supplied.
        background : orionis.background.BackgroundTask | None, optional
            Task to run after the response is sent.
        context : collections.abc.Mapping[str, typing.Any] | None, optional
            Template variables, including names reserved for response options.
        **variables : typing.Any
            Additional template variables, overriding matching context entries.

        Returns
        -------
        orionis.view.pending.PendingView
            Awaitable proxy that resolves to an :class:`orionis.http.HTMLResponse` and
            accepts chained mutators such as ``withStatusCode()`` and
            ``withErrors()``.

        Raises
        ------
        TypeError
            If *context* is neither a mapping nor ``None``.

        Notes
        -----
        Response options are validated when the pending view is awaited.
        Chained mutations are applied after the initial options, in call order.
        """
        return View.make(
            template,
            status_code=status_code,
            headers=headers,
            background=background,
            context=context,
            **variables,
        )

    def html(
        self,
        content: str | bytes = "",
        status_code: HTTPStatus | int = 200,
        headers: Mapping[str, str] | None = None,
        background: BackgroundTask | None = None,
    ) -> HTMLResponse:
        """
        Build a response carrying raw HTML content.

        Parameters
        ----------
        content : str | bytes, optional
            HTML content to send.
        status_code : orionis.http.enums.HTTPStatus | int, optional
            The HTTP status code for the response.
        headers : collections.abc.Mapping[str, str] | None, optional
            Extra headers to include.
        background : orionis.background.BackgroundTask | None, optional
            Task to run after the response is sent.

        Returns
        -------
        orionis.http.HTMLResponse
            The configured HTML response.
        """
        return HTMLResponse(
            content=content,
            status_code=status_code,
            headers=headers,
            background=background,
        )

    def schema[T: Schema](
        self,
        content: T,
        *,
        status_code: HTTPStatus | int = 200,
        headers: Mapping[str, str] | None = None,
        background: BackgroundTask | None = None,
    ) -> T:
        """
        Configure a direct schema result without bypassing output validation.

        Return this value directly from the controller. The HTTP kernel validates
        it before creating the JSON response. Options belong to this request
        and never become fields of the schema.

        Parameters
        ----------
        content : orionis.schemas.Schema
            Schema instance to return.
        status_code : orionis.http.enums.HTTPStatus or int, optional
            Final status permitting a JSON body, defaulting to 200.
        headers : collections.abc.Mapping[str, str] or None, optional
            Additional response headers, copied at the time of the call.
        background : orionis.background.BackgroundTask or None, optional
            Task to run after the validated response is sent.

        Returns
        -------
        orionis.schemas.Schema
            The original instance with its concrete schema type preserved.

        Raises
        ------
        RuntimeError
            If called outside an active HTTP request.
        TypeError
            If the content or an option has an unsupported type.
        ValueError
            If the status forbids a JSON body or a header is invalid.
        """
        SchemaResponseOptions.bind(content, status_code, headers, background)
        return content

    def json(
        self,
        content: Any,
        status_code: HTTPStatus | int = 200,
        headers: Mapping[str, str] | None = None,
        background: BackgroundTask | None = None,
        *,
        indent: int | None = None,
        ensure_ascii: bool = False,
        separators: tuple[str, str] | None = None,
        default: Any | None = None,
    ) -> JSONResponse:
        """
        Build a response serialising the content as JSON.

        Parameters
        ----------
        content : typing.Any
            Content to serialise as JSON.
        status_code : orionis.http.enums.HTTPStatus | int, optional
            The HTTP status code for the response.
        headers : collections.abc.Mapping[str, str] | None, optional
            Extra headers to include.
        background : orionis.background.BackgroundTask | None, optional
            Task to run after the response is sent.
        indent : int | None, optional
            Indentation level for pretty-printing JSON.
        ensure_ascii : bool, optional
            Whether to escape non-ASCII characters.
        separators : tuple[str, str] | None, optional
            Item and key separators for JSON output.
        default : typing.Any | None, optional
            Custom encoder for unsupported types.

        Returns
        -------
        orionis.http.JSONResponse
            The configured JSON response.
        """
        return JSONResponse(
            content=content,
            status_code=status_code,
            headers=headers,
            background=background,
            indent=indent,
            ensure_ascii=ensure_ascii,
            separators=separators,
            default=default,
        )

    def text(
        self,
        content: str | bytes = "",
        status_code: HTTPStatus | int = 200,
        headers: Mapping[str, str] | None = None,
        background: BackgroundTask | None = None,
    ) -> PlainTextResponse:
        """
        Build a response carrying plain text content.

        Parameters
        ----------
        content : str | bytes, optional
            Plain text content to send.
        status_code : orionis.http.enums.HTTPStatus | int, optional
            The HTTP status code for the response.
        headers : collections.abc.Mapping[str, str] | None, optional
            Extra headers to include.
        background : orionis.background.BackgroundTask | None, optional
            Task to run after the response is sent.

        Returns
        -------
        orionis.http.PlainTextResponse
            The configured plain text response.
        """
        return PlainTextResponse(
            content=content,
            status_code=status_code,
            headers=headers,
            background=background,
        )

    def redirect(
        self,
        url: str,
        status_code: HTTPStatus | int = 302,
        headers: Mapping[str, str] | None = None,
        background: BackgroundTask | None = None,
    ) -> RedirectResponse:
        """
        Build a response redirecting the client to another URL.

        Parameters
        ----------
        url : str
            Target URL for the redirection.
        status_code : orionis.http.enums.HTTPStatus | int, optional
            Redirect status code (301, 302, 303, 307, 308).
        headers : collections.abc.Mapping[str, str] | None, optional
            Extra headers to include.
        background : orionis.background.BackgroundTask | None, optional
            Task to run after the response is sent.

        Returns
        -------
        orionis.http.RedirectResponse
            The configured redirect response.
        """
        return RedirectResponse(
            url=url,
            status_code=status_code,
            headers=headers,
            background=background,
        )

    def stream(
        self,
        content: AsyncIterable[bytes] | Iterable[bytes],
        status_code: HTTPStatus | int = 200,
        headers: Mapping[str, str] | None = None,
        media_type: str | None = None,
        background: BackgroundTask | None = None,
    ) -> StreamingResponse:
        """
        Build a response streaming byte chunks to the client.

        Parameters
        ----------
        content : collections.abc.AsyncIterable[bytes] | collections.abc.Iterable[bytes]
            Streaming content source.
        status_code : orionis.http.enums.HTTPStatus | int, optional
            The HTTP status code for the response.
        headers : collections.abc.Mapping[str, str] | None, optional
            Extra headers to include.
        media_type : str | None, optional
            Media type advertised for the stream.
        background : orionis.background.BackgroundTask | None, optional
            Task to run after the response is sent.

        Returns
        -------
        orionis.http.StreamingResponse
            The configured streaming response.
        """
        return StreamingResponse(
            content=content,
            status_code=status_code,
            headers=headers,
            media_type=media_type,
            background=background,
        )

    def eventStream(
        self,
        content: AsyncIterable[ServerSentEvent | str] | Iterable[ServerSentEvent | str],
        status_code: HTTPStatus | int = 200,
        headers: Mapping[str, str] | None = None,
        background: BackgroundTask | None = None,
    ) -> EventStreamResponse:
        """
        Build a streaming response carrying UTF-8 server-sent events.

        Parameters
        ----------
        content : ``AsyncIterable`` or ``Iterable``
            Typed events or text payloads, consumed lazily during delivery.
        status_code : orionis.http.enums.HTTPStatus | int, optional
            HTTP status code for the response.
        headers : collections.abc.Mapping[str, str] | None, optional
            Extra headers; Content-Length is discarded.
        background : orionis.background.BackgroundTask | None, optional
            Task to run after successful delivery and stream cleanup.

        Returns
        -------
        orionis.http.EventStreamResponse
            The configured server-sent event response.
        """
        return EventStreamResponse(
            content=content,
            status_code=status_code,
            headers=headers,
            background=background,
        )

    def file(
        self,
        path: str | Path,
        status_code: HTTPStatus | int = 200,
        headers: Mapping[str, str] | None = None,
        media_type: str | None = None,
        filename: str | None = None,
        chunk_size: int = 64 * 1024,
        background: BackgroundTask | None = None,
    ) -> FileResponse:
        """
        Build a response streaming a file from disk.

        Parameters
        ----------
        path : str | pathlib.Path
            Path to the file to serve.
        status_code : orionis.http.enums.HTTPStatus | int, optional
            The HTTP status code for the response.
        headers : collections.abc.Mapping[str, str] | None, optional
            Extra headers to include.
        media_type : str | None, optional
            Media type of the file; guessed from the path when omitted.
        filename : str | None, optional
            Name advertised in the ``Content-Disposition`` header.
        chunk_size : int, optional
            Size of the chunks read from disk.
        background : orionis.background.BackgroundTask | None, optional
            Task to run after the response is sent.

        Returns
        -------
        orionis.http.FileResponse
            The configured file response.
        """
        return FileResponse(
            path=path,
            status_code=status_code,
            headers=headers,
            media_type=media_type,
            filename=filename,
            chunk_size=chunk_size,
            background=background,
        )

    def download(
        self,
        path: str | Path,
        filename: str | None = None,
        headers: Mapping[str, str] | None = None,
        media_type: str | None = None,
        background: BackgroundTask | None = None,
    ) -> FileResponse:
        """
        Build a file response forced to be downloaded as an attachment.

        Parameters
        ----------
        path : str | pathlib.Path
            Path to the file to serve.
        filename : str | None, optional
            Name advertised to the client; defaults to the file name.
        headers : collections.abc.Mapping[str, str] | None, optional
            Extra headers to include.
        media_type : str | None, optional
            Media type of the file; guessed from the path when omitted.
        background : orionis.background.BackgroundTask | None, optional
            Task to run after the response is sent.

        Returns
        -------
        orionis.http.FileResponse
            The configured attachment response.
        """
        file_response = FileResponse(
            path=path,
            headers=headers,
            media_type=media_type,
            background=background,
        )
        name = filename or file_response.getPath().name
        file_response.setHeader(
            "content-disposition",
            f'attachment; filename="{name}"',
        )
        return file_response

    def noContent(
        self,
        status_code: HTTPStatus | int = 204,
        headers: Mapping[str, str] | None = None,
        background: BackgroundTask | None = None,
    ) -> Response:
        """
        Build an empty response, typically for ``204 No Content``.

        Parameters
        ----------
        status_code : orionis.http.enums.HTTPStatus | int, optional
            The HTTP status code for the response.
        headers : collections.abc.Mapping[str, str] | None, optional
            Extra headers to include.
        background : orionis.background.BackgroundTask | None, optional
            Task to run after the response is sent.

        Returns
        -------
        orionis.http.Response
            The configured empty response.
        """
        return Response(
            status_code=status_code,
            headers=headers,
            background=background,
        )

    def make(
        self,
        content: Any = None,
        status_code: HTTPStatus | int = 200,
        headers: Mapping[str, str] | None = None,
        media_type: str | None = None,
        background: BackgroundTask | None = None,
    ) -> Response:
        """
        Build a bare response with full control over its content.

        Parameters
        ----------
        content : typing.Any, optional
            The response content or stream.
        status_code : orionis.http.enums.HTTPStatus | int, optional
            The HTTP status code for the response.
        headers : collections.abc.Mapping[str, str] | None, optional
            Extra headers to include.
        media_type : str | None, optional
            Media type advertised for the content.
        background : orionis.background.BackgroundTask | None, optional
            Task to run after the response is sent.

        Returns
        -------
        orionis.http.Response
            The configured response.
        """
        return Response(
            content=content,
            status_code=status_code,
            headers=headers,
            media_type=media_type,
            background=background,
        )


# Stateless factory shared by every controller; safe to import directly.
response: ResponseFactory = ResponseFactory()
"""Stateless factory shared by every controller; safe to import directly."""
