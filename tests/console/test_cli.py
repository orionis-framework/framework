# ruff: noqa: PT009, S603
# Preserve native TestCase assertions, boundary probes, and fixture signatures.
# Use explicit process arguments or locally constructed execution fixtures.
"""Exercise ``orionis.console.cli``."""

import json
import os
import subprocess
import sys
import sysconfig
import tempfile
import tomllib
from pathlib import Path
from orionis.test import TestCase
from tests.fixtures.subprocess_environment import checkout_environment

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_ENTRY_POINT = (
    "import os, sys; "
    "sys.path[:] = [path for path in sys.path if path]; "
    "os.environ['ORIONIS_CLI_TEST_PID'] = str(os.getpid()); "
    "from orionis.console.cli import main; "
    "sys.dont_write_bytecode = False; "
    "raise SystemExit(main())"
)
_BOOTSTRAP_SOURCE = """import json
import os
import subprocess
import sys
from pathlib import Path
from orionis.console.stdio import protocol_stdout

print("bootstrap diagnostic")
_BYTECODE_DISABLED = sys.dont_write_bytecode

class Application:
    async def handleCommand(self, arguments: list[str]) -> int:
        print("command diagnostic")
        sys.stderr.write("application stderr\\n")
        child_bytecode_disabled = None
        if "spawn-child" in arguments[1:]:
            child_bytecode_disabled = bool(int(subprocess.check_output(
                [sys.executable, "-c", (
                    "import sys; import orionis_cli_child; "
                    "print(int(sys.dont_write_bytecode))"
                )],
                text=True,
                timeout=5,
            )))
        payload = json.dumps({
            "argv": arguments,
            "bytecode_disabled": _BYTECODE_DISABLED,
            "bytecode_environment": os.environ.get("PYTHONDONTWRITEBYTECODE"),
            "child_bytecode_disabled": child_bytecode_disabled,
            "cwd": str(Path.cwd()),
            "executable": sys.executable,
            "marker": "project bootstrap",
            "stdin": sys.stdin.read(),
            "pid": os.getpid(),
            "entry_point_pid": int(os.environ["ORIONIS_CLI_TEST_PID"]),
        })
        stream = protocol_stdout()
        if stream is None:
            print(payload)
        else:
            stream.write((payload + "\\n").encode("utf-8"))
            stream.flush()
        return 23 if "fail" in arguments[1:] else 0

app = Application()
"""


