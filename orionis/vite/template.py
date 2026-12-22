"""Expose Vite to Jinja without retaining a request in the global environment."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from markupsafe import Markup
    from orionis.foundation.contracts.application import IApplication


_SERVICE = "orionis.vite"
"""Resolve the scoped service without importing the Vite renderer."""


class TemplateVite:
    """Resolve the current request's Vite service for each Jinja invocation."""

    def __init__(self, app: IApplication) -> None:
        """
        Initialize the template helper.

        Parameters
        ----------
        app : ``IApplication``
            Container that manages request scopes.

        Returns
        -------
        None
            Store the application for later service resolution.
        """
        self.app = app
        """Resolve Vite through this application's active request scope."""

    async def __call__(self, *entries: str | list[str]) -> Markup:
        """
        Render Vite tags in the active request scope.

        Parameters
        ----------
        *entries : str or list[str]
            Entry paths as positional strings or a single flat list.

        Returns
        -------
        ``markupsafe.Markup``
            Stylesheets, module preloads and scripts for the selected entries.
        """
        service = await self.app.make(_SERVICE)
        return await service.tags(*entries)

    async def asset(self, path: str) -> str:
        """
        Resolve a source asset in the active request scope.

        Parameters
        ----------
        path : str
            Relative source path or manifest key.

        Returns
        -------
        str
            Browser URL for the development or compiled asset.
        """
        service = await self.app.make(_SERVICE)
        return await service.asset(path)

    async def reactRefresh(self) -> Markup:  # NOSONAR - Orionis public API
        """
        Render the React Refresh preamble for Jinja.

        Returns
        -------
        ``markupsafe.Markup``
            Initialization script for live development or empty markup.
        """
        service = await self.app.make(_SERVICE)
        return await service.reactRefresh()

    react_refresh = reactRefresh
    """Expose the existing snake-case name to Jinja templates."""
