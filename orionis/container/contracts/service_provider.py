"""Define the contract for service provider implementations."""

from __future__ import annotations
from abc import ABC, abstractmethod


class IServiceProvider(ABC):
    """Define the contract for service provider implementations."""

    @abstractmethod
    def register(self) -> None:
        """
        Register services and components into the application container.

        This synchronous method must be implemented by subclasses to bind services,
        configurations, or other components to the application container. It is called
        during the application's service registration phase.

        Returns
        -------
        None
            This method does not return a value.

        Raises
        ------
        NotImplementedError
            If the method is not overridden in a subclass.

        Notes
        -----
        This method must be synchronous. Asynchronous operations are not supported
        in this method.
        """

    @abstractmethod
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
