# ruff: noqa: TC001
# Keep runtime reflection annotations and intentionally deferred imports.
"""Generate a custom command for the Orionis CLI."""

from asyncio import to_thread
from typing import ClassVar
from orionis.console._signature import COMMAND_SIGNATURE
from orionis.console.args.argument import Argument
from orionis.console.commands.make._base import MakeStubCommand
from orionis.console.core.contracts.reactor import IReactor
from orionis.console.templates.stub import double_quoted_literal
from orionis.foundation.contracts.application import IApplication


class MakeConsoleCommand(MakeStubCommand):
    """Generate a custom command for the Orionis CLI."""

    timestamps: bool = False
    """Timestamps flag used by ``MakeConsoleCommand``."""
    signature: str = "make:console-command"
    """Signature identifier: ``make:console-command``."""
    description: str = "Creates a new custom console command."
    """Description identifier: ``Creates a new custom console command.``."""
    template_name: str = "console_command"
    """Template name identifier: ``console_command``."""
    path_key: str = "app_console_commands"
    """Path key identifier: ``app_console_commands``."""
    success_label: str = "Console command"
    """Success label identifier: ``Console command``."""
    postfix: str | None = "Command"
    """Postfix identifier: ``Command``."""
    replacement_arguments: ClassVar[dict[str, str]] = {
        "signature": "signature",
        "description": "description",
    }
    """Command arguments forwarded to template placeholder replacement."""
    arguments: ClassVar[list[Argument]] = [
        Argument(
            name_or_flags="name",
            type_=str,
            required=True,
            help="The file and class name for the new console command.",
        ),
        Argument(
            name_or_flags=["--signature", "-s"],
            type_=str,
            required=True,
            help="Unique command signature, e.g. app:sync_users.",
        ),
        Argument(
            name_or_flags=["--description", "-d"],
            type_=str,
            required=False,
            help="A short description shown in command help.",
        ),
    ]
    """Command-line argument declarations accepted by this command."""

    def getReplacements(self) -> dict[str, str]:
        """
        Return the signature and description placeholders.

        Returns
        -------
        dict[str, str]
            Placeholder values for the console command stub.
        """
        signature = self.getArgument("signature")
        description = self.getArgument("description")
        if description is None:
            description = "A custom console command."
        if not isinstance(signature, str) or not isinstance(description, str):
            error_msg = "Command signature and description must be strings."
            raise TypeError(error_msg)
        return {
            "signature_literal": double_quoted_literal(signature),
            "description_literal": double_quoted_literal(description),
        }

    async def handle(
        self,
        app: IApplication,
        reactor: IReactor | None = None,
    ) -> int | None:
        """
        Validate a command signature and create its file on a worker thread.

        Parameters
        ----------
        app : orionis.IApplication
            Application that resolves the destination path.
        reactor : orionis.console.core.contracts.reactor.IReactor, optional
            Command registry for duplicate checks. Defaults to the registry
            provided by the application.

        Returns
        -------
        int or None
            Return 1 after reporting a generation error, or None on success.
        """
        self.newLine()
        try:
            name = self.getArgument("name")
            if not name:
                error_msg = "The 'name' argument is required."
                raise ValueError(error_msg)

            signature = self.getArgument("signature")
            replacements = self.getReplacements()
            if COMMAND_SIGNATURE.fullmatch(signature) is None:
                error_msg = "Invalid 'signature' format. Example: app:sync_users."
                raise ValueError(error_msg)
            if reactor is None:
                reactor = await app.make(IReactor)
            if await reactor.hasCommand(signature):
                error_msg = (
                    f"A command with the signature '{signature}' already exists."
                )
                raise ValueError(error_msg)

            file_path = await to_thread(
                self.createFile,
                app,
                name,
                replacements=replacements,
            )
            self.success(f"Console command [{file_path}] created successfully.")
        except (OSError, TypeError, ValueError) as error:
            self.error(error)
            return 1
        finally:
            self.newLine()
        return None
