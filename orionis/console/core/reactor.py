# ruff: noqa: BLE001, PLR0913, SLF001, TC001
# Keep runtime reflection annotations and intentionally deferred imports.
# Keep established public and external protocol names and signatures.
# Preserve error ownership, cleanup, and non-recursive failure reporting.
"""
Resolve and execute registered console commands.

Share the command registry between CLI and application invocations.
"""

import argparse
from contextlib import suppress
import operator
import sys
from typing import Any
from orionis.console.base.contracts.command import IBaseCommand
from orionis.console.core.contracts.reactor import IReactor
from orionis.console.core.loader import Loader
from orionis.console.entities.command import Command, CommandInfo
from orionis.console.fluent.contracts.command import ICommand
from orionis.console.output.executor import Executor
from orionis.console.output.help_command import HelpCommand
from orionis.failure.contracts.catch import ICatch
from orionis.failure.enums.kernel_type import KernelContext
from orionis.failure.runtime import capture, capture_result, operation
from orionis.foundation.contracts.application import IApplication
from orionis.logging.contracts.logger import ILogger
from orionis.support.performance.counter import PerformanceCounter
from orionis.support.types.sentinel import MISSING


def _is_internal(signature: str) -> bool:
    """
    Identify commands hidden from the public listing.

    Parameters
    ----------
    signature : str
        Registered command name.

    Returns
    -------
    bool
        Whether double underscores enclose the signature.
    """
    return signature.startswith("__") and signature.endswith("__")


async def _command_labels(reactor: IReactor) -> list[tuple[str, str]]:
    """
    Read the built-in listing or honor a custom reactor's command information.

    Parameters
    ----------
    reactor : orionis.console.core.contracts.reactor.IReactor
        Reactor selected by the application's console kernel.

    Returns
    -------
    list[tuple[str, str]]
        Visible signatures and descriptions in display order.
    """
    if type(reactor) is Reactor:
        labels = await reactor._metadataLabels()
        if labels is not None:
            return labels
    return [(cmd["signature"], cmd["description"]) for cmd in await reactor.info()]


