# ruff: noqa: PLR2004, PT009, PT027, SLF001
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
"""Exercise make commands."""

import ast
import importlib.util
from asyncio import CancelledError, gather
from datetime import UTC, datetime
from inspect import iscoroutinefunction
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import get_ident
from typing import Final, get_type_hints
from unittest.mock import AsyncMock, patch
from orionis.console.commands.make import _base as make_module
from orionis.console.commands.make._base import MakeStubCommand
from orionis.console.commands.make.console import MakeConsoleCommand
from orionis.console.commands.make.console_listener import MakeConsoleListener
from orionis.console.commands.make.contract import MakeContract
from orionis.console.commands.make.database_migration import MakeDatabaseMigration
from orionis.console.commands.make.database_schema import MakeDatabaseSchema
from orionis.console.commands.make.database_seeder import MakeDatabaseSeeder
from orionis.console.commands.make.facade import MakeFacade
from orionis.console.commands.make.factory import MakeFactory
from orionis.console.commands.make.http_controller import MakeHttpController
from orionis.console.commands.make.http_middleware import MakeHttpMiddleware
from orionis.console.commands.make.http_schema import MakeHttpSchema
from orionis.console.commands.make.http_schema_rule import MakeHttpSchemaRule
from orionis.console.commands.make.job import MakeJob
from orionis.console.commands.make.mail import MakeMail
from orionis.console.commands.make.mcp import (
    MakeMcpPrompt,
    MakeMcpResource,
    MakeMcpServer,
    MakeMcpTool,
)
from orionis.console.commands.make.model import MakeModel
from orionis.console.commands.make.provider import MakeProvider
from orionis.console.commands.make.realtime import MakeRealtimeHub, MakeRealtimeSocket
from orionis.console.commands.make.service import MakeService
from orionis.console.commands.make.test import MakeTest
from orionis.console.core.commands import CORE_COMMANDS
from orionis.console.core.contracts.reactor import IReactor
from orionis.database.contracts.migration import Migration
from orionis.foundation.contracts.application import IApplication
from orionis.foundation.core_paths import CORE_APP_PATHS
from orionis.http import WebSocket
from orionis.orm.schema import TableDefinition
from orionis.realtime import Hub
from orionis.realtime.metadata import compile_hub
from orionis.schemas.rule import Rule
from orionis.test import TestCase
from tests.http.test_websocket import _ASGIPeer


class _RecordedMakeCommand(MakeStubCommand):
    """Record output and file creation while retaining each command's behavior."""

    __slots__ = ("creation_threads", "errors", "lines", "successes", "timestamps")

    def __init__(self) -> None:
        """Initialize command arguments and isolated output records.

        Returns
        -------
        None
            Create empty message and thread records and reset the line count.
        """
        super().__init__()
        self.creation_threads: list[int] = []
        self.errors: list[str] = []
        self.lines = 0
        self.successes: list[str] = []
        self.timestamps: list[bool] = []

    def newLine(self, count: int = 1) -> None:
        """Record requested blank lines without terminal output.

        Parameters
        ----------
        count : int, optional
            Number of blank lines to add to the total; defaults to one.

        Returns
        -------
        None
            Increment the recorded blank-line count.
        """
        self.lines += count

    def success(self, message: str, *, timestamp: bool = True) -> None:
        """Record a success message and its timestamp flag.

        Parameters
        ----------
        message : str
            Success notification to record without terminal output.
        timestamp : bool, optional
            Timestamp flag to record alongside the message; defaults to True.

        Returns
        -------
        None
            Append the message and timestamp flag to their respective records.
        """
        self.successes.append(message)
        self.timestamps.append(timestamp)

    def error(self, message: object, *, timestamp: bool = True) -> None:
        """Record a command error as text with its timestamp flag.

        Parameters
        ----------
        message : object
            Error value to convert to text without terminal output.
        timestamp : bool, optional
            Timestamp flag to record alongside the error; defaults to True.

        Returns
        -------
        None
            Append the error text and timestamp flag to their respective records.
        """
        self.errors.append(str(message))
        self.timestamps.append(timestamp)

    def createFile(
        self,
        app: IApplication,
        name: str,
        *,
        template_name: str | None = None,
        extension: str = "py",
        replacements: dict[str, str] | None = None,
    ) -> str:
        """Record the current thread and delegate stub file creation.

        Parameters
        ----------
        app : IApplication
            Application supplying output paths.
        name : str
            Requested class name or relative file path.
        template_name : str or None, optional
            Packaged template override, or None to use the command's default.
        extension : str, optional
            Output file extension; defaults to ``"py"``.
        replacements : dict of str to str or None, optional
            Placeholder values forwarded to the renderer, when provided.

        Returns
        -------
        str
            Application-relative path returned by the stub generator.
        """
        self.creation_threads.append(get_ident())
        return super().createFile(
            app,
            name,
            template_name=template_name,
            extension=extension,
            replacements=replacements,
        )


def _record_command(command_type: type[MakeStubCommand]) -> _RecordedMakeCommand:
    """Instantiate a recording subclass that preserves command overrides.

    Parameters
    ----------
    command_type : type of MakeStubCommand
        Command class to combine with the recording implementation.

    Returns
    -------
    _RecordedMakeCommand
        Fresh command that creates real files and records console notifications.
    """
    recorded_type = type(
        f"_Recorded{command_type.__name__}",
        (command_type, _RecordedMakeCommand),
        {"__slots__": ()},
    )
    return recorded_type()


