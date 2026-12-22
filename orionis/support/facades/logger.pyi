# ruff: noqa: PYI021
# Keep public facade methods documented alongside their static signatures.
"""Declare the typed facade for the logger."""

import logging
from typing import ClassVar
from orionis.container.facades.facade import Facade
from orionis.logging.contracts.logger import ILogger

class Log(Facade):
    """Write records and manage the active logging channels."""

    name: ClassVar[str]

    @classmethod
    def getFacadeAccessor(cls) -> str:
        """Return the container key for the logger.

        Returns
        -------
        str
            Binding alias ``x-orionis-ILogger``.
        """

    @classmethod
    async def resolve(cls, *args: object, **kwargs: object) -> ILogger:
        """Resolve the logger from the application container.

        Parameters
        ----------
        *args : object
            Positional arguments passed to the container when resolving the service.
        **kwargs : object
            Named arguments passed to the container when resolving the service.

        Returns
        -------
        ILogger
            The logger bound to the active application.
        """

    @classmethod
    def info(cls, message: str) -> None:
        """Log an informational message.

        Parameters
        ----------
        message : str
            The message to log.

        Returns
        -------
        None
            The logger submits the record at INFO level to the configured handlers.
        """

    @classmethod
    def error(cls, message: str) -> None:
        """Log an error message.

        Parameters
        ----------
        message : str
            Error message to log.

        Returns
        -------
        None
            The logger submits the record at ERROR level to the configured handlers.
        """

    @classmethod
    def warning(cls, message: str) -> None:
        """Log a warning message.

        Parameters
        ----------
        message : str
            Warning message to log.

        Returns
        -------
        None
            The logger submits the record at WARNING level to the configured
            handlers.
        """

    @classmethod
    def debug(cls, message: str) -> None:
        """Log a debug message.

        Parameters
        ----------
        message : str
            Debug message to log.

        Returns
        -------
        None
            The logger submits the record at DEBUG level to the configured handlers.
        """

    @classmethod
    def critical(cls, message: str) -> None:
        """Log a critical message.

        Parameters
        ----------
        message : str
            Critical message to log.

        Returns
        -------
        None
            The logger submits the record at CRITICAL level to the configured
            handlers.
        """

    @classmethod
    def getLogger(cls) -> logging.Logger:
        """Return the internal logger instance for advanced usage.

        Returns
        -------
        logging.Logger
            The configured logger instance.
        """

    @classmethod
    def reloadConfiguration(cls) -> None:
        """Reload the logger configuration from the application.

        Returns
        -------
        None
            The logger applies the current application settings.
        """

    @classmethod
    def switchChannel(cls, channel_name: str) -> bool:
        """Switch to a different logging channel.

        Parameters
        ----------
        channel_name : str
            Name of the channel to switch to.

        Returns
        -------
        bool
            True if the switch was successful, False otherwise.
        """

    @classmethod
    def close(cls) -> None:
        """Close all handlers and release logger resources.

        Returns
        -------
        None
            The logger releases its active handlers.
        """

    @classmethod
    async def aclose(cls) -> None:
        """Drain queued records and close handlers without blocking the event loop.

        Returns
        -------
        None
            Pending records are drained before the handlers close.
        """

    @classmethod
    def getActiveChannels(cls) -> list[str]:
        """Return the names of active logging channels.

        Returns
        -------
        list[str]
            List containing the names of active logging channels.
        """

    @classmethod
    def getActiveChannel(cls) -> str | None:
        """Return the name of the currently active logging channel.

        Returns
        -------
        str | None
            The name of the active channel, or None if no channel is active.
        """

    @classmethod
    def getAvailableChannels(cls) -> list[str]:
        """Return all available logging channels from configuration.

        Returns
        -------
        list[str]
            List of all configured channel names.
        """
