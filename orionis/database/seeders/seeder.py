"""Define the base class for asynchronous database seeders."""

from abc import ABC, abstractmethod


class Seeder(ABC):
    """Define the base class for asynchronous database seeders."""

    __slots__ = ()
    """Declare that this class introduces no additional instance slots."""

    @abstractmethod
    async def run(self) -> None:
        """
        Insert the application data described by this seeder.

        Returns
        -------
        None
            No return value.
        """