class _Clock:
    """Supply successive fixed timestamps to the database generators."""

    __slots__ = ("calls",)

    def __init__(self) -> None:
        """Reset the deterministic timestamp request counter.

        Returns
        -------
        None
            Set the number of observed timestamp requests to zero.
        """
        self.calls = 0

    def now(self) -> datetime:
        """Return a fixed UTC timestamp with the next sequential second.

        Returns
        -------
        datetime
            Timestamp on 2026-09-30 at 12:22 with the call count as its second.

        Raises
        ------
        ValueError
            If the incremented call count reaches 60 and is not a valid second.
        """
        self.calls += 1
        return datetime(2026, 9, 30, 12, 22, self.calls, tzinfo=UTC)


class _Application:
    """Resolve core application paths inside a temporary project directory."""

    __slots__ = ("basePath", "paths")

    def __init__(self, base_path: Path) -> None:
        """Store the temporary project root for generated files.

        Parameters
        ----------
        base_path : Path
            Project root used to resolve application output paths.

        Returns
        -------
        None
            Assign the project root to ``basePath``.
        """
        self.basePath = base_path
        self.paths = {
            key: base_path.joinpath(*value.split("/"))
            for key, value in CORE_APP_PATHS.items()
        }

    def path(self, key: str) -> Path:
        """Resolve a core application path relative to the project root.

        Parameters
        ----------
        key : str
            Key declared in ``CORE_APP_PATHS``.

        Returns
        -------
        Path
            Project root joined with the requested core path.

        Raises
        ------
        KeyError
            If the key is not declared in ``CORE_APP_PATHS``.
        """
        return self.paths[key]

    def config(self, key: str) -> object:
        """Look up a fixed mail sender setting by configuration key.

        Parameters
        ----------
        key : str
            Dot-notated application configuration key.

        Returns
        -------
        str or None
            Sender address or display name, or None for an unknown key.
        """
        return {
            "mail.from_address.address": "notifications@example.test",
            "mail.from_address.name": "Example Notifications",
        }.get(key)


class _Reactor:
    """Report that custom command signatures are available."""

    __slots__ = ("registered",)

    def __init__(self) -> None:
        """Create an isolated command signature registry.

        Returns
        -------
        None
            Initialize an empty set of registered command signatures.
        """
        self.registered: set[str] = set()

    async def hasCommand(self, signature: str) -> bool:
        """Check whether the test registry contains a command signature.

        Parameters
        ----------
        signature : str
            Command signature to look up in the registry.

        Returns
        -------
        bool
            True if the signature is registered, otherwise False.
        """
        return signature in self.registered


def _get_python_sources(root: Path) -> set[Path]:
    """Collect Python source and interface files recursively.

    Parameters
    ----------
    root : Path
        Directory containing generated files.

    Returns
    -------
    set of Path
        Paths matching ``*.py`` or ``*.pyi`` below the root.
    """
    return set(root.rglob("*.py")) | set(root.rglob("*.pyi"))