class TestCliEntryPoint(TestCase):
    """Test CLI entry point."""

    def setUp(self) -> None:
        """Create an isolated project with a bootstrap but no Reactor script.

        Returns
        -------
        None
            The temporary project is registered for automatic cleanup.
        """
        self._temporary = tempfile.TemporaryDirectory(prefix="orionis cli ")
        self.addCleanup(self._temporary.cleanup)
        self._root = Path(self._temporary.name).resolve()
        bootstrap = self._root / "bootstrap"
        bootstrap.mkdir()
        (bootstrap / "app.py").write_text(_BOOTSTRAP_SOURCE, encoding="utf-8")

    def _run(
        self,
        *arguments: str,
        startup_environment: bool = False,
        extra_import_path: Path | None = None,
    ) -> subprocess.CompletedProcess[str]:
        """Invoke the entry point from the temporary project's root.

        Parameters
        ----------
        *arguments : str
            Command tokens forwarded to the local application's console handler.
        startup_environment : bool, optional
            Protect interpreter startup through the environment instead of -B.
        extra_import_path : pathlib.Path or None, optional
            Prepend another project to the subprocess import path.

        Returns
        -------
        subprocess.CompletedProcess[str]
            Captured streams and exit status of the CLI process.
        """
        environment = os.environ.copy()
        environment["PYTHONPATH"] = str(_PROJECT_ROOT)
        if extra_import_path is not None:
            environment["PYTHONPATH"] = os.pathsep.join(
                (str(extra_import_path), str(_PROJECT_ROOT)),
            )
        environment.pop("PYTHONDONTWRITEBYTECODE", None)
        environment.pop("PYTHONPYCACHEPREFIX", None)
        command = [sys.executable]
        if startup_environment:
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            environment["PYTHONPYCACHEPREFIX"] = str(self._root / "bytecode")
        else:
            command.append("-B")
        command.extend(["-c", _ENTRY_POINT, *arguments])
        return subprocess.run(
            command,
            cwd=self._root,
            env=environment,
            input="protocol input\n",
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )

    def testForwardsArgumentsWithoutShellParsing(self) -> None:
        """Forward commands, options, and quoted values as separate tokens.

        Returns
        -------
        None
            Assertions verify that spaces and shell characters remain literal.
        """
        arguments = (
            "serve",
            "--port=9000",
            "value with spaces",
            'quoted"value',
            "literal;value",
            "",
        )
        result = self._run(*arguments)

        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout.splitlines()[-1])
        self.assertEqual(payload["argv"], ["reactor", *arguments])

    def testUsesCurrentInterpreterAndDisablesBytecode(self) -> None:
        """Use the active interpreter and disable bytecode before bootstrap.

        Returns
        -------
        None
            Assertions verify interpreter identity and the absence of pyc files.
        """
        result = self._run("serve")

        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout.splitlines()[-1])
        self.assertTrue(Path(payload["executable"]).samefile(sys.executable))
        self.assertTrue(payload["bytecode_disabled"])
        self.assertEqual(list(self._root.rglob("__pycache__")), [])

    def testDisablesBytecodeInChildInterpreters(self) -> None:
        """Disable bytecode in child interpreters launched without Python flags.

        Returns
        -------
        None
            Assertions verify inherited protection and the absence of pyc files.
        """
        (self._root / "orionis_cli_child.py").write_text(
            "VALUE = 1\n",
            encoding="utf-8",
        )

        result = self._run("spawn-child")

        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout.splitlines()[-1])
        self.assertTrue(payload["child_bytecode_disabled"])
        self.assertEqual(payload["bytecode_environment"], "1")
        self.assertEqual(list(self._root.rglob("__pycache__")), [])
        self.assertEqual(list(self._root.rglob("*.pyc")), [])

    def testStartupEnvironmentPreventsAllBytecodeFiles(self) -> None:
        """Protect console-script imports and children without passing -B.

        Returns
        -------
        None
            Assertions verify that no startup or application cache is written.
        """
        (self._root / "orionis_cli_child.py").write_text(
            "VALUE = 1\n",
            encoding="utf-8",
        )

        result = self._run("spawn-child", startup_environment=True)

        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout.splitlines()[-1])
        self.assertTrue(payload["bytecode_disabled"])
        self.assertTrue(payload["child_bytecode_disabled"])
        self.assertEqual(list(self._root.rglob("*.pyc")), [])
        self.assertEqual(list(self._root.rglob("__pycache__")), [])
        self.assertFalse((self._root / "bytecode").exists())

    def testUsesBootstrapFromWorkingDirectoryWithoutReactor(self) -> None:
        """Import the local bootstrap without relying on a Reactor script.

        Returns
        -------
        None
            Assertions verify the project root and local bootstrap marker.
        """
        result = self._run("serve")

        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout.splitlines()[-1])
        self.assertEqual(Path(payload["cwd"]), self._root)
        self.assertEqual(payload["marker"], "project bootstrap")
        self.assertFalse((self._root / "reactor").exists())

    def testRunsCommandsInEntryPointProcess(self) -> None:
        """Run the console handler in the process that invoked the entry point.

        Returns
        -------
        None
            Assertions verify that command execution does not create a child.
        """
        result = self._run("serve")

        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout.splitlines()[-1])
        self.assertEqual(payload["pid"], payload["entry_point_pid"])

    def testPropagatesExitCode(self) -> None:
        """Return a nonzero exit code from the console handler unchanged.

        Returns
        -------
        None
            Assertions verify that failed commands remain failures.
        """
        result = self._run("fail")

        self.assertEqual(result.returncode, 23)

    def testAllowsNoCommandArguments(self) -> None:
        """Leave the no-command behavior to the application's console handler.

        Returns
        -------
        None
            Assertions verify that no extra command is inserted by the launcher.
        """
        result = self._run()

        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout.splitlines()[-1])
        self.assertEqual(payload["argv"], ["reactor"])

    def testPreservesStandardStreams(self) -> None:
        """Preserve ordinary command input and keep stdout and stderr separate.

        Returns
        -------
        None
            Assertions verify that stream routing is unchanged.
        """
        result = self._run("serve")

        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual(lines[:2], ["bootstrap diagnostic", "command diagnostic"])
        self.assertEqual(json.loads(lines[-1])["stdin"], "protocol input\n")
        self.assertEqual(result.stderr, "application stderr\n")

    def testRedirectsMcpBootstrapAndCommandDiagnostics(self) -> None:
        """Keep MCP protocol stdout free of bootstrap and command diagnostics.

        Returns
        -------
        None
            Assertions verify diagnostic redirection before importing bootstrap.
        """
        for prefix in ((), ("-B", "-q")):
            with self.subTest(prefix=prefix):
                result = self._run(*prefix, "mcp:start", "status")
                self.assertEqual(result.returncode, 0, result.stderr)
                payload = json.loads(result.stdout)
                self.assertEqual(payload["stdin"], "protocol input\n")
                self.assertEqual(
                    payload["argv"],
                    ["reactor", *prefix, "mcp:start", "status"],
                )
                self.assertEqual(
                    result.stderr,
                    "bootstrap diagnostic\ncommand diagnostic\napplication stderr\n",
                )

    def testIgnoresExistingReactorScript(self) -> None:
        """Ignore the root Reactor script even when executing it would fail.

        Returns
        -------
        None
            Assertions verify that only the local bootstrap is executed.
        """
        (self._root / "reactor").write_text(
            "raise RuntimeError('the Reactor script must not execute')\n",
            encoding="utf-8",
        )

        result = self._run("serve")

        self.assertEqual(result.returncode, 0, result.stderr)

    def testMissingBootstrapReportsImportError(self) -> None:
        """Report a missing local bootstrap instead of launching another app.

        Returns
        -------
        None
            Assertions verify that bootstrap import failures remain visible.
        """
        (self._root / "bootstrap" / "__init__.py").write_text(
            "",
            encoding="utf-8",
        )
        (self._root / "bootstrap" / "app.py").unlink()

        result = self._run("serve")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ModuleNotFoundError", result.stderr)
        self.assertIn("bootstrap.app", result.stderr)
        self.assertEqual(result.stdout, "")

    def testMissingBootstrapIgnoresOtherProjectsOnPythonPath(self) -> None:
        """Reject a missing local bootstrap before importing another application.

        Returns
        -------
        None
            Verify the failure and the absence of a foreign import marker.
        """
        foreign_root = self._root / "other project"
        foreign_bootstrap = foreign_root / "bootstrap"
        foreign_bootstrap.mkdir(parents=True)
        (foreign_bootstrap / "__init__.py").write_text(
            "from pathlib import Path\n"
            "Path(__file__).with_name('package-imported').touch()\n",
            encoding="utf-8",
        )
        (foreign_bootstrap / "app.py").write_text(
            "from pathlib import Path\n"
            "Path(__file__).with_name('imported').touch()\n" + _BOOTSTRAP_SOURCE,
            encoding="utf-8",
        )
        (self._root / "bootstrap" / "app.py").unlink()

        result = self._run("list", extra_import_path=foreign_root)

        self.assertFalse((foreign_bootstrap / "package-imported").exists())
        self.assertFalse((foreign_bootstrap / "imported").exists())
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ModuleNotFoundError", result.stderr)
        self.assertIn("bootstrap.app", result.stderr)

    def testLocalBootstrapPreservesMissingDependencyError(self) -> None:
        """Report the original import error raised inside a local bootstrap.

        Returns
        -------
        None
            Verify that the diagnostic identifies the missing dependency.
        """
        dependency = "orionis_missing_cli_test_dependency"
        (self._root / "bootstrap" / "app.py").write_text(
            f"import {dependency}\n",
            encoding="utf-8",
        )

        result = self._run("list")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(
            result.stderr.splitlines()[-1],
            f"ModuleNotFoundError: No module named '{dependency}'",
        )

    def testProjectRegistersEntryPoint(self) -> None:
        """Register the installable command against the package's launcher.

        Returns
        -------
        None
            Assertions verify the console-script metadata in the manifest.
        """
        manifest = tomllib.loads(
            (_PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"),
        )

        self.assertEqual(
            manifest["project"]["scripts"]["orionis"],
            "orionis.console.cli:main",
        )


class TestInstalledCli(TestCase):
    """Exercise the installed console script against isolated applications."""

    def setUp(self) -> None:
        """Create a minimal application in a temporary project root.

        Returns
        -------
        None
            Prepare ``root`` for the test.
        """
        temporary = tempfile.TemporaryDirectory(prefix="orionis installed cli ")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        bootstrap = self.root / "bootstrap"
        bootstrap.mkdir()
        (bootstrap / "app.py").write_text(
            "from pathlib import Path\n"
            "from orionis import Application\n"
            "app = Application(base_path=Path.cwd()).create()\n",
            encoding="utf-8",
        )

    def _runInstalled(
        self,
        *arguments: str,
        encoding: str = "utf-8",
    ) -> subprocess.CompletedProcess[bytes]:
        """Run the installed command and capture its encoded output.

        Parameters
        ----------
        *arguments : str
            Tokens supplied to the console script.
        encoding : str, optional
            Encoding and optional error handler for the child streams.

        Returns
        -------
        subprocess.CompletedProcess[bytes]
            Process status and the exact bytes written to each pipe.
        """
        executable = Path(sysconfig.get_path("scripts")) / (
            "orionis.exe" if sys.platform == "win32" else "orionis"
        )
        return subprocess.run(
            [str(executable), *arguments],
            cwd=self.root,
            env={**checkout_environment(), "PYTHONIOENCODING": encoding},
            capture_output=True,
            check=False,
            timeout=60,
        )

    def testRunApplicationTestsThroughLegacyAndUtf8Pipes(self) -> None:
        """Run the test alias on pipes with UTF-8 and limited encodings.

        Returns
        -------
        None
            No return value.
        """
        tests = self.root / "tests"
        tests.mkdir()
        (tests / "test_probe.py").write_text(
            "from pathlib import Path\n"
            "from orionis.test import TestCase\n"
            "class TestConsumer(TestCase):\n"
            "    def testSelected(self):\n"
            "        print('consumer ' + chr(0x1f680), flush=True)\n"
            "        Path(__file__).with_name('selected').touch()\n",
            encoding="utf-8",
        )
        for prefix, encoding, marker in (
            ((), "cp1252:strict", b"consumer \\U0001f680"),
            (("-B",), "cp1252:surrogateescape", b"consumer \\U0001f680"),
            ((), "utf-8:strict", "consumer \U0001f680".encode()),
        ):
            with self.subTest(encoding=encoding):
                result = self._runInstalled(
                    *prefix,
                    "tests",
                    "--start-dir=tests",
                    "--file-pattern=test_probe.py",
                    "--method-pattern=testSelected",
                    "--no-panel",
                    encoding=encoding,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn(marker, result.stdout)
                self.assertTrue((tests / "selected").is_file())

    def testPreferApplicationTestsCommandWithFrameworkNamedFiles(self) -> None:
        """Dispatch an application's own tests command in a legacy project.

        Returns
        -------
        None
            No return value.
        """
        for relative in ("tests/framework_cli.py", "orionis/console/cli.py", "reactor"):
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("raise AssertionError('unexpected entry')\n", "utf-8")
        (self.root / "bootstrap/app.py").write_text(
            "from pathlib import Path\n"
            "from orionis import Application\n"
            "app = Application(base_path=Path.cwd())\n"
            "app.withRouting(console='custom_routes.py').create()\n",
            encoding="utf-8",
        )
        (self.root / "custom_routes.py").write_text(
            "from orionis.support.facades import Reactor\n"
            "class Handler:\n"
            "    def run(self):\n"
            "        print('application tests command')\n"
            "Reactor.command('tests', [Handler, 'run'])\n",
            encoding="utf-8",
        )
        result = self._runInstalled("tests")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(b"application tests command", result.stdout)

    def testUseApplicationTestsWithUnreadableCheckoutMetadata(self) -> None:
        """Dispatch application tests when checkout metadata cannot be read.

        Returns
        -------
        None
            Verify the application's test help for each invalid manifest.
        """
        for relative in ("tests/framework_cli.py", "orionis/console/cli.py"):
            target = self.root / relative
            target.parent.mkdir(parents=True)
            target.write_text("raise AssertionError('unexpected entry')\n", "utf-8")
        manifest = self.root / "pyproject.toml"
        manifest.mkdir()
        for kind in ("directory", "invalid encoding"):
            with self.subTest(kind=kind):
                if kind == "invalid encoding":
                    manifest.rmdir()
                    manifest.write_bytes(b"\xff\xfe[")
                result = self._runInstalled("tests", "--help")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn(b"--no-panel", result.stdout)

    def testRejectOtherFrameworkInstallation(self) -> None:
        """Report the repair command when the active CLI comes from another tree.

        Returns
        -------
        None
            No return value.
        """
        for relative in ("tests/framework_cli.py", "orionis/console/cli.py"):
            target = self.root / relative
            target.parent.mkdir(parents=True)
            target.write_text("raise AssertionError('unexpected entry')\n", "utf-8")
        (self.root / "pyproject.toml").write_text(
            '[project]\nname = "orionis"\n',
            encoding="utf-8",
        )
        result = self._runInstalled("tests")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn(b"uv sync --locked --extra jwt", result.stderr)

    def testServeHelpWithoutProjectLauncher(self) -> None:
        """Display serve options from an application without a launcher file.

        Returns
        -------
        None
            No return value.
        """
        result = self._runInstalled("serve", "--help")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(b"--port", result.stdout)
        self.assertIn(b"--no-reload", result.stdout)
