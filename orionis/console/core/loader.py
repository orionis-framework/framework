# ruff: noqa: PLC0415, TC001
# Keep runtime reflection annotations and intentionally deferred imports.
"""
Discover command classes and prepare their runtime registrations.

Track the effective origin as project registrations override built-ins.
"""

import argparse
import importlib
import sys
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any
from orionis.cache.file_based_cache import FileBasedCache
from orionis.console._signature import COMMAND_SIGNATURE
from orionis.console.args.argument import Argument
from orionis.console.base.command import BaseCommand
from orionis.console.base.contracts.command import IBaseCommand
from orionis.console.bootstrap import bootstrap_recovery_active, recovering_route
from orionis.console.core.contracts.loader import ILoader
from orionis.console.entities.command import Command
from orionis.console.enums.actions import ArgumentAction as _ArgumentAction
from orionis.console.fluent.command import Command as FluentCommand
from orionis.console.fluent.contracts.command import ICommand
from orionis.foundation.contracts.application import IApplication
from orionis.introspection.modules.inspector import ModuleInspector
from orionis.support.types.sentinel import MISSING as _MISSING

_MISSING_TYPE = type(_MISSING)
"""
Identify command attributes that have not been set.
"""
_LOADER_PATH = Path(__file__).resolve()
"""
Invalidate compiled metadata when its discovery format changes.
"""
_CORE_COMMANDS_PATH = _LOADER_PATH.with_name("commands.py")
"""
Locate the built-in command registry.
"""
_FRAMEWORK_METADATA_PATH = _LOADER_PATH.parents[2] / "metadata/framework.py"
"""
Track framework releases that change built-in command arguments.
"""


def _restore_argument_type(type_name: str) -> Callable[..., object]:
    """
    Resolve a cached parser callable without hiding its import failures.

    Parameters
    ----------
    type_name : str
        Module-qualified callable name, including any class nesting.

    Returns
    -------
    collections.abc.Callable[``...``, object]
        Resolved argument converter.

    Raises
    ------
    ImportError
        If the converter cannot be resolved or its module fails to import.
    TypeError
        If the resolved object is not callable.
    """
    parts = type_name.split(".")
    for index in range(len(parts) - 1, 0, -1):
        module_path = ".".join(parts[:index])
        try:
            resolved = importlib.import_module(module_path)
        except ModuleNotFoundError as error:
            # Negation must cover both module-name comparisons.
            if error.name is None or not (  # NOSONAR(S1110)
                module_path == error.name or module_path.startswith(error.name + ".")
            ):
                raise
            continue
        try:
            for attribute in parts[index:]:
                resolved = getattr(resolved, attribute)
        except AttributeError:
            continue
        if not isinstance(resolved, Callable):
            message = f"Command argument type {type_name!r} must be callable."
            raise TypeError(message)
        return resolved
    message = f"Cannot resolve command argument type {type_name!r}."
    raise ImportError(message)