class Reactor(IReactor):
    """
    Resolve and execute registered console commands.

    Dispatch commands through the application container.
    """

    def __init__(
        self,
        app: IApplication,
        loader: Loader,
        executer: Executor,
        logger: ILogger,
        catch: ICatch,
        performance_counter: PerformanceCounter,
    ) -> None:
        """
        Initialize the command dispatcher and its services.

        Parameters
        ----------
        app : orionis.foundation.contracts.application.IApplication
            Application container used to resolve and invoke command handlers.
        loader : orionis.console.core.loader.Loader
            Loader used to register and discover commands.
        executer : orionis.console.output.executor.Executor
            Output service used to display command execution status.
        logger : orionis.logging.contracts.logger.ILogger
            Logger used to record command outcomes.
        catch : orionis.failure.contracts.catch.ICatch
            Exception handler used to present command failures.
        performance_counter : orionis.support.performance.counter.PerformanceCounter
            Timer used to measure command execution.

        Returns
        -------
        None
            Initialize the dispatcher with an empty metadata cache.
        """
        # Set the application instance for command processing
        self.__app = app
        """
        Resolve command dependencies through the application.
        """

        # Initialize the list for fluent command definitions
        self.__loader = loader
        """
        Load registered command definitions.
        """

        # Initialize the executor for command output management
        self.__executer = executer
        """
        Run commands through the configured executor.
        """

        # Initialize the logger service for logging command execution details
        self.__logger = logger
        """
        Log command execution details.
        """

        # Initialize the performance counter for measuring command execution time
        self.__performance_counter = performance_counter
        """
        Measure command execution time.
        """

        # Store the catch instance for exception handling
        self.__catch = catch
        """
        Handle command exceptions.
        """

        # Initialize cache for command information
        self.__cache_info: list[CommandInfo] | None = None
        """
        Initialize cache for command information.
        """

    def __parseCommandArgs(
        self,
        command: Command,
        args: list[str] | None = None,
    ) -> dict:
        """
        Parse command arguments and omit values marked as missing.

        Parameters
        ----------
        command : orionis.console.entities.command.Command
            Command whose argument parser supplies the parsed values.
        args : list[str] or None, optional
            Command-line tokens to parse; use an empty list when ``None``.

        Returns
        -------
        dict
            Parsed arguments without ``MISSING`` values, or an empty dictionary
            when the command has no argument parser.

        Raises
        ------
        SystemExit
            If argument parsing fails or help is requested.
        """
        # Initialize parsed_args to None
        parsed_args = None

        # Parse arguments only if the command expects them and has an ArgumentParser
        if command.args is not None and isinstance(
            command.args,
            argparse.ArgumentParser,
        ):
            # Use an empty list if no arguments are provided
            if args is None:
                args = []

            # Try to parse the provided arguments using the command's ArgumentParser
            try:
                # Parse the arguments and store the result in parsed_args
                parsed_args = command.args.parse_args(args)

            except SystemExit as e:
                # Print help information for the command when argparse raises
                # SystemExit, which occurs on parsing errors or when help is requested
                HelpCommand.printActions(
                    command.signature,
                    command.args._actions,
                    is_error=e.code != 0,
                )

                # If the exit code is non-zero,
                # it indicates an error in argument parsing
                if e.code != 0:
                    self.__executer.fail(program=command.signature, time="0s")
                    sys.exit(e.code)

                # Exit with success code if help was requested
                sys.exit(0)

        # Keep the original tokens separate from the parsed namespace.
        if isinstance(parsed_args, argparse.Namespace):
            values = vars(parsed_args)
        elif isinstance(parsed_args, dict):
            values = parsed_args
        else:
            return {}

        # Filter out any arguments that were not provided (those with value MISSING)
        return {k: v for k, v in values.items() if v is not MISSING}

    def command(
        self,
        signature: str,
        handler: list[type[Any] | str | None] | str,
    ) -> ICommand:
        """
        Register a command and return its fluent configuration.

        Parameters
        ----------
        signature : str
            Signature used to identify the command.
        handler : list[type[typing.Any] | str | None] | str
            Handler definition forwarded to the loader; default the method to
            ``__call__`` when omitted.

        Returns
        -------
        orionis.console.fluent.contracts.command.ICommand
            Fluent command definition for further configuration.

        Raises
        ------
        TypeError
            If the handler class or method name has an invalid type.
        ValueError
            If the handler list is empty.
        AttributeError
            If the handler method is missing or not callable.
        """
        # Normalize handler to list format and register with loader
        normalized_handler: list[type[Any] | str | None] = (
            handler if isinstance(handler, list) else [handler, "__call__"]
        )
        return self.__loader.addFluentCommand(signature, normalized_handler)

    async def hasCommand(self, signature: str) -> bool:
        """
        Check whether a command signature is registered.

        Parameters
        ----------
        signature : str
            Signature of the command to locate.

        Returns
        -------
        bool
            ``True`` if the loader finds the command, otherwise ``False``.
        """
        return await self.__loader.get(signature) is not None

    def catalogLoader(self) -> Loader | None:
        """
        Select the built-in loader for deferred catalogue queries.

        Returns
        -------
        Loader or None
            Use public command information for alternative implementations.
        """
        if type(self) is Reactor and type(self.__loader) is Loader:
            return self.__loader
        return None

    async def _metadataLabels(self) -> list[tuple[str, str]] | None:
        """
        List visible commands directly from the built-in loader's metadata.

        Returns
        -------
        list[tuple[str, str]] or None
            Sorted labels, or None to reuse cached info or a custom loader.
        """
        if self.__cache_info is not None or self.catalogLoader() is None:
            return None
        labels = await self.__loader._commandLabels()
        return sorted(pair for pair in labels if not _is_internal(pair[0]))

    async def info(self) -> list[CommandInfo]:
        """
        Return cached metadata for non-internal commands.

        Exclude signatures enclosed in double underscores and cache the result
        after the first lookup.

        Returns
        -------
        list[dict]
            Dictionaries containing ``timestamps``, ``signature``, ``description``,
            ``arguments``, ``object``, and ``method``, sorted by signature.
        """
        # None = not yet built; [] = empty but valid
        if self.__cache_info is not None:
            return self.__cache_info

        # Prepare a list to hold command information
        commands_info: list[CommandInfo] = []

        # Ensure all commands are loaded before retrieving their information
        all_commands: dict[str, Command] = await self.__loader.all()

        # Iterate through all registered commands in the internal registry
        for command in all_commands.values():
            # Skip internal commands (those with double underscores)
            if _is_internal(command.signature):
                continue

            # Append command information to the list
            commands_info.append(
                {
                    "timestamps": command.timestamps,
                    "signature": command.signature,
                    "description": command.description,
                    "arguments": command.args,
                    "object": command.obj,
                    "method": command.method,
                },
            )

        # Return the sorted list of command information by signature
        # Sort command metadata by its signature.
        self.__cache_info = sorted(commands_info, key=operator.itemgetter("signature"))
        return self.__cache_info

    async def call(
        self,
        signature: str,
        args: list[str] | None = None,
    ) -> int:
        """
        Execute a command in an isolated failure-reporting context.

        Parameters
        ----------
        signature : str
            Registered command signature to execute.
        args : list[str] or None, optional
            Command-line tokens to parse; use an empty list when ``None``.

        Returns
        -------
        int
            Handler exit code, ``0`` for non-integer results, or ``1`` for
            failures handled during dispatch.

        Raises
        ------
        SystemExit
            If argument parsing fails or command help is requested.
        Exception
            If dispatch or failure reporting raises an unhandled error.
        """
        with operation(self.__app, flow="console", operation=signature, isolated=True):
            try:
                return await self.__call(signature, args)
            except Exception as error:
                await capture(
                    error,
                    app=self.__app,
                    flow="console",
                    phase="dispatch",
                )
                raise

    async def __call(
        self,
        signature: str,
        args: list[str] | None = None,
    ) -> int:
        """
        Execute a command within a scoped application context.

        Parse arguments, resolve the handler, and report execution status and
        handled failures.

        Parameters
        ----------
        signature : str
            Registered command signature to execute.
        args : list[str] or None, optional
            Command-line tokens to parse; use an empty list when ``None``.

        Returns
        -------
        int
            Handler exit code, ``0`` for non-integer results, or ``1`` after
            handling a dispatch or execution error.

        Raises
        ------
        SystemExit
            If argument parsing fails or command help is requested.
        Exception
            If scope management, initial timing, or failure reporting fails.
        """
        async with self.__app.beginScope() as scope:
            scope.set("kernel", KernelContext.CONSOLE)
            await self.__performance_counter.astart()
            target = signature
            timestamps = False
            try:
                command = await self.__resolveCommand(signature)
                # Allow native prompts and output to take over the terminal.
                feedback = sys.modules.get("orionis.console.startup")
                if feedback is not None:
                    feedback.stop_startup_feedback()
                tokens = args or []
                timestamps = command.timestamps and {"-h", "--help"}.isdisjoint(tokens)
                if timestamps:
                    self.__executer.running(program=signature)

                arguments = self.__parseCommandArgs(command, args)
                instance = await self.__app.build(command.obj)
                target = f"{type(instance).__name__}.{command.method}"
                if isinstance(instance, IBaseCommand):
                    instance.setArguments(arguments)
                    result = await self.__app.call(instance, command.method)
                else:
                    result = await self.__app.call(
                        instance,
                        command.method,
                        **arguments,
                    )
            except BaseException as error:
                # Always finish timing on parser exits, cancellation and Ctrl+C.
                # A secondary timer error must preserve the original failure.
                with suppress(Exception):
                    await self.__performance_counter.astop()
                if not isinstance(error, Exception):
                    raise
                await self.__reportFailure(
                    signature,
                    target,
                    error,
                    timestamps=timestamps,
                )
                return 1

            try:
                await self.__performance_counter.astop()
                return await self.__reportResult(
                    signature,
                    result if isinstance(result, int) else 0,
                    timestamps=timestamps,
                )
            except Exception as error:
                await self.__reportFailure(
                    signature,
                    target,
                    error,
                    timestamps=timestamps,
                )
                return 1

    async def __resolveCommand(self, signature: str) -> Command:
        """
        Resolve a command and honor an explicit registration of the tests alias.

        Parameters
        ----------
        signature : str
            Requested command name.

        Returns
        -------
        orionis.console.entities.command.Command
            Effective registration for the requested signature.

        Raises
        ------
        TypeError
            If the signature is not a string.
        ValueError
            If the signature is empty or unknown.
        """
        if not isinstance(signature, str):
            message = "Command signature must be a string."
            raise TypeError(message)
        if not signature:
            message = "Command signature cannot be empty."
            raise ValueError(message)
        command = await self.__loader.get(signature)
        if command is None and signature == "tests":
            command = await self.__loader.get("test")
        if command is None:
            message = f"Command '{signature}' not found."
            raise ValueError(message)
        return command

    async def __reportResult(
        self,
        signature: str,
        exit_code: int,
        *,
        timestamps: bool,
    ) -> int:
        """
        Report the completed invocation and preserve its exit code.

        Parameters
        ----------
        signature : str
            Command requested by the caller.
        exit_code : int
            Status returned by the handler.
        timestamps : bool
            Whether to display elapsed time in the terminal.

        Returns
        -------
        int
            Original status after reporting the result.
        """
        elapsed_time = round(await self.__performance_counter.agetSeconds(), 2)
        if exit_code != 0:
            if timestamps:
                self.__executer.fail(program=signature, time=f"{elapsed_time}s")
            receipt = await capture_result(
                exit_code,
                app=self.__app,
                flow="console",
                phase="result",
                operation=signature,
            )
            if receipt is None:
                error_message = (
                    f"Command '{signature}' failed with exit code {exit_code} "
                    f"in ({elapsed_time}) seconds."
                )
                self.__logger.error(error_message)
            return exit_code
        if timestamps:
            self.__executer.done(program=signature, time=f"{elapsed_time}s")

        # Record completed commands without recreating cleared log files.
        if signature != "clear:logs":
            info_msg = (
                f"Command '{signature}' executed successfully in "
                f"({elapsed_time}) seconds."
            )
            self.__logger.info(info_msg)

        return exit_code

    async def __reportFailure(
        self,
        signature: str,
        target: str,
        error: Exception,
        *,
        timestamps: bool,
    ) -> None:
        """
        Report the original dispatch failure and isolate presentation errors.

        Parameters
        ----------
        signature : str
            Command requested by the caller.
        target : str
            Resolved handler or the original signature if lookup failed.
        error : Exception
            Exception raised during dispatch or result reporting.
        timestamps : bool
            Whether to display failure timing in the terminal.

        Returns
        -------
        None
            Delegate the original exception to the application error handler.
        """
        receipt = await capture(
            error,
            app=self.__app,
            flow="console",
            operation=target,
        )
        try:
            feedback = sys.modules.get("orionis.console.startup")
            if feedback is not None:
                feedback.stop_startup_feedback()
        except Exception as feedback_error:
            await capture(
                feedback_error,
                app=self.__app,
                flow="console",
                phase="feedback",
                operation=target,
            )
        if receipt is None:
            try:
                error_message = f"Command '{signature}' execution failed: {error}"
                self.__logger.error(error_message)
            except Exception as log_error:
                await capture(
                    log_error,
                    app=self.__app,
                    flow="console",
                    phase="report",
                    operation=target,
                )
        try:
            elapsed_time = round(
                await self.__performance_counter.agetSeconds(),
                2,
            )
            if timestamps:
                self.__executer.fail(program=signature, time=f"{elapsed_time}s")
        except Exception as feedback_error:
            await capture(
                feedback_error,
                app=self.__app,
                flow="console",
                phase="feedback",
                operation=target,
            )
        try:
            await self.__catch.exception(error)
        except Exception as handler_error:
            await capture(
                handler_error,
                app=self.__app,
                flow="console",
                phase="presentation",
                operation=target,
            )
