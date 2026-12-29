# ruff: noqa: PT009, S603
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Use explicit process arguments or locally constructed execution fixtures.
"""Exercise configuration templates."""

import ast
import logging
import os
import re
import subprocess
import sys
from dataclasses import MISSING, fields, is_dataclass
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from dotenv.parser import parse_stream
from config.database import BootstrapDatabase
from config.http import BootstrapHTTP
from config.logging import BootstrapLogging
from config.session import BootstrapSession
from orionis.foundation.config.database import PGSQL, MySQL, SQLServer
from orionis.foundation.config.logging import (
    Chunked,
    Daily,
    Hourly,
    Logging,
    Monthly,
    Stack,
    Weekly,
)
from tests.foundation.config.test_environment import (
    ConfigurationTestCase,
    configuration_classes,
)

_ROOT = Path(__file__).resolve().parents[3]
_REFERENCE = _ROOT / ".env.reference"


class TestConfigurationTemplates(ConfigurationTestCase):
    """Test configuration templates."""

    def _environmentKeys(
        self,
        *,
        include_commented: bool = True,
    ) -> list[str]:
        """
        Parse active and commented declarations in the environment reference.

        Parameters
        ----------
        include_commented : bool, optional
            Include optional commented declarations, by default True.

        Returns
        -------
        list[str]
            Environment names in declaration order, retaining duplicates.
        """
        content = _REFERENCE.read_text(encoding="utf-8")
        if include_commented:
            content = re.sub(
                r"(?m)^#[ \t]*(?=[A-Z][A-Z0-9_]*[ \t]*=)",
                "",
                content,
            )
        bindings = list(parse_stream(StringIO(content)))
        for binding in bindings:
            self.assertFalse(
                binding.error,
                f"Invalid dotenv syntax at line {binding.original.line}.",
            )
        return [binding.key for binding in bindings if binding.key]

    def testEnvironmentReferenceIsTheOnlyTemplate(self) -> None:
        """
        Require a single reference with unique environment declarations.

        Returns
        -------
        None
            Check the checkout root and both active and optional settings.
        """
        files = {path.name for path in _ROOT.glob(".env*") if path.is_file()}
        self.assertEqual(files, {_REFERENCE.name})
        keys = self._environmentKeys()
        self.assertEqual(len(keys), len(set(keys)))
        self.assertIn("APP_NAME", self._environmentKeys(include_commented=False))

    def testReferenceEnvironmentDocumentsEveryConfigurationVariable(self) -> None:
        """
        Keep every consumed configuration variable visible in the reference.

        Returns
        -------
        None
            Active or commented declarations cover both configuration layers.
        """
        documented = set(self._environmentKeys())
        required: set[str] = set()
        for module in self.modules:
            tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if (
                    not isinstance(node, ast.Call)
                    or not isinstance(node.func, ast.Attribute)
                    or not isinstance(node.func.value, ast.Name)
                    or node.func.value.id != "Env"
                    or node.func.attr != "get"
                ):
                    continue
                key = (
                    node.args[0]
                    if node.args
                    else next(
                        (item.value for item in node.keywords if item.arg == "key"),
                        None,
                    )
                )
                with self.subTest(module=module.__name__, line=node.lineno):
                    self.assertIsInstance(key, ast.Constant)
                    if isinstance(key, ast.Constant):
                        self.assertIsInstance(key.value, str)
                        required.add(key.value)
        self.assertTrue(required)
        self.assertEqual(
            required - documented,
            set(),
            "Document every Env.get key in .env.reference, including optional keys.",
        )

    def testReferenceDocumentsRuntimeSettings(self) -> None:
        """
        Cover dynamic serve options and process settings outside configuration.

        Returns
        -------
        None
            Require documented runtime keys and keep process metadata inactive.
        """
        process = {"BACKEND_ORIGIN", "CI", "NO_COLOR", "TERM", "WT_SESSION"}
        serve: set[str] = set()
        for relative in (
            "console/commands/serve/launch.py",
            "console/commands/serve/worker.py",
            "console/startup.py",
            "environment/core/dot_env.py",
            "foundation/lifespan/startup.py",
        ):
            source = (_ROOT / "orionis" / relative).read_text(encoding="utf-8")
            for node in ast.walk(ast.parse(source)):
                if (
                    isinstance(node, ast.Constant)
                    and isinstance(node.value, str)
                    and node.value.startswith(("ORIONIS_", "GRANIAN_"))
                ):
                    process.add(node.value)
                if not isinstance(node, ast.Call) or not node.args:
                    continue
                key = node.args[0]
                if not isinstance(key, ast.Constant) or not isinstance(key.value, str):
                    continue
                match ast.unparse(node.func):
                    case "_environment":
                        serve.add(key.value)
                    case "os.environ.get" | "os.getenv":
                        process.add(key.value)
        self.assertEqual((process | serve) - set(self._environmentKeys()), set())
        active = set(self._environmentKeys(include_commented=False))
        self.assertEqual(process & active, set())

    def testReferenceBuildsEveryApplicationConfiguration(self) -> None:
        """
        Construct all application configurations from a temporary reference copy.

        Returns
        -------
        None
            Check the development profile without persisting a generated key.
        """
        environment_keys = set(self._environmentKeys())
        environment = {
            key: value
            for key, value in os.environ.items()
            if key not in environment_keys
        }
        script = """
import importlib
import json
import os
from pathlib import Path
from dataclasses import is_dataclass
errors = []
count = 0
for path in sorted((Path(os.environ['ORIONIS_AUDIT_ROOT']) / 'config').glob('*.py')):
    module = importlib.import_module('config.' + path.stem)
    for value in vars(module).values():
        if not isinstance(value, type) or not is_dataclass(value):
            continue
        if value.__module__ != module.__name__:
            continue
        count += 1
        try:
            value()
        except Exception as error:
            errors.append([module.__name__, type(error).__name__, str(error)])
print(json.dumps({'configurations': count, 'errors': errors}))
raise SystemExit(bool(errors) or count == 0)
"""
        with TemporaryDirectory() as directory:
            (Path(directory) / ".env").write_bytes(_REFERENCE.read_bytes())
            result = subprocess.run(
                [sys.executable, "-B", "-c", script],
                cwd=directory,
                env={
                    **environment,
                    "PYTHONPATH": str(_ROOT),
                    "ORIONIS_AUDIT_ROOT": str(_ROOT),
                },
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=30,
                check=False,
            )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def testEditableTemplatesLeaveConversionsToEnvironment(self) -> None:
        """Keep casts and manual environment conversions out of application files.

        Returns
        -------
        None
            Check each editable template independently of the framework core.
        """
        conversions = {"bool", "dict", "float", "int", "list", "set", "str", "tuple"}
        templates = Path(__file__).resolve().parents[3] / "config"
        for path in sorted(templates.glob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module == "typing":
                    self.assertNotIn("cast", {item.name for item in node.names}, path)
                if not isinstance(node, ast.Call):
                    continue
                name = ast.unparse(node.func)
                location = f"{path}:{node.lineno}"
                self.assertNotEqual(name.rsplit(".", 1)[-1], "cast", location)
                if (
                    name in conversions
                    and node.args
                    and isinstance(node.args[0], ast.Call)
                ):
                    source = ast.unparse(node.args[0].func)
                    self.assertNotEqual(source, "Env.get", location)

    def testEveryApplicationOptionIsDeclaredInItsTemplate(self) -> None:
        """Keep every framework option visible in the editable application layer.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        for cls in configuration_classes(self.modules):
            if not cls.__module__.startswith("config."):
                continue
            with self.subTest(template=cls.__module__):
                self.assertEqual(
                    set(cls.__annotations__),
                    {item.name for item in fields(cls) if item.init},
                )

    def testNestedTemplatesDelegateSharedSettingsToEntities(self) -> None:
        """
        Keep shared settings in entity factories and expose the remaining options.

        Returns
        -------
        None
            Verify that each omitted option has a framework default.
        """
        shared = {
            MySQL: {"charset"},
            PGSQL: {"charset"},
            SQLServer: {"charset"},
            Stack: {"path"},
            Hourly: {"path", "retention_hours"},
            Daily: {"path", "retention_days"},
            Weekly: {"path", "retention_weeks"},
            Monthly: {"path", "retention_months"},
            Chunked: {"path"},
        }
        for module in self.modules:
            if not module.__name__.startswith("config."):
                continue
            tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                with self.subTest(
                    template=module.__name__,
                    line=getattr(node, "lineno", 0),
                ):
                    if (
                        isinstance(node, ast.keyword)
                        and node.arg == "default_factory"
                        and isinstance(node.value, ast.Name)
                    ):
                        self.assertFalse(
                            is_dataclass(vars(module).get(node.value.id)),
                            "Expand the entity factory in config/.",
                        )
                    if not isinstance(node, ast.Call) or not isinstance(
                        node.func,
                        ast.Name,
                    ):
                        continue
                    entity = vars(module).get(node.func.id)
                    if not isinstance(entity, type) or not is_dataclass(entity):
                        continue
                    declared = {option.arg for option in node.keywords}
                    options = {item.name: item for item in fields(entity) if item.init}
                    self.assertLessEqual(declared, options.keys())
                    omitted = options.keys() - declared
                    self.assertEqual(omitted - {"driver"}, shared.get(entity, set()))
                    for name in omitted:
                        option = options[name]
                        self.assertTrue(
                            option.default_factory is not MISSING
                            or (name == "driver" and option.default is not MISSING),
                            f"Missing default for {entity.__name__}.{name}",
                        )

    def testRecentHttpAndSessionOptionsReadEnvironment(self) -> None:
        """Expose HTTP and session options through the application templates.

        Returns
        -------
        None
            Assertions verify the selected environment values.
        """
        self.environment.values.update(
            HTTP_MONITOR_DISCONNECTS=True,
            SESSION_TRACK_PREVIOUS_URL=False,
            SESSION_RENEWAL_INTERVAL=60,
        )
        self.assertTrue(BootstrapHTTP().monitor_disconnects)
        session = BootstrapSession()
        self.assertFalse(session.track_previous_url)
        self.assertEqual(session.renewal_interval, 60)

    def testDatabaseTemplateReadsNestedEnvironmentOptions(self) -> None:
        """Apply application choices across all five explicitly configured drivers.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        self.environment.values.update(
            DB_HOST="database.example.com",
            DB_PREFIX="tenant_",
            DB_FOREIGN_KEYS=True,
            DB_BUSY_TIMEOUT=None,
            DB_STRICT=False,
            DB_SEARCH_PATH="tenant,public",
            DB_SERVICE_NAME="TENANT",
            DB_ORACLE_THICK_MODE=True,
            DB_TRUST_SERVER_CERTIFICATE=False,
        )
        connections = BootstrapDatabase().connections
        for name in ("mysql", "pgsql", "oracle", "sqlserver"):
            with self.subTest(connection=name):
                self.assertEqual(
                    getattr(connections, name).host,
                    "database.example.com",
                )
        self.assertEqual(connections.sqlite.prefix, "tenant_")
        self.assertEqual(connections.sqlite.foreign_key_constraints, "ON")
        self.assertIsNone(connections.sqlite.busy_timeout)
        self.assertFalse(connections.mysql.strict)
        self.assertEqual(connections.pgsql.search_path, "tenant,public")
        self.assertEqual(connections.oracle.service_name, "TENANT")
        self.assertTrue(connections.oracle.thick_mode)
        self.assertFalse(connections.sqlserver.trust_server_certificate)

    def testLoggingTemplateReadsEachChannelOptions(self) -> None:
        """Apply paths and retention independently to each logging channel.

        Returns
        -------
        None
            Assertions verify the behavior described above.
        """
        retentions = {
            "hourly": "retention_hours",
            "daily": "retention_days",
            "weekly": "retention_weeks",
            "monthly": "retention_months",
        }
        for name in ("stack", "hourly", "daily", "weekly", "monthly", "chunked"):
            path = (
                "storage/tenant.log"
                if name == "stack"
                else "storage/tenant_{suffix}.log"
            )
            self.environment.values.update(
                LOG_CHANNEL=name,
                LOG_PATH=path,
                LOG_LEVEL="DEBUG",
                LOG_RETENTION=2,
                LOG_ROTATION_TIME="03:30",
                LOG_MB_SIZE=20,
                LOG_FILES=3,
            )
            for config_type in (Logging, BootstrapLogging):
                with self.subTest(channel=name, entity=config_type.__name__):
                    config = config_type()
                    channel = getattr(config.channels, name)
                    self.assertEqual(channel.path, path)
                    if name in retentions:
                        self.assertEqual(getattr(channel, retentions[name]), 2)
                    for other in fields(config.channels):
                        self.assertEqual(
                            getattr(config.channels, other.name).level,
                            logging.DEBUG,
                        )
                        if other.name != name:
                            self.assertNotEqual(
                                getattr(config.channels, other.name).path,
                                path,
                            )
                    self.assertEqual(config.channels.daily.at.hour, 3)
                    self.assertEqual(config.channels.daily.at.minute, 30)
                    self.assertEqual(config.channels.chunked.mb_size, 20)
                    self.assertEqual(config.channels.chunked.files, 3)

    def testLoggingFactoriesReadCurrentEnvironmentForEachInstance(self) -> None:
        """Read the active channel options lazily without mutating prior instances.

        Returns
        -------
        None
            Verify both configuration layers retain independent environment snapshots.
        """
        self.environment.values.update(
            LOG_CHANNEL="stack",
            LOG_PATH="storage/first.log",
            LOG_RETENTION=168,
        )
        first = (Logging(), BootstrapLogging())
        self.environment.values.update(
            LOG_CHANNEL="hourly",
            LOG_PATH="storage/hourly_{suffix}.log",
        )
        second = (Logging(), BootstrapLogging())
        for before, after in zip(first, second, strict=True):
            self.assertEqual(before.default, "stack")
            self.assertEqual(before.channels.stack.path, "storage/first.log")
            self.assertEqual(before.channels.hourly.retention_hours, 24)
            self.assertEqual(after.default, "hourly")
            self.assertEqual(after.channels.stack.path, "storage/logs/stack.log")
            self.assertEqual(after.channels.hourly.path, "storage/hourly_{suffix}.log")
            self.assertEqual(after.channels.hourly.retention_hours, 168)
            self.assertEqual(after.channels.monthly.retention_months, 4)
