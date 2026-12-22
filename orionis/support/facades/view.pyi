# ruff: noqa: ANN401, PYI021
# Templates accept arbitrary context values.
"""Declare the typed facade for the view factory."""

from collections.abc import Mapping
from typing import Any
from orionis.background.task import BackgroundTask
from orionis.container.facades.facade import Facade
from orionis.http.enums.status import HTTPStatus
from orionis.view.contracts.factory import IViewFactory
from orionis.view.pending import PendingView

class View(Facade):
    """Prepare HTML responses from templates and context data."""

    @classmethod
    def getFacadeAccessor(cls) -> type[IViewFactory]:
        """Return the container key for the view factory.

        Returns
        -------
        type[IViewFactory]
            The ``IViewFactory`` interface registered with the application.
        """

    @classmethod
    async def resolve(cls, *args: object, **kwargs: object) -> IViewFactory:
        """Resolve the view factory from the application container.

        Parameters
        ----------
        *args : object
            Positional arguments passed to the container when resolving the service.
        **kwargs : object
            Named arguments passed to the container when resolving the service.

        Returns
        -------
        IViewFactory
            The view factory bound to the active application.
        """

    @classmethod
    def make(
        cls,
        template: str,
        *,
        status_code: HTTPStatus | int = 200,
        headers: Mapping[str, str] | None = None,
        background: BackgroundTask | None = None,
        context: Mapping[str, Any] | None = None,
        **variables: Any,
    ) -> PendingView:
        """Prepare a template render as an awaitable, chainable response.

        Parameters
        ----------
        template : str
            Template name using dot notation (e.g. ``'users.index'``) or a direct
            path relative to a configured template directory.
        status_code : HTTPStatus | int, optional
            HTTP status code for the rendered response.
        headers : Mapping[str, str] | None, optional
            Response headers. The SSR marker is added when not supplied.
        background : BackgroundTask | None, optional
            Task to run after the response is sent.
        context : Mapping[str, Any] | None, optional
            Template variables, including names reserved for response options.
        **variables : Any
            Additional template variables, overriding matching context entries.

        Returns
        -------
        PendingView
            An awaitable HTML response with chainable response settings.
        """
