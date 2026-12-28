"""
Bootstrap the console runtime and dispatch command invocations.

Route help, interactive sessions and ordinary commands after boot.
"""

from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar
from orionis.console._arguments import LAUNCHER_TOKENS, command_index
from orionis.console.contracts.kernel import IKernelCLI
from orionis.console.core.contracts.reactor import IReactor

if TYPE_CHECKING:
    from orionis.foundation.contracts.application import IApplication


class KernelCLI(IKernelCLI):
    """
    Bootstrap the console runtime and dispatch command invocations.

    Reuse the application and dispatcher resolved during boot.
    """

    __slots__ = ("__application", "__reactor")
    """
    Declare the instance attribute slots reserved by this class.
    """

    IGNORE_FLAGS: ClassVar[frozenset[str]] = LAUNCHER_TOKENS
    """
    Ignore flags used by ``KernelCLI``.
    """

    _HELP_FLAGS: ClassVar[frozenset[str]] = frozenset({"help", "--help", "-h"})
    """
    Recognize requests for the command list.
    """

    async def boot(
        self,
        application: IApplication,
    ) -> None:
        """
        Initialize the kernel CLI and register commands with the reactor.

        Parameters
        ----------
        application : orionis.IApplication
            The application instance used to create the reactor.

        Returns
        -------
        None
            This method does not return a value.
        """
        # Create and assign the reactor instance using the application factory.
        self.__application = application
        """
        Reuse the booted application when opening the interactive explorer.
        """
        self.__reactor: IReactor = await application.make(IReactor)
        """
        Create and assign the reactor instance using the application factory.
        """

    async def handle(self, args: list[str] | None = None) -> int:
        """
        Process and dispatch command line arguments to the appropriate handler.

        Parameters
        ----------
        args : list of str, optional
            List of command line arguments.

        Returns
        -------
        int
            The exit code from the command execution.
        """
        # Validate that args is a list or None
        if args is not None and not isinstance(args, list):
            error_msg = "Arguments must be provided as a list."
            raise TypeError(error_msg)

        if args:
            del args[: command_index(args, self.IGNORE_FLAGS)]

        # If no command remains after stripping flags, show help
        if not args or args[0] in self._HELP_FLAGS:
            return await self.__reactor.call("list")

        if args[0] == "reactor":
            from orionis.console.interactive.session import explore  # noqa: PLC0415

            return await explore(self.__application, self.__reactor, args[1:])

        # Dispatch command with remaining arguments
        return await self.__reactor.call(args[0], args[1:])
