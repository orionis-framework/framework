"""Bind the native Vite services without loading files during startup."""

from orionis.container.providers.service_provider import ServiceProvider
from orionis.vite.assets.paths import ApplicationVitePaths, VitePaths
from orionis.vite.contracts.vite import IVite
from orionis.vite.vite import Vite


class ViteServiceProvider(ServiceProvider):
    """Provide application paths and request-scoped Vite assets on demand."""

    def register(self) -> None:
        """Bind the shared settings and the request-local asset service.

        Returns
        -------
        None
            Defer path resolution until a template or command uses Vite.
        """
        self.app.singleton(VitePaths, ApplicationVitePaths)
        self.app.scoped(IVite, Vite, alias="orionis.vite")
