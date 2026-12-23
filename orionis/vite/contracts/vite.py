"""Define the request-scoped Vite asset service contract."""

from abc import ABC, abstractmethod
from markupsafe import Markup  # noqa: TC002 - keep resolved contract annotations.


class IVite(ABC):
    """Resolve browser assets from a consistent snapshot of the current request."""

    @abstractmethod
    async def tags(self, *entries: str | list[str]) -> Markup:
        """Render tags for the selected browser entries.

        Parameters
        ----------
        *entries : str or list[str]
            Entry paths or a single list of paths. Omit to use the only entry.

        Returns
        -------
        ``markupsafe.Markup``
            Styles, module preloads and scripts in dependency order.
        """

    @abstractmethod
    async def asset(self, path: str) -> str:
        """Resolve a browser URL for a source asset.

        Parameters
        ----------
        path : str
            Source path or explicit manifest key.

        Returns
        -------
        str
            URL of the selected asset.
        """

    @abstractmethod
    async def version(self) -> str | None:
        """Return the version of the active build.

        Returns
        -------
        str or None
            Manifest fingerprint or None for a live development server.
        """

    @abstractmethod
    async def reactRefresh(self) -> Markup:
        """Render the preamble for React Refresh.

        Returns
        -------
        ``markupsafe.Markup``
            Initialization script for live development or empty markup.
        """
