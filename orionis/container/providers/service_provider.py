# ruff: noqa: TC001
# Resolve the provider's application annotation during dependency injection.
"""Define optional registration and startup hooks for service providers."""

from orionis.container.contracts.service_provider import IServiceProvider
from orionis.foundation.contracts.application import IApplication


class ServiceProvider(IServiceProvider):
    """Define optional registration and startup hooks for service providers."""

    def __init__(
        self,
        app: IApplication,
    ) -> None:
        """
        Initialize a new ServiceProvider instance with the given application container.

        Parameters
        ----------
        app : orionis.IApplication
            The application container instance to which this service
            provider will be attached.

        Returns
        -------
        None
            This constructor does not return a value.
        """
        self.app = app
        """
        The application container instance to which this service provider will be
        attached.
        """

    def register(self) -> None:
        """
        Register services and components into the application container.

        Subclasses may override this synchronous hook to bind services,
        configurations, or other components to the application container. It is called
        during the application's service registration phase.

        Returns
        -------
        None
            This method does not return a value.

        Notes
        -----
        This method must be synchronous. Asynchronous operations are not supported
        in this method.
        """

    async def boot(self) -> None:
        """
        Perform post-registration initialization tasks.

        This asynchronous method is called after all services have been registered.
        Subclasses may override this method to initialize services or perform operations
        required at application boot time.

        Returns
        -------
        None
            This method does not return a value.
        """
