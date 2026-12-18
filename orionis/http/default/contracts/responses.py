"""Define the contract for default responses implementations."""

from __future__ import annotations
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING
from orionis.http.enums.status import HTTPStatus

if TYPE_CHECKING:
    from orionis.http.request import Request
    from orionis.http.responses import (
        FileResponse,
        HTMLResponse,
        JSONResponse,
        Response,
    )


class IDefaultResponses(ABC):
    """Define the contract for default responses implementations."""

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    @abstractmethod
    async def favicon(self) -> FileResponse | Response:
        """
        Return the favicon file response or a 404 response if not found.

        Searches for a favicon in the public storage directory using common
        favicon file names and content types. If not found, attempts to use
        the framework's internal fallback favicon. Caches the result for
        subsequent calls.

        Returns
        -------
        orionis.http.FileResponse or orionis.http.Response
            A FileResponse containing the favicon if found, otherwise a
            Response with status 404.
        """

    @abstractmethod
    async def robotsTxt(self) -> FileResponse | Response:
        """
        Return the robots.txt file or a 404 response if not found.

        Search for a robots.txt file in the public storage directory. If not
        found, check for a fallback file. Cache the result for future calls.

        Returns
        -------
        orionis.http.FileResponse or orionis.http.Response
            FileResponse with robots.txt if found, otherwise Response with 404.
        """

    @abstractmethod
    async def sitemapXml(self) -> FileResponse | Response:
        """
        Return the public sitemap.xml file, or a 404 response when absent.

        Retain the selected path and read its current metadata for each response.

        Returns
        -------
        orionis.http.FileResponse or orionis.http.Response
            FileResponse with sitemap.xml if found, otherwise Response with status 404.
        """

    async def docs(self) -> HTMLResponse:
        """Load the bundled Swagger UI without serializing the contract.

        Returns
        -------
        orionis.http.HTMLResponse
            Interactive API documentation for the current application.
        """
        raise NotImplementedError

    async def openapi(self) -> Response:
        """Serve the OpenAPI document for the active HTTP route inventory.

        Returns
        -------
        orionis.http.Response
            The selected contract as JSON or a sanitized error response.
        """
        raise NotImplementedError

    @abstractmethod
    async def health(self, request: Request) -> HTMLResponse | JSONResponse:
        """
        Render the application health state as an HTML or JSON response.

        Parameters
        ----------
        request : orionis.http.Request
            The HTTP request object.

        Returns
        -------
        orionis.http.HTMLResponse or orionis.http.JSONResponse
            HTMLResponse with the state page content or JSONResponse with the
            application status. Status is 200 if healthy, 503 if under
            maintenance.
        """

    @abstractmethod
    async def error(
        self,
        status_code: int | HTTPStatus,
        content: str | dict,
        *,
        expects_json: bool,
        headers: dict[str, str] | None = None,
    ) -> HTMLResponse | JSONResponse:
        """
        Return an error page or JSON response for the specified status code.

        Parameters
        ----------
        status_code : int | orionis.http.enums.HTTPStatus
            Integer HTTP status between 100 and 599. Unlisted codes use
            an ``HTTP <code>`` label on the HTML page.
        content : str | dict
            Content of the error to display. A str is used as the message;
            a dict is serialised directly into the JSON payload or extracted
            via its ``message`` key for HTML rendering. The HTML description
            is escaped text; JSON preserves the supplied values.
        expects_json : bool
            If True, returns a JSON response; otherwise, returns HTML.
        headers : dict[str, str] | None, optional
            Additional headers to include in the response.

        Returns
        -------
        orionis.http.HTMLResponse or orionis.http.JSONResponse
            HTMLResponse with rendered error page, or JSONResponse if
            expects_json is True.

        Raises
        ------
        TypeError
            If status_code is not an integer.
        ValueError
            If status_code is outside the range 100 to 599.
        """

    @abstractmethod
    async def exception(
        self,
        request_path: str,
        request_method: str,
        exception: BaseException,
        status_code: int | HTTPStatus = HTTPStatus.INTERNAL_SERVER_ERROR,
    ) -> HTMLResponse:
        """
        Render an exception page with request and traceback details.

        Parameters
        ----------
        request_path : str
            Path of the request that caused the exception.
        request_method : str
            HTTP method of the request that caused the exception.
        exception : BaseException
            Exception instance to be rendered.
        status_code : int | orionis.http.enums.HTTPStatus, optional
            HTTP status code for the response. Defaults to 500.

        Returns
        -------
        orionis.http.HTMLResponse
            Rendered exception page as an HTMLResponse with the given status code.
        """

    @abstractmethod
    async def dump(self, content: str) -> HTMLResponse:
        """
        Wrap an escaped variable dump in the framework's diagnostic layout.

        Parameters
        ----------
        content : str
            Trusted HTML fragment produced by ``VarDumper.toHtml()``.
            Variable values and type labels must already be escaped.

        Returns
        -------
        orionis.http.HTMLResponse
            Uncached debug page using the shared local styles and fonts.
        """

    @abstractmethod
    def asset(self, path: str) -> FileResponse | Response:
        """
        Return an allowlisted framework asset, or a 404 response.

        Parameters
        ----------
        path : str
            Asset path relative to the framework's public asset prefix.

        Returns
        -------
        orionis.http.FileResponse or orionis.http.Response
            Packaged static file when allowed and present, otherwise a 404.
        """
