# ruff: noqa: PYI021
# Keep public facade methods documented alongside their static signatures.
"""Declare the typed facade for the console command dispatcher."""

from typing import Any
from orionis.console.entities.command import CommandInfo
from orionis.console.fluent.contracts.command import ICommand
from orionis.console.core.contracts.reactor import IReactor
from orionis.container.facades.facade import Facade

class Reactor(Facade):
    """Register and run console commands through Reactor."""

    @classmethod
    def getFacadeAccessor(cls) -> str:
        """Return the container key for the console command dispatcher.

        Returns
        -------
        str
            Binding alias ``x-orionis-IReactor``.
        """

    @classmethod
    async def resolve(cls, *args: object, **kwargs: object) -> IReactor:
        """Resolve the console command dispatcher from the application container.

        Parameters
        ----------
        *args : object
            Positional arguments passed to the container when resolving the service.
        **kwargs : object
            Named arguments passed to the container when resolving the service.

        Returns
        -------
        IReactor
            The console command dispatcher bound to the active application.
        """

    @classmethod
    def command(
        cls,
        signature: str,
        handler: list[type[Any] | str | None] | str,
    ) -> ICommand:
        """Register a command and return its fluent configuration.

        Parameters
        ----------
        signature : str
            Signature used to identify the command.
        handler : list[type[Any] | str | None] | str
            Handler definition forwarded to the loader. Default the method to
            ``__call__`` when omitted.

        Returns
        -------
        ICommand
            Fluent command definition for further configuration.
        """

    @classmethod
    async def hasCommand(cls, signature: str) -> bool:
        """Check whether the command signature is registered.

        Parameters
        ----------
        signature : str
            Signature of the command to locate.

        Returns
        -------
        bool
            ``True`` if the loader finds the command, otherwise ``False``.
        """

    @classmethod
    async def call(
        cls,
        signature: str,
        args: list[str] | None = None,
    ) -> int:
        """Execute a command in an isolated failure-reporting context.

        Parameters
        ----------
        signature : str
            Registered command signature to execute.
        args : list[str] | None, optional
            Command-line tokens to parse. Use an empty list when ``None``.

        Returns
        -------
        int
            Handler exit code, ``0`` for non-integer results, or ``1`` for failures
            handled during dispatch.
        """

    @classmethod
    async def info(cls) -> list[CommandInfo]:
        """Return cached metadata for non-internal commands.

        Returns
        -------
        list[CommandInfo]
            Dictionaries containing ``timestamps``, ``signature``, ``description``,
            ``arguments``, ``object``, and ``method``, sorted by signature.
        """
