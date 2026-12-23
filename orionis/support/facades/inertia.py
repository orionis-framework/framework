"""Expose the current Inertia visit through a request-scoped facade."""

from orionis.container.facades.facade import ScopedFacade
from orionis.inertia.contracts import IInertia


class Inertia(ScopedFacade):
    """Render pages and navigate using the active request's Inertia service."""

    @classmethod
    def getFacadeAccessor(cls) -> type[IInertia]:
        """Return the service key shared with dependency injection.

        Returns
        -------
        type[IInertia]
            Inertia renderer registered for page requests.
        """
        return IInertia