class Loader(ILoader):
    """
    Discover command classes and prepare their runtime registrations.

    Load argument metadata separately from executable handlers.
    """

    def __init__(self, app: IApplication) -> None:
        """
        Initialize the Loader instance.

        Parameters
        ----------
        app : orionis.IApplication
            The application instance providing configuration and paths.

        Returns
        -------
        None
            Initializes internal state and sets up command caching.
        """
        # Initialize internal lists and dictionaries for commands and metadata.
        self.__fluent_commands: list[ICommand] = []
        """
        Initialize internal lists and dictionaries for commands and metadata.
        """
        self.__commands: dict[str, Command] = {}
        """
        Index discovered commands by signature.
        """
        self.__metadata: dict[str, Any] = {}
        """
        Store compiled registration metadata.
        """
        self.__imported_modules: dict[str, Any] = {}
        """
        Track modules already imported during discovery.
        """
        self.__app: IApplication = app
        """
        Read configuration and paths from the current application.
        """
        self.__all_loaded: bool = False
        """
        Track whether all command handlers have been loaded.
        """
        self.__metadata_loaded: bool = False
        """
        Track whether command metadata has been loaded.
        """

        # Set up persistence for command caching.
        self.__use_cache: bool = False
        """
        Set up persistence for command caching.
        """
        self.__persistence: FileBasedCache | None = self.__getCachePersistence()
        """
        Keep the configured metadata cache.
        """

    def __getCachePersistence(self) -> FileBasedCache | None:
        """
        Get the persistence mechanism for command caching.

        Returns
        -------
        orionis.cache.FileBasedCache | None
            FileBasedCache instance for command caching, or None if no cache
            configuration is available.
        """
        # Rebuild metadata from source while optional components are enabled.
        if bootstrap_recovery_active():
            return None

        if not self.__app.compiled:
            return None
        path = self.__app.compiledPath
        if path is None:
            return None

        # Enable caching
        self.__use_cache = True

        # Create and return FileBasedCache instance
        return FileBasedCache(
            path=path,
            filename="commands",
            monitored_dirs=self.__app.compiledInvalidationPathsDirs,
            monitored_files=[
                *self.__app.compiledInvalidationPathsFiles,
                _CORE_COMMANDS_PATH,
                _FRAMEWORK_METADATA_PATH,
                _LOADER_PATH,
            ],
        )

    async def get(self, signature: str) -> Command | None:
        """
        Retrieve a command instance by its signature.

        Parameters
        ----------
        signature : str
            The unique signature identifying the command.

        Returns
        -------
        orionis.console.entities.Command | None
            The Command instance if found, otherwise None.
        """
        # Load the command corresponding to the given signature
        await self.__load(signature)
        return self.__commands.get(signature)

    async def _commandLabels(self) -> Iterable[tuple[str, str]]:
        """
        Read command labels without resolving handlers or argument types.

        Returns
        -------
        collections.abc.Iterable[tuple[str, str]]
            Signature and description pairs after application overrides.
        """
        await self.__loadMetadata()
        return (
            (entry["signature"], entry["description"])
            for entry in self.__metadata.values()
        )

    def commandOrigin(self, signature: str) -> tuple[str, str]:
        """
        Read the effective registration behind an already loaded label.

        Parameters
        ----------
        signature : str
            Exact signature in the command catalogue.

        Returns
        -------
        tuple[str, str]
            Registration kind and relative source path. Older metadata may
            supply neither value.
        """
        entry = self.__metadata.get(signature, {})
        return entry.get("origin", "unknown"), entry.get("source", "")

    async def all(self) -> dict[str, Command]:
        """
        Return all loaded commands.

        Returns
        -------
        dict[str, orionis.console.entities.Command]
            A dictionary mapping command signatures to Command instances.
        """
        # Load all commands into the internal dictionary if not already loaded
        await self.__load()
        return self.__commands

    async def load(self) -> None:
        """
        Load all command classes and their metadata.

        This method loads command metadata from cache if available, otherwise
        discovers core commands, custom commands, and fluent commands. It then
        builds Command instances for each command and populates the internal
        commands dictionary.

        Returns
        -------
        None
            This method populates the internal commands dictionary and does not
            return a value.
        """
        await self.__load()

    def addFluentCommand(
        self,
        signature: str,
        handler: list[type[Any] | str | None],
    ) -> ICommand:
        """
        Define a new command using the fluent interface.

        Create a command with the given signature and handler. The handler must be
        a list containing the class and optionally the method name. Validate input
        types and conventions. Return the created ICommand instance.

        Parameters
        ----------
        signature : str
            Unique identifier for the command.
        handler : list of typing.Any
            List containing the class and optionally the method name.

        Returns
        -------
        orionis.console.fluent.contracts.command.ICommand
            The created FluentCommand instance.

        Raises
        ------
        TypeError
            If the signature is not a string or the handler is not a valid list.
        ValueError
            If the signature does not meet naming conventions.
        """
        # Validate that handler is a list with at least one element
        if not isinstance(handler, list) or len(handler) < 1:
            # Handler must be a list with at least one element (the callable)
            error_msg = (
                "Handler must be a list with at least one element (the callable)."
            )
            raise ValueError(error_msg)

        # Ensure the first element is a class
        if not callable(handler[0]) or not hasattr(handler[0], "__name__"):
            # The first element of handler must be a class
            error_msg = "The first element of handler must be a class."
            raise TypeError(error_msg)

        method = handler[1] if len(handler) > 1 else "__call__"
        if not isinstance(method, str):
            error_msg = "The method name must be a string."
            raise TypeError(error_msg)
        f_command = FluentCommand(
            signature=signature,
            concrete=handler[0],
            method=method,
        )

        # Add the new command to the internal list
        self.__fluent_commands.append(f_command)

        # Return the newly created command for further configuration
        return f_command

    def __register(self, metadata: dict, origin: str, source: str) -> None:
        """
        Record the winning command and any registration it replaced.

        Parameters
        ----------
        metadata : dict
            Serializable handler and argument information.
        origin : str
            Discovery stage that provided the command.
        source : str
            Relative path of the registration when known.

        Returns
        -------
        None
            Retain only provenance for earlier definitions.
        """
        signature = metadata["signature"]
        previous = self.__metadata.get(signature)
        if previous:
            metadata["overrides"] = [
                *previous.get("overrides", ()),
                {
                    "origin": previous.get("origin", "unknown"),
                    "source": previous.get("source", ""),
                },
            ]
        metadata["origin"] = origin
        metadata["source"] = source
        self.__metadata[signature] = metadata

    def __registerClass(self, obj: type[BaseCommand], origin: str, root: Path) -> None:
        """
        Register a discovered class with a path relative to its own package.

        Parameters
        ----------
        obj : type[BaseCommand]
            Command class defined by the discovered module.
        origin : str
            Framework or application class registration.
        root : pathlib.Path
            Directory containing the framework or application package.

        Returns
        -------
        None
            Keep the source empty for modules outside the expected root.
        """
        filename = getattr(sys.modules.get(obj.__module__), "__file__", None)
        source = ""
        if filename:
            path = Path(filename)
            if path.is_relative_to(root) and ".." not in path.parts:
                source = path.relative_to(root).as_posix()
        self.__register(
            {
                "module_path": obj.__module__,
                "class": obj.__name__,
                "method": "handle",
                "signature": self.__getSignature(obj),
                "description": self.__getDescription(obj),
                "timestamps": self.__getTimestamps(obj),
                "arguments": self.__getArguments(obj),
            },
            origin,
            source,
        )

    async def __loadCoreCommands(self) -> None:
        """
        Load and register core command classes provided by the Orionis framework.

        Discover and register core command classes bundled with the Orionis framework.
        Validate required attributes for each command and add them to the internal
        registry.

        Returns
        -------
        None
            Registers core commands internally for later lookup and execution.
        """
        # Import implementations only when cached command metadata is unavailable.
        from orionis.console.core.commands import CORE_COMMANDS

        # Iterate and register each core command
        for obj in CORE_COMMANDS:
            self.__registerClass(obj, "core", _LOADER_PATH.parents[3])

    async def __loadCustomCommands(self) -> None:
        """
        Load custom command classes from the commands directory.

        Walk through the commands directory, import Python modules, and register
        command classes that inherit from BaseCommand. Sanitize module paths and
        validate command structure before registration.

        Returns
        -------
        None
            Registers command classes internally in the reactor's command registry.
        """
        # Scan the commands directory for Python modules
        modules = ModuleInspector.discoverModules(
            base_path=self.__app.basePath,
            target_path=self.__app.path("app_console_commands"),
        )

        # Iterate through all module names discovered in the commands directory
        for module_name in modules:
            module = importlib.import_module(module_name)

            # Register command classes defined by the current module.
            for obj in vars(module).values():
                if (
                    isinstance(obj, type)
                    and obj.__module__ == module_name
                    and issubclass(obj, BaseCommand)
                    and obj is not BaseCommand
                    and obj is not IBaseCommand
                ):
                    self.__registerClass(obj, "application_class", self.__app.basePath)

    def __importFluentCommandRoutes(self) -> dict[ICommand, str]:
        """
        Import fluent command route modules from application routing paths.

        Load and import all route modules defined in the application's console
        routing configuration. Convert file paths to module names and import
        them to register fluent commands.

        Returns
        -------
        dict[ICommand, str]
            Commands registered during each import and their route paths.
        """
        # Retrieve the routes file paths from application configuration
        routes_path: list[Path] | Path | None = self.__app.routingPaths("console")
        if not routes_path:
            return {}
        routes_path = routes_path if isinstance(routes_path, list) else [routes_path]

        # Get the application root directory
        app_root: Path = self.__app.basePath
        sources = {}

        # Iterate through each route file path
        for route_file in routes_path:
            # Defer only the missing console file explicitly being recovered.
            if recovering_route("console") and not route_file.exists():
                continue
            # Convert file path to relative path from application root
            relative_path = route_file.relative_to(app_root)

            # Convert relative path to module name format
            full_module_name = ".".join(relative_path.with_suffix("").parts)

            # Import the module to register fluent commands
            start = len(self.__fluent_commands)
            importlib.import_module(full_module_name)
            for command in self.__fluent_commands[start:]:
                sources[command] = relative_path.as_posix()
        return sources

    def __loadFluentCommands(self) -> None:
        """
        Register commands defined via the fluent interface.

        Discover and register all commands created using the fluent API. Validate
        their structure and metadata before adding them to the internal registry.

        Returns
        -------
        None
            Registers fluent commands internally for later lookup and execution.
        """
        # Discover fluent commands defined in the routes directory
        sources = self.__importFluentCommandRoutes()

        # Iterate through all fluent command definitions
        for f_command in self.__fluent_commands:
            # Retrieve signature and command entity
            signature, command = f_command.get()

            # Convert Argument instances to dictionaries for metadata storage
            if isinstance(command.args, argparse.ArgumentParser):
                message = "Fluent commands must declare arguments before compilation."
                raise TypeError(message)
            arguments = [self.__argToDict(arg) for arg in command.args or ()]

            # Register command metadata
            self.__register(
                {
                    "module_path": command.obj.__module__,
                    "class": command.obj.__name__,
                    "method": command.method,
                    "signature": signature,
                    "description": command.description,
                    "timestamps": command.timestamps,
                    "arguments": arguments,
                },
                "application_route",
                sources.get(f_command, ""),
            )

    def __getSignature(self, obj: type[IBaseCommand]) -> str:
        """
        Validate and return the 'signature' attribute of a command class.

        Parameters
        ----------
        obj : type[orionis.console.base.contracts.command.IBaseCommand]
            Command class to validate.

        Returns
        -------
        str
            The validated signature string.

        Raises
        ------
        ValueError
            If the class lacks a 'signature' attribute, if the signature is empty,
            or if the signature does not match the required pattern.
        TypeError
            If the 'signature' attribute is not a string.
        """
        # Read the declared signature from the command class.
        try:
            signature = obj.signature
        except AttributeError as exc:
            error_msg = (  # NOSONAR(S1110) - Preserve multiline grouping.
                f"Command class {obj.__name__} must have a 'signature' attribute."
            )
            raise ValueError(error_msg) from exc

        # Ensure the signature attribute is a string
        if not isinstance(signature, str):
            error_msg = f"Command class {obj.__name__} 'signature' must be a string."
            raise TypeError(error_msg)

        # Normalize whitespace around the declared signature.
        signature = signature.strip()
        if not signature:
            error_msg = (
                f"Command class {obj.__name__} 'signature' cannot be an empty string."
            )
            raise ValueError(error_msg)

        # Validate the complete signature against the required pattern.
        if COMMAND_SIGNATURE.fullmatch(signature) is None:
            error_msg = (
                f"Command class {obj.__name__} 'signature' must contain only "
                "alphanumeric characters within each lowercase word. Separate "
                "command words with hyphens or underscores. An optional "
                "alphanumeric namespace can precede the command with ':'. "
                "The name and namespace must each start with a lowercase letter."
            )
            raise ValueError(error_msg)

        return signature

    def __getTimestamps(
        self,
        obj: type[IBaseCommand],
    ) -> bool:
        """
        Retrieve the 'timestamps' attribute from a command class.

        Parameters
        ----------
        obj : type[orionis.console.base.contracts.command.IBaseCommand]
            Command class to inspect.

        Returns
        -------
        bool
            True if the 'timestamps' attribute exists and is a boolean, otherwise
            False.

        Raises
        ------
        TypeError
            If the 'timestamps' attribute exists but is not a boolean.
        """
        # Read the declared timestamp setting.
        timestamps = getattr(obj, "timestamps", _MISSING)
        if timestamps is _MISSING:
            return False

        # Ensure the 'timestamps' attribute is a boolean
        if not isinstance(timestamps, bool):
            error_msg = f"Command class {obj.__name__} 'timestamps' must be a boolean."
            raise TypeError(error_msg)

        # Return the value of the 'timestamps' attribute
        return timestamps

    def __getDescription(
        self,
        obj: type[IBaseCommand],
    ) -> str:
        """
        Retrieve and validate the 'description' attribute of a command class.

        Ensure the command class has a non-empty string 'description' attribute.
        If missing, set a default description. Raise an error if the attribute
        is not a string or is empty.

        Parameters
        ----------
        obj : type[orionis.console.base.contracts.command.IBaseCommand]
            Command class to validate.

        Returns
        -------
        str
            The validated and stripped description string.

        Raises
        ------
        ValueError
            If the 'description' attribute is empty.
        TypeError
            If the 'description' attribute is not a string.
        """
        # Return default without mutating the class
        description = getattr(obj, "description", None)
        if description is None:
            return "No description provided."

        # Ensure the description is a string
        if not isinstance(description, str):
            error_msg = f"Command class {obj.__name__} 'description' must be a string."
            raise TypeError(error_msg)

        # Ensure the description is not empty
        stripped = description.strip()
        if not stripped:
            error_msg = (
                f"Command class {obj.__name__} 'description' cannot be an empty string."
            )
            raise ValueError(error_msg)

        # Return the validated description
        return stripped

    def __getArguments(
        self,
        obj: type[IBaseCommand],
    ) -> list[dict]:
        """
        Retrieve and validate Argument inputs for a command class.

        Parameters
        ----------
        obj : type[orionis.console.base.contracts.command.IBaseCommand]
            Command class to validate.

        Returns
        -------
        list of dict
            List of Argument instances as dictionaries. Returns an empty list
            if no inputs are present.

        Raises
        ------
        TypeError
            If the 'inputs' method does not return a list or contains non-
            Argument instances.
        """
        # Read the declared arguments.
        inputs = getattr(obj, "arguments", _MISSING)
        if inputs is _MISSING:
            return []

        # Ensure inputs is a list
        if not isinstance(inputs, list):
            error_msg = f"Command class {obj.__name__} 'inputs' must return a list."
            raise TypeError(error_msg)

        # Validate all items are Argument instances
        for idx, arg in enumerate(inputs):
            if not isinstance(arg, Argument):
                error_msg = (
                    f"Command class {obj.__name__} 'inputs' must contain only "
                    f"Argument instances, found '{type(arg).__name__}' at index "
                    f"{idx}."
                )
                raise TypeError(error_msg)

        # Return the list of Argument instances as serializable dictionaries
        return [self.__argToDict(arg) for arg in inputs]

    def __argToDict(self, arg: Argument) -> dict:
        """
        Convert an Argument instance to a JSON-compatible dictionary.

        Serialize argument metadata including name, action, type, and other
        properties into a dictionary suitable for caching or transport.

        Parameters
        ----------
        arg : orionis.console.Argument
            The Argument instance to serialize.

        Returns
        -------
        dict
            A dictionary with serialized argument properties.
        """
        # Read the argument fields used in the serialized metadata.
        action = arg.action
        const = arg.const
        default = arg.default
        type_ = arg.type_
        choices = arg.choices
        metavar = arg.metavar

        return {
            "name_or_flags": list(arg.name_or_flags),
            "action": action.value if isinstance(action, _ArgumentAction) else action,
            "nargs": arg.nargs,
            "const": "__MISSING__" if isinstance(const, _MISSING_TYPE) else const,
            "default": "__MISSING__" if isinstance(default, _MISSING_TYPE) else default,
            "const_missing": isinstance(const, _MISSING_TYPE),
            "default_missing": isinstance(default, _MISSING_TYPE),
            "type_": (
                f"{type_.__module__}.{type_.__qualname__}"
                if type_ is not None
                else None
            ),
            "choices": list(choices) if choices is not None else None,
            "required": arg.required,
            "help": arg.help,
            "metavar": list(metavar) if isinstance(metavar, tuple) else metavar,
            "dest": arg.dest,
            "version": arg.version,
            "extra": dict(arg.extra),
        }

    def __argFromDict(self, d: dict) -> Argument:
        """
        Reconstruct an Argument instance from a serialized dictionary.

        Deserialize argument metadata by restoring callable types, MISSING
        sentinels, and tuple metavar from their serialized representations.

        Parameters
        ----------
        d : dict
            Dictionary produced by __argToDict containing serialized argument
            properties.

        Returns
        -------
        orionis.console.Argument
            A reconstructed Argument instance with restored properties.
        """
        d = dict(d)

        # Restore callable type from module-qualified string.
        type_str = d.get("type_")
        if type_str is not None:
            d["type_"] = _restore_argument_type(type_str)

        # Older caches have only the string marker; new flags preserve literal values.
        for name in ("const", "default"):
            missing = d.pop(f"{name}_missing", _MISSING)
            if missing is not _MISSING and type(missing) is not bool:
                message = f"Cached {name}_missing must be a boolean."
                raise TypeError(message)
            if missing is True or (
                missing is _MISSING and d.get(name) == "__MISSING__"
            ):
                d[name] = _MISSING

        # Restore tuple metavar from list.
        if isinstance(d.get("metavar"), list):
            d["metavar"] = tuple(d["metavar"])

        return Argument(**d)

    def __buildArgumentParser(
        self,
        arguments: list[dict],
        signature: str,
        description: str,
    ) -> argparse.ArgumentParser | None:
        """
        Construct and configure an ArgumentParser for a command class.

        Build an ArgumentParser using the provided Argument options. Returns
        the parser if arguments exist, otherwise returns None.

        Parameters
        ----------
        arguments : list[dict]
            List of Argument option dictionaries.
        signature : str
            Command signature.
        description : str
            Command description.

        Returns
        -------
        ``argparse.ArgumentParser`` | None
            ArgumentParser instance configured with the command's arguments, or None
            if no arguments are present.
        """
        # Build the ArgumentParser for the command
        arg_parser = argparse.ArgumentParser(
            epilog=(
                "To ensure the command definition is up to date, run "
                "'orionis optimize:clear' to clear the command cache."
            ),
            usage=f"orionis {signature}",
            description=f"Command [{signature}]: {description}",
            formatter_class=argparse.RawTextHelpFormatter,
            add_help=True,
            allow_abbrev=False,
            exit_on_error=True,
            prog=signature,
        )

        # Add each Argument to the ArgumentParser
        for arg in arguments:
            self.__argFromDict(arg).addToParser(arg_parser)

        # Return the constructed ArgumentParser
        return arg_parser

    def __buildCommand(self, meta: dict) -> Command:
        """
        Build a Command instance from metadata.

        Parameters
        ----------
        meta : dict
            Metadata dictionary containing command information.

        Returns
        -------
        orionis.console.entities.Command
            The constructed Command instance.
        """
        # Import the module and retrieve the command class, caching imports
        module_path: str = meta["module_path"]
        module = self.__imported_modules.get(module_path)
        if module is None:
            module = importlib.import_module(module_path)
            self.__imported_modules[module_path] = module
        cls = getattr(module, meta["class"])

        # Build and return the Command instance using metadata
        return Command(
            obj=cls,
            method=meta["method"],
            signature=meta["signature"],
            description=meta["description"],
            timestamps=meta["timestamps"],
            args=self.__buildArgumentParser(
                meta["arguments"],
                meta["signature"],
                meta["description"],
            ),
        )

    async def __loadMetadata(self) -> None:
        """
        Load command metadata from cache or discover commands.

        Loads metadata from cache if available and caching is enabled. If no cached
        metadata exists, discovers all command types and optionally saves to cache.

        Returns
        -------
        None
            Populates the internal metadata dictionary.
        """
        # Return when command metadata has already been loaded.
        if self.__metadata_loaded:
            return

        # Load from cache if enabled
        if self.__use_cache and self.__persistence:
            self.__metadata = self.__persistence.get() or {}

        # Discover commands if no metadata available
        if not self.__metadata:
            await self.__loadCoreCommands()
            await self.__loadCustomCommands()
            self.__loadFluentCommands()

            # Save to cache if enabled
            if self.__use_cache and self.__persistence:
                self.__persistence.save(self.__metadata)

        self.__metadata_loaded = True

    async def __load(self, signature: str | None = None) -> None:
        """
        Load command classes from metadata and populate the commands dictionary.

        Parameters
        ----------
        signature : str | None
            The unique signature of the command to load, or None to load all.

        Returns
        -------
        None
            This method populates the internal commands dictionary and does not
            return a value.
        """
        # Load metadata if not already loaded
        await self.__loadMetadata()

        # Load specific command or all commands based on the signature parameter
        if signature:
            if signature in self.__commands:
                return
            meta = self.__metadata.get(signature)
            if not meta:
                return
            self.__commands[signature] = self.__buildCommand(meta)
        else:
            if self.__all_loaded:
                return
            # Load all commands from metadata
            for sig, meta in self.__metadata.items():
                if sig not in self.__commands:
                    self.__commands[sig] = self.__buildCommand(meta)
            self.__all_loaded = True