class TestMakeCommands(TestCase):
    """Verify built-in make command registration and file generation."""

    def setUp(self) -> None:
        """Install a deterministic clock for timestamped database files.

        Returns
        -------
        None
            Bind a fresh clock and schedule restoration of the original DateTime.
        """
        self.clock = _Clock()
        self.enterContext(patch.object(make_module, "DateTime", self.clock))

    async def testConsoleHandleCreatesFilesOnAWorkerThread(self) -> None:
        """Verify console file creation runs on a worker thread.

        Returns
        -------
        None
            Assert one worker write, one success, no errors, and two blank lines.
        """
        with TemporaryDirectory() as temporary:
            command = _record_command(MakeConsoleCommand)
            command.setArguments(
                {
                    "name": "sync_users",
                    "signature": "app:sync_users",
                },
            )
            await command.handle(_Application(Path(temporary)), _Reactor())
            self.assertEqual(len(command.creation_threads), 1)
            self.assertNotEqual(command.creation_threads[0], get_ident())
            self.assertEqual(len(command.successes), 1)
            self.assertEqual(command.errors, [])
            self.assertEqual(command.lines, 2)
            source = (
                Path(temporary) / "app/console/commands/sync_users_command.py"
            ).read_text(encoding="utf-8")
            self.assertIn("class SyncUsersCommand(BaseCommand):", source)
            self.assertIn('    signature: str = "app:sync_users"\n', source)
            self.assertIn(
                '    description: str = "A custom console command."\n',
                source,
            )

    async def testConsoleResolvesRegistryFromApplication(self) -> None:
        """Reject duplicates when called with the common generator signature.

        Returns
        -------
        None
            Check registry lookup and the absence of generated files.
        """
        reactor = _Reactor()
        reactor.registered.add("app:sync_users")
        command = _record_command(MakeConsoleCommand)
        command.setArguments({"name": "sync_users", "signature": "app:sync_users"})
        with TemporaryDirectory() as temporary:
            app = _Application(Path(temporary))
            resolver = AsyncMock(return_value=reactor)
            with patch.object(_Application, "make", resolver, create=True):
                self.assertEqual(await command.handle(app), 1)
            resolver.assert_awaited_once_with(IReactor)
            self.assertIn("already exists", str(command.errors[0]))
            self.assertEqual(_get_python_sources(app.basePath), set())

    async def testConsoleRejectsInvalidOrRegisteredSignaturesBeforeWriting(
        self,
    ) -> None:
        """Verify invalid, missing, or registered signatures prevent file writes.

        Returns
        -------
        None
            Assert each rejection records an error without creating any files.
        """
        with TemporaryDirectory() as temporary:
            app = _Application(Path(temporary))
            reactor = _Reactor()
            reactor.registered.add("generated:taken")
            for signature in ("INVALID", "generated:taken", None):
                command = _record_command(MakeConsoleCommand)
                command.setArguments({"name": "rejected", "signature": signature})
                self.assertEqual(await command.handle(app, reactor), 1)
                self.assertEqual(command.creation_threads, [])
                self.assertEqual(command.successes, [])
                self.assertEqual(len(command.errors), 1)
            self.assertEqual(_get_python_sources(app.basePath), set())

    async def testIndependentGeneratorsCreateTheirOwnFilesConcurrently(
        self,
    ) -> None:
        """Verify concurrent service generators keep their output independent.

        Returns
        -------
        None
            Assert each file contains its own class and reports error-free success.
        """
        with TemporaryDirectory() as temporary:
            app = _Application(Path(temporary))
            commands = [_record_command(MakeService) for _ in range(8)]
            for index, command in enumerate(commands):
                command.setArguments({"name": f"worker_{index}"})
            await gather(*(command.handle(app) for command in commands))
            for index, command in enumerate(commands):
                target = app.basePath / f"app/services/worker_{index}.py"
                self.assertIn(
                    f"class Worker{index}",
                    target.read_text(encoding="utf-8"),
                )
                self.assertEqual(len(command.successes), 1)
                self.assertEqual(command.errors, [])

    def testFacadeContractGeneratesBoundSignaturesWithoutImportingIt(self) -> None:
        """
        Read inheritance and overloads without executing application code.

        Returns
        -------
        None
            Assert that generated facade signatures preserve the parsed contract.
        """
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "report_api.py").write_text(
                "from typing import TYPE_CHECKING, overload\n"
                "from orionis.foundation.config import options as config\n"
                "raise RuntimeError('contract was imported')\n"
                "class ReportsBase[T]:\n"
                "    @staticmethod\n"
                "    def format(value: str, /) -> bytes: ...\n"
                "    def convert(self, cls: type[T], /, *, _cls: str) -> T: ...\n"
                "class Reports(ReportsBase[int]):\n"
                "    if TYPE_CHECKING:\n"
                "        title: str\n"
                "        class Metadata: ...\n"
                "    def metadata(self) -> 'Metadata': ...\n"
                "    def configure(self, config_data: config.AppOptions) -> None: ...\n"
                "    @overload\n"
                "    async def read(self, key: str) -> str: ...\n"
                "    @overload\n"
                "    async def read(self, key: int) -> bytes: ...\n"
                "    async def read(self, key): ...\n"
                "    def update(self, *, enabled: bool = True) -> None: ...\n",
                encoding="utf-8",
            )
            command = MakeFacade()
            command.setArguments(
                {"accessor": "reports", "contract": "report_api.Reports"},
            )
            _, (_, path) = command.createFiles(_Application(root), "reports")
            source = (root / path).read_text(encoding="utf-8")
            self.assertIn("def format(cls, value: str, /) -> bytes:", source)
            self.assertIn("def update(cls, *, enabled: bool=True) -> None:", source)
            self.assertIn("async def read(cls, key: int) -> bytes:", source)
            self.assertIn("async def read(cls, key: str) -> str:", source)
            self.assertIn("title: ClassVar[str]", source)
            self.assertIn(
                "from orionis.foundation.config import options as _options",
                source,
            )
            self.assertIn("config_data: _options.AppOptions", source)
            self.assertIn("-> report_api.Reports.Metadata:", source)
            self.assertIn(
                "convert(__cls, cls: type[int], /, *, _cls: str) -> int:",
                source,
            )
            self.assertEqual(source.count("@overload"), 2)
            self.assertEqual(source.count("@classmethod"), 9)
            compile(source, str(path), "exec")

    def testFacadeContractFailureLeavesNoPartialPair(self) -> None:
        """
        Validate the contract and preserve any independently existing stub.

        Returns
        -------
        None
            Assert that validation failures and collisions preserve existing files.
        """
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            app = _Application(root)
            command = MakeFacade()
            command.setArguments({"accessor": "reports", "contract": "unknown.Reports"})
            with self.assertRaises(ValueError):
                command.createFiles(app, "reports")
            self.assertFalse(list(root.rglob("reports.py")))

            command.setArguments({"accessor": "reports", "contract": None})
            _, (_, path) = command.createFiles(app, "reports")
            stub = root / path
            original = stub.read_bytes()
            runtime = stub.with_suffix(".py")
            initial_runtime = runtime.read_bytes()
            with self.assertRaises(FileExistsError):
                command.createFiles(app, "reports")
            self.assertEqual(stub.read_bytes(), original)
            self.assertEqual(runtime.read_bytes(), initial_runtime)
            stub.with_suffix(".py").unlink()
            with self.assertRaises(FileExistsError):
                command.createFiles(app, "reports")
            self.assertEqual(stub.read_bytes(), original)
            self.assertFalse(stub.with_suffix(".py").exists())

    def testGeneratedStringLiteralsPreserveQuotedAndMultilineValues(self) -> None:
        """Verify generated literals preserve quoted and multiline values.

        Returns
        -------
        None
            Assert command metadata and facade accessors round-trip unchanged.
        """
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            app = _Application(root)
            description = (
                'A "quoted" command. '
                r"Backslash before a quote: \"."
                "\n\tCafé \U0001f680\x00"
            )
            accessor = 'services."mailer"\nnext\\segment'

            command = MakeConsoleCommand()
            command.setArguments(
                {"signature": "reports:show", "description": description},
            )
            command_source = root / command.createFile(app, "report_command")
            source = command_source.read_text(encoding="utf-8")
            self.assertIn('    signature: str = "reports:show"\n', source)
            self.assertIn('    description: str = "', source)
            command_class = next(
                node
                for node in ast.parse(source).body
                if isinstance(node, ast.ClassDef)
            )
            assignments = {
                node.target.id: ast.literal_eval(node.value)
                for node in command_class.body
                if isinstance(node, ast.AnnAssign)
                and isinstance(node.target, ast.Name)
                and node.target.id in {"signature", "description"}
            }
            self.assertEqual(assignments["signature"], "reports:show")
            self.assertEqual(assignments["description"], description)

            facade = MakeFacade()
            facade.setArguments({"accessor": accessor})
            facade_source = root / facade.createFile(app, "report_facade")
            source = facade_source.read_text(encoding="utf-8")
            facade_class = next(
                node
                for node in ast.parse(source).body
                if isinstance(node, ast.ClassDef)
            )
            accessor_method = next(
                node
                for node in facade_class.body
                if isinstance(node, ast.FunctionDef)
                and node.name == "getFacadeAccessor"
            )
            accessor_return = next(
                node for node in accessor_method.body if isinstance(node, ast.Return)
            )
            literal = ast.get_source_segment(source, accessor_return.value)
            self.assertTrue(literal.startswith('"'))
            self.assertEqual(ast.literal_eval(accessor_return.value), accessor)

    async def testMakeTestCreatesDiscoverableNestedModule(self) -> None:
        """Verify nested test modules use a single discovery prefix.

        Returns
        -------
        None
            Assert paths, class names, inheritance, and async method documentation.
        """
        for name in ("billing/invoice.py", "billing/test_invoice.py"):
            with TemporaryDirectory() as temporary:
                root = Path(temporary)
                command = _record_command(MakeTest)
                command.setArguments({"name": name})

                await command.handle(_Application(root))

                target = root / "tests" / "billing" / "test_invoice.py"
                self.assertTrue(target.is_file())
                self.assertEqual(list((root / "tests").rglob("test_*.py")), [target])
                module = ast.parse(target.read_text(encoding="utf-8"))
                test_case = next(
                    node for node in module.body if isinstance(node, ast.ClassDef)
                )
                self.assertEqual(test_case.name, "TestInvoice")
                self.assertEqual([base.id for base in test_case.bases], ["TestCase"])
                test_method = next(
                    node
                    for node in test_case.body
                    if isinstance(node, ast.AsyncFunctionDef)
                )
                self.assertEqual(test_method.name, "testExample")
                self.assertIsNotNone(ast.get_docstring(test_method))
                self.assertEqual(len(command.successes), 1)
                self.assertEqual(command.errors, [])

    async def testMakeDatabaseMigrationTimestampsDiscoverableModules(self) -> None:
        """Verify timestamped migrations remain importable in nested directories.

        Returns
        -------
        None
            Assert file paths, class names, async methods, and Migration inheritance.
        """
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            app = _Application(root)
            for name in ("create_accounts.py", "billing/create_invoices.py"):
                command = _record_command(MakeDatabaseMigration)
                command.setArguments({"name": name})
                await command.handle(app)
                self.assertEqual(command.errors, [])
            self.assertEqual(self.clock.calls, 2)

            migration_root = root / "database" / "migrations"
            expected = (
                (
                    migration_root / "m20260930122201_create_accounts.py",
                    "CreateAccounts",
                ),
                (
                    migration_root / "billing" / "m20260930122202_create_invoices.py",
                    "CreateInvoices",
                ),
            )
            for target, expected_class in expected:
                self.assertTrue(target.is_file())
                module = ast.parse(target.read_text(encoding="utf-8"))
                migration = next(
                    node for node in module.body if isinstance(node, ast.ClassDef)
                )
                self.assertEqual(migration.name, expected_class)
                self.assertEqual([base.id for base in migration.bases], ["Migration"])
                methods = {
                    node.name
                    for node in migration.body
                    if isinstance(node, ast.AsyncFunctionDef)
                }
                self.assertEqual(methods, {"up", "down"})
                spec = importlib.util.spec_from_file_location(
                    f"generated_{target.stem}",
                    target,
                )
                module_instance = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module_instance)
                self.assertTrue(
                    issubclass(getattr(module_instance, expected_class), Migration),
                )

    async def testMakeDatabaseMigrationIgnoresScaffoldSequence(self) -> None:
        """Verify existing migration numbering does not alter timestamp prefixes.

        Returns
        -------
        None
            Assert the generated filename uses the deterministic clock's timestamp.
        """
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            migration_root = root / "database" / "migrations"
            migration_root.mkdir(parents=True)
            (migration_root / "m0000000001_existing.py").write_text(
                "",
                encoding="utf-8",
            )
            command = _record_command(MakeDatabaseMigration)
            command.setArguments({"name": "create_orders.py"})

            await command.handle(_Application(root))

            self.assertTrue(
                (migration_root / "m20260930122201_create_orders.py").is_file(),
            )
            self.assertEqual(command.errors, [])

    async def testMakeDatabaseSeederTimestampsFilenames(self) -> None:
        """Verify the creation time prefixes seeder filenames in configured paths.

        Returns
        -------
        None
            Assert generated class names, base classes, and template defaults.
        """
        cases = (
            (
                "account",
                Path("database/seeders/s20260930122201_account_seeder.py"),
                "AccountSeeder",
            ),
            (
                "sales/account_seeder.py",
                Path("database/seeders/sales/s20260930122202_account_seeder.py"),
                "AccountSeeder",
            ),
        )
        for name, relative_path, expected_class in cases:
            with self.subTest(name=name), TemporaryDirectory() as temporary:
                root = Path(temporary)
                command = _record_command(MakeDatabaseSeeder)
                command.setArguments({"name": name})
                await command.handle(_Application(root))

                self.assertEqual(command.errors, [])
                self.assertEqual(
                    command.successes,
                    [f"Database seeder [{relative_path}] created successfully."],
                )
                target = root / relative_path
                self.assertTrue(target.is_file())
                module = ast.parse(target.read_text(encoding="utf-8"))
                generated_class = next(
                    node for node in module.body if isinstance(node, ast.ClassDef)
                )
                self.assertEqual(generated_class.name, expected_class)
                self.assertEqual(
                    [ast.unparse(base) for base in generated_class.bases],
                    ["Seeder"],
                )
                self.assertIn(
                    "from orionis.database.seeders.seeder import Seeder",
                    target.read_text(encoding="utf-8"),
                )
                self.assertTrue(
                    any(
                        isinstance(node, ast.AsyncFunctionDef) and node.name == "run"
                        for node in generated_class.body
                    ),
                )

    async def testMakeDatabaseSchemaCreatesModuleLevelTableDefinition(self) -> None:
        """Verify schemas expose a final table definition without a holder class.

        Returns
        -------
        None
            Assert nested paths, single suffixes, stub content, and runtime types.
        """
        cases = (
            ("sales/account.py", Path("database/schemas/sales/account_schema.py")),
            (
                "sales/account_schema.py",
                Path("database/schemas/sales/account_schema.py"),
            ),
        )
        for name, relative_path in cases:
            with self.subTest(name=name), TemporaryDirectory() as temporary:
                root = Path(temporary)
                command = _record_command(MakeDatabaseSchema)
                command.setArguments({"name": name})

                await command.handle(_Application(root))

                self.assertEqual(command.errors, [])
                self.assertEqual(len(command.successes), 1)
                target = root / relative_path
                self.assertTrue(target.is_file())
                self.assertEqual(
                    target.read_text(encoding="utf-8").splitlines(),
                    [
                        "from typing import Final",
                        "from orionis.orm.schema import TableDefinition",
                        "",
                        "TABLE: Final[TableDefinition | None] = None",
                    ],
                )
                spec = importlib.util.spec_from_file_location(
                    "generated_database_schema",
                    target,
                )
                if spec is None or spec.loader is None:
                    self.fail("Generated database schema must be importable.")
                module_instance = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module_instance)
                self.assertIsNone(module_instance.TABLE)
                self.assertEqual(
                    get_type_hints(module_instance),
                    {"TABLE": Final[TableDefinition | None]},
                )

    async def testMakeServiceCreatesNestedFileAfterRemovingExtension(self) -> None:
        """Verify service generation strips extensions and preserves nested paths.

        Returns
        -------
        None
            Assert the service path, class name, and successful command output.
        """
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            app = _Application(root)
            command = _record_command(MakeService)
            command.setArguments({"name": "billing/invoice_service.py"})

            await command.handle(app)

            target = root / "app" / "services" / "billing" / "invoice_service.py"
            self.assertTrue(target.is_file())
            self.assertIn("class InvoiceService", target.read_text(encoding="utf-8"))
            self.assertEqual(len(command.successes), 1)
            self.assertEqual(command.errors, [])

    async def testMakeControllerGeneratesAsyncApiResourceActions(self) -> None:
        """Verify API controllers declare documented async resource actions.

        Returns
        -------
        None
            Assert JSON return types, method spacing, and docstring-only bodies.
        """
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            app = _Application(root)
            command = _record_command(MakeHttpController)
            command.setArguments({"name": "api/invoice.py", "api": True})

            await command.handle(app)

            target = (
                root / "app" / "http" / "controllers" / "api" / "invoice_controller.py"
            )
            content = target.read_text(encoding="utf-8")
            module = ast.parse(content)
            controller_class = next(
                node for node in module.body if isinstance(node, ast.ClassDef)
            )
            methods = {
                node.name: node
                for node in controller_class.body
                if isinstance(node, ast.AsyncFunctionDef)
            }

            self.assertEqual(
                set(methods),
                {"index", "create", "store", "show", "edit", "update", "destroy"},
            )
            self.assertTrue(
                all(
                    "JSONResponse" in ast.unparse(method.returns)
                    for method in methods.values()
                ),
            )
            ordered_methods = sorted(
                methods.values(),
                key=lambda method: method.lineno,
            )
            self.assertTrue(
                all(
                    next_method.lineno - method.end_lineno >= 2
                    for method, next_method in pairwise(ordered_methods)
                ),
            )
            self.assertTrue(
                all(
                    len(method.body) == 1
                    and isinstance(method.body[0], ast.Expr)
                    and isinstance(method.body[0].value, ast.Constant)
                    and isinstance(method.body[0].value.value, str)
                    for method in methods.values()
                ),
            )
            self.assertNotIn("return ", content)
            self.assertEqual(command.errors, [])

    async def testMakeControllerCanGenerateAnInvokableAction(self) -> None:
        """Verify invokable controllers declare a single async ``__call__`` action.

        Returns
        -------
        None
            Assert the action name, HttpResponse import, and absence of return code.
        """
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            app = _Application(root)
            command = _record_command(MakeHttpController)
            command.setArguments({"name": "health", "invoke": True})

            await command.handle(app)

            target = root / "app" / "http" / "controllers" / "health_controller.py"
            content = target.read_text(encoding="utf-8")
            module = ast.parse(content)
            controller_class = next(
                node for node in module.body if isinstance(node, ast.ClassDef)
            )
            methods = [
                node.name
                for node in controller_class.body
                if isinstance(node, ast.AsyncFunctionDef)
            ]

            self.assertEqual(methods, ["__call__"])
            self.assertIn("HttpResponse", content)
            self.assertNotIn("return ", content)
            self.assertEqual(command.errors, [])

    async def testMakeProviderAddsProviderPostfixOnce(self) -> None:
        """Verify provider filenames and class names receive one suffix.

        Returns
        -------
        None
            Assert flat and nested paths retain the expected provider class name.
        """
        for index, name in enumerate(("cache", "billing/cache_provider.py")):
            with TemporaryDirectory() as temporary:
                root = Path(temporary)
                app = _Application(root)
                command = _record_command(MakeProvider)
                command.setArguments({"name": name})

                await command.handle(app)

                relative_path = Path("app") / "providers" / "cache_provider.py"
                if index:
                    relative_path = (
                        Path("app") / "providers" / "billing" / "cache_provider.py"
                    )
                content = (root / relative_path).read_text(encoding="utf-8")
                self.assertIn("class CacheProvider", content)
                self.assertEqual(command.errors, [])

    async def testMakeModelAndMailUseTheirApplicationDirectories(self) -> None:
        """Verify model and mail templates use their configured directories.

        Returns
        -------
        None
            Assert model defaults, runtime application typing, and mail senders.
        """
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            app = _Application(root)
            for command_type, name in (
                (MakeModel, "user"),
                (MakeMail, "welcome"),
            ):
                command = _record_command(command_type)
                command.setArguments({"name": name})
                await command.handle(app)
                self.assertEqual(command.errors, [])

            model = (root / "app" / "models" / "user.py").read_text(encoding="utf-8")
            mail = (root / "app" / "notifications" / "welcome_mail.py").read_text(
                encoding="utf-8",
            )
            self.assertIn("fillable: ClassVar[list[str]] = []", model)
            self.assertIn("casts: ClassVar[dict[str, str]] = {}", model)
            self.assertIn(
                "table_definition: ClassVar[TableDefinition | None] = None",
                model,
            )
            self.assertIn("def __init__(self, application: IApplication)", mail)
            self.assertIn("class WelcomeMail(Mailable)", mail)
            self.assertIn(
                'self.application.config("mail.from_address.address")',
                mail,
            )
            mail_path = root / "app" / "notifications" / "welcome_mail.py"
            spec = importlib.util.spec_from_file_location(
                "generated_welcome_mail",
                mail_path,
            )
            mail_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mail_module)
            self.assertIs(
                mail_module.WelcomeMail.__init__.__annotations__["application"],
                IApplication,
            )
            sender = mail_module.WelcomeMail(app).envelope().from_address
            self.assertIsNotNone(sender)
            self.assertEqual(sender.address, "notifications@example.test")
            self.assertEqual(sender.name, "Example Notifications")

    async def testMakeRealtimeCreatesNestedFilesWithSingleSuffixes(self) -> None:
        """Verify realtime names, suffixes, paths and worker-thread creation.

        Returns
        -------
        None
            Assert both generators create the expected documented classes.
        """
        cases = (
            (MakeRealtimeSocket, "sockets", "Socket"),
            (MakeRealtimeHub, "hubs", "Hub"),
        )
        for command_type, directory, suffix in cases:
            filename = f"chat_{suffix.lower()}.py"
            for name, nested in (
                ("chat", False),
                (filename, False),
                ("rooms\\chat.py", True),
                (f"rooms\\{filename}", True),
            ):
                with (
                    self.subTest(command=command_type.signature, name=name),
                    TemporaryDirectory() as temporary,
                ):
                    root = Path(temporary)
                    command = _record_command(command_type)
                    command.setArguments({"name": name})

                    await command.handle(_Application(root))

                    target = root / "app" / "realtime" / directory
                    if nested:
                        target /= "rooms"
                    target /= filename
                    self.assertEqual(_get_python_sources(root), {target})
                    module = ast.parse(target.read_text(encoding="utf-8"))
                    generated_class = next(
                        node for node in module.body if isinstance(node, ast.ClassDef)
                    )
                    self.assertEqual(generated_class.name, f"Chat{suffix}")
                    self.assertEqual(command.errors, [])
                    self.assertEqual(len(command.successes), 1)
                    self.assertEqual(command.lines, 2)
                    self.assertEqual(len(command.creation_threads), 1)
                    self.assertNotEqual(
                        command.creation_threads[0],
                        get_ident(),
                    )

    async def testMakeRealtimeUsesCustomPathsWithoutOverwritingFiles(self) -> None:
        """Verify configured paths are authoritative and existing files survive.

        Returns
        -------
        None
            Assert repeated generation reports an error and preserves file bytes.
        """
        for command_type, filename in (
            (MakeRealtimeSocket, "chat_socket.py"),
            (MakeRealtimeHub, "chat_hub.py"),
        ):
            with (
                self.subTest(command=command_type.signature),
                TemporaryDirectory() as temporary,
            ):
                root = Path(temporary)
                app = _Application(root)
                destination = root / "custom" / "endpoints"
                app.paths[command_type.path_key] = destination
                command = _record_command(command_type)
                command.setArguments({"name": "chat"})

                await command.handle(app)
                target = destination / filename
                original = target.read_bytes()
                await command.handle(app)

                self.assertEqual(_get_python_sources(root), {target})
                self.assertEqual(target.read_bytes(), original)
                self.assertEqual(len(command.successes), 1)
                self.assertEqual(len(command.errors), 1)
                self.assertIn("already exists", command.errors[0])

    async def testMakeRealtimeRejectsMissingAndUnsafeNames(self) -> None:
        """Verify invalid realtime names fail before creating source files.

        Returns
        -------
        None
            Assert missing names and unsafe paths produce errors, not successes.
        """
        for command_type in (MakeRealtimeSocket, MakeRealtimeHub):
            with TemporaryDirectory() as temporary:
                root = Path(temporary)
                for name in (
                    None,
                    "",
                    "..\\chat",
                    "rooms\\..\\chat",
                    "\\chat",
                    "C:\\chat",
                    "invalid-name",
                ):
                    with self.subTest(command=command_type.signature, name=name):
                        command = _record_command(command_type)
                        command.setArguments({"name": name})

                        await command.handle(_Application(root))

                        self.assertEqual(command.successes, [])
                        self.assertEqual(len(command.errors), 1)
                        self.assertEqual(_get_python_sources(root), set())

    async def testMakeRealtimeSocketProducesAWorkingConnectionHandler(self) -> None:
        """Verify generated sockets echo text and close without hiding failures.

        Returns
        -------
        None
            Assert runtime annotations, text echo, disconnects and error cleanup.
        """
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            command = MakeRealtimeSocket()
            target = root / command.createFile(_Application(root), "chat")
            spec = importlib.util.spec_from_file_location(
                "generated_chat_socket",
                target,
            )
            if spec is None or spec.loader is None:
                self.fail("Generated socket module must be importable.")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            self.assertIs(
                module.ChatSocket.__call__.__annotations__["socket"],
                WebSocket,
            )
            peer = _ASGIPeer()
            for message in ("Hello", "Realtime"):
                peer.events.put_nowait(
                    {
                        "type": "websocket.receive",
                        "text": message,
                    },
                )
            peer.events.put_nowait({"type": "websocket.disconnect", "code": 1000})
            socket = peer.socket()

            await module.ChatSocket()(socket)

            self.assertTrue(socket.closed)
            self.assertEqual(
                [event["type"] for event in peer.sent],
                ["websocket.accept", "websocket.send", "websocket.send"],
            )
            self.assertEqual(
                [event["text"] for event in peer.sent[1:]],
                ["Hello", "Realtime"],
            )
            for failure in (RuntimeError("Receive failed"), CancelledError()):
                with self.subTest(failure=type(failure).__name__):
                    peer = _ASGIPeer()
                    socket = peer.socket()
                    with (
                        patch.object(WebSocket, "receiveText", side_effect=failure),
                        self.assertRaises(type(failure)),
                    ):
                        await module.ChatSocket()(socket)
                    self.assertTrue(socket.closed)
                    self.assertEqual(peer.sent[-1]["type"], "websocket.close")

    async def testMakeRealtimeHubProducesACompilableTypedRemoteMethod(self) -> None:
        """Verify generated hubs can bind and invoke their declared operation.

        Returns
        -------
        None
            Assert Hub inheritance, explicit remote exposure and typed arguments.
        """
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            command = MakeRealtimeHub()
            target = root / command.createFile(_Application(root), "chat")
            spec = importlib.util.spec_from_file_location(
                "generated_chat_hub",
                target,
            )
            if spec is None or spec.loader is None:
                self.fail("Generated hub module must be importable.")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            self.assertTrue(issubclass(module.ChatHub, Hub))
            methods = compile_hub(module.ChatHub)
            self.assertEqual(set(methods), {"echo"})
            bound = await methods["echo"].bind(["Hello"], {})
            self.assertEqual(bound, {"message": "Hello"})
            self.assertIs(module.ChatHub.echo.__annotations__["message"], str)
            self.assertIs(module.ChatHub.echo.__annotations__["return"], str)
            self.assertEqual(await module.ChatHub().echo(**bound), "Hello")

    async def testMakeHttpSchemaRuleProducesAnImportableAsyncRule(self) -> None:
        """
        Verify that the generator produces an importable asynchronous rule.

        Returns
        -------
        None
            Assert the generated rule's inheritance, metadata, and enforcement.
        """
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            command = MakeHttpSchemaRule()
            target = root / command.createFile(_Application(root), "availability")
            spec = importlib.util.spec_from_file_location(
                "generated_availability_rule",
                target,
            )
            if spec is None or spec.loader is None:
                self.fail("Generated rule module must be importable.")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            rule_class = module.AvailabilityRule
            self.assertTrue(issubclass(rule_class, Rule))
            self.assertTrue(iscoroutinefunction(rule_class.enforce))
            rule = rule_class()
            self.assertEqual(rule._code, "custom_rule")
            self.assertEqual(rule._message, "The value is invalid.")
            with self.assertRaisesRegex(
                NotImplementedError,
                "Implement the custom validation rule",
            ):
                await rule.validate("quantity", 1, object())

    def _assertDocstringLayout(self, module: ast.Module, path: Path) -> None:
        """Check that multiline docstrings start their summary on the second line.

        Parameters
        ----------
        module : ast.Module
            Parsed Python module generated by the command.
        path : Path
            Path of the resource under test.

        Returns
        -------
        None
            No return value.
        """
        for node in ast.walk(module):
            if not isinstance(
                node,
                ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef,
            ):
                continue
            doc = ast.get_docstring(node, clean=False)
            if doc and "\n" in doc:
                opening, summary = doc.split("\n", 2)[:2]
                location = f"{path}:{node.body[0].lineno}: D213"
                self.assertFalse(opening.strip(), location)
                self.assertTrue(summary.strip(), location)

    async def testEveryMakeStubProducesDocumentedPython(self) -> None:
        """
        Verify make templates render valid Python and document their classes.

        Returns
        -------
        None
            Assert syntax, import style, and documentation for class-based stubs.
        """
        cases = (
            (
                MakeConsoleCommand,
                {"signature": "generated:command", "description": None},
            ),
            (MakeConsoleListener, {}),
            (MakeContract, {}),
            (MakeFacade, {"accessor": "generated.service"}),
            (MakeProvider, {}),
            (MakeProvider, {"deferred": True}),
            (MakeService, {}),
            (MakeModel, {}),
            (MakeFactory, {}),
            (MakeJob, {}),
            (MakeMail, {}),
            (MakeHttpController, {}),
            (MakeHttpController, {"invoke": True}),
            (MakeHttpMiddleware, {}),
            (MakeHttpSchema, {}),
            (MakeHttpSchemaRule, {}),
            (MakeRealtimeSocket, {}),
            (MakeRealtimeHub, {}),
            (MakeMcpServer, {}),
            (MakeMcpTool, {}),
            (MakeMcpResource, {}),
            (MakeMcpPrompt, {}),
            (MakeTest, {}),
            (MakeDatabaseMigration, {}),
            (MakeDatabaseSeeder, {}),
            (MakeDatabaseSchema, {}),
        )
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            app = _Application(root)
            for index, (command_type, extra_arguments) in enumerate(cases):
                command = _record_command(command_type)
                arguments = {
                    "name": f"generated/file_{index}.py",
                    **extra_arguments,
                }
                command.setArguments(arguments)
                before = _get_python_sources(root)
                if isinstance(command, MakeConsoleCommand):
                    await command.handle(app, _Reactor())
                else:
                    await command.handle(app)

                generated = _get_python_sources(root) - before
                self.assertTrue(generated, command.signature)
                self.assertEqual(command.errors, [])
                for file_path in generated:
                    content = file_path.read_text(encoding="utf-8")
                    if command_type is MakeHttpMiddleware:
                        self.assertNotIn("del request", content)
                    self.assertNotIn(
                        "from __future__ import annotations",
                        content,
                    )
                    self.assertNotIn("TYPE_CHECKING", content)
                    module = ast.parse(content)
                    self._assertDocstringLayout(module, file_path)
                    classes = [
                        node for node in module.body if isinstance(node, ast.ClassDef)
                    ]
                    if command_type is MakeDatabaseSchema:
                        self.assertEqual(classes, [])
                        continue
                    self.assertTrue(classes, str(file_path))
                    for class_node in classes:
                        if file_path.suffix == ".pyi":
                            self.assertIn(
                                "# This interface pairs with the facade implementation",
                                content,
                            )
                        else:
                            self.assertIsNotNone(
                                ast.get_docstring(class_node),
                                f"{file_path}:{class_node.name}",
                            )
                        methods = [
                            node
                            for node in class_node.body
                            if isinstance(
                                node,
                                ast.FunctionDef | ast.AsyncFunctionDef,
                            )
                        ]
                        for method in methods:
                            self.assertIsNotNone(
                                ast.get_docstring(method),
                                f"{file_path}:{class_node.name}.{method.name}",
                            )

    def testRegistersEveryPlannedMakeCommand(self) -> None:
        """Verify all planned make commands appear in the core registry.

        Returns
        -------
        None
            Assert signature coverage, uniqueness, and canonical seeder spelling.
        """
        signatures = {command.signature for command in CORE_COMMANDS}

        expected = {
            "make:console-command",
            "make:console-listener",
            "make:contract",
            "make:facade",
            "make:provider",
            "make:service",
            "make:model",
            "make:mail",
            "make:http-controller",
            "make:http-middleware",
            "make:http-schema",
            "make:http-schema-rule",
            "make:realtime-socket",
            "make:realtime-hub",
            "make:test",
            "make:database-migration",
            "make:database-seeder",
            "make:database-schema",
        }
        self.assertTrue(expected.issubset(signatures))
        self.assertEqual(len(signatures), len(CORE_COMMANDS))
        self.assertNotIn("make:database-seader", signatures)
        seeder_count = sum(
            command.signature == "make:database-seeder" for command in CORE_COMMANDS
        )
        self.assertEqual(seeder_count, 1)
